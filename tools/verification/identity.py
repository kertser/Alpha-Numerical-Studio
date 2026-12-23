"""Audit tracked sources and optional sdist/wheel files from the repository root.

The allowlist pins the ordered matching lines (or historical fixture bytes)
per path. Review changed lines before updating a digest. No path exceptions.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import zipfile

PATTERN = re.compile(rb"elmer[ _-]*studio", re.I)
ALLOW = json.loads(Path(__file__).with_name("identity.json").read_text())


def entries(artifact):
    if not artifact:
        for name in subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0"):
            if name:
                yield name, Path(name).read_bytes()
    elif artifact.endswith(".whl"):
        with zipfile.ZipFile(artifact) as wheel:
            for name in wheel.namelist():
                yield name, wheel.read(name)
    else:
        with tarfile.open(artifact) as source:
            for item in source:
                if item.isfile():
                    yield item.name.split("/", 1)[-1], source.extractfile(item).read()


def audit(artifact=None):
    found = {}
    for name, data in entries(artifact):
        if PATTERN.search(name.encode()):
            raise SystemExit(f"Legacy path: {name}")
        if name.endswith(".esm"):
            # Public golden archives are immutable, including nested snapshots.
            matches = data
        else:
            matches = b"\n".join(line for line in data.splitlines() if PATTERN.search(line))
        if matches:
            key = re.sub(r"^alpha_numerical_studio-[^/]+\.dist-info/", "", name)
            key = {"METADATA": "README.md", "PKG-INFO": "README.md",
                   "alpha_numerical_studio.egg-info/PKG-INFO": "README.md",
                   "licenses/NOTICE.md": "NOTICE.md"}.get(key, key)
            found[name] = (key, hashlib.sha256(matches).hexdigest())
    unexpected = [name for name, (key, digest) in found.items() if ALLOW.get(key, {}).get("sha256") != digest]
    if not artifact:
        unexpected.extend(key for key in ALLOW if Path(key).exists() and key not in found)
    if unexpected:
        raise SystemExit(f"Review identity exceptions: {unexpected}")
    print(f"{artifact or 'tracked'}: {len(found)} reviewed files")


if __name__ == "__main__":
    audit()
    for argument in sys.argv[1:]:
        path = Path(argument)
        for archive in (path.iterdir() if path.is_dir() else [path]):
            audit(str(archive))
