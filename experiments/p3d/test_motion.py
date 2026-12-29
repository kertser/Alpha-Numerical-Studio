"""Flat anode recession from extended test_deforming through the supervised study."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.fields import field_record, solution_archive
from studio.engineering.service import Service
from tests.test_deforming import C


def test_motion(tmp_path):
    path = tmp_path/"recession"
    L, voltage, sigma = 300e-6, .05, 10.
    step = 20e-6*L/(5*C*sigma*voltage)
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.insert("rectangle", w="200[um]", h="300[um]")
        a.prepare()
        a.assign("material", [1], sigma="10[S/m]")
        a.assign("cd.pot", [3], phil0="-0.05[V]")
        a.assign("cd.sym", [1, 4])
        a.edit("assign", kind="cd.es", variant="moving_primary", build=a.shape["build"], numbers=[2],
               fields=dict(phis="0", Eeq="0", M="55.845[g/mol]", nel="2", rhom="7870[kg/m^3]", eff="1"))
        a.interface("time")
        a.edit("configure-motion", study=a.science()["study"], interval=f"{step}[s]",
               outputs=5, substeps=1, integrator="heun", cfl=.3)
        a.size("25[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert len(result["series"]) == 6
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            for i in reversed(range(6)):
                entry = result["series"][i]
                record = field_record(sol, "phil", view["component"], i)
                assert record == entry["fields"][0]
                assert record["axes"]["time_s"] == pytest.approx(step*i)
                exact = math.sqrt(L**2+2*C*sigma*voltage*step*i)-L
                y = sol.topo.nodes[sol.boundary_lumped([2]) > 0, 1]*sol.scale
                print(i, exact, -y.mean(), np.ptp(y), entry["electrode_motion"], flush=True)
                assert np.ptp(y) < 1e-12
                assert abs(-y.mean()-exact) <= 2e-4*max(exact, 1e-9)+1e-12
                assert entry["electrode_motion"][0]["maximum_motion_m"] == pytest.approx(exact, rel=2e-4)
                assert entry["source"]["quantity"]["configuration"] == "moving"
                itot = sol.integrate("cd.iloc", i, "boundary", [2])
                assert itot == pytest.approx(sigma*voltage*.0002/(L-y.mean()), rel=1e-9)
                assert entry["electrode_motion"][0]["current_A_per_m"] == pytest.approx(itot, rel=1e-9)
