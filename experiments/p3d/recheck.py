"""Recheck a supervised P3C benchmark after the original test process exits."""
import argparse
import json
from pathlib import Path

from experiments.p3b2.test_science import Author
from experiments.p3c.test_routes import verify_reopened
from studio.engineering.service import Service


def check(folder, kind):
    with Service(folder) as service:
        a = Author(service)
        jobs = a.science()["runs"]
        mesh, = [a.call("run", run=r["run"]) for r in jobs if r["op"] == "mesh"]
        solve, = [a.call("run", run=r["run"]) for r in jobs if r["op"] == "solve"]
        if solve["status"] != "completed":
            raise SystemExit(solve["status"])
    verify_reopened(folder, kind, mesh, solve)
    result = solve["result"]
    stats = result["statistics"]
    if kind == "solid":
        return dict(max_x_m=stats["displacement"]["x"]["maximum"],
                    min_xx_Pa=stats["stress"]["xx"]["minimum"])
    return dict(max_u_m_s=stats["velocity"]["x"]["maximum"],
                residence_s=result["trajectory"]["summary"]["residence_time"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("solid", "spf"))
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.project, args.kind)))
