"""Compare the original and current monitors during a deliberately blocked build."""
import json
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

from studio.engineering import jobs, worker
from studio.engineering.service import Service


def reproduce(root):
    faults = []
    observations = {"writer_seconds": 11, "thread_faults": faults}

    def capture(args):
        faults.append(args.exc_type.__name__)

    def dispatch(root, receipt, fds):
        run = receipt["run"]

        def blocked_build(*args, **kwargs):
            with service.tx() as db:
                before = jobs.get(db, run)["heartbeat"]
                time.sleep(observations["writer_seconds"])
            time.sleep(3)
            with service.tx(False) as db:
                observations["heartbeat_resumed"] = jobs.get(db, run)["heartbeat"] > before
            # No scientific output. End the probe with an explicit build failure.
            raise RuntimeError("end of probe")

        with patch.object(worker.meshing, "build_mesh", blocked_build), patch.object(threading, "excepthook", capture):
            worker.perform(root, run, fds)

    with Service.create(root) as service, patch.object(jobs, "dispatch", dispatch):
        address = dict(version=1, project=service.project)
        snapshot = service.execute(dict(address, op="snapshot"))
        study = next(n["node"] for n in snapshot["nodes"] if n["tag"] == "std1")
        receipt = service.execute(dict(address, op="mesh", key="probe", base=1, study=study))
        job = service.execute(dict(address, op="run", run=receipt["run"]))
        assert job["status"] == "failed" and job["failure"]["phase"] == "building"
    return observations


if __name__ == "__main__":
    print(json.dumps(reproduce(Path(sys.argv[1])), indent=2))
