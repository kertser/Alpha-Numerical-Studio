"""Linux disposable monitor-loss probe. Run with PYTHONPATH=. and a fresh workspace argument."""
import json
import sqlite3
import sys
import time
from pathlib import Path

import psutil

from experiments.p2.test_commands import Client
from experiments.p2.test_jobs import submit
from studio.engineering import jobs, worker
from studio.engineering.service import Service

root = Path(sys.argv[1])
start = time.monotonic()
records = []
original = worker.poll
observed = []
def sample(when, intent):
    live = root / intent["attempt"] / "live"
    holders = []
    for process in observed:
        try:
            if any(f.path == str(live) for f in process.open_files()):
                holders.append([process.pid, process.name(), process.create_time()])
        except psutil.NoSuchProcess:
            pass
    with sqlite3.connect(root/"project.sqlite") as db:
        events = list(db.execute("SELECT seq,kind FROM events ORDER BY seq"))
        state = db.execute("SELECT status FROM jobs").fetchone()[0]
    records.append(dict(after_s=time.monotonic()-start, when=when, state=state,
                        inode=live.stat().st_ino, holders=holders, events=events))
    print(json.dumps(records[-1]),flush=True)

def fail(path, intent, progress, runner, write):
    if runner and runner._proc and runner._proc.poll() is None:
        proc = psutil.Process(runner._proc.pid)
        if len(sys.argv)>2 and not proc.children():
            return original(path, intent, progress, runner, write)
        observed.extend([psutil.Process(), proc, *proc.children(recursive=True)])
        sample("monitor fault", intent)
        raise RuntimeError("controlled lost monitor")
    return original(path, intent, progress, runner, write)

worker.poll = fail
jobs.dispatch = lambda path, receipt, fds: worker.perform(path,receipt["run"],fds)
with Service.create(root) as s:
    c = Client(s)
    receipt = submit(c)
    assert observed
    sample("worker returned",receipt)
    for i in range(100):
        job = c.call("run", run=receipt["run"])
        assert "result" not in job and not job["stop_requested"]
        sample("reconcile", receipt)
        if job["status"] == "interrupted":
            break
        assert job["status"] == "unknown"
        time.sleep(.1)
    assert job["status"] == "interrupted"
    assert submit(c)==receipt
