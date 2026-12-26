"""Controlled process lifetime tests. No numerical result is generated here."""
import subprocess
import sys

import pytest

from experiments.p2.test_jobs import c, submit
from studio.core.study_runner import StudyCancelled
from studio.engineering import jobs, worker


@pytest.mark.parametrize("retain", [False, True])
@pytest.mark.parametrize("fault", [SystemExit, RuntimeError])
def test_lost_monitor_with_inherited_lease(c, monkeypatch, retain, fault):
    original = worker.poll
    injection = []
    holders = []

    def fail(root, intent, progress, runner, write):
        if runner is not None and runner._proc and runner._proc.poll() is None:
            injection.append(runner._proc)
            raise fault()
        return original(root, intent, progress, runner, write)

    def child(runner):
        def spawn():
            return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"],
                                    pass_fds=runner.lease_fds)

        if retain:
            holders.append(spawn())
        runner._proc = spawn()
        try:
            runner._proc.wait(timeout=10)
        finally:
            runner.stop()
            runner._proc.wait()
        raise StudyCancelled()

    monkeypatch.setattr(worker.StudyRunner, "run", child)
    monkeypatch.setattr(worker, "poll", fail)
    monkeypatch.setattr(jobs, "dispatch", lambda root, receipt, fds: worker.perform(root, receipt["run"], fds))
    try:
        receipt = submit(c)
        assert len(injection) == 1 and injection[0].returncode is not None
        job = c.call("run", run=receipt["run"])
        assert job["status"] == ("unknown" if retain else "interrupted")
        assert "result" not in job and not job["stop_requested"]
        assert submit(c) == receipt
    finally:
        for process in holders:
            process.terminate()
            process.wait(timeout=5)
    assert c.call("run", run=receipt["run"])["status"] == "interrupted"
