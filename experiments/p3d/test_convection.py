"""Manufactured plug-flow energy balance with computed Stokes velocity."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service


def test_convection(tmp_path):
    project = tmp_path/"channel"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", mu="0.01", Cp="1000", k="10")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2,3,4,5], variant="slip")
        a.assign("ht.temperature", [1], T0="300[K]")
        # T = 300 + 100 x. Source balances advection. Conductive flux
        # enters the outlet and leaves the inlet at equal rates.
        a.assign("ht.source", [1], Q0="1e5[W/m^3]")
        a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=[6],
               variant="general", fields=dict(q0="1000[W/m^2]"))
        a.size("5[mm]")
        a.interface("stationary")
        assert "Nonisothermal" in str(a.science()["diagnostics"])
        a.interface("mp.nitf")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result["convergence"], result["values"], result["statistics"]["velocity"]["x"])
        assert result["convergence"] == "converged"
        for end in ("minimum", "maximum"):
            assert result["statistics"]["velocity"]["x"][end] == pytest.approx(.001, rel=1e-6)
        for key, expected in (("minimum", 300), ("maximum", 304), ("volume_mean", 302)):
            assert result["values"][key] == pytest.approx(expected, abs=1e-6)
