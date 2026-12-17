"""Portable tests of discovery, offline installs, profiles, recovery and archive confinement."""
import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from dataclasses import asdict
from pathlib import Path

import pytest

from elmerstudio.core import elmer, solvers
from elmerstudio.core.solver_manager import SolverManager
from elmerstudio.core.solver_storage import InstallCancelled, SolverError, extract
from elmerstudio.core import solver_runtime

EXE = ".exe" if os.name == "nt" else ""


def fake_distribution(tmp_path, version="81.0"):
    archive = tmp_path / f"synthetic-{version}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        member = tarfile.TarInfo(f"fixture/bin/ElmerSolver{EXE}")
        blob = version.encode()
        member.size, member.mode = len(blob), 0o755
        tar.addfile(member, io.BytesIO(blob))
    entry = copy.deepcopy(solvers.DISTRIBUTIONS[0])
    entry["version"] = version
    platform = solvers.platform_key()
    entry["platforms"] = {platform: {
        "file": archive.name, "size": archive.stat().st_size, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "unpacked_limit": 1024**2, "abi": "Windows" if os.name == "nt" else "glibc",
        "mpi": "none", "architecture": "x86_64",
    }}
    manifest = tmp_path / f"synthetic-{version}.json"
    manifest.write_text(json.dumps({"schema": 1, "distributions": [entry]}), encoding="utf-8")
    return archive, manifest, entry


def test_discovery_reads_multiple_hosts_without_creating_data(tmp_path, monkeypatch):
    hosts = [tmp_path / f"elmer-{n}" for n in (9, 26)]
    for host in hosts:
        binary = host / "bin" / f"ElmerSolver{EXE}"
        binary.parent.mkdir(parents=True)
        binary.touch()
    monkeypatch.delenv("ELMER_HOME", raising=False)
    monkeypatch.setattr(elmer, "_candidate_homes", lambda: [str(path) for path in hosts])
    monkeypatch.setattr(solvers, "ensure", lambda *a, **k: pytest.fail("Discovery initiated installation"))
    manager = SolverManager(tmp_path / "absent-data")
    found = [x for x in manager.inventory() if x.solver == "elmer"]
    assert [Path(x.path) for x in found] == hosts
    assert all(x.ownership == "host-managed" for x in found)
    assert manager.resolve("elmer", path=str(hosts[1])).home == str(hosts[1])
    with pytest.raises(SolverError, match="No elmer installation"):
        manager.resolve("elmer", path=str(tmp_path / "unavailable"))
    assert not manager.data.exists()


def test_offline_side_by_side_and_rollback(tmp_path, monkeypatch):
    manager = SolverManager(tmp_path / "data")
    monkeypatch.setenv("ELMERSTUDIO_OFFLINE", "1")
    monkeypatch.setattr(solvers.urllib.request, "urlopen", lambda *a, **k: pytest.fail("Offline installation reached network"))
    first, first_manifest, _ = fake_distribution(tmp_path)
    second, second_manifest, _ = fake_distribution(tmp_path, "82.0")
    with pytest.raises(SolverError, match="offline only"):
        manager.install(manifest=first_manifest, online=True)
    root1 = manager.install(archive=first, manifest=first_manifest)
    root2 = manager.install(archive=second, manifest=second_manifest)
    assert root1 != root2
    assert manager.register("old", "elmer", root1).archive_sha256
    manager.register("current", "elmer", root2)
    assert manager.activate("elmer", "old") == "old"
    assert manager.activate("elmer", "current") == "current"
    reloaded = SolverManager(manager.data)
    assert reloaded.resolve("elmer").home == root2
    assert reloaded.rollback("elmer") == "old"
    assert reloaded.resolve("elmer").home == root1
    assert {row.version for row in manager.inventory() if row.ownership == "application-managed" and row.solver == "elmer"} == {"81.0", "82.0"}
    assert Path(root2).is_dir()
    marker = Path(root1).parent / solvers.MARKER
    previous = json.loads(marker.read_text(encoding="utf-8"))
    previous["sha256"] = "0" * 64
    marker.write_text(json.dumps(previous), encoding="utf-8")
    with pytest.raises(SolverError, match="changed or is missing"):
        reloaded.resolve("elmer")


def test_cancel_and_recover_preserve_unowned_data(tmp_path, monkeypatch):
    manager = SolverManager(tmp_path / "data")
    archive, manifest, _ = fake_distribution(tmp_path)
    package = manager.distribution(manifest=manifest)
    home = Path(package.home(manager.data))
    signalled = False

    def advance(done, total):
        nonlocal signalled
        signalled = True

    with pytest.raises(InstallCancelled):
        manager.install(archive=archive, manifest=manifest, cancel=lambda: signalled, progress=advance)
    assert not home.exists()
    prefix = f".{home.name}.stage-"
    assert not list(home.parent.glob(prefix + "*"))
    abandoned = home.parent / (prefix + "abandoned")
    abandoned.mkdir()
    (abandoned / solvers.TRANSACTION).write_text(json.dumps(
        {"schema": 1, "slot": home.name, "package": package.name}), encoding="utf-8")
    foreign = home.parent / (prefix + "foreign")
    foreign.mkdir()
    (foreign / "project").write_text("preserve", encoding="utf-8")
    assert manager.recover(manifest=manifest) == [abandoned.name]
    assert not abandoned.exists()
    assert (foreign / "project").read_text(encoding="utf-8") == "preserve"
    home.mkdir()
    (home / "unowned").write_text("keep", encoding="utf-8")
    with pytest.raises(SolverError, match="contains existing data"):
        manager.install(archive=archive, manifest=manifest)
    assert (home / "unowned").read_text(encoding="utf-8") == "keep"


