"""Compare an existing Windows slot against the freshly extracted installer."""
from hashlib import file_digest
from pathlib import Path
import sys


def inventory(root):
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise ValueError("Redirected or invalid Manager directory.")
    files = {}
    for directory, folders, names in root.walk(on_error=raise_error):
        for name in folders + names:
            path = directory / name
            if path.is_symlink() or path.is_junction():
                raise ValueError("Redirected Manager content.")
        for name in names:
            path = directory / name
            with path.open("rb") as stream:
                files[path.relative_to(root)] = file_digest(stream, "sha256").digest()
    return files


def raise_error(error):
    raise error


def matches(staged, installed):
    existing = inventory(installed)
    existing.pop(Path("Uninstall.exe"), None)
    existing.pop(Path(".review-ready.json"), None)
    return inventory(staged) == existing


if __name__ == "__main__":
    sys.exit(0 if matches(Path(sys.argv[1]), Path(sys.argv[2])) else 1)
