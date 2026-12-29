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


@pytest.mark.parametrize("pulse", [True, False])
def test_galvanostatic(tmp_path, pulse):
    from tests.test_electrochemistry import f
    path = tmp_path/"galvanostatic"
    interval = 100. if pulse else 15e-6/(C*1000*3)
    count = 2 if pulse else 3
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.insert("rectangle", w="200[um]", h="300[um]")
        a.prepare()
        a.assign("material", [1], sigma="10[S/m]")
        a.assign("cd.pot", [3], phil0="0")
        fields = dict(iavg="1000[A/m^2]", Eeq="0", M="55.845[g/mol]", nel="2", rhom="7870[kg/m^3]", eff="1")
        if pulse:
            fields.update(phis=".03[V]", i_after="200[A/m^2]", pulse_end="100[s]")
        else:
            fields.update(phis=".1[V]", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]")
        a.edit("assign", kind="cd.es", variant="moving_pulse_primary" if pulse else "moving_avg_bv",
               build=a.shape["build"], numbers=[2], fields=fields)
        a.interface("time")
        if pulse:
            assert "explicit Euler" in str(a.science()["diagnostics"])
        a.edit("configure-motion", study=a.science()["study"], interval=f"{interval}[s]",
               outputs=count, substeps=1, integrator="euler" if pulse else "heun", cfl=.3)
        a.size("25[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert len(result["series"]) == count+1
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            for index in reversed(range(count+1)):
                voltage = sol.evaluate("phis_es1", index)
                assert np.allclose(voltage, result["series"][index]["electrode_motion"][0]["solved_V"])
                assert sol.frame_index(index) == index
        for i, frame in enumerate(result["series"]):
            entry = frame["electrode_motion"][0]
            density = 200. if pulse and i else 1000.
            h = C*interval*(1200 if pulse and i == 2 else 1000*i)
            expected = density*(.0003+h)/10+(0 if pulse else 2/f*math.asinh(10))
            print(i, h, expected, entry)
            assert entry["target_A_m2"] == density
            assert entry["current_A_per_m"] == pytest.approx(density*.0002, rel=1e-5)
            assert entry["maximum_motion_m"] == pytest.approx(h, rel=1e-3 if pulse else 2e-4, abs=1e-12)
            assert entry["solved_V"] == pytest.approx(expected, abs=1e-4)
