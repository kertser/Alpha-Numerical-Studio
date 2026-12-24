"""Local command latency. Use a new folder on the filesystem under test."""
import json
import math
import os
import platform
import resource
import sqlite3
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

from studio.engineering.jobs import implementation
from studio.engineering.service import Service


def measure(root, count=100):
    times = {}
    initial_load = os.getloadavg()

    def timed(name, action, *args):
        start = time.perf_counter()
        value = action(*args)
        times.setdefault(name, []).append(1000*(time.perf_counter()-start))
        return value

    class TimedConnection(sqlite3.Connection):
        def commit(self):
            # Measure the actual SQLite commit inside the service command,
            # including WAL sync and any automatic checkpoint.
            return timed("sqlite_commit", super().commit)

    connect = sqlite3.connect

    def instrument(*args, **kwargs):
        return connect(*args, factory=TimedConnection, **kwargs)

    with timed("create", Service.create, root) as service:
        def call(name, op, **kwargs):
            return timed(name, service.execute, dict(version=1, op=op, project=service.project, **kwargs))

        initial = call("first_snapshot", "snapshot")
        nodes = {n["tag"]: n["node"] for n in initial["nodes"]}
        call("first_geometry", "geometry", base=1)
        for idx in range(count):
            base = call("snapshot", "snapshot")["revision"]
            call("describe", "describe", node=nodes["hf1"], base=base)
            changes = [dict(op="set", node=nodes["param"], field="Vtot", expression=f"{20+idx%2}[mV]")]
            plan = call("preview", "preview", base=base, changes=changes)
            with patch("sqlite3.connect", instrument):
                call("commit", "commit", base=base, changes=changes, plan=plan["plan"], key=str(idx))
        timed("export", service.export_copy, root.with_suffix(".esm"), base+1)
    with timed("reopen", Service, root):
        pass
    with timed("import", Service.import_copy, root.with_suffix(".copy"), root.with_suffix(".esm").read_bytes()):
        pass
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    assert len(times["sqlite_commit"]) == count
    times["outside_sqlite_commit"] = [a-b for a, b in zip(times["commit"], times["sqlite_commit"])]
    return dict(load_average_start=initial_load, load_average_end=os.getloadavg(),
                sqlite=sqlite3.sqlite_version, platform=platform.platform(), cpu=cpu, implementation=implementation(),
                peak_host_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                measurements_ms={k: dict(n=len(v), samples=v, p50=statistics.median(v),
                                        p95=sorted(v)[math.ceil(.95*len(v))-1])
                                 for k, v in times.items()})


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
