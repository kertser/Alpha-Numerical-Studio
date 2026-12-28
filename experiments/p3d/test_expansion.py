"""Hydrostatic thermal stress with all outer surfaces restrained."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_expansion(tmp_path):
    project = tmp_path/"heated"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("ht")
        a.interface("solid")
        a.insert("block", w="20[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        with pytest.raises(Error, match="stationary-required"):
            a.interface("time")
        a.interface("stationary")
        # A rigid 1 µm offset retains zero strain and gives the relative solver
        # convergence test a nonzero displacement norm.
        a.edit("assign", build=a.shape["build"], kind="solid.disp", variant="xyz",
               numbers=list(range(1, 7)), fields=dict(ux="1e-6[m]", uy="0", uz="0"))
        a.assign("ht.temperature", [1], T0="313.15[K]")
        material = dict(E="200[GPa]", nu="0.25", rho="7850", k="50", Cp="480")
        node = a.assign("material", [1], **material)
        problems = str(a.science()["diagnostics"])
        assert "alpha" in problems and "Thermal Expansion" in problems
        a.assign("material", [1], node=node, alpha="1e-5[1/K]", **material)
        a.interface("mp.te")
        with pytest.raises(Error, match="dimension"):
            a.assign("mp.te", Tref="1[Pa]")
        a.assign("mp.te", Tref="303.15[K]")
        a.size("16[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged", result["criteria"]
        stats = result["statistics"]
        expected = -200e9*1e-5*10/(1-2*.25)
        print(stats["stress"])
        for end in ("minimum", "maximum"):
            assert stats["displacement"]["x"][end] == pytest.approx(1e-6, rel=1e-6)
            for axis in ("xx", "yy", "zz"):
                assert stats["stress"][axis][end] == pytest.approx(expected, rel=1e-6)
            for shear in ("xy", "yz", "xz"):
                assert stats["stress"][shear][end] == pytest.approx(0, abs=.1)
