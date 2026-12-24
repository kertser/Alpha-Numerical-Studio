"""Run on Linux with the real Elmer installation. No provider or remote worker."""
from __future__ import annotations

import copy
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil
import pytest

from experiments.p2.test_commands import Client
from studio.core import project, study_runner, update_activity
from studio.core.solver_storage import SolverError
from studio.engineering import evidence, jobs, worker
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_NUMERICAL_UPDATE_ACTIVITY", str(tmp_path/"updates"))
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    with Service.create(tmp_path/"workspace") as service:
        yield Client(service)


def wait(client, run, condition=lambda r: r["status"] not in jobs.ACTIVE, timeout=300):
    deadline = time.monotonic()+timeout
    while True:
        state = client.call("run", run=run)
        if condition(state):
            return state
        assert time.monotonic() < deadline, state
        time.sleep(.2)


def submit(c, op="solve", key="one", base=1):
    return c.call(op, key=key, base=base, study=c.ids["std1"])


def test_real_late_solution_and_fault_control(c, tmp_path):
    receipt = submit(c)
    assert submit(c) == receipt
    run = receipt["run"]
    root = c.service.root
    c.service.close()
    with Service(root) as reopened:
        client = Client(reopened)
        assert submit(client) == receipt
        with pytest.raises(Error, match="busy"):
            submit(client, key="two")
        client.apply([client.set("25[mV]", "param", "Vtot")])
        result = wait(client, run)
        assert result["status"] == "completed" and result["historical"], result
        row = client.call("evidence", run=run)
        assert row["returncode"] == 0 and row["convergence"] == "converged"
        assert row["verification"] == "pass" and row["physical_validation"] == "unknown"
        assert row["claim"]["supported"] and row["series"] == "not evaluated"
        assert {"static current", "heat equation"} <= row["criteria"]["observed"].keys()
        missing, _ = evidence.convergence(dict(convergence=row["criteria"], status="converged"), "")
        assert missing == "unknown"
        assert not evidence.check(row["protocol"], dict(row, convergence=missing))["claim"]["supported"]
        assert row["source"]["revision"] == 1 and row["conditions"]["V0"] == .02
        assert row["values"]["maximum"] > 300 and row["values"]["maximum"]-row["values"]["minimum"] < 10
        assert row["mesh"]["domains"] == 7
        assert row["block"]["data"] == [row["values"]] and row["block"]["units"]["volume_mean"] == "K"
        assert row["block"]["source"] == row["source"]
        # Same values, wrong declared units/association. No positive claim.
        for field, bad in [("unit", "m"), ("association", "cell"), ("frame", 1)]:
            fault = copy.deepcopy(row)
            fault["source"]["quantity"][field] = bad
            with pytest.raises(Error, match="evidence-mismatch"):
                evidence.check(row["protocol"], fault)
        assert evidence.check(row["protocol"], row)["claim"]["supported"]
        with pytest.raises(Error, match="incomplete-series"):
            evidence.series([row])
        with pytest.raises(Error, match="evidence-mismatch"):
            evidence.check(dict(row["protocol"], minimum_peak_exclusive_K=0), row)
        cold = copy.deepcopy(row)
        cold["values"].update(minimum=290., maximum=294.)
        assert evidence.check(row["protocol"], cold)["verification"] == "fail"
        ref = dict(version=1, project=reopened.project, run=run, artifact=row["source"]["artifact"])
        with pytest.raises(Error, match="forbidden"):
            reopened.artifact(dict(ref, project=uid()))
        with pytest.raises(Error, match="artifact-mismatch"):
            reopened.artifact(dict(ref, artifact="0"*64))
        blob = reopened.artifact(ref)
        assert digest(blob) == ref["artifact"]
        path = tmp_path/"solved.esm"
        path.write_bytes(blob)
        model, work = project.load(str(path))
        try:
            assert not model.load_problems
            native = evidence.Solution(str(Path(work)/"std1"/"sol_0_0"))
            assert native.integrate("T", 0, "domain", None, average=True) == row["values"]["volume_mean"]
        finally:
            project.discard_workdir(work)
        for method in ("minimum", "maximum", "volume_mean", "nodal_mean"):
            reading = reopened.execute(dict(ref, op="evaluate", method=method, association="point", field="T", frame=0))
            assert reading["value"] == row["values"][method]
        assert len(client.call("snapshot")["runs"]) == 1
        assert client.call("stop", run=run, key="late")["status"] == "completed"
    with Service(root) as reopened:
        assert Client(reopened).call("evidence", run=run) == row
        with reopened.tx() as db:
            db.execute("UPDATE jobs SET artifact=?", (blob[:-1],))
        with pytest.raises(Error, match="integrity"):
            Client(reopened).call("evidence", run=run)
    with Service(root) as reopened:
        assert Client(reopened).call("run", run=run)["status"] == "quarantined"
        with pytest.raises(Error, match="unavailable"):
            reopened.artifact(ref)


