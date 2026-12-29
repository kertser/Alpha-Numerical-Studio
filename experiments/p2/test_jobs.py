"""Run on Linux with the real Elmer installation. No provider or remote worker."""
from __future__ import annotations

import copy
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import psutil
import pytest

from experiments.p2.test_commands import Client
from studio.core import project, study_runner, update_activity
from studio.core.solver_storage import SolverError
from studio.engineering import evidence, jobs, worker
from studio.engineering.contracts import Error, digest, encode, uid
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
    # A missing module exits 1 on the host build and 0 on the pinned
    # distribution. Require the actual native outcome and absence of output.
    folder = c.service.root / job["attempt"] / "std1" / "sol_0_0"
    meta = worker.decode((folder / "meta.json").read_bytes())
    assert '"MissingP2TestModule"' in (folder / "case.sif").read_text()
    assert not study_runner.result_files(str(folder)) and meta["diagnostics"]
    assert job["failure"]["convergence"] == meta["status"] == "failed"
    assert type(meta["returncode"]) is int and job["failure"]["returncode"] == meta["returncode"]
    assert job["failure"]["code"] == "StudyRunError" and "result" not in job
    with pytest.raises(Error, match="unavailable"):
        c.call("evidence", run=job["run"])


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
            with c.service.tx(False) as db:
                identity = jobs.supervision(db, run)["identity"]
            supervisor = owner.parent()
            assert owner.create_time() == progress["started"]
            assert supervisor is not None and supervisor.ppid() == os.getpid()
            assert identity == encode(jobs.process_identity(supervisor.pid))
            children = [p for p in owner.children() if p.name() == "ElmerSolver"]
            if children:
                break
        assert time.monotonic() < deadline
        time.sleep(.1)
    solver = children[0]
    try:
        # Prevent an early broken-pipe exit when the worker closes stdout.
        solver.suspend()
        owner.kill()
        owner.wait(timeout=10)
        # No worker can acknowledge this request. Losing the stopping
        # heartbeat must not lose the request or free the orphan's leases.
        c.call("stop", key="orphan", run=run)
        with c.service.tx() as db:
            db.execute("UPDATE jobs SET heartbeat=0 WHERE run=?", (run,))
        stale = c.call("run", run=run)
        assert stale["status"] == "unknown" and stale["stop_requested"]
        assert stale["supervision"]["owned"]
        assert submit(c) == receipt
        with pytest.raises(Error, match="busy"):
            submit(c, key="not-safe")
        with pytest.raises(SolverError, match="simulation is active"):
            with update_activity.idle_for_activation(update_activity.default_update_root()):
                pass
    finally:
        if solver.is_running():
            solver.kill()
    final = wait(c, run, timeout=20)
    assert final["status"] == "interrupted" and final["stop_requested"]


@pytest.mark.parametrize("stop_first", [False, True])
def test_stop_survives_stale_heartbeat_and_reopen(c, monkeypatch, stop_first):
    """Keep both actual dispatch descriptors locked throughout reconciliation."""
    def dispatch(root, receipt, fds):
        run = receipt["run"]
        if stop_first:
            c.call("stop", run=run, key="cancel")
        with c.service.tx() as db:
            db.execute("UPDATE jobs SET heartbeat=0 WHERE run=?", (run,))
        assert c.call("run", run=run)["status"] == "unknown"
        if not stop_first:
            assert c.call("stop", run=run, key="cancel")["status"] == "unknown"
        c.service.close()
        with Service(root) as reopened:
            client = Client(reopened)
            job = client.call("run", run=run)
            assert job["stop_requested"] and job["heartbeat"] == 0 and job["status"] == "unknown"
            assert submit(client) == receipt
            with pytest.raises(Error, match="busy"):
                submit(client, key="second")
            worker.perform(root, run, fds)
            assert client.call("run", run=run)["status"] == "cancelled"

    monkeypatch.setattr(jobs, "dispatch", dispatch)
    submit(c)


def live_solver(c, run):
    def child(job):
        if (p := job["progress"]) and p["phase"] == "solving":
            owner = psutil.Process(p["worker"])
            assert owner.create_time() == p["started"]
            children = [proc for proc in owner.children() if proc.name() == "ElmerSolver"]
            if children:
                return children[0]

    job = wait(c, run, child, timeout=90)
    return job, child(job)


