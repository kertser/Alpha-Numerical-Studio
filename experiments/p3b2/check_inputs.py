"""Independent pre-solve evidence only. Does not substitute for qualify.py."""
import json
from pathlib import Path
import sys

import numpy as np

from experiments.p3b1.test_cad import busbar, compare
from studio.core import builder, meshing, sif, tutorial_busbar
from studio.engineering import domain, evidence, jobs, native
from studio.engineering.contracts import digest
from studio.engineering.service import Service
from studio.engineering.storage import load

from .qualify import normalized, resize
from .test_science import Author, run_job


def deck(model, mesh):
    study, = model.studies()
    step, = builder.study_steps(study)
    return normalized(sif.build_sif(model, study, step, mesh.geometry, len(mesh.nodes), save_restart=True).text)


def inspect(a, width=None):
    info = a.science()
    assert info["ready"] and not info["diagnostics"]
    row = run_job(a, "generate-mesh", component=info["component"])
    with a.s.tx(False) as db:
        revision, state = load(db)
        assert revision == row["revision"]
        model = domain.model_at(state)
        intent = dict(row["intent"], op="solve", mesh_run=row["run"], mesh_artifact=row["result"]["artifact"])
    mesh = native.build(a.s.root, model, state, intent)
    actual = deck(model, mesh)
    if width:
        oracle = tutorial_busbar.build_model()
        oracle.by_tag("param").props["table"][3]["expr"] = f"{width}[mm]"
        geo, contacts = domain.geometry_at(width*.001)
        tutorial_busbar.setup_physics(oracle, geo, contacts)
        for level in ("domain", "boundary", "edge", "point"):
            assert [e["signature"] for e in a.shape["entities"][level]] == [
                geo.signature(level, i) for i in geo.numbers[level]]
        expected = meshing.build_mesh(oracle)
        assert actual == deck(oracle, expected)
        np.testing.assert_array_equal(mesh.nodes, expected.nodes)
        for field in ("bulk", "bnd"):
            one, two = getattr(mesh, field), getattr(expected, field)
            assert one.keys() == two.keys()
            for k in one:
                assert len(one[k]) == len(two[k]) == 1 and one[k][0][0] == two[k][0][0]
                np.testing.assert_array_equal(one[k][0][1], two[k][0][1])
    return dict(revision=revision, run=row["run"], mesh=row["result"]["asset"],
                deck=digest(actual), minimum_quality=row["result"]["worst"][0]["quality"],
                assignments=[dict(kind=r["kind"], numbers=r["selection"]["entities"], source=r["source"])
                             for r in info["rows"] if r.get("assignment")])


def record(root, case):
    rows = []
    with Service.blank(root/case) as service:
        a = Author(service)
        if case == "heat":
            a.heat()
            for h in (10, 5, 2.5):
                if rows:
                    a.size(f"{h}[mm]")
                rows.append(dict(h_mm=h, **inspect(a)))
                print(case, h, flush=True)
            assert all(x["mesh"]["elements"] < y["mesh"]["elements"] for x, y in zip(rows, rows[1:]))
        else:
            a.shape = busbar(a)
            compare(a, a.shape)
            a.edit("wizard", physics="joule", stationary=True, build=a.shape["build"])
            refs = [None]*5
            for width in evidence.WIDTHS:
                if rows:
                    resize(a, width)
                geo, (left, right, top) = domain.geometry_at(width*.001)
                walls = [i for i in geo.exterior_boundaries() if i not in (left, right, top)]
                bar = max(a.shape["entities"]["domain"], key=lambda item:item["measure"])["number"]
                bolts = [i for i in geo.numbers["domain"] if i != bar]
                refs = [a.assign("material", [bar], refs[0], "Copper"),
                        a.assign("material", bolts, refs[1], "Titanium beta-21S"),
                        a.assign("ec.pot", [top], refs[2], V0="Vtot"),
                        a.assign("ec.ground", [left, right], refs[3]),
                        a.assign("ht.heatflux", walls, refs[4], h="htc", Text="293.15")]
                if not rows:
                    a.assign("mesh.size", hmax="mh", hmin="mh-mh/3", hcurve="0.2")
                rows.append(dict(width_mm=width, **inspect(a, width)))
                print(case, width, flush=True)
    with Service(root/case) as service:
        for item in rows:
            job = Author(service).call("run", run=item["run"])
            assert job["result"]["asset"] == item["mesh"] and job["historical"] == (item != rows[-1])
    result = dict(protocol="pre-solve only", implementation=jobs.implementation(), rows=rows)
    (root/(case+"-inputs.json")).write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    base = Path(sys.argv[1])
    base.mkdir(mode=0o700)
    for name in ("heat", "coupled"):
        record(base, name)
