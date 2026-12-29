"""Ephemeral TUF repository builder for verification of synthetic and private CI artifacts."""
import hashlib
import io
import json
import platform
import zipfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta, timezone

from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, MetaFile, Root, Snapshot, TargetFile, Targets, Timestamp


ROLES = ("root", "targets", "snapshot", "timestamp")
def digest(data):
    return hashlib.sha256(data).hexdigest()


def signed(payload, *keys):
    metadata = Metadata(payload)
    for key in keys:
        metadata.sign(key, append=True)
    return metadata.to_bytes()


def archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path, content in files.items():
            zipped.writestr(path, content)
    return buffer.getvalue()


class SignedMirror:
    def __init__(self, path, channel="stable"):
        self.path = path
        self.channel = channel
        self.metadata = path / "metadata"
        self.metadata.mkdir(parents=True)
        self.key = CryptoSigner.generate_ed25519()
        self.expiry = datetime.now(timezone.utc) + timedelta(days=1)
        self.bootstrap = self.root(1, self.key)
        self.version = 0

    def root(self, version, key, *signers):
        root = Root(version=version, expires=self.expiry, consistent_snapshot=False)
        for role in ROLES:
            root.add_key(key.public_key, role)
        path = self.metadata / f"{version}.root.json"
        path.write_bytes(signed(root, key, *signers))
        return path

    def enroll(self, manager):
        manager.trust(self.channel, self.bootstrap, digest(self.bootstrap.read_bytes()))

    def release(self, component, version, data, *, model="data", compat=None, expired=False, **fields):
        folder = f"channels/{self.channel}/{component}"
        artifact = folder + "/payload"
        architecture = platform.machine().lower()
        architecture = {"amd64": "x86_64", "arm64": "aarch64"}.get(architecture, architecture)
        requirements = {"os": [platform.system().lower()], "architecture": [architecture], **(compat or {})}
        if isinstance(data, Path):
            with data.open("rb") as stream:
                info = TargetFile.from_data(artifact, stream, ["sha256"])
        else:
            info = TargetFile.from_data(artifact, data, ["sha256"])
        manifest = {
            "schema": 1, "channel": self.channel, "component": component, "version": version,
            "provenance": {"source": "https://example.invalid/source", "commit": "a" * 40},
            "release_notes": "Synthetic qualification candidate",
            "artifacts": {model: {"target": artifact, "sha256": info.hashes["sha256"], "bytes": info.length,
                                  "max_unpacked": max(100000, info.length * 8), "compatibility": requirements}},
            **fields,
        }
        payloads = {folder + "/release.json": json.dumps(manifest).encode(), artifact: data}
        self.publish_targets(payloads, expired=expired)
        return self.path / "targets" / artifact

    def publish_targets(self, payloads, *, expired=False):
        self.version += 1
        files = {}
        for name, content in payloads.items():
            target = self.path / "targets" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, Path):
                shutil.copyfile(content, target)
                with target.open("rb") as stream:
                    files[name] = TargetFile.from_data(name, stream, ["sha256"])
            else:
                target.write_bytes(content)
                files[name] = TargetFile.from_data(name, content, ["sha256"])
        targets = signed(Targets(version=self.version, expires=self.expiry, targets=files), self.key)
        snapshot = signed(Snapshot(version=self.version, expires=self.expiry,
                                   meta={"targets.json": MetaFile.from_data(self.version, targets, ["sha256"])}),
                          self.key)
        expiry = self.expiry if not expired else datetime.now(timezone.utc) - timedelta(days=1)
        timestamp = signed(Timestamp(version=self.version, expires=expiry,
                                     snapshot_meta=MetaFile.from_data(self.version, snapshot, ["sha256"])), self.key)
        for name, contents in {"targets": targets, "snapshot": snapshot, "timestamp": timestamp}.items():
            (self.metadata / f"{name}.json").write_bytes(contents)