@pytest.mark.parametrize("prolonged", [False, True])
def test_contended_monitor(c, prolonged):
    receipt = submit(c)
    run = receipt["run"]
    job, solver = live_solver(c, run)
    try:
        # Keep even a very fast hosted solver alive across the lock interval.
        # The fail-closed monitor can still stop its suspended solver if it
        # loses ownership. A normal user stop only asks for graceful exit.
        solver.suspend()
        # Hold a real WAL writer beyond the old ten-second connection timeout.
        with c.service.tx() as db:
            initial = jobs.get(db, run)["heartbeat"]
            if prolonged:
                deadline = time.monotonic()+25
                while solver.is_running() and solver.status() != psutil.STATUS_ZOMBIE:
                    assert time.monotonic() < deadline
                    time.sleep(.2)
            else:
                time.sleep(11)
                assert solver.is_running()
        if prolonged:
            final = wait(c, run)
            assert final["status"] == "interrupted" and not final["stop_requested"]
            assert "result" not in final
        else:
            restored = wait(c, run, lambda j: j["heartbeat"] > initial, timeout=10)
            assert restored["status"] == "running" and restored["attempt"] == job["attempt"]
            c.call("stop", run=run, key="after-contention")
            assert solver.status() == psutil.STATUS_STOPPED
            solver.resume()
            assert wait(c, run)["status"] == "cancelled"
        assert submit(c) == receipt
    finally:
        if solver.is_running():
            solver.kill()


@pytest.mark.parametrize("fault", [RuntimeError, SystemExit])
def test_monitor_exit_stops_own_solver_without_success(c, monkeypatch, fault):
    original = worker.poll
    injected = []

    def fail(root, intent, progress, runner, write):
        if runner is not None and runner._proc is not None and runner._proc.poll() is None:
            injected.append(runner._proc)
            raise fault()
        return original(root, intent, progress, runner, write)

    monkeypatch.setattr(worker, "poll", fail)
    monkeypatch.setattr(jobs, "dispatch", lambda root, receipt, fds: worker.perform(root, receipt["run"], fds))
    receipt = submit(c)
    assert len(injected) == 1 and injected[0].returncode is not None
    job = c.call("run", run=receipt["run"])
    assert job["status"] == "interrupted" and "result" not in job and not job["stop_requested"]
    assert submit(c) == receipt


def test_replaced_attempt_cannot_be_updated(c, monkeypatch):
    def dispatch(root, receipt, fds):
        run = receipt["run"]
        with c.service.tx() as db:
            intent = worker.decode(jobs.get(db, run)["intent"])
            db.execute("UPDATE jobs SET attempt=? WHERE run=?", (uid(), run))
        with pytest.raises(Error, match="fenced"):
            worker.poll(root, intent, {}, None, True)
        with pytest.raises(Error, match="fenced"):
            worker.publish(root, intent, {}, b"")
        with pytest.raises(Error, match="fenced"):
            worker.perform(root, run, fds)

    monkeypatch.setattr(jobs, "dispatch", dispatch)
    job = c.call("run", run=submit(c)["run"])
    assert job["status"] == "unknown" and "result" not in job


def test_legacy_stop_backfill_and_read_during_write(c, monkeypatch):
    def dispatch(root, receipt, fds):
        run = receipt["run"]
        with c.service.tx() as db:
            # Recreate a v1 stopping job from before the additive upgrade.
            db.execute("DROP TABLE cancellations")
            db.execute("UPDATE jobs SET status='stopping', heartbeat=0 WHERE run=?", (run,))
            intent = worker.decode(jobs.get(db, run)["intent"])
        c.service.close()
        with Service(root) as reopened:
            job = Client(reopened).call("run", run=run)
            assert job["status"] == "unknown" and job["stop_requested"]
            runner = Mock(spec=study_runner.StudyRunner)
            with reopened.tx():
                with pytest.raises(worker.sqlite3.OperationalError, match="locked"):
                    worker.poll(root, intent, {}, runner, True)
                runner.stop.assert_called_once_with()
            assert worker.poll(root, intent, {}, runner, True)
            assert Client(reopened).call("run", run=run)["status"] == "stopping"
            with pytest.raises(Error, match="already-claimed"):
                worker.perform(root, run, fds)

    monkeypatch.setattr(jobs, "dispatch", dispatch)
    submit(c)


def test_reaper_start_failure_does_not_release_spawned_attempt(c, monkeypatch):
    # Lose the reply after Popen. Keep the real handle for test cleanup.
    children = []
    popen = subprocess.Popen

    def launch(*args, **kwargs):
        children.append(popen(*args, **kwargs))
        return children[-1]

    threads = Mock()
    threads.Thread.return_value.start.side_effect = OSError("no reaper")
    with monkeypatch.context() as patch:
        patch.setattr(jobs, "threading", threads)
        patch.setattr(jobs, "subprocess", Mock(Popen=launch, DEVNULL=subprocess.DEVNULL))
        with pytest.raises(OSError, match="no reaper"):
            submit(c, "mesh")
    try:
        receipt = submit(c, "mesh")
        assert len(children) == 1
        result = wait(c, receipt["run"])
        assert result["status"] == "completed"
        assert len(c.call("snapshot")["runs"]) == 1
    finally:
        children[0].wait(timeout=90)
