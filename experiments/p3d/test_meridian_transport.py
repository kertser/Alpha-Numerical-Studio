"""Passive species advected by the computed meridional or Cartesian velocity."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
@pytest.mark.parametrize("scheme,first", [("flow_supg", "spf"), ("flow_galerkin", "tds")])
def test_transport(tmp_path, dimension, scheme, first):
    """Slip walls give u=.001 m/s. The sink u dc/dy = -.025 maintains c=1-25y."""
    project = tmp_path/"transport"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface(first)
        a.insert("rectangle", w="5[mm]", h="40[mm]")
        a.prepare()
        build = a.shape["build"]
        if first == "spf" and dimension == "2D":
            a.edit("configure-flow", formulation="k_epsilon")
            with pytest.raises(Error, match="laminar-flow-required"):
                a.interface("tds")
            a.edit("configure-flow", formulation="laminar")
        a.interface("tds" if first == "spf" else "spf")
        if dimension == "2D":
            with pytest.raises(Error, match="laminar-flow-required"):
                a.edit("configure-flow", formulation="k_epsilon")
        if first == "spf":
            a.edit("configure-flow", formulation="stokes")
        a.assign("material", [1], rho="1000", mu="0.01")
        a.assign("spf.symmetry", [1])
        a.assign("spf.inlet", [2], U0=".001")
        a.assign("spf.outlet", [3], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=build, numbers=[4], variant="slip")
        a.assign("tds.conc", [2], c0="1")
        a.assign("tds.conc", [3], c0="0")
        a.assign("tds.reac", [1], k="0", R0="-0.025[mol/(m^3*s)]")
        a.size(".6[mm]")
        a.interface("stationary")
        a.edit("assign", kind="tds.tp", build=build, variant=scheme, fields={"D":"1e-5[m^2/s]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        ref = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(ref), source) as sol:
            data = sol.arrays(0)
            np.testing.assert_allclose(data["velocity"][:,1], .001, rtol=1e-6)
            y = sol.topo.nodes[:,1]*sol.scale
            np.testing.assert_allclose(data["concentration"].flatten(), 1-25*y, atol=1e-6)
        balance = result["elmer_balance"]
        ports = {row["boundary"]: row for row in balance["boundaries"]}
        rate = .001*(.005 if dimension == "2D" else np.pi*.005**2)
        assert ports[2]["advective"] == pytest.approx(-rate, rel=1e-6)
        assert ports[2]["mixed_mol_m3"] == pytest.approx(1.)
        assert ports[3]["mixed_mol_m3"] == pytest.approx(0., abs=1e-7)
        assert ports[4]["mixed_mol_m3"] is None


def test_mixed_profile():
    from studio.engineering.meridian import line_weights, transported
    weights = line_weights(np.array([[[0., 0.], [1., 0.]]]), True)
    speed = np.array([[0., 1.]])
    flux, mixed, reverse = transported(speed, weights, speed, 2*np.pi/3, 1e-12)
    assert flux == pytest.approx(np.pi/2)
    assert mixed == pytest.approx(.75)
    assert not reverse
    _, mixed, reverse = transported(np.array([[-1., 1.]]), weights, speed, np.pi/3, 1e-12)
    assert mixed is None and reverse
