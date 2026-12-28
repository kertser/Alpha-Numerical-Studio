"""Planar MagnetoDynamics2D with the legacy free-space wire and stranded coil."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


def solve(a):
    view = a.science()
    assert not view["diagnostics"], view["diagnostics"]
    mesh = run_job(a, "generate-mesh", component=view["component"])
    return run_job(a, "compute", study=view["study"], mesh=mesh["run"])


def test_wire(tmp_path):
    project = tmp_path/"wire"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("mf")
        air = a.insert("circle", r="50[mm]")
        wire = a.insert("circle", r="5[mm]")
        a.insert("union", input=[air, wire])
        a.prepare()
        a.interface("stationary")
        inner, outer = sorted(a.shape["entities"]["domain"], key=lambda d: d["measure"])
        a.assign("material", [inner["number"]], library="Copper")
        a.assign("material", [outer["number"]], library="Air")
        a.assign("mf.ecd", [inner["number"]], Jz="1e6[A/m^2]")
        a.size("1.25[mm]")
        job = solve(a)
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        assert source["field_hash"].encode() in render_data(service, Scene(**addr, op="scene", revision=job["revision"]))
        with solution_archive(service.artifact(addr), source) as sol:
            r = np.array([2.5,10,20,30])*1e-3
            b = sol.point_eval("mf.normB", 0, np.column_stack([r, np.zeros(len(r))]))
            mu, J, radius = 4e-7*math.pi, 1e6, .005
            exact = mu*J/2*np.where(r <= radius, r, radius**2/r)
            # W per unit length = integral B²/(2 mu) over the whole disc.
            energy = mu*math.pi*J**2*radius**4/4*(.25+math.log(10))
            print(b, exact, result["energy_J_per_m"], energy, flush=True)
            np.testing.assert_allclose(b, exact, rtol=.01)
            assert result["energy_J_per_m"] == pytest.approx(energy, rel=.01)


def test_coil(tmp_path):
    with Service.blank(tmp_path/"coil") as service:
        a = Author(service)
        a.interface("mf")
        a.insert("rectangle", w=".1[m]", h=".05[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Copper")
        with pytest.raises(Error, match="invalid-turn-count"):
            a.assign("mf.coil", [1], I="5[A]", N=".5", cross_section="1[cm^2]")
        a.assign("mf.coil", [1], I="5[A]", N="100", cross_section="1[cm^2]")
        a.size("5[mm]")
        job = solve(a)
        result = job["result"]
        stats = result["statistics"]
        print(stats, result["energy_J_per_m"], flush=True)
        assert stats["current_density"]["current_density"]["maximum"] == pytest.approx(5e6, rel=.001)
        assert stats["flux_density"]["flux_density"]["maximum"] > 0
        assert result["energy_J_per_m"] > 0