def test_cancel_process_and_protect_update(c):
    run = submit(c)["run"]
    deadline = time.monotonic()+60
    while True:
        job = c.call("run", run=run)
        progress = job.get("progress")
        if progress:
            p = psutil.Process(progress["worker"])
            children = [kid for kid in p.children() if kid.name() == "ElmerSolver"]
            if children:
                break
        assert time.monotonic() < deadline, job
        time.sleep(.1)
    with pytest.raises(SolverError, match="simulation is active"):
        with update_activity.idle_for_activation(update_activity.default_update_root()):
            pass
    assert c.call("stop", key="stop", run=run)["status"] == "stopping"
    assert wait(c, run)["status"] == "cancelled"
    assert not any(kid.is_running() for kid in children)
    with pytest.raises(Error, match="unavailable"):
        c.call("evidence", run=run)


def test_mesh_and_cancel_before_launch(c, monkeypatch):
    original = jobs.dispatch

    def stop_then_launch(root, receipt, fds):
        c.call("stop", key="stop", run=receipt["run"])
        original(root, receipt, fds)

    with monkeypatch.context() as patch:
        patch.setattr(jobs, "dispatch", stop_then_launch)
        run = submit(c, "mesh")["run"]
        assert wait(c, run)["status"] == "cancelled"
    run = submit(c, "mesh", key="build")["run"]
    job = wait(c, run)
    assert job["status"] == "completed" and job["result"]["mesh"]["order"] == 2
    assert "verification" not in job["result"]
    with pytest.raises(Error, match="unavailable"):
        c.call("evidence", run=run)


def test_real_solver_error(c, monkeypatch):
    # In-process test harness calls the same worker. Break a disposable SIF after generation.
    original = study_runner.write_case

    def broken(folder, mesh, sif):
        assert '"StatCurrentSolve"' in sif
        original(folder, mesh, sif.replace('"StatCurrentSolve"', '"MissingP2TestModule"'))

    monkeypatch.setattr(study_runner, "write_case", broken)
    monkeypatch.setattr(jobs, "dispatch", lambda root, receipt, fds: worker.perform(root, receipt["run"], fds))
    job = wait(c, submit(c)["run"])
    assert job["status"] == "failed", job
    assert job["failure"]["returncode"] != 0 and job["failure"]["code"] == "StudyRunError"
    assert "result" not in job


def test_zero_exit_nonconverged(c, monkeypatch):
    # Inject an exhausted coupling history, retaining actual solver exit and output bytes.
    judge = study_runner.judge_run

    def exhausted(rs, meta, folder, label):
        assert rs.returncode == 0
        rs.conv = [(0, "heat equation", "SS", 1., meta["convergence"]["ss_maxit"])]
        return judge(rs, meta, folder, label)

    monkeypatch.setattr(study_runner, "judge_run", exhausted)
    monkeypatch.setattr(jobs, "dispatch", lambda root, receipt, fds: worker.perform(root, receipt["run"], fds))
    row = wait(c, submit(c)["run"])["result"]
    assert row["returncode"] == 0 and row["convergence"] == "not converged"
    assert row["diagnostics"] and row["verification"] == "inconclusive" and not row["claim"]["supported"]


