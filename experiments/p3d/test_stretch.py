"""Single-step 3D counterpart to tests/test_gossamer_structures.py."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_stretch(tmp_path):
    project = tmp_path/"stretch"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], E="1[MPa]", nu="0", rho="1000")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="115500[Pa]", Fy="0", Fz="0")
        a.size("4[mm]")
        a.edit("configure-solid", kinematics="finite-deformation")
        with pytest.raises(Error, match="stationary-required"):
            a.interface("eigen")
        a.interface("stationary")
    with Service(project) as service:
        a = Author(service)
        assert a.science()["kinematics"] == "finite-deformation"
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])
        # P = E/2 * lambda * (lambda^2 - 1), lambda = 1.1
        for theory, extension in (("finite-deformation", .1), ("small-strain", .1155)):
            if theory == "small-strain":
                a.edit("configure-solid", kinematics=theory)
            job = run_job(a, "compute", study=a.science()["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged"
            displacement = result["statistics"]["displacement"]["x"]["maximum"]
            print(theory, displacement, result["convergence"], flush=True)
            assert displacement/.04 == pytest.approx(extension, rel=1e-6, abs=1e-9)
            saved = a.call("run", run=job["run"])["result"]
            for field, value in (("small_strain", extension), ("green_strain", extension + extension**2/2)):
                for bound in ("minimum", "maximum"):
                    assert saved["statistics"][field]["xx"][bound] == pytest.approx(value, abs=2e-6)
