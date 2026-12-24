"""Reopen a completed qualify.py workspace and check every native artifact and report source."""
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from studio.engineering import evidence, jobs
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
                                 implementation=job["intent"]["implementation"], returncode=row["returncode"],
                                 elapsed=row["elapsed"], verification=row["verification"], checks=row["checks"],
                                 historical=job["historical"], profile=job["intent"]["profile"],
                                 convergence=status, observed=criteria["observed"], bytes=len(blob)))
    series = evidence.series(rows)
    assert series["passed"] and series == json.loads((root/"series.json").read_text())
    return dict(series=series, replayed=replayed)


def compare(record):
    """Report observed differences only. Acceptance remains protocol 1."""
    baseline = json.loads((Path(__file__).parent/"evidence"/"parity.json").read_bytes())
    assert baseline["baseline"] == "6bfee7077798c8bd88870ec5278156f366c0be72"
    runtime = jobs.implementation()
    differences = []
    for row, native in zip(record["replayed"], baseline["native"], strict=True):
        assert row["implementation"] == runtime
        assert row["values"]["width_mm"] == native["width_mm"]
        assert row["mesh"]["nodes"] == native["nodes"]
        delta = {k: row["values"][k]-native[k] for k in ("minimum", "maximum", "volume_mean", "nodal_mean")}
        differences.append(dict(width_mm=native["width_mm"], service_minus_native_K=delta))
    return dict(record, baseline=baseline["baseline"], comparisons=differences)


if __name__ == "__main__":
    record = replay(Path(sys.argv[1]))
    if sys.argv[2:] == ["--compare"]:
        record = compare(record)
    print(json.dumps(record, indent=2))
