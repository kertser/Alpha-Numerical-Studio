"""Elmer Stokes checks against the legacy hydrostatic and flow-rate controls."""
import pytest

from experiments.p3b2.test_science import Author
from experiments.p3d.test_features import solve
from experiments.p3b2.test_science import run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def column(a):
    a.interface("spf")
    a.edit("configure-flow", formulation="stokes")
    a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
    a.prepare()
    a.assign("material", [1], rho="1000", mu="0.01")
    a.interface("stationary")
    a.size("4[mm]")
    a.assign("spf.outlet", [6], p0="1[Pa]")


def test_hydrostatic(tmp_path):
    with Service.blank(tmp_path/"hydrostatic") as service:
        a = Author(service)
        column(a)
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        for kind, fields in (("spf.gravity",dict(gx="-9.81[m/s^2]", gy="0", gz="0")),
                             ("spf.vf",dict(Fx="-9810[N/m^3]", Fy="0", Fz="0"))):
            node = a.assign(kind, [1], **fields)
            result = solve(a, mesh)
            pressure = result["statistics"]["pressure"]["pressure"]
            delta = pressure["maximum"]-pressure["minimum"]
            print(kind, delta, flush=True)
            assert delta == pytest.approx(1000*9.81*.04, rel=.02)
            assert "NS Convect" in result["deck"]
            a.edit("remove-input", node=node)


def test_inlets(tmp_path):
    folder = tmp_path/"rates"
    with Service.blank(folder) as service:
        a = Author(service)
        column(a)
        default = next(r for r in a.science()["rows"] if r["kind"] == "spf.wall")
        with pytest.raises(Error, match="protected-node"):
            a.edit("remove-input", node=default["node"])
        with pytest.raises(Error, match="selection-locked"):
            a.assign("spf.wall", [2], node=default["node"])
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2,3], variant="slip")
        a.assign("spf.symmetry", [4,5])
        with pytest.raises(Error, match="dimension"):
            a.edit("assign", kind="spf.inlet", build=a.shape["build"], numbers=[1], variant="mass_rate",
                   fields={"mass_rate":"0.1[m^3/s]"})
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        inlet = None
        for key, value in (("mass_rate", "0.0001[kg/s]"), ("volume_rate", "1e-7[m^3/s]")):
            inlet = a.edit("assign", kind="spf.inlet", build=a.shape["build"], numbers=[1],
                           variant=key, fields={key:value}, node=inlet)
            result = solve(a, mesh)
            speed = result["statistics"]["velocity"]["x"]
            print(key, speed, flush=True)
            for extreme in ("maximum", "minimum"):
                assert speed[extreme] == pytest.approx(1e-3, rel=1e-5)
                for key in ("vorticity", "velocity_divergence", "strain_rate", "rotation_q"):
                    for values in result["statistics"][key].values():
                        assert abs(values[extreme]) < 1e-6
    with Service(folder) as service:
        info = Author(service).science()
        assert info["flow"] == "stokes"
        assert next(r for r in info["rows"] if r["node"] == inlet)["variant"] == "volume_rate"


@pytest.mark.parametrize("pressure", [-2., 3.])
def test_equal_pressures(tmp_path, pressure):
    with Service.blank(tmp_path/"reference") as service:
        a = Author(service)
        column(a)
        outlet = next(r for r in a.science()["rows"] if r["kind"] == "spf.outlet")
        p = f"{pressure}[Pa]"
        a.assign("spf.outlet", [6], node=outlet["node"], p0=p)
        a.edit("assign", kind="spf.inlet", variant="pressure", fields={"p0": p},
               numbers=[1], build=a.shape["build"])
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])
        stats = solve(a, mesh["run"])["statistics"]
        for key in ("minimum", "maximum"):
            assert stats["pressure"]["pressure"][key] == pytest.approx(pressure, abs=1e-7)
            for axis in "xyz":
                assert stats["velocity"][axis][key] == pytest.approx(0, abs=1e-9)


def test_planar_turbulence(tmp_path):
    path = tmp_path/"channel"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.edit("configure-flow", formulation="k_epsilon")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        size = a.assign("mesh.size", hmax="1.2[mm]", hmin="0.3[mm]", hcurve=".3")
        edges = a.shape["entities"]["boundary"]
        left, right = [fn(edges, key=lambda e: e["bounds"][0]+e["bounds"][3])["number"] for fn in (min, max)]
        walls = sorted({1,2,3,4}-{left,right})
        print("edges",left, right, walls, flush=True)
        a.assign("spf.inlet", [left], U0="10[m/s]", turb_I="0.05", turb_L="5[mm]")
        a.assign("spf.outlet", [right], p0="0[Pa]")
        assert "wall distance" in str(a.science()["diagnostics"])
        with pytest.raises(Error, match="nonpositive"):
            a.assign("spf.wall", walls, delta_w="0[m]")
        a.assign("spf.wall", walls, delta_w="0.2[mm]")
        k = 1.5*(10*.05)**2
        ep = .09**.75*k**1.5/.005
        a.assign("spf.init", ux="0", uy="0", p0="0", k0=f"{k}[m^2/s^2]", ep0=f"{ep}[m^2/s^3]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        from studio.engineering.fields import solution_archive
        from tests.test_turbulent_flow import _log_law_error
        errors = []
        for hmax in ("1.2[mm]", "0.6[mm]"):
            if errors:
                a.assign("mesh.size", node=size, hmax=hmax, hmin="0.3[mm]", hcurve=".3")
            mesh = run_job(a, "generate-mesh", component=view["component"])
            assert mesh["result"]["asset"]["order"] == 1
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged" and "KESolver" in result["deck"]
            for name in ("kinetic_energy", "dissipation_rate"):
                assert result["statistics"][name][name]["maximum"] > 0
            assert result["statistics"]["velocity"]["x"]["maximum"] > 0
            source = result["source"]
            addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(addr), source) as sol:
                water = view["materials"]["Water, liquid"]
                err, count = _log_law_error(sol, .01, .1, float(water["rho"]), float(water["mu"]))
                print(hmax, err, count, flush=True)
                errors.append(err)
        assert errors[1] < .15 and errors[1] < errors[0]
    with Service(path) as service:
        assert Author(service).science()["flow"] == "k_epsilon"


