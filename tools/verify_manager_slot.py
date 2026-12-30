"""Compare installed Manager files to a freshly verified distribution."""
import hashlib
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


def matches(staged, installed):
    existing = inventory(installed)
    existing.pop(Path("Uninstall.exe"), None)
    existing.pop(Path(".review-ready.json"), None)
    expected = inventory(staged)
    # The XDG installer does not copy the standalone launcher into slots.
    if os.name == "posix" and Path("install-manager.sh") not in existing:
        expected.pop(Path("install-manager.sh"), None)
    return expected == existing


if __name__ == "__main__":
    sys.exit(0 if matches(Path(sys.argv[1]), Path(sys.argv[2])) else 1)
