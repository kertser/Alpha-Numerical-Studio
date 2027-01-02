"""Acceptance checks for the exact Windows artifact on a fresh hosted runner."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import ZipFile


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_package(folder, revision):
    check(re.fullmatch("[a-f0-9]{40}", revision), "Invalid build revision")
    check((folder/"REVISION").read_text().strip() == revision, "Wrong artifact revision")
    installer = folder/f"Manager-{revision[:12]}.exe"
    digest, name = (folder/"SHA256SUMS").read_text().split()
    with installer.open("rb") as stream:
        check(name == installer.name and hashlib.file_digest(stream, "sha256").hexdigest() == digest,
              "Windows installer checksum mismatch")
    with ZipFile(folder/(installer.stem+"-windows-slot.zip")) as archive:
        check(archive.read("manager.revision").decode().strip() == revision, "Slot revision mismatch")
        launcher = archive.read("tools/start_manager.py")
    return installer, launcher


def exercise(folder, revision):
    check(sys.platform == "win32" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
          and os.environ.get("GITHUB_ACTIONS") == "true", "Use an isolated Windows hosted runner")
    installer, launcher = check_package(folder, revision)
    version = revision[:12]
    root = Path(os.environ["LOCALAPPDATA"])/"Programs"/"ANSManager-Review"
    slots = root/"slots"
    active = slots/version
    desktop = Path(os.environ["USERPROFILE"])/"Desktop"/"Studio Manager (Review).lnk"
    menu = Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs"/desktop.name
    data = Path.home()/".alpha-numerical-studio"
    for path in (root, desktop, menu, data):
        check(not os.path.lexists(path), f"Refusing to modify a pre-existing installation at {path}")
    stale = slots/(".stage-"+version)
    sentinels = [stale/"interrupted", slots/"archived"/"preserve", data/"review-profiles/Lab.json",
                 data/"projects/retained/project.sqlite", data/"manager-view.json"]
    for path in sentinels:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("retain "+path.name)

    def preserved():
        for path in sentinels:
            check(path.read_text() == "retain "+path.name, f"Unexpected change to {path}")

    def backups():
        return set(slots.glob("*.previous-"+version))

    def setup(label, *options):
        print(label, flush=True)
        subprocess.run([installer, "/S", *options], check=True, timeout=180)
        check((active/"manager.revision").read_text().strip() == revision, "Installed revision mismatch")
        check((active/"tools/start_manager.py").read_bytes() == launcher, "Installed launcher mismatch")
        check(desktop.is_file() and menu.is_file(), "Missing Studio shortcut")
        check(not [p for p in slots.glob("*.stage") if p != stale], "Setup left a new staging directory")
        preserved()

    setup("Install alongside interrupted staging and a sibling installation")
    desktop.unlink()
    setup("Repair missing shortcut without replacing a healthy slot")
    check(not backups(), "Intact Manager was unexpectedly replaced")
    damaged = b"# damaged launcher\n"
    (active/"tools/start_manager.py").write_bytes(damaged)
    setup("Repair changed launcher")
    first, = backups()
    check((first/"tools/start_manager.py").read_bytes() == damaged, "Damaged slot was lost")
    setup("Reinstall intact Manager", "/REINSTALL")
    second, = backups() - {first}
    check((second/"tools/start_manager.py").read_bytes() == launcher, "Missing recovery copy")
    check((first/"tools/start_manager.py").read_bytes() == damaged, "Previous backup was overwritten")
    print("Uninstall and verify retained user data", flush=True)
    subprocess.run([active/"Uninstall.exe", "/S"], timeout=120, check=True)
    # NSIS can hand removal to a temporary process and exit the parent.
    deadline = time.monotonic() + 120
    while active.exists() and time.monotonic() < deadline:
        time.sleep(.25)
    check(not active.exists() and not desktop.exists() and not menu.exists(), "Incomplete uninstall")
    check(backups() == {first, second}, "Recovery folders were lost")
    preserved()


if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve(), os.environ["GITHUB_SHA"])
