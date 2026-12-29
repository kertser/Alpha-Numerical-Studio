"""Install the Linux review client in immutable slots under one XDG root."""

import fcntl
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tkinter

PAYLOAD = Path(__file__).resolve().parents[1]


def atomic_text(destination, text):
    with tempfile.NamedTemporaryFile("w", dir=destination.parent, encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


def check_slot(slot, revision):
    if slot.is_symlink() or (slot / "manager.revision").read_text().strip() != revision:
        raise ValueError("The installed version slot does not match the review package.")
    manifest = "manager.bootstrap.json"
    if (PAYLOAD / manifest).is_file() and (slot / manifest).read_bytes() != (PAYLOAD / manifest).read_bytes():
        raise ValueError("The installed bootstrap metadata does not match the review package.")
    for source in sorted((PAYLOAD / "tools").glob("*.py")):
        candidate = slot / "tools" / source.name
        if candidate.is_symlink() or candidate.read_bytes() != source.read_bytes():
            raise ValueError(f"Installed version differs from the package in {source.name}.")
        compile(candidate.read_bytes(), source.name, "exec")


def install(data):
    if not tkinter.TkVersion:
        raise RuntimeError("Install the Python Tk package for your Linux distribution.")
    revision = (PAYLOAD / "manager.revision").read_text().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid review package revision.")
    root = data / "alpha-numerical-studio-review"
    if any(c in str(root) for c in '\n\r"\\$`%'):
        raise ValueError("Use a simple absolute XDG data path for the Studio Manager shortcut.")
    slots = root / "slots"
    if root.is_symlink() or slots.is_symlink():
        raise ValueError("The application root and its slots must be local directories.")
    slots.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid() or slots.stat().st_uid != os.getuid():
        raise ValueError("The review application directories must belong to the current user.")
    lock_path = root / "install.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        slot = slots / revision
        if not slot.exists():
            with tempfile.TemporaryDirectory(prefix=".stage-", dir=slots) as directory:
                staged = Path(directory) / revision
                staged.mkdir(mode=0o700)
                for item in ("tools", "web", "runtime", "vendor", "studio"):
                    if (PAYLOAD / item).is_dir():
                        shutil.copytree(PAYLOAD / item, staged / item)
                for item in ("manager.revision", "LICENSE", "NOTICE.md"):
                    shutil.copyfile(PAYLOAD / item, staged / item)
                if (PAYLOAD / "manager.bootstrap.json").is_file():
                    shutil.copyfile(PAYLOAD / "manager.bootstrap.json", staged / "manager.bootstrap.json")
                check_slot(staged, revision)
                staged.replace(slot)
        check_slot(slot, revision)

        active = root / "current"
        relative = Path("slots") / revision
        previous = os.readlink(active) if active.is_symlink() else None
        if active.exists() and previous is None:
            raise ValueError("The current slot marker was replaced by a regular file or directory.")
        if previous and not re.fullmatch(r"slots/[0-9a-f]{40}", previous):
            raise ValueError("The current slot marker points outside the managed slots.")

        desktop = data / "applications" / "alpha-numerical-studio-review.desktop"
        desktop.parent.mkdir(parents=True, exist_ok=True)
        proof = root / "launcher.desktop"
        if desktop.is_symlink() or proof.is_symlink() or (desktop.exists() and
                (not proof.is_file() or desktop.read_bytes() != proof.read_bytes())):
            raise ValueError("The review shortcut is owned by another installation.")
        python = shutil.which("python3.12") or sys.executable
        launch = f"""[Desktop Entry]
Type=Application
Name=Alpha-Numerical Studio Manager (Review)
Exec="{python}" -I -B "{active}/tools/start_manager.py"
Icon={active}/web/public/identity/studio.svg
Terminal=false
Categories=Science;Engineering;
"""
        atomic_text(proof, launch)
        atomic_text(desktop, launch)
        if previous and previous != str(relative):
            atomic_text(root / "previous", previous + "\n")
        with tempfile.TemporaryDirectory(prefix=".activate-", dir=root) as directory:
            marker = Path(directory) / "slot"
            marker.symlink_to(relative)
            marker.replace(active)

    print(f"Installed Studio Manager in {root}.")
    print("Open Alpha-Numerical Studio Manager (Review) from the application menu.")


if __name__ == "__main__":
    install(Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share").resolve())
