"""Read the disposable browser heat case after qualify-workflow-history."""
from pathlib import Path
import json
import sys

import numpy as np

from experiments.p3b2.test_science import Author
from studio.core.results import Solution
from studio.engineering import domain, jobs, native
from studio.engineering.contracts import digest
from studio.engineering.service import Service
from studio.engineering.storage import load


def verify(root):
    with Service(root) as service:
        a = Author(service)
        rows = a.science()["runs"]
        run, = [r for r in rows if r["op"] == "solve" and r["status"] == "completed"]
        stopped, = [r for r in rows if r["op"] == "solve" and r["status"] == "cancelled"]
        record = a.call("run", run=run["run"])
        assert record["historical"] and run["rev"] == 15 and a.base == 18
        assert a.call("run", run=stopped["run"])["stop_requested"]
        intent = record["intent"]
        assert jobs.implementation() == intent["implementation"]
        with service.tx(False) as db:
            _, state = load(db, run["rev"])
        assert digest(state) == intent["input_hash"]
        model = domain.model_at(state)
        mesh = native.build(root, model, state, intent)
        sol = Solution(str(root/record["attempt"]/"std1"/"sol_0_0"))
        np.testing.assert_array_equal(mesh.nodes, sol.topo.nodes)
        x = sol.topo.nodes[:, 0]*sol.scale
        err = float(abs(sol.evaluate("T", 0)-(310-200*x)).max())
        power = []
        for end, normal in [(0, -1), (.1, 1)]:
            ids = [i for i, blocks in sol.topo.bnd.items() if np.allclose(x[blocks[0][1]], end)]
            assert len(ids) == 1
            power.append(float(normal*sol.integrate("ht.tfluxx", 0, "boundary", ids)))
        assert err < 1e-5 and abs(power[0]+.4) < 1e-5 and abs(power[1]-.4) < 1e-5 and abs(sum(power)) < 1e-5
        return dict(max_error_K=err, outward_W=power, net_W=sum(power), result=record["result"]["values"],
                    implementation=intent["implementation"], source=record["result"]["source"],
                    mesh=record["result"]["mesh"], stop=stopped["status"], historical=record["historical"])


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2))
