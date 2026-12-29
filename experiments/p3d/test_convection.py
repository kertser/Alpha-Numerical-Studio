"""Manufactured plug-flow energy balance with computed Stokes velocity."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from studio.engineering.contracts import Error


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
        with pytest.raises(Error, match="prescribed-heat-velocity"):
            a.assign("ht.fluid", [1], ux=".001", uy="0", uz="0")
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


def test_buoyancy(tmp_path):
    with Service.blank(tmp_path/"vertical") as service:
        a = Author(service)
        a.interface("ht")
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("mp.nitf")
        a.insert("block", w="10[mm]", d="10[mm]", h="40[mm]")
        a.prepare()
        a.interface("stationary")
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="boussinesq",
               fields={"Tref": "300[K]"})
        assert "alpha" in a.science()["required"]
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="forced", fields={})
        assert "alpha" not in a.science()["required"]
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="boussinesq",
               fields={"Tref": "300[K]"})
        gravity = a.assign("spf.gravity", [1], gx="0", gy="0", gz="-9.81[m/s^2]")
        assert "Remove explicit gravity" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=gravity)
        a.assign("material", [1], rho="1000", mu="0.01", Cp="1000", k="10", alpha="1e-4[1/K]")
        faces = a.shape["entities"]["boundary"]
        top, = [i["number"] for i in faces if abs(i["bounds"][2]-.04)<1e-9]
        bottom, = [i["number"] for i in faces if abs(i["bounds"][5])<1e-9]
        a.assign("ht.temperature", [bottom], T0="310[K]")
        a.assign("spf.inlet", [bottom], U0=".001")
        a.assign("spf.outlet", [top], p0="1[Pa]")
        sides = [i["number"] for i in faces if i["number"] not in (bottom, top)]
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=sides, variant="slip")
        a.size("5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        pressure = result["statistics"]["pressure"]["pressure"]
        print(result["convergence"], pressure, result["values"])
        assert result["convergence"] == "converged"
        for end in ("minimum", "maximum"):
            assert result["values"][end] == pytest.approx(310, abs=1e-6)
            assert result["statistics"]["velocity"]["z"][end] == pytest.approx(.001, rel=1e-6)
        assert pressure["maximum"] == pytest.approx(1, abs=1e-6)
        assert pressure["minimum"] == pytest.approx(1 - 1000*1e-4*10*9.80665*.04, abs=1e-6)
