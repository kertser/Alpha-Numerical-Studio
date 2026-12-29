"""Elmer ModelPDE controls for a dimensionless dependent variable."""
import math
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from studio.engineering.fields import solution_archive
from web.scene import Scene, render_data


@pytest.mark.parametrize("time", [False, True])
@pytest.mark.parametrize("dimension", ["3D", "2D", "2Daxi"])
def test_scalar(tmp_path, time, dimension):
    project = tmp_path/"scalar"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("pde")
        if dimension == "3D":
            a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        else:
            a.insert("rectangle", x="10[mm]", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("time" if time else "stationary")
        study = a.science()["study"]
        eq = dict(c="1e-3[m^2/s]", a="1[1/s]" if time else "0", f="0", da="1", bx="0", by="0", bz="0")
        if dimension != "3D":
            eq.pop("bz")
        with pytest.raises(Error, match="dimension"):
            a.assign("pde.cfeq", **dict(eq, c="1[m/s]"))
        a.assign("pde.cfeq", **eq)
        if time:
            a.assign("pde.init", u0="1")
            a.edit("configure-time", study=study, interval="0.1[s]", outputs=5, substeps=10, bdf="2")
        else:
            a.assign("pde.dir", [1], r="0")
            # Unit outer value. For the annulus, u = ln(r/a)/ln(b/a).
            flux = .01+.001/(.05*math.log(5)) if dimension == "2Daxi" else .035
            a.assign("pde.flux", [6 if dimension == "3D" else 4], g=f"{flux}[m/s]", q="0.01[m/s]")
        a.size("0.5[mm]" if dimension == "2Daxi" and not time else "5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result["convergence"], result["statistics"])
        assert result["source"]["quantity"]["unit"] == "1"
        assert result["fields"][0]["alias"] == "pde.u"
        if time:
            assert len(result["series"]) == 5
            for i, row in enumerate(result["series"], 1):
                packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i-1,
                                     revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))
                assert row["source"]["field_hash"].encode() in packet
                for end in ("minimum", "maximum"):
                    assert row["statistics"]["u"]["u"][end] == pytest.approx(math.exp(-i*.1), rel=3e-4)
        else:
            assert result["convergence"] == "converged"
            field = result["statistics"]["u"]["u"]
            assert field["minimum"] == pytest.approx(0, abs=1e-8)
            print(dimension, field["maximum"])
            assert field["maximum"] == pytest.approx(1, abs=1e-7)
            if dimension == "2Daxi":
                source = result["source"]
                addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
                with solution_archive(service.artifact(addr), source) as sol:
                    radius = sol.topo.nodes[:, 0]*sol.scale
                    profile = sol.arrays(0)["u"]
                    error = np.max(np.abs(profile-np.log(radius/.01)/np.log(5)))
                    print("radial error", error)
                    assert error < 1e-5


def test_poisson(tmp_path):
    # Extrude the legacy unit square through z with natural end caps.
    # Invariance in z preserves the original analytical maximum and 3% tolerance.
    with Service.blank(tmp_path/"poisson") as service:
        a = Author(service)
        a.interface("pde")
        a.insert("block", w="1[m]", d="1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("pde.cfeq", c="1[m^2/s]", a="0", f="1[1/s]", da="0", bx="0", by="0", bz="0")
        sides = [face["number"] for face in a.shape["entities"]["boundary"]
                 if face["bounds"][5] - face["bounds"][2] > .09]
        assert len(sides) == 4
        a.assign("pde.dir", sides, r="0")
        a.size("0.1[m]")
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        assert job["result"]["convergence"] == "converged"
        maximum = job["result"]["statistics"]["u"]["u"]["maximum"]
        print("Poisson maximum", maximum)
        assert maximum == pytest.approx(.0736713532, rel=.03)


@pytest.mark.parametrize("axial", [True, False])
def test_axisymmetric_source(tmp_path, axial):
    """Constant source balances axial transport or radial diffusion through r=0."""
    with Service.blank(tmp_path/"section") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("pde")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("pde.cfeq", c="1e-4[m^2/s]", a="0", f="1[1/s]" if axial else "4[1/s]",
                 da="0", bx="0", by="0.01[m/s]" if axial else "0")
        if axial:
            for value in (0, 1):
                edge, = [b["number"] for b in a.shape["entities"]["boundary"]
                         if max(abs(b["bounds"][j]-.01*value) for j in (1, 4)) < 1e-10]
                a.assign("pde.dir", [edge], r=str(value))
        else:
            a.assign("pde.dir", [4], r="0")
        a.size("0.5[mm]")
        info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            r, z = (sol.topo.nodes*sol.scale/.01).T[:2]
            expected = z if axial else 1-r*r
            error = np.max(np.abs(sol.arrays(0)["u"]-expected))
            print("source error", error)
            assert error < 1e-6
