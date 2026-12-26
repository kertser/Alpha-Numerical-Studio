"""Measure durable cancellation across owner disconnect without killing a process by PID."""
import json
from pathlib import Path
import sys
import time

from studio.engineering import jobs
from studio.engineering.contracts import uid
from studio.engineering.service import Service

from .test_science import Author


def measure(path):
    with Service.blank(path) as service:
        a = Author(service)
        a.block()
        a.size("1[mm]")
        request = dict(base=a.base, component=a.ids["comp1"], key=uid())
        start = time.monotonic()
        receipt = a.call("generate-mesh", **request)
        submitted = time.monotonic()
        assert a.call("generate-mesh", **request) == receipt
        run = receipt["run"]
    with Service(path) as service:
        a = Author(service)
        resumed = time.monotonic()
        timeline = []
        stopped = None
        while time.monotonic()-start < 90:
            job = a.call("run", run=run)
            status = job["status"]
            if not timeline or timeline[-1]["status"] != status:
                timeline.append(dict(status=status, after_s=time.monotonic()-start))
            if status == "running" and stopped is None:
                stopped = time.monotonic()
                a.call("stop", run=run, key=uid())
            if status not in jobs.ACTIVE:
                break
            time.sleep(.1)
        assert stopped is not None and status == "cancelled" and job["stop_requested"], timeline
        assert "result" not in job and not a.science()["mesh"]
        return dict(receipt_s=submitted-start, reconnect_s=resumed-submitted, stop_s=time.monotonic()-stopped,
                    poll_interval_s=.1, timeline=timeline, published=False)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    result = measure(path)
    (path/"monitor.json").write_text(json.dumps(result, indent=2)+"\n")
