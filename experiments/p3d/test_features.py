"""Stationary feature combinations on a prismatic bar with analytical solutions."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def setup(a, physics):
    a.interface(physics)
    a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
    a.prepare()
    a.interface("stationary")
    a.size("3[mm]")
    if physics == "solid":
        a.assign("material", [1], E="100[GPa]", nu="0", rho="7800")
        a.assign("solid.fixed", [1])
    else:
        a.assign("material", [1], k="10[W/(m*K)]", rho="7800", Cp="500")
        a.assign("ht.temperature", [1], T0="300[K]")


def solve(a, mesh):
    view = a.science()
    assert not view["diagnostics"], view["diagnostics"]
    result = run_job(a, "compute", study=view["study"], mesh=mesh)["result"]
    assert result["convergence"] == "converged"
    return result


def test_bar_controls(tmp_path):
    folder = tmp_path/"bar"
    with Service.blank(folder) as service:
        a = Author(service)
        setup(a, "solid")
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        with pytest.raises(Error, match="dimension"):
            a.edit("assign", build=a.shape["build"], kind="solid.bload", numbers=[6],
                   variant="pressure", fields={"p": "1[N]"})
        with pytest.raises(Error, match="unsupported-variant"):
            a.edit("assign", build=a.shape["build"], kind="solid.fixed", numbers=[2], variant="pressure")
        load = None
        for variant, fields, sign in (("total", dict(Ftx="100[N]", Fty="0", Ftz="0"), 1),
                                      ("pressure", dict(p="1[MPa]"), -1)):
            load = a.edit("assign", build=a.shape["build"], kind="solid.bload", node=load, numbers=[6],
                          variant=variant, fields=fields)
            view = a.science()
            assert not view["diagnostics"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            stress = next(f for f in result["fields"] if f["name"] == "stress")
            address = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                           field="stress", mesh=stress["mesh"], name="von Mises stress", derived=True, checksum=stress["hash"])
            spec = dict(kind="integral", source=address, level="boundary", revolved=False, entities=[6])
            loads = a.call("evaluate-analysis", spec=spec)["resultant"]
            assert loads["force"] == pytest.approx([100*sign, 0, 0], abs=.001)
            assert loads["moment"] == pytest.approx([0, .5*sign, -.5*sign], abs=1e-5)
            spec.update(moment_origin_m=[.04, .005, .005])
            centred = a.call("evaluate-analysis", spec=spec)["resultant"]
            assert centred["moment"] == pytest.approx([0, 0, 0], abs=1e-5)
            extreme = "maximum" if sign > 0 else "minimum"
            stats = result["statistics"]
            print(variant, stats["displacement"]["x"][extreme], stats["stress"]["xx"][extreme], flush=True)
            assert stats["displacement"]["x"][extreme] == pytest.approx(sign*4e-7, rel=1e-5)
            assert stats["stress"]["xx"][extreme] == pytest.approx(sign*1e6, rel=1e-4)
        a.edit("remove-input", node=load)
        a.edit("assign", build=a.shape["build"], kind="solid.disp", variant="x",
               numbers=[6], fields={"ux":"0.4[um]"})
        a.assign("solid.roller", [2])
        a.assign("solid.symmetry", [3])
        result = solve(a, mesh)
        assert result["statistics"]["stress"]["xx"]["minimum"] == pytest.approx(1e6, rel=1e-4)
    with Service(folder) as service:
        rows = Author(service).science()["rows"]
        assert next(r for r in rows if r["kind"] == "solid.disp")["variant"] == "x"


def test_source_and_flux(tmp_path):
    with Service.blank(tmp_path/"conduction") as service:
        a = Author(service)
        setup(a, "ht")
        a.assign("ht.source", [1], Q0="30000[W/m^3]")
        a.assign("ht.symmetry", [2])
        a.edit("assign", kind="ht.heatflux", variant="general", build=a.shape["build"],
               numbers=[6], fields={"q0":"500[W/m^2]"})
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        result = solve(a, mesh)
        # T(0) + qL/(2k) + QL²/(3k), with positive inward flux at L.
        print("mean", result["values"]["volume_mean"], flush=True)
        assert result["values"]["volume_mean"] == pytest.approx(302.6, abs=1e-5)


def test_body_forces(tmp_path):
    with Service.blank(tmp_path/"body") as service:
        a = Author(service)
        setup(a, "solid")
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        for kind, values in (("solid.gravity", dict(gx="10[m/s^2]", gy="0", gz="0")),
                             ("solid.bodyload", dict(Fx="78000[N/m^3]", Fy="0", Fz="0"))):
            node = a.assign(kind, [1], **values)
            result = solve(a, mesh)
            maximum = result["statistics"]["displacement"]["x"]["maximum"]
            print(kind, maximum, flush=True)
            expected = 78000*.04**2/(2*1e11)
            assert maximum == pytest.approx(expected, rel=1e-5, abs=1e-16)
            a.edit("remove-input", node=node)


def test_quadratic_mean():
    import numpy as np
    from studio.core.results import Topology
    topology = Topology.__new__(Topology)
    topology.sdim = 3
    topology.bulk = {1: [(11, np.arange(10).reshape(1, 10))]}
    topology.nodes = np.array([[0,0,0], [1,0,0], [0,1,0], [0,0,1], [.5,0,0], [.5,.5,0],
                               [0,.5,0], [0,0,.5], [0,.5,.5], [.5,0,.5]])
    x, y, _ = topology.nodes.T
    assert topology.affine_tet10_mean(x*x) == pytest.approx(.1)
    assert topology.affine_tet10_mean(x*y) == pytest.approx(.05)
    topology.nodes[4, 1] = .01
    assert topology.affine_tet10_mean(x*y) is None


def test_physics_discovery(tmp_path):
    with Service.blank(tmp_path/"discovery") as service:
        a = Author(service)

        def rows():
            return {r["kind"]: r for r in a.science()["physics"] if r["kind"]}

        empty = rows()
        assert not any(p["admitted"] for k, p in empty.items() if k.startswith("mp."))
        electrode, = [f for f in empty["cd"]["features"] if f["kind"] == "cd.es"]
        assert any("Total current" in s and "Butler" in s for s in electrode["options"])
        assert any(f["kind"] == "solid.damp" for f in empty["solid"]["features"])
        a.interface("ht")
        assert not rows()["mp.te"]["admitted"]
        assert "Solid Mechanics" in rows()["mp.te"]["description"]
        a.interface("solid")
        pair = rows()
        assert pair["mp.te"]["admitted"] and not pair["mp.jh"]["admitted"]
        assert pair["solid"]["studies"] == ["stationary"]


def test_radiative_balance(tmp_path):
    """Constant axial flux through a plate radiating from one end."""
    with Service.blank(tmp_path/"radiation") as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("3[mm]")
        a.assign("material", [1], k="10[W/(m*K)]", rho="7800", Cp="500")
        q = .8*5.670374419e-8*(350**4-300**4)
        a.edit("assign", kind="ht.heatflux", variant="general", build=a.shape["build"],
               numbers=[1], fields={"q0":f"{q}[W/m^2]"})
        with pytest.raises(Error, match="range"):
            a.assign("ht.radiation", [6], eps="1.2", Tamb="300[K]")
        radiator = a.assign("ht.radiation", [6], eps="0", Tamb="300[K]")
        assert "positive emissivity" in str(a.science()["diagnostics"])
        a.assign("ht.radiation", [6], node=radiator, eps="0.8", Tamb="300[K]")
        study = a.science()["study"]
        a.edit("configure-solver", study=study, interface="ht", limit=1)
        assert "needs nonlinear iterations" in str(a.science()["diagnostics"])
        a.edit("configure-solver", study=study, interface="ht", limit=0)
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        result = solve(a, mesh)
        print(q, result["values"])
        assert result["values"]["minimum"] == pytest.approx(350, abs=1e-4)
        assert result["values"]["maximum"] == pytest.approx(350+q*.04/10, abs=1e-4)


def test_spring_foundation(tmp_path):
    with Service.blank(tmp_path/"spring") as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("3[mm]")
        a.assign("material", [1], E="40[GPa]", nu="0", rho="7800")
        a.edit("assign", build=a.shape["build"], kind="solid.disp", variant="xyz",
               numbers=[1], fields=dict(ux="1[um]", uy="0", uz="0"))
        a.assign("solid.spring", [6], k="1e12[N/m^3]")
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        stats = solve(a, mesh)["statistics"]
        print(stats["displacement"]["x"], stats["stress"]["xx"])
        # k = E/L gives equal displacements across the bar and foundation.
        assert stats["displacement"]["x"]["minimum"] == pytest.approx(.5e-6, rel=1e-5)
        assert stats["stress"]["xx"]["minimum"] == pytest.approx(-5e5, rel=1e-4)
