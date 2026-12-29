"""One private local directory per project. All published bytes are SQLite-owned."""
from __future__ import annotations

import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from studio.core.solver_storage import FileLock, SolverError

from .contracts import Error, decode, digest, encode, require, uid

SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE project(id TEXT PRIMARY KEY, location TEXT, lineage TEXT, owner TEXT);
CREATE TABLE revisions(rev INTEGER PRIMARY KEY, state TEXT, hash TEXT, decision TEXT);
CREATE TABLE receipts(principal TEXT, key TEXT, request TEXT, reply TEXT, PRIMARY KEY(principal,key));
CREATE TABLE events(seq INTEGER PRIMARY KEY AUTOINCREMENT, time REAL, producer TEXT, kind TEXT, data TEXT);
CREATE TABLE grants(id TEXT PRIMARY KEY, base INTEGER, expires REAL, revoked INTEGER, remaining INTEGER);
CREATE TABLE proposals(id TEXT PRIMARY KEY, principal TEXT, base INTEGER, plan TEXT, body TEXT, status TEXT);
CREATE TABLE jobs(run TEXT PRIMARY KEY, attempt TEXT UNIQUE, rev INTEGER, op TEXT, status TEXT,
                  intent TEXT, progress TEXT, heartbeat REAL, result TEXT, seal TEXT, artifact BLOB);
CREATE UNIQUE INDEX one_active ON jobs((1)) WHERE status IN ('queued','running','stopping','unknown');
PRAGMA user_version=1;
"""
ACTIVE = ("queued", "running", "stopping", "unknown")
WINDOW = 128


def location(path):
    stat = path.stat()
    return f"{stat.st_dev}/{stat.st_ino}/{stat.st_uid}"


def connect(root, create=False, *, timeout=10):
    path = root / "project.sqlite"
    require(not path.is_symlink(), "ownership-lost")
    db = sqlite3.connect(path.as_uri() + ("?mode=rwc" if create else "?mode=rw"),
                         uri=True, isolation_level=None, timeout=timeout, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


@contextmanager
def transaction(root, write=True, *, timeout=10):
    db = connect(root, timeout=timeout)
    try:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()


def event(db, kind, producer="worker", **data):
    seq = db.execute("INSERT INTO events(time,producer,kind,data) VALUES(?,?,?,?)",
                     (time.time(), producer, kind, encode(data))).lastrowid
    db.execute("DELETE FROM events WHERE seq<=?", (seq-WINDOW,))
    return seq


def save(db, state, decision):
    # Revision timestamps outlive the bounded activity log and WAL checkpoints.
    record = dict(decision, modified=time.time())
    rev = db.execute("INSERT INTO revisions(state,hash,decision) VALUES(?,?,?)",
                     (encode(state), digest(state), encode(record))).lastrowid
    event(db, "revision", "owner", revision=rev)
    return rev


def load(db, rev=None):
    row = db.execute("SELECT * FROM revisions ORDER BY rev DESC LIMIT 1" if rev is None
                     else "SELECT * FROM revisions WHERE rev=?", () if rev is None else (rev,)).fetchone()
    require(row, "missing-revision")
    state = decode(row["state"])
    require(digest(state) == row["hash"], "corrupt-revision")
    return row["rev"], state


class Workspace:
    def __init__(self, path, state=None, lineage=None, blobs=None):
        root = self.root = Path(path).absolute()
        if state is not None:
            root.mkdir(mode=0o700)
        require(root.is_dir() and not root.is_symlink() and root.stat().st_uid == os.getuid()
                and root.stat().st_mode & 0o077 == 0, "private-workspace-required")
        self.lock = FileLock(root / "writer.lock", wait=0)
        try:
            self.lock.__enter__()
        except SolverError as exc:
            raise Error("writer-busy") from exc
        try:
            self.owner = uid()
            db = connect(root, state is not None)
            try:
                if state is not None:
                    require(db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal", "storage")
                    db.executescript(SCHEMA)
                    db.execute("INSERT INTO project VALUES(?,?,?,?)", (uid(), location(root), encode(lineage), self.owner))
                    if state.get("capability") == "cad-v1":
                        db.execute("CREATE TABLE assets(name TEXT PRIMARY KEY, data BLOB NOT NULL)")
                        db.executemany("INSERT INTO assets VALUES(?,?)", (blobs or {}).items())
                    save(db, state, {"op": "create", "lineage": lineage})
                    db.commit()
                require(db.execute("PRAGMA user_version").fetchone()[0] == 1, "unsupported-schema")
                row = db.execute("SELECT * FROM project").fetchone()
                require(row and row["location"] == location(root), "unverified-copy")
                self.project = row["id"]
                self.lineage = decode(row["lineage"])
                self.identity = location(root / "project.sqlite")
                load(db)
                if row["owner"] != self.owner:
                    db.execute("UPDATE project SET owner=?", (self.owner,))
                # Keep WAL open across short calls. Each operation still has a separate
                # transaction and synchronous FULL, without a last-close checkpoint per poll.
                self.anchor = connect(root)
                self.anchor.execute("SELECT id FROM project").fetchone()
            finally:
                db.close()
        except BaseException:
            self.close()
            raise

    @staticmethod
    def inspect(path):
        """Trusted local read-only fallback. No recovery, credentials, jobs or mutation."""
        root = Path(path).absolute()
        file = root / "project.sqlite"
        require(root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o077 == 0
                and not root.is_symlink() and not file.is_symlink(), "private-workspace-required")
        db = sqlite3.connect(file.as_uri()+"?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            require(db.execute("PRAGMA user_version").fetchone()[0] == 1, "unsupported-schema")
            revision, state = load(db)
            return dict(project=db.execute("SELECT id FROM project").fetchone()[0],
                        revision=revision, read_only=True, model_hash=digest(state), snapshot=state)
        finally:
            db.close()

    def check(self, db):
        row = db.execute("SELECT * FROM project").fetchone()
        try:
            valid = (not self.lock.file.closed and row and row["id"] == self.project and row["owner"] == self.owner
                     and location(self.root) == row["location"] and self.identity == location(self.root / "project.sqlite")
                     and os.path.samestat(os.fstat(self.lock.file.fileno()), (self.root / "writer.lock").stat()))
        except OSError:
            valid = False
        require(valid, "ownership-lost")

    @contextmanager
    def tx(self, write=True):
        require(not self.lock.file.closed, "ownership-lost")
        with transaction(self.root, write) as db:
            self.check(db)
            yield db
            self.check(db)

    def close(self):
        if hasattr(self, "anchor"):
            self.anchor.close()
        self.lock.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
