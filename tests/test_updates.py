"""Signed offline repositories and real, isolated payloads. All keys are ephemeral."""
import hashlib
import io
import json
import os
import platform
import shlex
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

import pytest
from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, MetaFile, Root, Snapshot, TargetFile, Targets, Timestamp

from elmerstudio import APP_NAME
from elmerstudio.core.update_manager import STAGING, UpdateManager
from elmerstudio.core.update_repository import UpdateCancelled, UpdateError

ROLES = ("root", "targets", "snapshot", "timestamp")
MODELS = (["windows-portable", "windows-installed", "python-runtime"] if os.name == "nt"
          else ["linux-appimage", "python-runtime"])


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


class Mirror:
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
        self.version += 1
        folder = f"channels/{self.channel}/{component}"
        artifact = folder + "/payload"
        architecture = platform.machine().lower()
        architecture = {"amd64": "x86_64", "arm64": "aarch64"}.get(architecture, architecture)
        requirements = {"os": [platform.system().lower()], "architecture": [architecture], **(compat or {})}
        manifest = {
            "schema": 1, "channel": self.channel, "component": component, "version": version,
            "provenance": {"source": "https://example.invalid/source", "commit": "a" * 40},
            "release_notes": "Synthetic qualification candidate",
            "artifacts": {model: {"target": artifact, "sha256": digest(data), "bytes": len(data),
                                  "max_unpacked": max(100000, len(data) * 8), "compatibility": requirements}},
            **fields,
        }
        payloads = {folder + "/release.json": json.dumps(manifest).encode(), artifact: data}
        files = {}
        for name, content in payloads.items():
            target = self.path / "targets" / name
            target.parent.mkdir(parents=True, exist_ok=True)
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
        return self.path / "targets" / artifact


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(tmp_path / "science-data"))
    manager = UpdateManager(tmp_path / "deployment")
    mirror = Mirror(tmp_path / "mirror")
    mirror.enroll(manager)
    return manager, mirror


def stage(manager, mirror, component):
    plan = manager.plan(mirror.channel, component, mirror.path)
    return manager.stage(mirror.channel, component, mirror.path, plan.approval)


def activate(manager, mirror, plan):
    return manager.activate(mirror.channel, plan.component, mirror.path, plan.approval)


