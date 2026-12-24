"""Run the complete six-width protocol through the manual API on a new local workspace."""
import json
import sys
import time
from pathlib import Path

from studio.engineering import evidence
from studio.engineering.service import Service
from studio.engineering.storage import ACTIVE


def qualify(root):
    with Service.create(root) as service:
        def call(op, **kw):
            return service.execute(dict(version=1, project=service.project, op=op, **kw))
        nodes = {n["tag"]: n["node"] for n in call("snapshot")["nodes"]}
        rows = []
        for w in evidence.WIDTHS:
            base = call("snapshot")["revision"]
            changes = [dict(op="set", node=nodes["param"], field="wbb", expression=f"{w}[mm]")]
            plan = call("preview", base=base, changes=changes)
            edit = call("commit", base=base, changes=changes, key=f"edit-{w}", plan=plan["plan"])
            job = dict(base=edit["revision"], key=f"solve-{w}", study=nodes["std1"])
            receipt = call("solve", **job)
            assert receipt == call("solve", **job)
            run = receipt["run"]
            while (state := call("run", run=run))["status"] in ACTIVE:
                time.sleep(1)
            if state["status"] != "completed":
                raise RuntimeError(state)
            row = call("evidence", run=run)
            print(row["values"], flush=True)
            (root / f"{w}.json").write_text(json.dumps(row, indent=2))
            rows.append(row)
        result = evidence.series(rows)
        (root / "series.json").write_text(json.dumps(result, indent=2))
        assert result["passed"]


if __name__ == "__main__":
    qualify(Path(sys.argv[1]))
