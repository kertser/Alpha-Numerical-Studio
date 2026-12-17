"""Changes to shared profiles are visible to new jobs without rebinding an existing runner."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from elmerstudio.core.solver_manager import SolverManager
from elmerstudio.core.solver_storage import SolverError

EXE = ".exe" if os.name == "nt" else ""
ROOT = Path(__file__).resolve().parents[1]


def cli(data, *args):
    result = subprocess.run(
        [sys.executable, "-m", "elmerstudio.solver_cli", "--data-dir", str(data), *args],
        capture_output=True, text=True, cwd=ROOT, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def elmer_tree(root, *, parallel=True):
    binary = root / "bin" / f"ElmerSolver{EXE}"
    binary.parent.mkdir(parents=True)
    binary.touch()
    for name in ("ElmerSolver_mpi", "ElmerGrid") if parallel else ():
        (binary.parent / (name + EXE)).touch()
    return binary


def mpi_launcher(root):
    root.mkdir(parents=True, exist_ok=True)
    path = root / ("mpiexec" + EXE)
    path.touch()
    path.chmod(0o755)
    return path


def foam_tree(root, number):
    if os.name == "nt":
        bash = root / "msys64/usr/bin/bash.exe"
        bash.parent.mkdir(parents=True)
        bash.write_bytes(b"fixture")
        rc = root / f"msys64/home/ofuser/OpenFOAM/OpenFOAM-v{number}06/etc/bashrc"
    else:
        rc = root / "etc/bashrc"
    rc.parent.mkdir(parents=True)
    rc.write_text(f"export WM_PROJECT_VERSION={number}\n", encoding="utf-8")
    return rc


def test_cross_process_activation_unavailable_and_rollback(tmp_path):
    manager = SolverManager(tmp_path / "data")
    first = tmp_path / "first"
    replacement = tmp_path / "replacement"
    elmer_tree(first)
    second = elmer_tree(replacement)
    manager.register("initial", "elmer", str(first))
    manager.register("second", "elmer", str(replacement))
    manager.activate("elmer", "initial")
    observed = manager.resolve("elmer")
    cli(manager.data, "use", "elmer", "second")
    assert manager.resolve("elmer").home == str(replacement)
    second.unlink()
    second.with_name("ElmerSolver_mpi" + EXE).unlink()
    with pytest.raises(SolverError, match="Profile 'second' is unavailable"):
        manager.resolve("elmer")
    assert cli(manager.data, "rollback", "elmer")["active"] == "initial"
    assert manager.resolve("elmer").home == observed.home == str(first)


def test_explicit_elmer_path_observes_active_mpi_and_not_elmer_profile_override(tmp_path, monkeypatch, capsys):
    from elmerstudio.core import headless
    from elmerstudio.core.study_runner import StudyRunError

    manager = SolverManager(tmp_path / "data")
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(manager.data))
    explicit = tmp_path / "explicit"
    pinned = tmp_path / "pinned"
    serial = tmp_path / "serial"
    elmer_tree(explicit)
    elmer_tree(pinned)
    elmer_tree(serial, parallel=False)
    adjacent = mpi_launcher(explicit / "bin")
    per_elmer = mpi_launcher(tmp_path / "per-elmer")
    global_mpi = mpi_launcher(tmp_path / "global")
    manager.register("chosen", "elmer", str(pinned), mpi=str(per_elmer))
    manager.register("site-mpi", "mpi", str(global_mpi))
    manager.activate("elmer", "chosen")
    cli(manager.data, "use", "mpi", "site-mpi")
    assert manager.resolve("elmer").mpiexec == str(per_elmer)
    assert manager.resolve("elmer", path=str(explicit)).mpiexec == str(global_mpi)

    actual = []
    class Runner:
        def __init__(self, model, study, workdir, inst, **kwargs):
            actual.append((inst.home, inst.mpiexec))

        def run(self):
            raise StudyRunError("stop after checking the selected adapter")

    monkeypatch.setattr(headless, "StudyRunner", Runner)
    assert headless.run_headless(["--example", "heat_sink", "--solver-path", str(explicit)]) == 1
    assert actual == [(str(explicit), str(global_mpi))]
    capsys.readouterr()
    global_mpi.unlink()
    with pytest.raises(SolverError, match="Profile 'site-mpi' is unavailable"):
        manager.resolve("elmer", path=str(explicit))
    assert manager.resolve("elmer", path=str(serial)).solver_mpi is None
    assert manager.resolve("elmer").mpiexec == str(per_elmer)
    cli(manager.data, "use", "mpi", "auto")
    assert manager.resolve("elmer", path=str(explicit)).mpiexec == str(adjacent)


@pytest.mark.parametrize("kind", ["elmer", "openfoam"])
def test_desktop_queued_job_resolves_then_keeps_its_binding(kind, tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from elmerstudio.core import project
    from elmerstudio.core.examples import EXAMPLES
    from elmerstudio.core.study_runner import StudyRunner
    from elmerstudio.ui.main_window import MainWindow

    if kind == "openfoam":
        from elmerstudio.core.backends.openfoam import case
        monkeypatch.setattr(case, "check_model", lambda *args: None)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("ALPHA_NUMERICAL_RECOVERY_DIR", str(tmp_path / "recovery"))
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    manager = SolverManager()
    first = tmp_path / "first"
    second = tmp_path / "second"
    if kind == "elmer":
        elmer_tree(first, parallel=False)
        missing_file = elmer_tree(second, parallel=False)
    else:
        foam_tree(first, 13)
        missing_file = foam_tree(second, 14)
    manager.register("first", kind, str(first))
    manager.register("second", kind, str(second))
    manager.activate(kind, "first")

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("autosave_s", 0)
    window = MainWindow(show_new=False, settings=settings)
    window.no_modal = True
    model = EXAMPLES["heat_sink"][1]()
    study = model.studies()[0]
    if kind == "openfoam":
        study.props["backend"] = "openfoam"
    window._set_model(model, None)
    jobs, seen = [], []
    monkeypatch.setattr(window, "_start_job", lambda work, *args, **kwargs: jobs.append(work))
    assert (window.inst.home if kind == "elmer" else window.foam.root) == str(first)

    def run(runner):
        selected = runner.inst if kind == "elmer" else runner.foam
        location = selected.home if kind == "elmer" else selected.root
        before = selected.env()
        cli(manager.data, "rollback", kind)
        window._refresh_solver_actions()
        monkeypatch.setenv("OMP_NUM_THREADS", "9")
        assert selected.env() == before
        exposed = selected.env()
        exposed["OMP_NUM_THREADS"] = "99"
        assert selected.env()["OMP_NUM_THREADS"] == "2"
        seen.append(location)
        return []

    monkeypatch.setattr(StudyRunner, "run", run)

    def start(work):
        window.job = SimpleNamespace(runner=None)
        try:
            return work(lambda *args: None)
        finally:
            window.job = None

    try:
        window.compute(study)  # Queue the job while the window still displays the first selection.
        cli(manager.data, "use", kind, "second")
        start(jobs.pop())
        assert seen == [str(second)]
        assert (window.inst.home if kind == "elmer" else window.foam.root) == str(first)
        cli(manager.data, "use", kind, "second")
        missing_file.unlink()
        window.compute(study)
        with pytest.raises(SolverError, match="Profile 'second' is unavailable"):
            start(jobs.pop())
        assert seen == [str(second)]
    finally:
        window.dirty = False
        window.close()
        app.processEvents()
        project.discard_workdir(window.workdir)


def test_profile_publication_retries_windows_sharing_violation(tmp_path, monkeypatch):
    from elmerstudio.core import solver_storage

    path = tmp_path / "solver-profiles.json"
    path.write_text('{"old": true}', encoding="utf-8")
    replace = os.replace
    calls = []

    def briefly_open(source, destination):
        calls.append(destination)
        if len(calls) == 1:
            assert json.loads(path.read_text(encoding="utf-8")) == {"old": True}
            error = PermissionError("fixture sharing violation")
            error.winerror = 32
            raise error
        replace(source, destination)

    monkeypatch.setattr(solver_storage.os, "replace", briefly_open)
    solver_storage.atomic_json(path, {"new": True})
    assert calls == [path, path]
    assert json.loads(path.read_text(encoding="utf-8")) == {"new": True}
