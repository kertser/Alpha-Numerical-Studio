"""Owner workflow for a blocked disposable mesh process and a separate project."""
import os
from pathlib import Path
import subprocess
import sys
import time

import psutil
import pytest

from experiments.p3b2.test_science import Author
from studio.core.solver_storage import FileLock
from studio.engineering import jobs
from studio.engineering.contracts import Error, encode, uid
from studio.engineering.service import Service
from studio.engineering.storage import location, transaction
from tools import dev_host


def until(check, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(.15)
    pytest.fail("Job supervision did not reach the expected state")


def blocked(root, run):
    # Simulate a backend stuck inside a native call with a nested launcher
    # that leaves the worker session. Only the supervisor can drain both.
    child = subprocess.Popen([sys.executable, "-c", "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(120)"],
                             start_new_session=True)
    with transaction(root) as db:
        row = jobs.get(db, run)
        jobs.status(db, run, "running")
    (root / row["attempt"] / "fixture-pids").write_text(f"{os.getpid()} {child.pid}")
    if root.name in ("Separate", "Bracket-mesh"):
        while child.poll() is None:
            with transaction(root) as db:
                db.execute("UPDATE jobs SET heartbeat=? WHERE run=?", (time.time(), run))
            time.sleep(1)
    child.wait()


def test_close_stuck_mesh_force_terminate_and_retry(tmp_path, monkeypatch):
    projects = tmp_path / "projects"
    projects.mkdir(mode=0o700)
    monkeypatch.setattr(dev_host, "HOME", tmp_path)
    monkeypatch.setattr(jobs, "STOP_GRACE_SECONDS", .2)
    monkeypatch.setenv("ALPHA_NUMERICAL_UPDATE_ACTIVITY", str(tmp_path / "updates"))
    dispatch = jobs.dispatch
    supervisors = []

    def launch(root, receipt, fds):
        run = receipt["run"]
        code = (
            "import sys; from pathlib import Path; "
            "from studio.engineering.job_supervisor import supervise; "
            "supervise(Path(sys.argv[1]),sys.argv[2],tuple(map(int,sys.argv[3:])),"
            "[sys.executable,'-m','experiments.p3d.test_job_supervision',sys.argv[1],sys.argv[2]])"
        )
        supervisors.append(subprocess.Popen([sys.executable, "-c", code, str(root), run, *map(str, fds)],
                                             start_new_session=True, pass_fds=fds))
    monkeypatch.setattr(jobs, "dispatch", launch)

    addresses = []
    for label in ("Target", "Separate"):
        with Service.blank(projects/label) as service:
            a = Author(service)
            a.block()
            a.size()
            scope = a.science()["component"]
            receipt = a.call("generate-mesh", base=a.base, key=uid(), component=scope)
            addresses.append(dict(project=label, expected=service.project,
                                  run=receipt["run"], attempt=receipt["attempt"]))

    target, other = addresses
    try:
        def process_pair(address):
            marker = projects/address["project"]/address["attempt"]/"fixture-pids"
            return marker.read_text().split() if marker.is_file() else None

        a, b = [tuple(psutil.Process(int(pid)) for pid in until(lambda: process_pair(item)))
                for item in addresses]
        request = lambda action, address: dev_host.manage_jobs(dict(action=action, **address))
        request("stop-job", target)
        request("stop-job", target)

        def view(address):
            return next(row for row in dev_host.manage_jobs({"action": "jobs"}) if row["run"] == address["run"])

        until(lambda: view(target)["supervision"]["state"] == "stop-timed-out")
        assert all(process.is_running() for process in a + b)
        with pytest.raises(Error, match="attempt-mismatch"):
            request("force-job", dict(target, attempt=other["attempt"]))
        request("force-job", target)
        request("force-job", target)
        until(lambda: view(target)["status"] == "terminated")
        assert all(not process.is_running() for process in a)
        assert all(process.is_running() for process in b)
        assert view(target)["supervision"]["state"] == "terminated"
        assert dev_host.summary(projects/"Target")["status"] == "terminated"
        with transaction(projects/"Target", write=False) as db:
            stopped = jobs.get(db, target["run"])
            assert stopped["artifact"] is None and stopped["seal"] is None
            assert db.execute("SELECT count(*) FROM events WHERE kind='force-requested'").fetchone()[0] == 1

        monkeypatch.setattr(jobs, "dispatch", dispatch)
        revision = view(target)["revision"]
        retry_command = dict(target, base=revision, key=uid())
        original_lock = projects/"Target"/target["attempt"]/"live"
        until(lambda: supervisors[0].poll() is not None)
        with FileLock(original_lock, wait=0):
            with pytest.raises(Error, match="attempt-lock-held"):
                request("retry-job", retry_command)
        retry = request("retry-job", retry_command)
        assert request("retry-job", retry_command) == retry
        assert retry["run"] != target["run"] and retry["revision"] == revision
        with Service(projects/"Target") as reopened:
            author = Author(reopened)
            assert reopened.project == target["expected"]
            until(lambda: author.call("run", run=retry["run"])["status"] == "completed")
            retry = author.call("run", run=retry["run"])
            assert retry["intent"]["retry_of"] == target["run"]
            assert retry["result"]["mesh"]["elements"] > 0
            assert revision == author.base
        target_path = projects/"Target"
        with transaction(target_path) as db:
            for state in ("queued", "failed"):
                run, attempt = uid(), uid()
                live = target_path/attempt/"live"
                live.parent.mkdir(mode=0o700)
                live.touch(mode=0o600)
                db.execute("INSERT INTO jobs(run,attempt,rev,op,status,intent,heartbeat) VALUES (?,?,?,?,?,?,?)",
                           (run, attempt, revision, "mesh", state,
                            encode(dict(lease=location(live), requested=time.time())), time.time()))
            jobs.reconcile(target_path, db)
            assert {r[0] for r in db.execute("SELECT status FROM jobs")} == {
                "completed", "interrupted", "failed", "terminated"}
        confirm = dict(project="Target", expected=target["expected"], confirm=target["expected"], base=revision)
        dev_host.manage(dict(action="trash", **confirm))
        with FileLock(live, wait=0):
            with pytest.raises(Error, match="attempt-lock-held"):
                dev_host.manage(dict(action="purge", **confirm))
        assert target_path.exists()
        with transaction(target_path) as db:
            seal = jobs.get(db, retry["run"])["seal"]
            db.execute("UPDATE jobs SET seal='invalid' WHERE run=?", (retry["run"],))
        with pytest.raises(Error, match="inspect-evidence"):
            dev_host.manage(dict(action="purge", **confirm))
        with transaction(target_path) as db:
            db.execute("UPDATE jobs SET seal=? WHERE run=?", (seal, retry["run"]))
        dev_host.manage(dict(action="purge", **confirm))
        assert not target_path.exists()
        assert request("force-project", dict(other, jobs=[[other["run"], other["attempt"]]]))
        until(lambda: view(other)["status"] == "terminated")
        assert all(not process.is_running() for process in b)
    finally:
        # All cleanup uses the same verified project/job-specific API.
        for address in addresses:
            if not (projects/address["project"]).exists():
                continue
            try:
                dev_host.manage_jobs(dict(action="force-job", **address))
            except Error:
                pass
        for supervisor in supervisors:
            supervisor.wait(timeout=15)


if __name__ == "__main__":
    blocked(Path(sys.argv[1]), sys.argv[2])
