"""Parallel plates on opposite faces with insulating sides."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("kind", ["es", "ec"])
def test_potential(tmp_path, kind):
    path = tmp_path/kind
    with Service.blank(path) as service:
        a = Author(service)
        a.interface(kind)
        with pytest.raises(Error, match="unsupported-combination"):
            a.interface("ec" if kind == "es" else "es")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("3[mm]")
        props = dict(epsr="4") if kind == "es" else dict(sigma="2[S/m]")
        assert a.science()["required"] == list(props)
        a.assign("material", [1], **props)
        a.assign(kind+".ground", [1])
        a.assign(kind+".terminal" if kind == "es" else kind+".pot", [6], V0="1[V]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        field, = result["fields"]
        assert field["unit"] == "V" and field["name"] == ("terminal_potential" if kind == "es" else "potential")
        addr = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"])
        render_data(service, Scene(version=1, project=service.project, op="scene", **addr))
        from studio.engineering.fields import solution_archive
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            import pyvista as pv
            voltage = pv.read(sol.frames[0].file).point_data[
                "potential ConstraintMode1" if kind == "es" else "potential"]
            error = abs(voltage-sol.topo.nodes[:,0]*sol.scale/.04).max()
            print(kind, "max voltage error", error, "C", result.get("capacitance_F"), flush=True)
            assert np.isfinite(voltage).all() and error < 1e-6
        if kind == "es":
            assert result["capacitance_F"] == pytest.approx(8.8541878128e-12*4*1e-4/.04, rel=1e-5, abs=0)


@pytest.mark.parametrize("kind", ["es", "ec"])
@pytest.mark.parametrize("mapped", [False, True])
def test_coaxial(tmp_path, kind, mapped):
    from studio.engineering.fields import solution_archive
    import pyvista as pv
    path = tmp_path/kind
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        with pytest.raises(Error, match="unsupported-axisymmetric-interface"):
            a.interface("solid")
        a.interface(kind)
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        if mapped:
            square_grid(a)
        else:
            a.size("0.5[mm]")
        a.assign("material", [1], **(dict(epsr="4") if kind == "es" else dict(sigma="2[S/m]")))
        a.assign(kind+".ground", [1])
        a.assign("es.terminal" if kind == "es" else "ec.pot", [4], V0="1[V]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            v = pv.read(sol.frames[0].file).point_data["potential ConstraintMode1" if kind == "es" else "potential"]
            err = abs(v-np.log(sol.topo.nodes[:,0]*sol.scale/.01)/np.log(2)).max()
            expected = 2*np.pi*8.8541878128e-12*4*.01/np.log(2)
            print(kind, err, result.get("capacitance_F"), expected)
            assert sol.meta["axi"] and err < 1e-5
            if kind == "es":
                assert result["capacitance_F_per_rad"] == sol.capacitance_matrix[0, 0]
                assert result["capacitance_F"] == pytest.approx(expected, rel=1e-5, abs=0)


def test_negative_radius(tmp_path):
    with Service.blank(tmp_path/"invalid") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("ec")
        a.insert("rectangle", x="-1[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        assert "Radius cannot be negative" in str(a.science()["diagnostics"])


def square_grid(a):
    a.assign("mesh.mapped")
    a.assign("mesh.distribution", [1, 2, 3, 4], n="20", ratio="1")


@pytest.mark.parametrize("dimension,mapped", [("2D", False), ("2Daxi", False), ("3D", False),
                                              ("2D", True), ("2Daxi", True)])
def test_joule_profile(tmp_path, dimension, mapped):
    """For constant sigma and k, T-T0 = sigma V(1-V)/(2k) between 0 and 1 V."""
    from studio.engineering.fields import solution_archive
    path = tmp_path/"heater"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for kind in (("ec", "ht") if dimension == "2Daxi" else ("ht", "ec")):
            a.interface(kind)
        end = 6 if dimension == "3D" else 4
        if dimension == "3D":
            a.insert("block", x="10[mm]", w="10[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("mp.jh")
        a.interface("stationary")
        if mapped:
            square_grid(a)
        else:
            a.size("2.5[mm]" if dimension == "3D" else "0.5[mm]")
        a.assign("material", [1], k="1[W/(m*K)]", Cp="1000[J/(kg*K)]", rho="1000[kg/m^3]", sigma="80[S/m]")
        a.assign("ec.ground", [1])
        a.assign("ec.pot", [end], V0="1[V]")
        a.assign("ht.temperature", [1, end], T0="300[K]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale/.01
            v = np.log(x)/np.log(2) if dimension == "2Daxi" else x-1
            dv = abs(v-sol.arrays(0)["potential"]).max()
            dt = abs(sol.evaluate("T", 0)-300-40*v*(1-v)).max()
            print(dimension, dv, dt)
            assert dv < 1e-5
            assert dt < (1e-3 if dimension == "2Daxi" else 1e-6)


def test_planar_capacitance(tmp_path):
    path = tmp_path/"plates"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("es")
        a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], epsr="4")
        a.assign("es.ground", [1])
        a.assign("es.terminal", [4], V0="1[V]")
        a.size("1[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result["capacitance_F_per_m"])
        assert "capacitance_F" not in result
        assert result["capacitance_F_per_m"] == pytest.approx(8.8541878128e-12, rel=1e-5, abs=0)
