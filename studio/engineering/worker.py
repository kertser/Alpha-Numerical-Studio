"""One isolated native attempt. No shell, client-specified files or dynamic backend."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import psutil

from studio.core import meshing
from studio.core.study_runner import (
    StudyCancelled,
    StudyNotConverged,
    StudyRunError,
    StudyRunner,
)

from . import domain, evidence, jobs
from .contracts import Error, decode, digest, encode, require
from .storage import load, location, transaction


def publish(root, run, attempt, result, blob):
    require(len(blob) <= 64 * 1024**2, "artifact-limit")
    with transaction(root) as db:
        row = jobs.get(db, run)
        require(row["attempt"] == attempt and row["status"] in ("running", "unknown", "stopping"), "fenced")
        intent = decode(row["intent"])
        _, state = load(db, row["rev"])
        require(intent["input_hash"] == digest(state) and location(root / attempt / "live") == intent["lease"],
                "fenced")
        if row["status"] == "stopping" and row["op"] == "mesh":
            raise StudyCancelled()
        db.execute("UPDATE jobs SET result=?,seal=?,artifact=? WHERE run=?",
                   (encode(result), digest([row["intent"], result, digest(blob)]), blob, run))
        jobs.status(db, run, "completed", stop_race=row["status"] == "stopping")


def perform(root, run, fds):
    with transaction(root) as db:
        row = jobs.get(db, run)
        intent = decode(row["intent"])
        attempt = intent["attempt"]
        folder = root / attempt
        require(location(folder / "live") == intent["lease"] and os.path.samestat(os.fstat(fds[0]), (folder / "live").stat())
                and row["attempt"] == attempt and intent["run"] == run, "fenced")
        if row["status"] == "stopping":
            jobs.status(db, run, "cancelled")
            return
        require(row["status"] == "queued", "fenced")
        _, state = load(db, row["rev"])
        jobs.status(db, run, "running", pid=os.getpid(), started=psutil.Process().create_time())
    done = threading.Event()
    runner = None
    phase = "building"
    progress = {"phase": phase, "worker": os.getpid(), "started": psutil.Process().create_time()}

    def supervise():
        last = 0.
        last_phase = None
        while not done.wait(.25):
            with transaction(root) as db:
                current = db.execute("SELECT status FROM jobs WHERE run=?", (run,)).fetchone()[0]
                if current not in jobs.ACTIVE:
                    return
                if current == "stopping" and runner:
                    runner.stop()
                if time.monotonic() - last >= 2 or progress["phase"] != last_phase:
                    last, last_phase = time.monotonic(), progress["phase"]
                    db.execute("UPDATE jobs SET heartbeat=?,progress=? WHERE run=?",
                               (time.time(), encode(progress), run))

    monitor = threading.Thread(target=supervise, daemon=True)
    monitor.start()
    try:
        require(digest(state) == intent["input_hash"] and intent["protocol"] == evidence.PROTOCOL, "input-mismatch")
        require(intent["implementation"] == jobs.implementation(), "runtime-changed")
        model = domain.model_at(state)
        require(domain.inputs(model) == intent["inputs"], "input-mismatch")
        inst, profile = jobs.binding()
        require(intent["profile"] == profile, "profile-changed")
        mesh = meshing.build_mesh(model, inst=inst)
        require(domain.topology(mesh.geometry) == intent["topology"], "stale-topology")
        domain.remap(model, mesh.geometry)
        require(digest(model.to_dict()) == digest(state["model"]), "input-mismatch")
        if intent["op"] == "mesh":
            result, blob = evidence.mesh_record(mesh, folder)
        else:
            progress["phase"] = phase = "solving"
            def observe(kind, payload):
                if kind == "conv":
                    progress["iteration"] = int(payload[-1])
                    progress["equation"] = str(payload[1])[:80]

            runner = StudyRunner(model, model.studies()[0], str(folder), inst, mesh_cache=mesh,
                                 on_event=observe, lease_fds=fds)
            with transaction(root, False) as db:
                if jobs.get(db, run)["status"] == "stopping":
                    raise StudyCancelled()
            try:
                paths = runner.run()
                require(len(paths) == 1, "missing-output")
                solution = paths[0]
            except StudyNotConverged as exc:
                solution = exc.folder
            progress["phase"] = phase = "evaluating"
            result, blob = evidence.measure(solution, model, mesh, intent, folder)
        publish(root, run, attempt, result, blob)
    except StudyCancelled:
        with transaction(root) as db:
            jobs.status(db, run, "cancelled")
    except Exception as exc:
        reason = exc.code if isinstance(exc, Error) else type(exc).__name__
        failure = dict(phase=phase, code=reason)
        if isinstance(exc, StudyRunError) and exc.folder:
            meta = decode((Path(exc.folder)/"meta.json").read_bytes())
            failure.update(returncode=meta.get("returncode"), convergence=meta.get("status"))
        with transaction(root) as db:
            if jobs.get(db, run)["status"] not in jobs.ACTIVE:
                return
            db.execute("UPDATE jobs SET result=? WHERE run=?", (encode(failure), run))
            jobs.status(db, run, "failed", **failure)
    finally:
        done.set()
        monitor.join()


if __name__ == "__main__":
    # Only the supervised child and its serial solver inherit these Linux limits.
    import resource

    for limit, bound in ((resource.RLIMIT_CPU, 1800), (resource.RLIMIT_FSIZE, 128 * 1024**2),
                         (resource.RLIMIT_AS, 8 * 1024**3)):
        soft, hard = resource.getrlimit(limit)
        cap = min(x for x in (soft, hard, bound) if x != resource.RLIM_INFINITY)
        resource.setrlimit(limit, (cap, cap))
    perform(Path(sys.argv[1]), sys.argv[2], tuple(map(int, sys.argv[3:])))
