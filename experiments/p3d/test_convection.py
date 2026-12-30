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
        check_advection(Author(service), job, result, "x", .4, False)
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


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_section_heat(tmp_path, dimension):
    """Uniform plug, T=300+100y, with identical conductive rates at each end."""
    import numpy as np
    from studio.engineering.fields import solution_archive
    project = tmp_path/"heated"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for kind in (["ht", "spf"] if dimension == "2D" else ["spf", "ht"]):
            a.interface(kind)
        a.edit("configure-flow", formulation="stokes")
        a.insert("rectangle", w="5[mm]", h="40[mm]")
        a.prepare()
        build = a.shape["build"]
        a.assign("material", [1], rho="1000", mu=".01", Cp="1000", k="10")
        a.assign("spf.symmetry", [1])
        a.assign("spf.inlet", [2], U0=".001")
        a.assign("spf.outlet", [3], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=build, numbers=[4], variant="slip")
        a.assign("ht.temperature", [2], T0="300[K]")
        a.assign("ht.source", [1], Q0="1e5[W/m^3]")
        a.edit("assign", kind="ht.heatflux", build=build, numbers=[3],
               variant="general", fields=dict(q0="1000[W/m^2]"))
        a.size(".65[mm]")
        a.interface("stationary")
        a.interface("mp.nitf")
        with pytest.raises(Error, match="spatial-buoyancy-required"):
            a.edit("assign", kind="mp.nitf", build=build, variant="boussinesq", fields={"Tref": "300[K]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        ref = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(ref), source) as sol:
            y = sol.topo.nodes[:, 1]*sol.scale
            np.testing.assert_allclose(sol.arrays(0)["temperature"].flatten(), 300+100*y, rtol=0, atol=1e-5)
        ports = {row["boundary"]: row for row in result["elmer_balance"]["boundaries"]}
        gain = ports[3]["mixed_K"] - ports[2]["mixed_K"]
        area = .005 if dimension == "2D" else np.pi*.005**2
        check_advection(Author(service), job, result, "y", 1e5*area*.04, dimension == "2Daxi")
        assert gain == pytest.approx(4., abs=1e-5)
        assert 1e6*ports[3]["outward"]*gain == pytest.approx(1e5*area*.04, rel=5e-6)
        assert ports[4]["mixed_K"] is None

def check_advection(a, job, result, axis, power, revolved):
    expected = (("temperature_gradient", axis, 100.), ("advective_rate", "advective_rate", .1),
                ("heat_advection", "heat_advection", 1.e5))
    for field, quantity, value in expected:
        extrema = result["statistics"][field][quantity]
        print(field, extrema["minimum"], extrema["maximum"])
        for bound in ("minimum", "maximum"):
            assert extrema[bound] == pytest.approx(value, rel=5e-5)
    f = next(f for f in result["fields"] if f["name"] == "heat_advection")
    src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
               field=f["name"], name=f["name"], derived=True, mesh=f["mesh"], checksum=f["hash"])
    spec = dict(kind="integral", level="domain", entities=[], revolved=revolved, source=src)
    report = a.call("evaluate-analysis", spec=spec)
    assert report["integral_unit"] == ("W/m" if axis == "y" and not revolved else "W")
    assert report["integral"] == pytest.approx(power, rel=5e-6)
