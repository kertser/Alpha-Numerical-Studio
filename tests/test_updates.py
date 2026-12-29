"""Signed offline repositories and real, isolated payloads. All keys are ephemeral."""
import json
import io
import os
import shlex
import subprocess
import sys
from pathlib import Path
import time
import urllib.error

import pytest
from securesystemslib.signer import CryptoSigner

from studio import APP_NAME
from studio.core.update_manager import READY, STAGING, ActiveUpdateError, UpdateManager
from studio.core import update_repository
from studio.core.update_repository import UpdateCancelled, UpdateError
from tools.verification.update_fixture import SignedMirror, archive, digest

MODELS = (["windows-portable", "windows-installed", "python-runtime"] if os.name == "nt"
          else ["linux-appimage", "python-runtime"])


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(tmp_path / "science-data"))
    manager = UpdateManager(tmp_path / "deployment")
    mirror = SignedMirror(tmp_path / "mirror")
    mirror.enroll(manager)
    return manager, mirror


def stage(manager, mirror, component):
    plan = manager.plan(mirror.channel, component, mirror.path)
    return manager.stage(mirror.channel, component, mirror.path, plan.approval)


def test_github_release_transport_uses_enrolled_trust_and_validates_assets(deployment, monkeypatch):
    manager, mirror = deployment
    target = mirror.release("documentation", "1.0.0", archive({"index.html": "Verified manual"}))
    assets = {i: path for i, path in enumerate(sorted(mirror.path.rglob("*")), 1) if path.is_file()}
    index = json.dumps({
        "tag_name": "studio-updates-stable", "draft": False,
        "assets": [{"id": i, "name": update_repository.github_asset_name(path.relative_to(mirror.path).as_posix()),
                    "state": "uploaded"} for i, path in assets.items()],
    }).encode()
    served = "https://release-assets.githubusercontent.com/signed-object"
    tamper = False
    redirected = False

    class Release:
        def open(self, request, timeout):
            nonlocal redirected
            if request.full_url == served:
                assert request.get_header("Authorization") is None
                redirected = True
                return io.BytesIO(b"x" * target.stat().st_size if tamper else target.read_bytes())
            assert request.get_header("Authorization") == "Bearer isolated-test-token"
            if request.full_url.endswith("/releases/tags/studio-updates-stable"):
                return io.BytesIO(index)
            asset = assets[int(request.full_url.rsplit("/", 1)[1])]
            assert request.get_header("Accept") == "application/octet-stream"
            if asset == target:
                raise urllib.error.HTTPError(request.full_url, 302, "", {"Location": served}, None)
            return io.BytesIO(asset.read_bytes())

    monkeypatch.setenv("STUDIO_GITHUB_UPDATE_TOKEN", "isolated-test-token")
    monkeypatch.setattr(update_repository.urllib.request, "build_opener", lambda *handlers: Release())
    source = update_repository.GITHUB_SOURCE
    plan = manager.plan("stable", "documentation", source)
    tamper = True
    with pytest.raises(UpdateError, match="hash"):
        manager.stage("stable", "documentation", source, plan.approval)
    tamper = False
    assert manager.stage("stable", "documentation", source, plan.approval) == plan
    assert redirected


def activate(manager, mirror, plan):
    return manager.activate(mirror.channel, plan.component, mirror.path, plan.approval)


