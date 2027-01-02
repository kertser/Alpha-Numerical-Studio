"""Transactional filesystem primitives for the solver-managed data directory."""
from __future__ import annotations

import errno
import json
import os
import re
import stat
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

CHUNK = 1 << 20
WINDOWS_RESERVED = re.compile(r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?$")


class SolverError(RuntimeError):
    """A solver operation failed with a user-facing explanation."""


class InstallCancelled(SolverError):
    """An operation was stopped before the next state change."""


def check_cancel(cancel):
    if cancel():
        raise InstallCancelled("Solver installation cancelled.")


def atomic_json(path: Path, record):
    """Publish a complete JSON record on the same volume as the destination."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix="." + path.name + "-", delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(record, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        deadline = time.monotonic() + 1
        while True:
            try:
                os.replace(temp, path)
                break
            except PermissionError as exc:
                # A Windows reader can hold the old JSON file open without delete sharing.
                if getattr(exc, "winerror", None) not in (5, 32) or time.monotonic() >= deadline:
                    raise
                time.sleep(0.02)
    finally:
        temp.unlink(missing_ok=True)


class FileLock:
    """A process-owned lock. The OS releases it if the process dies."""

    def __init__(self, path, *, wait=600, cancel=lambda: False):
        self.path = Path(path)
        self.wait = wait
        self.cancel = cancel

    def __enter__(self):
        if self.path.is_symlink():
            raise SolverError(f"Refusing a redirected lock file: {self.path}")
        self.file = self.path.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                # The CRT can lock a byte beyond EOF. Initializing the file
                # before acquiring the lock races with another process that
                # has already locked that byte.
                def lock():
                    self.file.seek(0)
                    msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                def lock():
                    fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            deadline = time.monotonic() + self.wait
            while True:
                check_cancel(self.cancel)
                try:
                    lock()
                    return self
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise SolverError(f"Could not lock solver data at {self.path}: {exc}") from exc
                    if time.monotonic() >= deadline:
                        raise SolverError(f"Another process holds {self.path}. Wait for it to finish and retry.") from exc
                    time.sleep(0.1)
        except BaseException:
            self.file.close()
            raise

    def __exit__(self, *exc):
        self.file.close()


def relative_parts(name: str) -> tuple[str, ...]:
    """Use portable names. Reject both POSIX and Windows path redirections."""
    if not isinstance(name, str) or "\\" in name or ":" in name or any(ord(ch) < 32 for ch in name):
        raise SolverError(f"Unsafe archive path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or any(p == ".." or p.endswith((" ", ".")) or WINDOWS_RESERVED.fullmatch(p)
                                 or any(c in p for c in '<>"|?*') for p in path.parts):
        raise SolverError(f"Unsafe archive path: {name!r}")
    return path.parts


def extract(archive: Path, dest: Path, limit: int, cancel):
    """Extract regular files/directories only, with bounded size and cooperative cancellation."""
    entries = 0
    size = 0
    seen: dict[str, tuple[str, ...]] = {}

    def write(name, directory, count, mode, opener):
        nonlocal entries, size
        check_cancel(cancel)
        entries += 1
        size += count
        if entries > 100_000 or count < 0 or size > limit:
            raise SolverError("Solver archive exceeds its declared extraction limits.")
        parts = relative_parts(name)
        if not parts:
            if directory:
                return
            raise SolverError(f"Unsafe empty file path: {name!r}")
        for end in range(1, len(parts) + 1):
            prefix = parts[:end]
            key = "/".join(prefix).casefold()
            if seen.setdefault(key, prefix) != prefix:
                raise SolverError(f"Conflicting archive paths: {name!r}")
        target = dest.joinpath(*parts)
        if directory:
            target.mkdir(parents=True, exist_ok=True)
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        remaining = count
        with opener() as src, target.open("xb") as out:
            while chunk := src.read(CHUNK):
                check_cancel(cancel)
                remaining -= len(chunk)
                if remaining < 0:
                    raise SolverError(f"Archive member exceeds its declared size: {name!r}")
                out.write(chunk)
        if remaining:
            raise SolverError(f"Truncated archive member: {name!r}")
        if os.name != "nt":
            target.chmod(0o644 | (mode & 0o111))

    try:
        if archive.name.endswith(".zip"):
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    mode = member.external_attr >> 16
                    if stat.S_IFMT(mode) not in (0, stat.S_IFDIR, stat.S_IFREG):
                        raise SolverError(f"Unsupported archive member: {member.filename!r}")
                    write(member.filename, member.is_dir(), member.file_size, mode,
                          lambda: bundle.open(member))
        else:
            with tarfile.open(archive, "r|*") as bundle:
                for member in bundle:
                    if not (member.isdir() or member.isfile()) or member.issparse():
                        raise SolverError(f"Unsupported archive member: {member.name!r}")
                    write(member.name, member.isdir(), member.size, member.mode,
                          lambda: bundle.extractfile(member))
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError, RuntimeError) as exc:
        if isinstance(exc, SolverError):
            raise
        raise SolverError(f"Could not extract solver archive: {exc}") from exc
