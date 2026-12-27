"""Bounded project assets and disposable native evaluation. No kernel work in writer transactions."""
from __future__ import annotations

import base64
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import cad_transfer, domain
from .contracts import CadActivity, CadBuild, ValidationError, Error, decode, digest, encode, require
from .storage import load

LIMIT = 2 << 20  # Legacy JSON command only. The owner binary path uses the configured policy.


def assets(db, state):
    blobs = {}
    for n in domain.model_at(state).root.walk():
        if n.kind == "geom.import":
            name = n.get("file")
            require(re.fullmatch(r"[0-9a-f]{64}\.(step|stp|iges|igs|brep)", name), "asset-integrity")
            row = db.execute("SELECT data FROM assets WHERE name=?", (name,)).fetchone()
            require(row and digest(row[0]) == name.split(".")[0], "asset-integrity")
            blobs[name] = row[0]
    return blobs


class Evaluator:
    def __init__(self):
        self.guard = threading.Lock()
        self.policy = cad_transfer.Policy.configured()
        self.pending = None
        self.active = None
        self.cache = {}

    def upload(self, db, cmd):
        name = cmd.checksum+"."+cmd.format
        try:
            block = base64.b64decode(cmd.chunk, validate=True)
        except ValueError as exc:
            raise Error("invalid-chunk") from exc
        with self.guard:
            if not cmd.offset:
                self.pending = (name, bytearray())
            require(self.pending and self.pending[0] == name and len(self.pending[1]) == cmd.offset, "offset")
            data = self.pending[1]
            require(len(data)+len(block) <= min(LIMIT, self.policy.file), "asset-limit")
            data.extend(block)
            if not cmd.final:
                return dict(offset=len(data))
            self.pending = None
            require(digest(bytes(data)) == cmd.checksum, "asset-integrity")
            cad_transfer.reject_active(data)
            self.policy.check(db, name, len(data))
            db.execute("INSERT OR IGNORE INTO assets VALUES (?,?)", (name, data))
            return dict(name=name, size=len(data))

    def lookup(self, stamp, revision, binary=False):
        with self.guard:
            pair = self.cache.get(stamp)
            require(pair and pair[0]["revision"] == revision, "build-previous-feature")
            return pair[1] if binary else pair[0]

    def run(self, service, cmd):
        require(sys.platform == "linux", "unsupported-platform")
        with service.tx(False) as db:
            head, state = load(db)
            require(state.get("capability") == "cad-v1", "unsupported-capability")
            if cmd.op == "build-activity":
                with self.guard:
                    require(self.active and self.active[0] == cmd.attempt, "inactive")
                    require(self.active[3] == head == cmd.base, "stale")
                    # Only a fixed-size stage and native ID can cross the parser boundary.
                    record = os.pread(self.active[2], 33, 0)
                    stages = {b"F": "feature", b"I": "import", b"N": "topology",
                              b"T": "tessellation", b"V": "validation", b"E": "encoding"}
                    stage = stages.get(record[:1], "starting")
                    ref = record[1:].decode("ascii", "ignore")
                    node = ref if ref in state["ids"].values() else None
                    return CadActivity(attempt=cmd.attempt, revision=head, stage=stage, node=node).model_dump()
            if cmd.op == "cancel-build":
                with self.guard:
                    require(self.active and self.active[0] == cmd.attempt, "inactive")
                    self.active[1].kill()
                    self.active = None
                    return dict(cancelled=True)
            require(head == cmd.base, "stale", head=head)
            blobs = assets(db, state)
        # Stage stdin before publishing the process. A simultaneous cancellation
        # must never leave the writer sending a snapshot to a closed pipe.
        with (tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as output,
              tempfile.TemporaryFile() as request, tempfile.TemporaryFile() as progress):
            request.write(encode([state, cmd.model_dump()]).encode())
            request.seek(0)
            for name, data in blobs.items():
                (Path(tmp)/name).write_bytes(data)
            fd = output.fileno()
            with self.guard:
                require(self.active is None, "build-busy")
                proc = subprocess.Popen([sys.executable, "-m", "studio.engineering.cad_worker", tmp, str(fd), str(progress.fileno())],
                                        stdin=request, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        pass_fds=(fd, progress.fileno()), env=dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                                        PYTHONDONTWRITEBYTECODE="1", HOME=tmp))
                self.active = (cmd.attempt, proc, progress.fileno(), head)
            try:
                proc.communicate(timeout=35)
                with self.guard:
                    require(self.active and self.active[1] is proc, "cancelled")
                require(proc.returncode == 0, "native-build-interrupted")
                output.seek(0)
                raw = output.read(19 << 20)
                require(len(raw) >= 4, "native-build-interrupted")
                size = struct.unpack_from("<I", raw)[0]
                require(size <= 2 << 20, "inventory-limit")
                info, packet = decode(raw[4:4+size]), raw[4+size:]
                if "error" in info:
                    raise Error(info["error"], **info["details"])
                try:
                    CadBuild.model_validate_json(raw[4:4+size])
                except ValidationError as exc:
                    raise Error("invalid-scene") from exc
                levels = {"object", "domain", "boundary", "point"}
                if info["dimension"] == 3:
                    levels.add("edge")
                require(set(info["entities"]) == levels and digest(info["entities"]) == info["topology"]
                        and all(item["number"] == i for group in info["entities"].values()
                                for i, item in enumerate(group, 1)), "invalid-topology")
                require(info["project"] == service.project and info["revision"] == head
                        and info["target"] == cmd.target and digest(packet) == info["packet"], "invalid-scene")
                with service.tx(False) as db:
                    require(load(db)[0] == head, "stale")
                    with self.guard:
                        require(self.active and self.active[1] is proc, "cancelled")
                        self.cache[info["build"]] = info, packet
                        if len(self.cache) > 3:
                            del self.cache[next(iter(self.cache))]
                        self.active = None
                return decode(encode(info))
            except subprocess.TimeoutExpired as exc:
                proc.kill()
                proc.wait()
                raise Error("build-timeout") from exc
            finally:
                with self.guard:
                    if self.active and self.active[1] is proc:
                        self.active = None
