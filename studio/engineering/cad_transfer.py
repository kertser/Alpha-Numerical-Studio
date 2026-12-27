"""Owner-scoped CAD staging. Only verified, complete sources enter the asset table."""
from __future__ import annotations

import hashlib
import mmap
import os
import re
import tempfile
import threading
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from .contracts import Hash, Id, Record, Revision, digest, require, uid
from .storage import load

CHUNK = 512 << 10
IDLE = 120
COUNT = 32


def limit(variable, default, maximum):
    value = os.environ.get(variable, str(default))
    if not re.fullmatch(r"[1-9][0-9]{0,2}", value) or int(value) > maximum:
        raise ValueError(f"{variable} must be an integer from 1 to {maximum} MiB")
    return int(value) << 20


@dataclass(frozen=True)
class Policy:
    file: int
    project: int

    @classmethod
    def configured(cls):
        budget = limit("STUDIO_CAD_PROJECT_MIB", 64, 128)
        return cls(min(limit("STUDIO_CAD_FILE_MIB", 32, 64), budget), budget)

    def check(self, db, name, size):
        require(0 < size <= self.file, "asset-limit", maximum=self.file)
        used, count = db.execute("SELECT coalesce(sum(length(data)),0),count(*) FROM assets WHERE name<>?",
                                 (name,)).fetchone()
        require(used + size <= self.project and count < COUNT, "asset-budget", maximum=self.project, files=COUNT)


class Begin(Record):
    version: Literal[1]
    project: Id
    op: Literal["begin-cad"]
    base: Revision
    format: Literal["step", "stp", "igs", "iges", "brep"]
    checksum: Hash
    size: int = Field(gt=0)

    @property
    def name(self):
        return self.checksum + "." + self.format


class End(Record):
    version: Literal[1]
    project: Id
    op: Literal["publish-cad", "abort-cad"]
    transfer: Id


class Block(Record):
    transfer: Id
    offset: int = Field(ge=0)
    checksum: Hash


# Reject active and externally referenced content before handoff to the isolated
# parser. Framing is an admission check, not a substitute for native validation.
UNSAFE = re.compile(rb"<\s*(?:[!?]|/?[a-z])|javascript:|\.\.[/\\]|\b(?:REFERENCE|ANCHOR)\s*;|"
                    rb"\b(?:EXTERNAL_SOURCE|EXTERNALLY_DEFINED_ITEM)\s*\(", re.I)


def reject_active(data):
    require(not UNSAFE.search(data) and data[:2] not in (b"#!", b"MZ", b"PK"), "unsafe-cad")


def validate_source(data, fmt):
    reject_active(data)
    head, tail = data[:512], data[-512:].rstrip()
    if fmt in ("step", "stp"):
        valid = head.lstrip().startswith(b"ISO-10303-21;") and tail.endswith(b"END-ISO-10303-21;")
    elif fmt in ("igs", "iges"):
        valid = head[72:73] == b"S" and re.search(rb"T *\d{1,7}$", tail)
    else:
        valid = head.lstrip().startswith((b"DBRep_DrawableShape", b"CASCADE Topology V"))
    require(valid and data.find(b"\x00") < 0, "cad-format")


class Transfers:
    """One anonymous file per project. Bind every control and block to its starting session."""

    def __init__(self, service):
        self.service = service
        self.guard = threading.Lock()
        self.pending = None

    def _clear(self):
        if self.pending:
            self.pending.close()
            self.pending = None

    def expire(self, *, close=False):
        # The HTTP accept loop must not wait for a publication transaction.
        if self.guard.acquire(blocking=close):
            try:
                if self.pending and (close or self.deadline <= time.monotonic()):
                    self._clear()
            finally:
                self.guard.release()

    def _check(self, db, request):
        require(request.project == self.service.project, "forbidden")
        head, state = load(db)
        require(head == request.base, "stale", head=head)
        require(state.get("capability") == "cad-v1", "unsupported-capability")
        self.service.cad.policy.check(db, request.name, request.size)

    def begin(self, session, request):
        with self.guard:
            with self.service.tx(False) as db:
                self._check(db, request)
            require(not self.pending or self.deadline <= time.monotonic() or self.session == session,
                    "upload-busy")
            self._clear()
            self.pending = tempfile.TemporaryFile(dir=self.service.root)
            self.session, self.transfer, self.request = session, uid(), request
            self.deadline = time.monotonic() + IDLE
            return dict(transfer=self.transfer, chunk=CHUNK)

    def _authorize(self, session, transfer):
        require(self.pending and self.session == session and self.transfer == transfer
                and self.deadline > time.monotonic(), "inactive-upload")

    def append(self, session, block, data):
        with self.guard:
            self._authorize(session, block.transfer)
            try:
                require(block.offset == self.pending.tell(), "offset")
                require(len(data) == min(CHUNK, self.request.size - block.offset) > 0, "invalid-chunk")
                require(digest(data) == block.checksum, "asset-integrity")
                self.pending.write(data)
                self.deadline = time.monotonic() + IDLE
                return dict(offset=self.pending.tell())
            except BaseException:
                self._clear()
                raise

    def end(self, session, request):
        with self.guard:
            self._authorize(session, request.transfer)
            try:
                if request.op == "abort-cad":
                    return dict(aborted=True)
                source = self.request
                require(self.pending.tell() == source.size, "invalid-chunk")
                self.pending.flush()
                with mmap.mmap(self.pending.fileno(), 0, access=mmap.ACCESS_READ) as data:
                    require(hashlib.sha256(data).hexdigest() == source.checksum, "asset-integrity")
                    validate_source(data, source.format)
                    with self.service.tx() as db:
                        self._check(db, source)
                        inserted = db.execute("INSERT OR IGNORE INTO assets VALUES(?,?)", (source.name, data))
                        if not inserted.rowcount:
                            row = db.execute("SELECT data FROM assets WHERE name=?", (source.name,)).fetchone()
                            require(row and digest(row[0]) == source.checksum, "asset-integrity")
                return dict(name=source.name, size=source.size)
            finally:
                self._clear()