@pytest.mark.parametrize("name", ["..//outside", "C:/target", "NUL.txt", "root/file:stream", r"root\..\outside"])
def test_nonportable_zip_members_are_rejected(tmp_path, name):
    archive = tmp_path / "test.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(name, b"outside")
    destination = tmp_path / "stage"
    destination.mkdir()
    with pytest.raises(SolverError, match="Unsafe archive path"):
        extract(archive, destination, 2048, lambda: False)


def test_tar_rejects_links_even_without_tarfile_data_filter(tmp_path):
    archive = tmp_path / "test.tar"
    with tarfile.open(archive, "w") as bundle:
        member = tarfile.TarInfo("fake/link")
        member.type = tarfile.SYMTYPE
        member.linkname = "../../outside"
        bundle.addfile(member)
    with pytest.raises(SolverError, match="Unsupported archive member"):
        extract(archive, tmp_path, 2048, lambda: False)


def test_processes_share_the_same_install_transaction(tmp_path):
    archive, manifest, _ = fake_distribution(tmp_path)
    command = [sys.executable, "-m", "elmerstudio.solver_cli", "--data-dir", str(tmp_path / "data"),
               "install", "elmer", "--archive", str(archive), "--manifest", str(manifest)]
    cwd = Path(__file__).resolve().parents[1]
    one = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    two = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=45)
    try:
        stdout, stderr = one.communicate(timeout=45)
    finally:
        if one.poll() is None:
            one.kill()
            one.wait()
    assert one.returncode == two.returncode == 0, (stderr, two.stderr)
    assert json.loads(stdout)["installed"] == json.loads(two.stdout)["installed"]


def test_process_exit_releases_lock_and_retry_recovers(tmp_path):
    archive, manifest, _ = fake_distribution(tmp_path)
    manager = SolverManager(tmp_path / "data")
    script = """
import os, sys
from elmerstudio.core.solver_manager import SolverManager
SolverManager(sys.argv[1]).install(archive=sys.argv[2], manifest=sys.argv[3], progress=lambda *_: os._exit(42))
"""
    result = subprocess.run([sys.executable, "-c", script, str(manager.data), str(archive), str(manifest)],
                            cwd=Path(__file__).resolve().parents[1], timeout=30, capture_output=True, text=True)
    assert result.returncode == 42, result.stderr
    home = Path(manager.distribution(manifest=manifest).home(manager.data))
    assert not home.exists()
    assert list(home.parent.glob(f".{home.name}.stage-*"))
    assert Path(manager.install(archive=archive, manifest=manifest)).exists()
    assert not list(home.parent.glob(f".{home.name}.stage-*"))


def test_mpi_family_mismatch_has_actionable_diagnostic(monkeypatch):
    inst = elmer.ElmerInstall("/opt/test", "/opt/test/bin", "/opt/test/bin/ElmerSolver",
                              solver_mpi="/opt/test/bin/ElmerSolver_mpi", mpiexec="/opt/mpich/bin/mpiexec")
    monkeypatch.setattr(solver_runtime, "expected_elmer_mpi", lambda executable, env: "Open MPI")
    monkeypatch.setattr(solver_runtime, "mpi_health", lambda *a: {"status": "ok", "family": "MPICH"})
    assert "requires Open MPI" in solver_runtime.elmer_mpi_problem(inst)
    monkeypatch.setattr(solver_runtime, "mpi_health", lambda *a: {"status": "ok", "family": "Open MPI"})
    assert solver_runtime.elmer_mpi_problem(inst) is None


def test_corrupt_profile_store_is_preserved(tmp_path):
    manager = SolverManager(tmp_path)
    manager.profile_file.write_text('{"schema":77}', encoding="utf-8")
    with pytest.raises(SolverError, match="Invalid solver profiles"):
        manager.activate("elmer")
    assert manager.profile_file.read_text(encoding="utf-8") == '{"schema":77}'


def test_qt_manager_lists_synthetic_inventory(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from elmerstudio.core.solver_manager import Installation
    from elmerstudio.ui.solver_manager import SolverManagerDialog
    import time

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    manager = SolverManager(tmp_path / "data")
    monkeypatch.setattr(manager, "inventory", lambda: [Installation("optical", "bundled-native", "transport")])
    dialog = SolverManagerDialog(manager)
    try:
        deadline = time.monotonic() + 5
        while dialog.task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert dialog.task is None
        assert dialog.table.item(0, 1).text() == "bundled-native"
        assert not manager.data.exists()
    finally:
        if dialog.task is not None:
            dialog.task.wait(5000)
            app.processEvents()
        dialog.close()
