"""Elmer ModelPDE controls for a dimensionless dependent variable."""
import math
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("time", [False, True])
def test_scalar(tmp_path, time):
    project = tmp_path/"scalar"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("pde")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("time" if time else "stationary")
        study = a.science()["study"]
        eq = dict(c="1e-3[m^2/s]", a="1[1/s]" if time else "0", f="0", da="1", bx="0", by="0", bz="0")
        with pytest.raises(Error, match="dimension"):
            a.assign("pde.cfeq", **dict(eq, c="1[m/s]"))
        a.assign("pde.cfeq", **eq)
        if time:
            a.assign("pde.init", u0="1")
            a.edit("configure-time", study=study, interval="0.1[s]", outputs=5, substeps=10, bdf="2")
        else:
            a.assign("pde.dir", [1], r="0")
            a.assign("pde.flux", [6], g="0.035[m/s]", q="0.01[m/s]")
        a.size("5[mm]")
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
            assert field["maximum"] == pytest.approx(1, abs=1e-7)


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
