"""Reopen a completed qualify.py workspace and check every native artifact and report source."""
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from studio.engineering import evidence
from studio.engineering.contracts import digest
from studio.engineering.service import Service


def replay(root):
    rows = []
    replayed = []
    with Service(root) as service:
        for width in evidence.WIDTHS:
            row = json.loads((root/f"{width}.json").read_text())
            ref = row["source"]
            address = dict(version=1, project=service.project, run=ref["run"])
            job = service.execute(dict(address, op="run"))
            assert job["result"] == row and job["historical"] == (width != evidence.WIDTHS[-1])
            snapshot = service.execute(dict(version=1, project=service.project, op="revision", revision=ref["revision"]))
            assert snapshot["model_hash"] == ref["input_hash"]
            blob = service.artifact(dict(address, artifact=ref["artifact"]))
            with ZipFile(io.BytesIO(blob)) as archive:
                meta = json.loads(archive.read("work/std1/sol_0_0/meta.json"))
                log = archive.read("work/std1/sol_0_0/solver.log").decode()
                mesh = archive.read("work/std1/sol_0_0/mesh.npz")
                assert digest(mesh) == ref["mesh_hash"]
            status, criteria = evidence.convergence(meta, log)
            assert status == row["convergence"] == "converged"
            assert row["block"]["source"] == ref and row["block"]["data"] == [row["values"]]
            rows.append(row)
            replayed.append(dict(source=ref, mesh=row["mesh"], values=row["values"], conditions=row["conditions"],
                                 elapsed=row["elapsed"], verification=row["verification"], checks=row["checks"],
                                 historical=job["historical"], profile=job["intent"]["profile"],
                                 convergence=status, observed=criteria["observed"], bytes=len(blob)))
    series = evidence.series(rows)
    assert series["passed"] and series == json.loads((root/"series.json").read_text())
    return dict(series=series, replayed=replayed)


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2))
