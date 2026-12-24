"""Local serial Elmer dispatch. A process-owned lock fences each durable attempt."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from studio.core.solver_manager import SolverManager
from studio.core.solver_storage import FileLock, SolverError
from studio.core.update_activity import simulation_lease

from . import domain, evidence
from .contracts import Error, decode, digest, encode, require, uid
from .storage import ACTIVE, event, transaction


def binding():
    try:
        inst = SolverManager().resolve("elmer")
        require(inst, "unavailable")
        inst = inst.snapshot()
        return inst, dict(solver="elmer", binary=digest(Path(inst.solver).read_bytes()),
                          distribution=inst.distribution_digest, processes=1, openmp_threads=2)
    except (OSError, SolverError) as exc:
        raise Error("unavailable") from exc


def status(db, run, status, **data):
    db.execute("UPDATE jobs SET status=?,heartbeat=? WHERE run=?", (status, time.time(), run))
    event(db, status, run=run, **data)


def get(db, run):
    row = db.execute("SELECT * FROM jobs WHERE run=?", (run,)).fetchone()
    require(row is not None, "missing-run")
    return row


def valid(row):
    result = decode(row["result"])
    blob = row["artifact"]
    return (blob and digest([row["intent"], result, digest(blob)]) == row["seal"]
            and digest(blob) == result.get("source", result).get("artifact"))


def reconcile(root, db, verify=False):
    rows = db.execute("SELECT run,attempt,status,heartbeat FROM jobs").fetchall()
    for row in rows:
        run = row["run"]
        if row["status"] in ACTIVE:
            try:
                with FileLock(root / row["attempt"] / "live", wait=0):
                    # No dispatcher, worker or solver owns this attempt. Fence late starts.
                    status(db, run, "interrupted")
            except SolverError:
                if row["status"] == "running" and time.time()-row["heartbeat"] > 15:
                    status(db, run, "unknown")
        elif verify and row["status"] == "completed":
            if not valid(get(db, run)):
                status(db, run, "quarantined")


def reserve(root, db, command, state, stack):
    require(sys.platform == "linux", "unsupported-platform")
    model = domain.model_at(state)
    require(command.study == state["ids"][model.studies()[0].tag], "missing-study")
    facts = domain.inputs(model)
    geo, _ = domain.geometry_at(facts["wbb"]["si"])
    domain.remap(model, geo)
    require(not any(r[0] in ACTIVE for r in db.execute("SELECT status FROM jobs")), "busy")
    _, profile = binding()
    run, attempt = uid(), uid()
    folder = root / attempt
    folder.mkdir(mode=0o700)
    lock = stack.enter_context(FileLock(folder / "live", wait=0))
    lease = stack.enter_context(simulation_lease(share=True))
    intent = dict(project=command.project, revision=command.base, study=command.study, run=run,
                  attempt=attempt, op=command.op, profile=profile, input_hash=digest(state),
                  protocol=evidence.PROTOCOL, inputs=facts, topology=domain.topology(geo),
                  requested=time.time(), policy="rebuild on pinned revision")
    db.execute("INSERT INTO jobs(run,attempt,rev,op,status,intent,heartbeat) VALUES (?,?,?,?,?,?,?)",
               (run, attempt, command.base, command.op, "queued", encode(intent), time.time()))
    event(db, "queued", "owner", run=run, attempt=attempt, revision=command.base)
    return dict(run=run, attempt=attempt, revision=command.base), (lock.file.fileno(), lease)


def dispatch(root, receipt, fds):
    # The receipt and reservation committed before spawn. Never resubmit on lost acknowledgement.
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "studio.engineering.worker", str(root), receipt["run"], *map(str, fds)],
            start_new_session=True, pass_fds=fds, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env={**os.environ, "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1"})
        threading.Thread(target=process.wait, daemon=True).start()
    except OSError:
        with transaction(root) as db:
            status(db, receipt["run"], "launch-failed")


def stop(db, run):
    row = get(db, run)
    if row["status"] in ("queued", "running", "unknown"):
        status(db, run, "stopping")
    return dict(run=run, status=get(db, run)["status"])


def read(db, run, head, op):
    row = get(db, run)
    public = dict(run=run, attempt=row["attempt"], status=row["status"], revision=row["rev"],
                  historical=row["rev"] != head, intent=decode(row["intent"]),
                  progress=decode(row["progress"] or "null"), heartbeat=row["heartbeat"])
    if row["status"] == "completed":
        require(valid(row), "integrity")
        public["result"] = decode(row["result"])
    elif row["status"] == "failed":
        public["failure"] = decode(row["result"])
    if op == "run":
        return public
    require(row["op"] == "solve" and row["status"] == "completed", "unavailable")
    return public["result"]