CRASH = """
import os, sys
from studio.engineering.service import Service
from studio.engineering import jobs,worker
from experiments.p2.test_jobs import Client, submit
point = sys.argv[2]
def crash(*args, **kw):
    os._exit(43)
def dispatch(root, receipt, fds):
    if point == "queued":
        crash()
    if point == "stopping":
        client.call("stop", run=receipt["run"], key="cancel")
        crash()
    if point == "running":
        worker.meshing.build_mesh = crash
    if point == "before-publish":
        worker.publish = crash
    if point == "during-publish":
        original = jobs.status
        def status(db, run, value, **data):
            original(db, run, value, **data)
            if value == "completed":
                crash()
        jobs.status = status
    worker.perform(root, receipt["run"], fds)
    crash()
jobs.dispatch = dispatch
with Service(sys.argv[1]) as s:
    client = Client(s)
    submit(client, "mesh")
"""


@pytest.mark.parametrize("point", ["queued", "running", "stopping", "before-publish", "during-publish", "after-commit"])
def test_hard_crash_recovery(c, point):
    root = c.service.root
    c.service.close()
    p = subprocess.run([sys.executable, "-c", CRASH, str(root), point], check=False, timeout=90)
    assert p.returncode == 43
    with Service(root) as s:
        client = Client(s)
        receipt = submit(client, "mesh")
        assert len(client.call("snapshot")["runs"]) == 1
        job = client.call("run", run=receipt["run"])
        if point == "after-commit":
            assert job["status"] == "completed"
            assert job["result"]["execution"] == "mesh-built"
        else:
            assert job["status"] == "interrupted" and "result" not in job
            with s.tx(False) as db:
                assert jobs.get(db, job["run"])["artifact"] is None


def test_missing_attempt_lock_is_not_clearance(c, monkeypatch):
    monkeypatch.setattr(jobs, "dispatch", lambda *args: None)
    receipt = submit(c)
    (c.service.root/receipt["attempt"]/"live").unlink()
    assert c.call("run", run=receipt["run"])["status"] == "unknown"
    assert submit(c) == receipt
    with pytest.raises(Error, match="busy"):
        submit(c, key="retry")


def test_binding_changed_and_launch_failed(c, monkeypatch):
    def changed(root, receipt, fds):
        with monkeypatch.context() as patch:
            original = jobs.binding
            patch.setattr(jobs, "binding", lambda: (original()[0], {"binary": "different"}))
            worker.perform(root, receipt["run"], fds)

    with monkeypatch.context() as patch:
        patch.setattr(jobs, "dispatch", changed)
        assert wait(c, submit(c)["run"])["failure"]["code"] == "profile-changed"

    def failed(*args, **kw):
        raise OSError("launch failed")

    monkeypatch.setattr(jobs.subprocess, "Popen", failed)
    assert wait(c, submit(c, key="retry")["run"])["status"] == "launch-failed"


def test_worker_death_does_not_release_living_solver(c):
    receipt = submit(c)
    run = receipt["run"]
    deadline = time.monotonic()+90
    while True:
        progress = c.call("run", run=run)["progress"]
        if progress:
            owner = psutil.Process(progress["worker"])
            assert owner.create_time() == progress["started"] and owner.ppid() == os.getpid()
            children = [p for p in owner.children() if p.name() == "ElmerSolver"]
            if children:
                break
        assert time.monotonic() < deadline
        time.sleep(.1)
    solver = children[0]
    try:
        owner.kill()
        owner.wait(timeout=10)
        with c.service.tx() as db:
            db.execute("UPDATE jobs SET heartbeat=0 WHERE run=?", (run,))
        assert c.call("run", run=run)["status"] == "unknown"
        assert submit(c) == receipt
        with pytest.raises(Error, match="busy"):
            submit(c, key="not-safe")
        with pytest.raises(SolverError, match="simulation is active"):
            with update_activity.idle_for_activation(update_activity.default_update_root()):
                pass
    finally:
        if solver.is_running():
            solver.kill()
    assert wait(c, run, timeout=20)["status"] == "interrupted"