def application_payload(model, version, directory, module="studio"):
    report = json.dumps({"ok": True, "name": APP_NAME, "version": version})
    if model == "linux-appimage":
        return (f'#!/bin/sh\nif test "$1" = --update-health; then\n'
                f'  printf "%s" {shlex.quote(report)} > "$2"\n'
                f'else\n  printf "%s" {shlex.quote(version)} > "$2"\nfi\n').encode()
    if model == "python-runtime":
        package = f"alpha_numerical_studio-{version}"
        info = package + ".dist-info"
        records = {
            f"{module}/__main__.py": "import sys\nfrom pathlib import Path\n"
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
    return archive({"AlphaNumericalStudio/AlphaNumericalStudio.exe": exe.read_bytes(),
                    "AlphaNumericalStudio/_internal/support.dat": b"synthetic bundled dependency"})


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
    slot = manager._slot(plan.approval)
    if model == "python-runtime":
        payload = next((slot / "venv").rglob("studio/__main__.py"))
    elif model == "linux-appimage":
        payload = slot / "download"
    else:
        payload = slot / "app/_internal/support.dat"
    initial = payload.read_bytes()
    info = payload.stat()
    payload.write_bytes(bytes([initial[0] ^ 1]) + initial[1:])
    os.utime(payload, ns=(info.st_atime_ns, info.st_mtime_ns))
    output.unlink()
    with pytest.raises(ActiveUpdateError, match="could not be verified"):
        manager.launch(["--emit", str(output)])
    assert not output.exists()
    assert manager.status()["active"]["application"] == plan.approval
    if model != "linux-appimage":
        # The signed archive remains intact, and recomputing local staging metadata cannot replace the activation record.
        assert digest((slot / "download").read_bytes()) == plan.sha256
        ready = slot / READY
        saved = ready.read_bytes()
        recorded = json.loads(saved)
        recorded["prepared_sha256"] = manager._prepared_digest(slot, plan, lambda: False)
        ready.write_text(json.dumps(recorded), encoding="utf-8")
        with pytest.raises(ActiveUpdateError, match="activation record has changed"):
            manager.launch(["--emit", str(output)])
        ready.write_bytes(saved)
        payload.write_bytes(initial)
        extra = payload.parent / "unexpected.dat"
        extra.write_text("unexpected file", encoding="utf-8")
        with pytest.raises(ActiveUpdateError, match="could not be verified"):
            manager.launch(["--emit", str(output)])
        extra.unlink()
        payload.unlink()
        with pytest.raises(ActiveUpdateError, match="could not be verified"):
            manager.launch(["--emit", str(output)])
        assert not output.exists()

    assert manager.rollback("application")["version"] == "1.0.0"
    assert manager.launch(["--emit", str(output)]) == 0
    assert output.read_text() == "1.0.0"
    with pytest.raises(UpdateError, match="accepted version"):
        manager.plan("stable", "application", mirror.path)
    assert manager.status()["highest"]["application"] == "1.1.0"
    with pytest.raises(UpdateError):
        manager.rollback("application")
    assert manager.rollback("application", baseline=True)["baseline"]
    assert manager.launch([]) is None
    assert manager.status()["highest"]["application"] == "1.1.0"
    assert slot.is_dir()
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
    preview = SignedMirror(tmp_path / "preview", "preview")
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
                              "from studio.core.update_activity import simulation_lease\n"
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
    from studio.core import update_manager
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


def test_managed_elmer_update_keeps_profiles_and_installs_side_by_side(deployment):
    from studio.core import solvers

    manager, mirror = deployment
    profiles = Path(solvers.data_dir()) / "solver-profiles.json"
    profiles.parent.mkdir()
    profile_data = b'{"schema":1,"active":{"elmer":"external"}}'
    profiles.write_bytes(profile_data)
    check = "bin/ElmerSolver.exe" if os.name == "nt" else "bin/ElmerSolver"
    release = "99.1.0"
    native_archive = archive({f"portable/{check}": "synthetic portable executable path"})
    source = "https://example.invalid/elmer/"
    manifest = {"schema": 1, "distributions": [{
        "name": "elmer", "version": release, "build": "fixture", "title": "Synthetic Elmer fixture",
        "provenance": "in-memory synthetic qualification fixture", "license": "GPL-2.0-or-later",
        "source": source, "build_source": source, "url": source, "check": [check],
        "platforms": {solvers.platform_key(): {
            "file": "elmer.zip", "size": len(native_archive), "unpacked_limit": 8192,
            "sha256": digest(native_archive), "architecture": "x86_64",
            "abi": "Windows" if os.name == "nt" else "glibc", "mpi": "none",
        }},
    }]}
    mirror.release("solver", release, archive({"solver.json": json.dumps(manifest), "elmer.zip": native_archive}))
    plan = stage(manager, mirror, "solver")
    activate(manager, mirror, plan)
    installed = [path for path in (profiles.parent / "solvers" / "elmer").glob(f"{release}-*")
                 if path.is_dir()]
    assert len(installed) == 1 and (installed[0] / "portable" / check).is_file()
    assert manager.active_path("solver").is_dir()
    assert manager.rollback("solver")["baseline"]
    assert (installed[0] / "portable" / check).is_file()
    assert profiles.read_bytes() == profile_data


def test_two_processes_stage_the_same_release(deployment):
    manager, mirror = deployment
    mirror.release("documentation", "3.0", archive({"index.html": "update"}))
    plan = manager.plan("stable", "documentation", mirror.path)
    command = [sys.executable, "-m", "studio", "updates", "--root", str(manager.root),
               "stage", "stable", "documentation", "--source", str(mirror.path), "--approve", plan.approval]
    children = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
    try:
        for child in children:
            stdout, stderr = child.communicate(timeout=60)
            assert child.returncode == 0, stderr.decode(errors="replace")
            assert json.loads(stdout)["approval"] == plan.approval
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
    activate(manager, mirror, plan)
    report = manager.root / "status.json"
    subprocess.run([*command[:6], "--output", str(report), "status"], check=True, timeout=30)
    assert json.loads(report.read_text())["active"]["documentation"] == plan.approval
    assert list((manager.root / "slots").iterdir()) == [manager._slot(plan.approval)]


def test_original_launch_bypasses_bad_pointer_for_one_session(deployment, tmp_path, monkeypatch):
    from studio.app import main
    from studio.core.solver_storage import atomic_json

    manager, _ = deployment
    state = manager.status()
    state["active"]["application"] = "f" * 64
    state["highest"]["application"] = "4.0"
    atomic_json(manager.state_file, state)
    monkeypatch.setenv("ALPHA_NUMERICAL_UPDATES", str(manager.root))
    monkeypatch.delenv("ALPHA_NUMERICAL_UPDATE_CHILD", raising=False)
    assert main(["--version"]) == 1
    with pytest.raises(SystemExit) as result:
        main(["--original", "--version"])
    assert result.value.code == 0
    assert manager.status() == state
    result_file = tmp_path / "recovered.json"
    assert main(["updates", "--output", str(result_file), "rollback", "application", "--baseline"]) == 0
    assert json.loads(result_file.read_text())["baseline"]
    assert manager.status()["highest"]["application"] == "4.0"


def test_phase2_python_slot_rollback(tmp_path, deployment):
    base, mirror = deployment
    manager = UpdateManager(base.root, model="python-runtime")
    for version, module in (("1.0.0", "elmerstudio"), ("1.1.0", "studio")):
        payload = application_payload(manager.model, version, tmp_path, module)
        mirror.release("application", version, payload, model=manager.model)
        activate(manager, mirror, stage(manager, mirror, "application"))
    manager.rollback("application")
    output = tmp_path / "selected.txt"
    assert manager.launch(["--emit", str(output)]) == 0
    assert output.read_text() == "1.0.0"
