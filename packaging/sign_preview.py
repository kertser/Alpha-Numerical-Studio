"""Sign an exact CI package set with keys authorized by the enrolled Preview root."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil

from cryptography.hazmat.primitives.serialization import load_pem_private_key
from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, MetaFile, Root, Snapshot, TargetFile, Targets, Timestamp

from studio.core.update_repository import PREVIEW_CHANNEL as CHANNEL, PREVIEW_PREFIX as PREFIX
from studio.core.update_repository import github_asset_name, preview_package_names as package_names


def exact_file(directory, name):
    paths = [p for p in directory.rglob(name) if p.is_file() and not p.is_symlink()]
    if len(paths) != 1:
        raise ValueError(f"Expected one CI artifact named {name}.")
    return paths[0]


def metadata(root, role, payload, signers):
    item = Metadata(payload)
    for signer in signers[role]:
        item.sign(signer, append=True)
    root.signed.verify_delegate(role, item.signed_bytes, item.signatures)
    return item.to_bytes()


def prepare(directory, output, revision, sequence, root_path, signers, previous=None):
    raw_root = root_path.read_bytes()
    root = Metadata.from_bytes(raw_root)
    now = datetime.now(timezone.utc)
    if not isinstance(root.signed, Root) or root.signed.is_expired(now):
        raise ValueError("The approved Preview root is invalid or expired.")
    root.signed.verify_delegate("root", root.signed_bytes, root.signatures)
    if previous:
        prior = Metadata.from_file(str(previous))
        root.signed.verify_delegate("timestamp", prior.signed_bytes, prior.signatures)
        if not isinstance(prior.signed, Timestamp) or sequence <= prior.signed.version:
            raise ValueError("The Preview metadata version must increase.")
    plan = json.loads(exact_file(directory, "review-set.json").read_text(encoding="utf-8"))
    if (plan["schema"], plan["channel"], plan["revision"]) != (1, CHANNEL, revision):
        raise ValueError("The CI package set has a different revision or channel.")
    if plan["service_protocol"] != "p3b2-owner-v1":
        raise ValueError("The package set declares an unexpected workstation protocol.")
    names = package_names(revision)
    if set(plan["packages"]) != set(names):
        raise ValueError("The package set is incomplete.")
    for key, name in names.items():
        listed = plan["packages"][key]
        file = exact_file(directory, name)
        with file.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if listed != {"name": name, "sha256": checksum, "bytes": file.stat().st_size}:
            raise ValueError(f"The CI manifest does not match {name}.")
    output.mkdir()
    assets = output/"channel"
    bootstrap = output/"bootstrap"
    assets.mkdir()
    bootstrap.mkdir()
    (assets/github_asset_name(f"metadata/{root.signed.version}.root.json")).write_bytes(raw_root)
    files = {}

    def target(logical, source):
        with source.open("rb") as stream:
            info = TargetFile.from_data(logical, stream, ["sha256"])
        files[logical] = info
        name = Path(logical)
        remote = (name.parent / (info.hashes["sha256"] + "." + name.name)
                  if root.signed.consistent_snapshot else name)
        shutil.copyfile(source, assets/github_asset_name("targets/" + remote.as_posix()))

    for name in names.values():
        source = exact_file(directory, name)
        target(PREFIX + revision + "/" + name, source)
        if not name.endswith("-windows-slot.zip"):
            shutil.copyfile(source, bootstrap/name)
    release = exact_file(directory, "review-set.json")
    target(PREFIX + "release.json", release)
    shutil.copyfile(release, bootstrap/"review-set.json")
    targets = metadata(root, "targets", Targets(version=sequence, expires=now + timedelta(days=30), targets=files), signers)
    snapshot = metadata(root, "snapshot", Snapshot(version=sequence, expires=now + timedelta(days=14),
                        meta={"targets.json": MetaFile.from_data(sequence, targets, ["sha256"])}), signers)
    timestamp = metadata(root, "timestamp", Timestamp(version=sequence, expires=now + timedelta(days=7),
                         snapshot_meta=MetaFile.from_data(sequence, snapshot, ["sha256"])), signers)
    qualifier = f"{sequence}." if root.signed.consistent_snapshot else ""
    for role, raw in ((qualifier+"targets", targets), (qualifier+"snapshot", snapshot), ("timestamp", timestamp)):
        (assets/github_asset_name(f"metadata/{role}.json")).write_bytes(raw)
    (bootstrap/"release-notes.txt").write_text(plan["release_notes"], encoding="utf-8")


if __name__ == "__main__":
    import re

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("revision")
    cli.add_argument("sequence", type=int)
    cli.add_argument("root", type=Path)
    cli.add_argument("--previous", type=Path)
    args = cli.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.revision) or args.sequence < 1:
        cli.error("Require a full commit and positive metadata version.")
    try:
        keys = json.loads(os.environ.pop("PREVIEW_SIGNING_KEYS"))
        signers = {role: [CryptoSigner(load_pem_private_key(pem.encode(), password=None)) for pem in keys[role]]
                   for role in ("targets", "snapshot", "timestamp")}
    except (KeyError, TypeError, ValueError):
        cli.error("Protected Preview signing keys are missing or invalid.")
    prepare(args.input, args.output, args.revision, args.sequence, args.root, signers, previous=args.previous)
