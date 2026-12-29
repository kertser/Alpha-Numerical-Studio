"""Local serial Elmer dispatch. A process-owned lock fences each durable attempt."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from importlib.metadata import version
from pathlib import Path

from studio.core.solver_manager import SolverManager
from studio.core.solver_storage import FileLock, SolverError
from studio.core.update_activity import simulation_lease

from . import domain, evidence
from .contracts import Error, decode, digest, encode, require, uid
from .storage import ACTIVE, event, location, transaction


def binding():
    try:
        manager = SolverManager()
        selected = manager.configuration()["active"].get("elmer")
        inst = manager.resolve("elmer", profile=selected)
        require(inst, "unavailable")
        inst = inst.snapshot()
        return inst, dict(solver="elmer", profile=selected or "auto", binary=digest(Path(inst.solver).read_bytes()),
                          distribution=inst.distribution_digest, processes=1, openmp_threads=2)
    except (OSError, SolverError) as exc:
        raise Error("unavailable") from exc


def implementation():
    # Source and installed wheels use the same relative paths. No machine-local names.
    package = Path(__file__).resolve().parents[1]
    sources = {str(p.relative_to(package)): digest(p.read_bytes())
               for name in ("core", "engineering") for p in sorted((package/name).rglob("*.py"))}
    return dict(source=digest(sources), python=sys.version.split()[0],
                packages={k: version(k) for k in ("gmsh", "numpy", "vtk", "pyvista")})


STALE_SECONDS = 15


def stop_requested(db, run):
    return db.execute("SELECT 1 FROM cancellations WHERE run=?", (run,)).fetchone() is not None


def transition(db, run, value):
    # Neither a client stop nor a recovery observation is a worker heartbeat.
    db.execute("UPDATE jobs SET status=? WHERE run=?", (value, run))
    event(db, value, run=run)


def status(db, run, status, **data):
    db.execute("UPDATE jobs SET status=?,heartbeat=? WHERE run=?", (status, time.time(), run))
    event(db, status, run=run, **data)


def get(db, run):
    row = db.execute("SELECT * FROM jobs WHERE run=?", (run,)).fetchone()
    require(row is not None, "missing-run")
    return row


def valid(row):
    try:
        result = decode(row["result"])
        blob_hash = digest(row["artifact"])
        intent = decode(row["intent"])
        source = result.get("source", result)
        return (row["artifact"] is not None
                and intent["attempt"] == row["attempt"] and intent["run"] == row["run"]
                and row["rev"] == intent["revision"] and intent["op"] == row["op"]
                and digest([row["intent"], result, blob_hash]) == row["seal"]
                and blob_hash == source.get("artifact"))
    except (Error, ValueError, TypeError, AttributeError, KeyError):
        return False


def reconcile(root, db, verify=False):
    rows = db.execute("SELECT run,attempt,status,heartbeat,intent FROM jobs").fetchall()
    for row in rows:
        run = row["run"]
        if row["status"] in ACTIVE:
            # A missing or replaced lock is not proof the old computation is dead.
            try:
                attempt = row["attempt"]
                require(re.fullmatch("[a-f0-9]{32}", attempt), "corrupt-attempt")
                live = root / attempt / "live"
                stamp = decode(row["intent"])["lease"]
                require(not live.parent.is_symlink() and not live.is_symlink()
                        and location(live) == stamp, "lease-lost")
                with FileLock(live, wait=0):
                    require(location(live) == stamp, "lease-lost")
                    status(db, run, "interrupted")
            except SolverError:
                if row["status"] != "unknown" and time.time()-row["heartbeat"] > STALE_SECONDS:
                    transition(db, run, "unknown")
            except (Error, OSError, KeyError, TypeError):
                if row["status"] != "unknown":
                    transition(db, run, "unknown")
        elif verify and row["status"] == "completed" and not valid(get(db, run)):
            status(db, run, "quarantined")


def reserve(root, db, command, state, stack):
    require(sys.platform == "linux", "unsupported-platform")
    model = domain.model_at(state)
    require(not any(r[0] in ACTIVE for r in db.execute("SELECT status FROM jobs")), "busy")
    if state.get("science"):
        from .native import reservation
        spec = reservation(db, command, model, state)
    else:
        require(command.study == state["ids"][model.studies()[0].tag], "missing-study")
        facts = domain.inputs(model)
        geo, _ = domain.geometry_at(facts["wbb"]["si"])
        domain.remap(model, geo)
        spec = dict(study=command.study, op=command.op, profile=binding()[1], protocol=evidence.PROTOCOL,
                    inputs=facts, topology=domain.topology(geo), policy="rebuild on pinned revision")
    run, attempt = uid(), uid()
    folder = root / attempt
    folder.mkdir(mode=0o700)
    lock = stack.enter_context(FileLock(folder / "live", wait=0))
    lease = stack.enter_context(simulation_lease(share=True))
    intent = dict(project=command.project, revision=command.base, run=run, attempt=attempt,
                  input_hash=digest(state), lease=location(folder/"live"), implementation=implementation(),
                  requested=time.time(), **spec)
    db.execute("INSERT INTO jobs(run,attempt,rev,op,status,intent,heartbeat) VALUES (?,?,?,?,?,?,?)",
               (run, attempt, command.base, intent["op"], "queued", encode(intent), time.time()))
    event(db, "queued", "owner", run=run, attempt=attempt, revision=command.base)
    return dict(run=run, attempt=attempt, revision=command.base), (lock.file.fileno(), lease)


def dispatch(root, receipt, fds):
    # The receipt and reservation committed before spawn. Never resubmit on lost acknowledgement.
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "studio.engineering.worker", str(root), receipt["run"], *map(str, fds)],
            start_new_session=True, pass_fds=fds, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env={**os.environ, "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1"})
    except OSError:
        with transaction(root) as db:
            row = get(db, receipt["run"])
            require(row["attempt"] == receipt["attempt"] and row["status"] in ACTIVE, "fenced")
            status(db, receipt["run"], "launch-failed")
        return
    # A reaper failure after spawn cannot certify launch failure.
    threading.Thread(target=process.wait, daemon=True).start()


def stop(db, run):
    row = get(db, run)
    if row["status"] in ACTIVE and not stop_requested(db, run):
        db.execute("INSERT INTO cancellations VALUES(?)", (run,))
        if row["status"] != "unknown":
            transition(db, run, "stopping")
        else:
            event(db, "stop-requested", "owner", run=run)
    return dict(run=run, status=get(db, run)["status"])


def read(db, run, head, op):
    row = get(db, run)
    public = dict(run=run, stop_requested=stop_requested(db, run), attempt=row["attempt"], status=row["status"], revision=row["rev"],
                  historical=row["rev"] != head, intent=decode(row["intent"]),
                  progress=decode(row["progress"] or "null"), heartbeat=row["heartbeat"])
    if row["status"] == "completed":
        require(valid(row), "integrity")
        public["result"] = decode(row["result"])
    elif row["status"] == "failed":
        public["failure"] = decode(row["result"])
        if public["failure"].pop("repair", None):
            public["repairable"] = True
    if op == "run":
        return public
    require(row["op"] == "solve" and row["status"] == "completed", "unavailable")
    return public["result"]