def test_planar_poiseuille(tmp_path):
    import numpy as np
    from studio.engineering.fields import solution_archive
    with Service.blank(tmp_path/"poiseuille") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        a.assign("mesh.size", hmax=".5[mm]", hmin=".01[mm]", hcurve=".3")
        a.assign("spf.inlet", [1], U0="1[mm/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert "kinetic_energy" not in result["statistics"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            xy = sol.topo.nodes
            ux = sol.arrays(0)["velocity"][:, 0]

            def profile(x):
                ids = np.where(np.isclose(xy[:, 0], x, atol=1e-9))[0]
                ids = ids[np.argsort(xy[ids, 1])]
                return np.trapezoid(ux[ids], xy[ids, 1]), ux[ids].max()

            inlet, _ = profile(0)
            outlet, peak = profile(.1)
            print("Poiseuille", peak, 1.5*inlet/.01, outlet/inlet, flush=True)
            assert peak == pytest.approx(1.5*inlet/.01, rel=.01)
            assert outlet/inlet == pytest.approx(1, abs=.01)
        record = next(f for f in result["fields"] if f["name"] == "velocity")
        address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                       field="velocity", name="x", derived=False, checksum=record["hash"],
                       mesh=record["mesh"])
        radius = .003
        arc = dict(plane="xy", radius_m=radius, start_deg=0, stop_deg=360, tangential=True)
        query = dict(kind="profile", source=address, start_m=[.05, .006, 0], arc=arc, count=129)
        profile = a.call("evaluate-analysis", spec=query)["primary"]
        # Poiseuille u_x=Umax*(1-((y-.005)/.005)^2). Stokes' theorem
        # integrates -du_x/dy over the displaced disk.
        developed_peak = 1.5 * inlet / .01
        gamma = np.pi * radius**2 * (2*developed_peak*.001/.005**2)
        assert profile["line_statistics"]["integral"] == pytest.approx(gamma, rel=.02)
        assert profile["samples"][32]["value"] == pytest.approx(-.36*developed_peak, rel=.03)
        assert profile["samples"][96]["value"] == pytest.approx(.84*developed_peak, rel=.03)
        clipped = a.call("evaluate-analysis", spec=dict(query, arc=dict(arc, radius_m=.005)))["primary"]
        assert any(row["value"] is None for row in clipped["samples"])
        assert any(row["value"] is not None for row in clipped["samples"])
        assert "line_statistics" not in clipped
        with pytest.raises(Error, match="analysis-tangential-source"):
            a.call("evaluate-analysis", spec=dict(query, arc=dict(arc, plane="yz")))


def test_flow_switch_requires_review(tmp_path):
    with Service.blank(tmp_path/"switch") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.assign("spf.init", ux="0", uy="0", p0="0")
        inlet = a.assign("spf.inlet", [1], U0="1[m/s]")
        wall = a.assign("spf.wall", [2,3])
        a.edit("configure-flow", formulation="k_epsilon")
        diagnostics = str(a.science()["diagnostics"])
        assert "initial k" in diagnostics and diagnostics.count("Set turbulence inputs") == 2
        with pytest.raises(Error, match="unsupported-planar-interface"):
            a.interface("time")
        a.assign("spf.inlet", [1], node=inlet, U0="1[m/s]", turb_I=".05", turb_L="1[mm]")
        a.assign("spf.wall", [2,3], node=wall, delta_w="0.1[mm]")
        a.assign("spf.init", ux="0", uy="0", p0="0", k0=".01", ep0=".01")
        diagnostics = str(a.science()["diagnostics"])
        assert "initial k" not in diagnostics and "Set turbulence inputs" not in diagnostics
        a.edit("configure-flow", formulation="stokes")
        assert not any("delta_w" in r["fields"] for r in a.science()["rows"])
    with Service.blank(tmp_path/"unsupported") as service:
        a = Author(service)
        a.interface("spf")
        with pytest.raises(Error, match="planar-component-required"):
            a.edit("configure-flow", formulation="k_epsilon")


def test_open_boundary(tmp_path):
    """Zero traction must replace the default wall, with no pressure offset."""
    path = tmp_path/"open"
    with Service.blank(path) as service:
        a = Author(service)
        column(a)
        outlet = next(r for r in a.science()["rows"] if r["kind"] == "spf.outlet")
        a.edit("remove-input", node=outlet["node"])
        a.assign("spf.open", [6])
        a.assign("spf.symmetry", [2, 3, 4, 5])
        a.edit("assign", kind="spf.inlet", variant="volume_rate", numbers=[1],
               fields={"volume_rate":"1e-7[m^3/s]"}, build=a.shape["build"])
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        data = result["statistics"]
        print(data["velocity"]["x"], data["pressure"]["pressure"])
        for key in ("minimum", "maximum"):
            assert data["velocity"]["x"][key] == pytest.approx(1e-3, rel=1e-5)
            assert abs(data["pressure"]["pressure"][key]) < 1e-6
