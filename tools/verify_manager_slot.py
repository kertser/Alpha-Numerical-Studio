"""Compare installed Manager files to a freshly verified distribution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


def redirected(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0)
                                              & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def slot_file(slot, relative):
    """Check each component of a fixed entry point before switching versions."""
    path = slot
    if redirected(slot.parent) or redirected(slot):
        return False
    for part in Path(relative).parts:
        path = path / part
        if redirected(path):
            return False
    return path.is_file()


def file_digest(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest


def inventory(root):
    if redirected(root) or not root.is_dir():
        raise ValueError("Redirected or invalid Manager directory.")
    files = {}
    for directory, folders, names in os.walk(root, onerror=raise_error):
        for name in folders + names:
            path = Path(directory) / name
            if redirected(path):
                raise ValueError("Redirected Manager content.")
        for name in names:
            path = Path(directory) / name
            mode = path.lstat().st_mode
            if not stat.S_ISREG(mode):
                raise ValueError("Unexpected Manager file type.")
            with path.open("rb") as stream:
                files[path.relative_to(root)] = (file_digest(stream).digest(),
                                                 0 if os.name == "nt" else mode & 0o111)
    return files


def raise_error(error):
    raise error


def installed_files(root):
    files = inventory(root)
    files.pop(Path("Uninstall.exe"), None)
    files.pop(Path(".review-ready.json"), None)
    return files


def inventory_digest(files):
    """Detect local changes between verification and deferred activation."""
    rows = sorted((path.as_posix(), digest.hex(), mode) for path, (digest, mode) in files.items())
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode("ascii")).hexdigest()


def matches_files(expected, existing):
    # The XDG installer does not copy the standalone launcher into slots.
    if os.name == "posix" and Path("install-manager.sh") not in existing:
        expected = {p: value for p, value in expected.items() if p != Path("install-manager.sh")}
    return expected == existing


def matches(staged, installed):
    return matches_files(inventory(staged), installed_files(installed))


if __name__ == "__main__":
    sys.exit(0 if matches(Path(sys.argv[1]), Path(sys.argv[2])) else 1)
