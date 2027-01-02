"""Stage an authenticated review service package on Linux without Git."""

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile


MAX_PACKAGE = 4 * 2**30
REVISION = re.compile(r"[a-f0-9]{40}")


def service_root():
    return Path.home() / ".alpha-numerical-studio" / "review-service"


def private_directory(path):
    if path.is_symlink():
        raise ValueError(f"Redirected review service directory: {path}")
    path.mkdir(mode=0o700, exist_ok=True)
    info = path.stat()
    if not path.is_dir() or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError(f"The review service directory must be owned by this account: {path}")
    return path


def slot_identity(path, revision):
    """An installed slot is never resolved through a profile-supplied symlink."""
    root = service_root()
    if not REVISION.fullmatch(revision) or path != root / "slots" / revision:
        return False
    parts = [root.parent, root, root / "slots", path]
    if any(p.is_symlink() or not p.is_dir() or p.stat().st_uid != os.getuid()
           or p.stat().st_mode & 0o022 for p in parts):
        return False
    marker = path / ".service-ready"
    return (not marker.is_symlink() and marker.is_file() and marker.stat().st_size == 41
            and marker.read_text(encoding="ascii") == revision + "\n")


def checked_archive(stream, destination, size, digest):
    if not 0 < size <= MAX_PACKAGE or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Invalid review service package size or checksum.")
    checksum = hashlib.sha256()
    with destination.open("xb") as target:
        remaining = size
        while remaining:
            block = stream.read(min(remaining, 1024 * 1024))
            if not block:
                raise ValueError("The package transfer was interrupted.")
            target.write(block)
            checksum.update(block)
            remaining -= len(block)
    if stream.read(1) or checksum.hexdigest() != digest:
        raise ValueError("The transferred package does not match the supplied checksum.")


def unpack(archive, target):
    seen, total = set(), 0
    with tarfile.open(archive, "r|gz") as bundle:
        for member in bundle:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or not path.parts or ".." in path.parts or "\\" in member.name
                    or path in seen or len(seen) >= 100000 or member.size < 0
                    or not (member.isdir() or member.isfile())):
                raise ValueError(f"Unsafe or duplicate package entry: {member.name}")
            seen.add(path)
            total += member.size
            if total > MAX_PACKAGE:
                raise ValueError("The unpacked service package exceeds its size limit.")
            destination = target.joinpath(*path.parts)
            if member.isdir():
                destination.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with bundle.extractfile(member) as source, destination.open("xb") as output:
                    shutil.copyfileobj(source, output)
                destination.chmod(0o700 if member.mode & 0o100 else 0o600)


def install(stream, revision, size, digest):
    import fcntl

    if not REVISION.fullmatch(revision):
        raise ValueError("Invalid service revision.")
    root = service_root()
    for path in (root.parent, root, root / "slots"):
        private_directory(path)
    slot = root / "slots" / revision
    fd = os.open(root / "install.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(prefix=".stage-", dir=root) as directory:
            archive = Path(directory) / "service.tar.gz"
            checked_archive(stream, archive, size, digest)
            if slot_identity(slot, revision):
                return slot
            if slot.exists() or slot.is_symlink():
                raise ValueError("The target version is occupied by an incomplete or unmanaged installation.")
            staged = Path(directory) / "payload"
            staged.mkdir(mode=0o700)
            unpack(archive, staged)
            if ((staged / "service.revision").read_text(encoding="ascii") != revision + "\n"
                    or (staged / ".service-ready").exists()
                    or not (staged / "web/dist/index.html").is_file()
                    or not (staged / "tools/dev_host.py").is_file()):
                raise ValueError("The service bundle does not match the approved revision.")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "PIP_"))}
            env.update(QT_QPA_PLATFORM="offscreen", PIP_CONFIG_FILE=os.devnull)
            def run(command):
                subprocess.run(command, cwd=staged, env=env, check=True, stdout=sys.stderr,
                               stdin=subprocess.DEVNULL, timeout=600)

            run([sys.executable, "-I", "-m", "venv", ".venv"])
            python = str(staged / ".venv/bin/python")
            run([python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "install",
                 "--no-index", "--only-binary=:all:", "--find-links=wheelhouse", "-r", "web/review-linux.txt"])
            run([python, "-I", "-m", "pip", "--isolated", "check"])
            run([python, "-B", "-c", "from web.host import files; from studio.engineering.service import Service; "
                 "from web.runtime import assets; assets(); assert files()['/index.html']"])
            shutil.rmtree(staged / "wheelhouse")
            (staged / ".service-ready").write_text(revision + "\n", encoding="ascii")
            staged.rename(slot)
    return slot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("size", type=int)
    parser.add_argument("sha256")
    args = parser.parse_args()
    os.umask(0o077)
    print(install(sys.stdin.buffer, args.revision, args.size, args.sha256))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
