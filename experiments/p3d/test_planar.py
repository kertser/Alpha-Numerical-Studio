"""Uniaxial patch under traction with exact lateral contraction and out-of-plane stress."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


@pytest.mark.parametrize("plane", ["strain", "stress"])
def test_patch(tmp_path, plane):
    project = tmp_path/"patch"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("solid")
        with pytest.raises(Error, match="unsupported-kinematics"):
            a.edit("configure-solid", kinematics="finite-deformation")
        if plane == "stress":
            a.edit("configure-solid", kinematics="plane-stress")
        a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="200[GPa]", nu=".25", rho="7850")
        edges = a.shape["entities"]["boundary"]
        def end(axis, fn):
            return fn(edges, key=lambda e: e["bounds"][axis]+e["bounds"][axis+3])["number"]
        left, bottom, right = end(0,min), end(1,min), end(0,max)
        build = a.shape["build"]
        with pytest.raises(Error, match="unsupported-variant"):
            a.edit("assign", kind="solid.disp", variant="z", numbers=[left], build=build, fields=dict(uz="1"))
        a.edit("assign", kind="solid.disp", variant="x", numbers=[left], build=build, fields=dict(ux="0"))
        assert "rotation" in str(a.science()["diagnostics"])
        a.edit("assign", kind="solid.disp", variant="y", numbers=[bottom], build=build, fields=dict(uy="0"))
        a.assign("solid.bload", [right], Fx="1[MPa]", Fy="0")
        a.size("3[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        print(plane, left, bottom, right, flush=True)
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        assert a.science()["kinematics"] == "plane-"+plane
        result = a.call("run", run=job["run"])["result"]
        stats = result["statistics"]
        print(plane, stats, flush=True)
        nu, strain = .25, 1e6/2e11
        blocked = plane == "strain"
        zz = 1e6*nu if blocked else 0
        assert stats["displacement"]["x"]["maximum"] == pytest.approx(.04*strain*(1-nu**2 if blocked else 1), rel=1e-6)
        assert stats["displacement"]["y"]["minimum"] == pytest.approx(-.01*strain*nu*(1+nu if blocked else 1), rel=1e-6)
        for key, expected in [("xx",1e6),("yy",0),("zz",zz),("xy",0)]:
            for which in ("minimum", "maximum"):
                assert stats["stress"][key][which] == pytest.approx(expected, abs=1)
        field = result["fields"][1]
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="stress", checksum=field["hash"])
        stress = a.call("nodal-statistics", **query)["statistics"]
        assert stress["von Mises stress"]["maximum"]["value"] == pytest.approx(np.sqrt(1e12-zz*1e6+zz**2), abs=1)