def application_payload(model, version, directory):
    report = json.dumps({"ok": True, "name": APP_NAME, "version": version})
    if model == "linux-appimage":
        return (f'#!/bin/sh\nif test "$1" = --update-health; then\n'
                f'  printf "%s" {shlex.quote(report)} > "$2"\n'
                f'else\n  printf "%s" {shlex.quote(version)} > "$2"\nfi\n').encode()
    if model == "python-runtime":
        package = f"alpha_numerical_studio-{version}"
        info = package + ".dist-info"
        records = {
            "elmerstudio/__main__.py": "import sys\nfrom pathlib import Path\n"
                                       f"Path(sys.argv[2]).write_text({report!r} if sys.argv[1] == "
                                       f"'--update-health' else {version!r}, encoding='utf-8')\n",
            f"{info}/METADATA": f"Metadata-Version: 2.1\nName: alpha-numerical-studio\nVersion: {version}\n",
            f"{info}/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        }
        records[f"{info}/RECORD"] = "".join(f"{name},,\n" for name in [*records, f"{info}/RECORD"])
        return archive({f"{package}-py3-none-any.whl": archive(records)})
    source = directory / "candidate.cpp"
    exe = directory / "candidate.exe"
    source.write_text(
        '#include <cstdio>\n#include <cstring>\n'
        'int main(int argc, char **argv) { if (argc != 3) return 1;\n'
        'FILE *out = fopen(argv[2], "wb"); if (!out) return 2;\n'
        f'fputs(strcmp(argv[1], "--update-health") == 0 ? {json.dumps(report)} : "{version}", out);\n'
        'return fclose(out); }\n', encoding="utf-8")
    subprocess.run([os.environ["CXX"], "-static", str(source), "-o", str(exe)], check=True)
    return archive({"AlphaNumericalStudio/AlphaNumericalStudio.exe": exe.read_bytes()})


@pytest.mark.parametrize("model", MODELS)
def test_real_upgrade_and_rollback_preserve_user_data(tmp_path, deployment, model):
    base, mirror = deployment
    manager = UpdateManager(base.root, model=model)
    protected = {tmp_path / "legacy.esm": b"legacy project bytes",
                 tmp_path / "settings.ini": b"[recent]\nsize=3",
                 tmp_path / "private-library.csv": b"private optical properties",
                 tmp_path / "solver-profiles.json": b'{"active":{"elmer":"external"}}'}
    for path, content in protected.items():
        path.write_bytes(content)
    output = tmp_path / "selected version.txt"
    for version in ("1.0.0", "1.1.0"):
        mirror.release("application", version, application_payload(model, version, tmp_path), model=model)
        plan = stage(manager, mirror, "application")
        activate(manager, mirror, plan)
        assert manager.launch(["--emit", str(output)]) == 0
        assert output.read_text() == version
    assert manager.rollback("application")["version"] == "1.0.0"
    assert manager.launch(["--emit", str(output)]) == 0
    assert output.read_text() == "1.0.0"
    with pytest.raises(UpdateError, match="accepted version"):
        manager.plan("stable", "application", mirror.path)
    assert manager.status()["highest"]["application"] == "1.1.0"
    assert {path: path.read_bytes() for path in protected} == protected


def test_release_identity_channel_expiry_and_compatibility(deployment, tmp_path):
    manager, mirror = deployment
    payload = archive({"index.html": "update"})
    with pytest.raises(UpdateError, match="No trust root"):
        manager.plan("preview", "documentation", mirror.path)
    with pytest.raises(UpdateError, match="development-channel HTTPS"):
        manager.plan("stable", "documentation", "https://example.invalid")
    with pytest.raises(UpdateError, match="fingerprint"):
        manager.trust("preview", mirror.bootstrap, "0" * 64)
    preview = Mirror(tmp_path / "preview", "preview")
    preview.enroll(manager)
    preview.release("documentation", "1.0rc1", payload, channel="stable")
    with pytest.raises(UpdateError, match="channel"):
        manager.plan("preview", "documentation", preview.path)
    mirror.release("documentation", "1.0.0", payload, compat={"application": ">=500"})
    with pytest.raises(UpdateError, match="requires application"):
        manager.plan("stable", "documentation", mirror.path)
    mirror.release("documentation", "1.0.0", payload, expired=True)
    with pytest.raises(UpdateError, match="expired"):
        manager.plan("stable", "documentation", mirror.path)
    mirror.release("documentation", "1.0.0", payload)
    plan = manager.plan("stable", "documentation", mirror.path)
    mirror.release("documentation", "1.0.1", payload)
    with pytest.raises(UpdateError, match="changed"):
        manager.stage("stable", "documentation", mirror.path, plan.approval)
    mirror.release("documentation", "1.0.1", payload, provenance={"source": "http://bad.invalid", "commit": "a" * 40})
    with pytest.raises(UpdateError, match="provenance"):
        manager.plan("stable", "documentation", mirror.path)


def test_root_rotation_and_interrupted_cache_pointer(deployment):
    manager, mirror = deployment
    payload = archive({"index.html": "update"})
    mirror.release("documentation", "1.0.0", payload)
    assert manager.plan("stable", "documentation", mirror.path).version == "1.0.0"
    rotated = CryptoSigner.generate_ed25519()
    mirror.root(2, rotated, mirror.key)
    mirror.key = rotated
    mirror.release("documentation", "1.1.0", payload)
    assert manager.plan("stable", "documentation", mirror.path).version == "1.1.0"
    (manager.root / "trust/stable/metadata/root.json").unlink()
    assert manager.plan("stable", "documentation", mirror.path).version == "1.1.0"
    timestamp = mirror.metadata / "timestamp.json"
    changed = json.loads(timestamp.read_text())
    changed["signed"]["version"] += 1
    timestamp.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(UpdateError):
        manager.plan("stable", "documentation", mirror.path)


def test_cancellation_corruption_and_owned_recovery(deployment):
    manager, mirror = deployment
    target = mirror.release("documentation", "1.0", archive({"index.html": "update"}))
    plan = manager.plan("stable", "documentation", mirror.path)
    original = target.read_bytes()
    target.write_bytes(bytes([original[0] ^ 1]) + original[1:])
    with pytest.raises(UpdateError):
        manager.stage("stable", "documentation", mirror.path, plan.approval)
    assert not manager._slot(plan.approval).exists()
    target.write_bytes(original)
    progress = []
    with pytest.raises(UpdateCancelled):
        manager.stage("stable", "documentation", mirror.path, plan.approval, cancel=lambda: bool(progress),
                      progress=lambda received, size: progress.append((received, size)))
    assert progress == [(len(original), len(original))]
    slot = manager._slot(plan.approval)
    slot.mkdir()
    (slot / STAGING).write_text(json.dumps({"schema": 1, "approval": plan.approval}))
    unknown = manager._slot("f" * 64)
    unknown.mkdir()
    assert manager.recover() == [plan.approval]
    assert not slot.exists() and unknown.exists()


def test_cross_process_activity_and_transactional_activation(deployment, tmp_path, monkeypatch):
    manager, mirror = deployment
    payload = archive({"index.html": "update"})
    mirror.release("documentation", "1.0", payload)
    plan = stage(manager, mirror, "documentation")
    ready = tmp_path / "busy"
    child = subprocess.Popen([sys.executable, "-c",
                              "import sys, time; from pathlib import Path; "
                              "from elmerstudio.core.update_activity import simulation_lease\n"
                              "with simulation_lease(sys.argv[1]):\n"
                              " Path(sys.argv[2]).touch(); time.sleep(60)",
                              str(manager.root), str(ready)])
    try:
        deadline = time.monotonic() + 15
        while not ready.exists() and child.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert ready.exists()
        with pytest.raises(UpdateError, match="simulation is active"):
            activate(manager, mirror, plan)
        assert manager.active_path("documentation") is None
    finally:
        child.kill()
        child.wait(timeout=10)
    from elmerstudio.core import update_manager
    original = update_manager.atomic_json

    def fail(path, state):
        if path == manager.state_file:
            raise OSError("simulated interruption before pointer publication")
        original(path, state)

    with monkeypatch.context() as patch:
        patch.setattr(update_manager, "atomic_json", fail)
        with pytest.raises(UpdateError, match="interruption"):
            activate(manager, mirror, plan)
    assert manager.active_path("documentation") is None
    activate(manager, mirror, plan)
    assert (manager.active_path("documentation") / "index.html").read_text() == "update"
    assert manager.rollback("documentation")["baseline"]


def test_failed_candidate_health_never_changes_pointer(deployment, tmp_path):
    base, mirror = deployment
    model = MODELS[0]
    manager = UpdateManager(base.root, model=model)
    mirror.release("application", "1.1.0", application_payload(model, "9.0.0", tmp_path), model=model)
    plan = manager.plan("stable", "application", mirror.path)
    with pytest.raises(UpdateError, match="candidate did not report"):
        manager.stage("stable", "application", mirror.path, plan.approval)
    assert manager.active_path("application") is None
    assert not manager._slot(plan.approval).exists()


def test_library_lifecycle_requires_distributable_data_and_safe_paths(deployment):
    manager, mirror = deployment
    payload = archive({"approved/catalog.csv": "wavelength_nm,n\n500,1.32\n"})
    mirror.release("libraries", "1.0", payload)
    with pytest.raises(UpdateError, match="redistributable"):
        manager.plan("stable", "libraries", mirror.path)
    mirror.release("libraries", "1.0", archive({"../private/catalog.csv": "overwrite"}), redistributable=True)
    with pytest.raises(UpdateError):
        stage(manager, mirror, "libraries")
    mirror.release("libraries", "1.0", payload, redistributable=True)
    plan = stage(manager, mirror, "libraries")
    activate(manager, mirror, plan)
    assert (manager.active_path("libraries") / "approved/catalog.csv").is_file()
    assert manager.rollback("libraries")["baseline"]
