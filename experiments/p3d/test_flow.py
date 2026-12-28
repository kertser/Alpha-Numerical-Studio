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
    with Service(folder) as service:
        info = Author(service).science()
        assert info["flow"] == "stokes"
        assert next(r for r in info["rows"] if r["node"] == inlet)["variant"] == "volume_rate"
