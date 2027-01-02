"""Signed Preview deployment using the existing Manager and workstation slots."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

from studio.core import update_repository as tuf
from studio.core.solver_storage import FileLock, atomic_json, extract
from studio.core.update_repository import PREVIEW_CHANNEL as CHANNEL, PREVIEW_PREFIX as PREFIX
from studio.core.update_repository import preview_package_names as package_names

if __package__:
    from .verify_manager_slot import file_digest, installed_files, inventory, inventory_digest, matches_files, redirected
else:
    from verify_manager_slot import file_digest, installed_files, inventory, inventory_digest, matches_files, redirected

MAX_SLOT = 1024**3


def installed_root(dev):
    if dev.ROOT.parent.name != "slots" or not (dev.ROOT/"manager.revision").is_file():
        raise tuf.UpdateError("Open Updates from the installed Preview Manager.")
    return dev.ROOT.parent.parent


def update_root(dev):
    folder = installed_root(dev)/"updates"
    if redirected(folder):
        raise tuf.UpdateError("The Preview update directory was redirected.")
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder


def enrolled(dev):
    return (update_root(dev)/"trust"/CHANNEL/"enrolled.json").is_file()


def enroll(dev, root, fingerprint):
    return tuf.enroll(update_root(dev), CHANNEL, root, fingerprint)


def platform_key():
    if platform.machine().lower() not in ("x86_64", "amd64"):
        raise tuf.UpdateError("This Preview distribution requires an x64 Manager.")
    if sys.platform == "win32":
        return "windows-manager-slot-x64"
    if sys.platform == "linux":
        return "linux-manager-x64"
    raise tuf.UpdateError("Preview Manager updates are available for Windows and Linux.")


def manifest_targets(repo, scratch, protocol):
    signed = repo.target(PREFIX + "release.json")
    path = scratch/"release.json"
    repo.download(signed, path, limit=tuf.MANIFEST_LIMIT)
    with path.open("rb") as stream:
        raw = stream.read()
    try:
        manifest = json.loads(raw)
        revision = manifest["revision"]
        if (manifest["schema"] != 1 or manifest["channel"] != CHANNEL
                or manifest["service_protocol"] != protocol or not re.fullmatch(r"[a-f0-9]{40}", revision)
                or not isinstance(manifest["release_notes"], str) or len(manifest["release_notes"]) > 16_000):
            raise ValueError("invalid build, release notes or protocol")
        names = package_names(revision)
        packages = {}
        for key in (platform_key(), "linux-service-x64"):
            entry = manifest["packages"][key]
            expected = PREFIX + revision + "/" + names[key]
            target = repo.target(expected)
            if (entry["name"] != names[key] or type(entry["bytes"]) is not int
                    or not 0 < entry["bytes"] <= tuf.TARGET_LIMIT
                    or target.length != entry["bytes"] or not tuf.DIGEST.fullmatch(entry["sha256"])
                    or target.hashes.get("sha256") != entry["sha256"]):
                raise ValueError("the signed package descriptions and targets differ")
            packages[key] = (entry, target)
    except (KeyError, TypeError, ValueError) as exc:
        raise tuf.UpdateError("The signed Preview release is incomplete or incompatible.") from exc
    return {
        "revision": revision, "notes": manifest["release_notes"],
        "bytes": sum(entry["bytes"] for entry, _ in packages.values()),
        "token": hashlib.sha256(raw).hexdigest(),
    }, packages


def check(dev, *, source=tuf.GITHUB_SOURCE):
    root = update_root(dev)
    with tuf.Repository(root, CHANNEL, source, lambda: False) as repo, tempfile.TemporaryDirectory(dir=root) as work:
        return manifest_targets(repo, Path(work), dev.PROTOCOL)[0]


def verified_download(repo, target, entry, cache, scratch, progress=None):
    path = cache/entry["name"]
    if redirected(path):
        raise tuf.UpdateError("The Preview download cache was redirected.")
    if path.is_file() and path.stat().st_size == entry["bytes"]:
        with path.open("rb") as stream:
            if file_digest(stream).hexdigest() == entry["sha256"]:
                return path
    fresh = scratch/entry["name"]
    repo.download(target, fresh, progress=progress)
    fresh.replace(path)
    return path


def slot_path(root, revision):
    return root/"slots"/(revision[:12] if sys.platform == "win32" else revision)


def stage_client(dev, archive, entry, revision, scratch):
    root = installed_root(dev)
    slot = slot_path(root, revision)
    record = {"revision": revision, "sha256": entry["sha256"]}
    if redirected(slot.parent) or redirected(slot):
        raise tuf.UpdateError("The Manager slot was redirected.")
    expanded = scratch/"expanded"
    expanded.mkdir()
    extract(archive, expanded, MAX_SLOT, lambda: False)
    payload = expanded if sys.platform == "win32" else expanded/("Manager-" + revision[:12])
    if ((payload/"manager.revision").read_text(encoding="ascii").strip() != revision
            or (payload/".review-ready.json").exists()):
        raise tuf.UpdateError("The Manager package revision does not match the signed release.")
    expected = inventory(payload)
    command = manager_command(payload, "--verify-update-slot")
    checked = subprocess.run(command, cwd=payload, capture_output=True, text=True, timeout=35,
                             creationflags=dev.HIDDEN)
    if checked.returncode or checked.stdout.strip() != revision:
        raise tuf.UpdateError("Candidate Manager health check failed. " + checked.stderr.strip()[-500:])
    if slot.exists():
        # A manual install has no updater marker. A previous stage can have
        # a matching marker but damaged files. Neither is proof of identity.
        try:
            existing = installed_files(slot)
            if matches_files(expected, existing):
                return inventory_digest(existing)
        except (OSError, ValueError) as exc:
            raise tuf.UpdateError("Could not verify the existing Manager slot. Its files were preserved.") from exc
        raise tuf.UpdateError("The installed Manager differs from this signed package. "
                              "Its files were preserved. Repair or reinstall this version.")
    atomic_json(payload/".review-ready.json", record)
    payload.replace(slot)
    return inventory_digest(expected)


def manager_command(slot, *args):
    executable = slot/"python/python.exe" if sys.platform == "win32" else Path(sys.executable)
    return [str(executable), "-I", "-B", str(slot/"tools/start_manager.py"), *args]


def pending_path(dev, key):
    return update_root(dev)/f"pair-{dev.name(key)}.json"


def pending(dev, key):
    try:
        path = pending_path(dev, key)
        if redirected(path):
            raise tuf.UpdateError("The pending Preview update was redirected.")
        pair = json.loads(path.read_text(encoding="utf-8"))
        candidate = pair["candidate"]
        if (not isinstance(pair["before"], dict) or not isinstance(candidate, dict)
                or dev.pin(candidate["pin"]) != candidate["review_client"]
                or not candidate.get("review_service")):
            raise ValueError
        return pair
    except FileNotFoundError:
        return None
    except (ValueError, TypeError, KeyError) as exc:
        raise tuf.UpdateError("Unreadable staged update. Check for updates and prepare Preview again.") from exc


def discard(dev, key, expected):
    """Forget a particular activation request without removing any installation."""
    with FileLock(update_root(dev)/".deploy.lock", wait=2):
        if expected is None or pending(dev, key) != expected:
            raise tuf.UpdateError("The staged update changed. Reopen Updates.")
        pending_path(dev, key).unlink()


def stage(dev, key, profile, approval, *, source=tuf.GITHUB_SOURCE, progress=None):
    def tell(label, done=None, total=None):
        if progress:
            progress(label, done, total)

    tell("Authenticating the Preview package set")
    root = update_root(dev)
    with FileLock(root/".deploy.lock", wait=2), tempfile.TemporaryDirectory(dir=root) as work:
        scratch = Path(work)
        if dev.read_profile(key) != profile:
            raise tuf.UpdateError("The selected connection changed. Check for updates again.")
        with tuf.Repository(root, CHANNEL, source, lambda: False) as repo:
            plan, packages = manifest_targets(repo, scratch, dev.PROTOCOL)
            if plan["token"] != approval:
                raise tuf.UpdateError("A newer signed release is available. Check for updates again.")
            revision = plan["revision"]
            if revision == dev.client_version() and revision == profile.get("pin"):
                raise tuf.UpdateError("This workstation already uses the current Preview.")
            cache = root/"downloads"/revision
            if redirected(cache.parent) or redirected(cache):
                raise tuf.UpdateError("The Preview download cache was redirected.")
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            manager_info, manager_target = packages[platform_key()]
            service_info, service_target = packages["linux-service-x64"]
            same_client = revision == dev.client_version()
            if same_client:
                if service_info != dev.bootstrap_service():
                    raise tuf.UpdateError("The signed service differs from this Manager’s bootstrap build.")
            else:
                tell("Checking Manager download cache")
                client = verified_download(repo, manager_target, manager_info, cache, scratch,
                                           lambda done, total: tell("Downloading Manager", done, total))
            tell("Checking Linux service download cache")
            server = verified_download(repo, service_target, service_info, cache, scratch,
                                       lambda done, total: tell("Downloading Linux service", done, total))
        if same_client:
            fingerprint = inventory_digest(installed_files(dev.ROOT))
        else:
            tell("Verifying and preparing Manager")
            fingerprint = stage_client(dev, client, manager_info, revision, scratch)
        kwargs = {"progress": progress} if progress else {}
        candidate = dev.stage_review_service(profile, server, revision, service_info, **kwargs)
        tell("Checking the matching Workbench")
        try:
            dev.probe(dev.client_root(candidate))
        except RuntimeError:
            tell("Preparing the Workbench browser")
            dev.prepare_browser(candidate)
        atomic_json(pending_path(dev, key), {"before": profile, "candidate": candidate,
                                             "manager_files": fingerprint})
        return plan


def activate(dev, key, *, repair=False):
    root = update_root(dev)
    with FileLock(root/".deploy.lock", wait=2):
        pair = pending(dev, key)
        if pair is None:
            raise tuf.UpdateError("Prepare a signed Preview before activation.")
        profile = dev.read_profile(key)
        candidate = pair["candidate"]
        slot = dev.client_root(candidate)
        try:
            if (redirected(slot.parent) or not pair.get("manager_files")
                    or inventory_digest(installed_files(slot)) != pair["manager_files"]):
                raise ValueError
        except (ValueError, OSError) as exc:
            raise tuf.UpdateError("Could not confirm the staged Manager files. Open Installation and recovery, "
                                  "discard the staged update and prepare Preview again.") from exc
        keys = ("server", "pin", "checkout", "review_client")
        # The connection record is the commit point. Recover if the process
        # exited after saving it and before cleaning up the staging record.
        if any(profile.get(k) != candidate.get(k) for k in keys):
            if profile != pair["before"]:
                raise tuf.UpdateError("The connection changed while the Preview was staged.")
            dev.activate_review_pair(key, profile, candidate, repair=repair)
        pending_path(dev, key).unlink()
        return slot


def restart(dev, slot=None):
    slot = slot or dev.ROOT
    command = manager_command(slot)
    if sys.platform == "win32":
        command[0] = str(slot/"python/pythonw.exe")
    subprocess.Popen(command, cwd=slot, creationflags=dev.HIDDEN)
