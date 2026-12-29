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


def test_diffusion_layer(tmp_path):
    """Flat limit of extended transport-limited levelling, mean edge follows anode."""
    from studio.engineering.contracts import Error, uid
    path = tmp_path/"layer"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("tds")
        a.insert("rectangle", w="200[um]", h="50[um]")
        a.prepare()
        a.interface("time")
        a.assign("tds.tp", D="1e-9[m^2/s]", ux="0", uy="0")
        a.assign("tds.conc", [2], c0="1000[mol/m^3]")
        a.assign("tds.conc", [3], c0="0")
        a.assign("tds.sym", [1, 4])
        a.size("10[um]")

        def move(edge, law, **fields):
            a.edit("assign", kind="dg.pnmv", variant=law, numbers=[edge],
                   fields=fields, build=a.shape["build"])

        with pytest.raises(Error, match="dimension"):
            move(2, "flux_speed", Vm="1[m/s]")
        assert "bdf" in a.science()["time"]
        move(3, "mean_speed")
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert "bdf" in a.science()["time"]
        a.call("undo", base=a.base, key=uid())  # Undo the compensating revision.
        a.refresh()
        assert "bdf" not in a.science()["time"]
        assert "one dissolution selection" in str(a.science()["diagnostics"])
        source = a.assign("dg.pnmv", [2], vn="-1[um/s]")
        assert "one dissolution selection" in str(a.science()["diagnostics"])
        a.edit("assign", kind="dg.pnmv", variant="flux_speed", node=source, numbers=[2],
               fields={"Vm":"7.1e-6[m^3/mol]"}, build=a.shape["build"])
        a.edit("configure-motion", study=a.science()["study"], interval="10[s]",
               outputs=2, substeps=1, integrator="heun", cfl=.3)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert len(result["series"]) == 3
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            for i in (2, 0, 1):
                sol.frame_index(i)
                offset = i*10*1e-9*1000*7.1e-6/50e-6
                y = sol.topo.nodes[:, 1]*sol.scale
                print(i, offset, y.min(), y.max())
                assert abs(y.min()+offset) < 1e-10
                assert abs(y.max()-50e-6+offset) < 1e-10
                assert abs(sol.evaluate("c", i)-1000*(1-(y+offset)/50e-6)).max() < .01


@pytest.mark.parametrize("mapped", [False, True])
def test_wavy_species(tmp_path, mapped):
    """Extended transport-limited levelling tolerances, using authored quadratic triangles."""
    lam, delta = 200e-6, 50e-6
    k = 2*math.pi/lam
    interval = 2e-6/(1e-9*1000*7.1e-6/delta)
    path = tmp_path/"levelling"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("tds")
        a.edit("parameters", rows=[dict(name=name, expr=value) for name, value in
                                   (("lam","200[um]"), ("dl","50[um]"), ("a0","1[um]"))])
        profile = a.insert("paramcurve", xexpr="lam*s", yexpr="a0*cos(2*pi*s)", npts=121)
        rest = a.insert("polygon", ptype="open", xs="lam lam 0 0", ys="a0 dl dl a0")
        a.insert("tosolid", input=[profile, rest])
        a.prepare()
        faces = a.shape["entities"]["boundary"]
        bottom = min(faces, key=lambda f: f["bounds"][4])["number"]
        top = max(faces, key=lambda f: f["bounds"][1])["number"]
        a.interface("time")
        a.assign("tds.tp", D="1e-9[m^2/s]", ux="0", uy="0")
        a.assign("tds.conc", [bottom], c0="1000[mol/m^3]")
        a.assign("tds.conc", [top], c0="0")
        a.assign("tds.sym", [f["number"] for f in faces if f["number"] not in (bottom,top)])
        if mapped:
            a.assign("mesh.mapped")
            assert a.science()["mesh_issue"] == "mapped-missing-counts"
            a.assign("mesh.distribution", [bottom, top], n="40", ratio="1")
            a.assign("mesh.distribution", [f["number"] for f in faces if f["number"] not in (bottom,top)],
                     n="24", ratio="1")
        else:
            a.size("3[um]")
        for edge, law, inputs in [(bottom,"flux_speed",dict(Vm="7.1e-6[m^3/mol]")), (top,"mean_speed",{})]:
            a.edit("assign", kind="dg.pnmv", variant=law, numbers=[edge], fields=inputs, build=a.shape["build"])
        a.edit("configure-motion", study=a.science()["study"], interval=f"{interval}[s]",
               outputs=8, substeps=1, integrator="heun", cfl=.3)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            amps, hb, gap = [], [], []
            for i in range(9):
                sol.frame_index(i)
                points = sol.topo.nodes[sol.boundary_lumped([bottom]) > 0]*sol.scale
                x, y = points[np.argsort(points[:, 0]), :2].T
                amps.append(2*np.trapezoid(y*np.cos(k*x), x)/lam)
                hb.append(-np.trapezoid(y, x)/lam)
                gap.append(sol.topo.nodes[:, 1].max()*sol.scale+hb[-1])
            depth = np.array(hb)-hb[0]
            slope = np.polyfit(depth, np.log(np.abs(amps)), 1)[0]
            exact = -k/math.tanh(k*delta)
            print(depth[-1], np.ptp(gap), slope, exact)
            assert depth[-1] > 10e-6
            assert np.ptp(gap) < 2e-3*delta
            assert abs(slope/exact-1) < .01


def test_electropolishing(tmp_path):
    """Extended electropolishing_levelling through revisioned assignment, solve and reopen."""
    path = tmp_path/"polish"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        profile = a.insert("paramcurve", xexpr="200[um]*s", yexpr="5[um]*cos(2*pi*s)", npts=61)
        rest = a.insert("polygon", ptype="open", xs="200[um] 200[um] 0 0", ys="5[um] 300[um] 300[um] 5[um]")
        a.insert("tosolid", input=[profile, rest])
        a.prepare()
        faces = a.shape["entities"]["boundary"]
        bottom = min(faces, key=lambda f: f["bounds"][4])["number"]
        top = max(faces, key=lambda f: f["bounds"][1])["number"]
        sides = [f["number"] for f in faces if f["number"] not in (bottom, top)]
        a.assign("material", [1], library="Phosphoric-sulfuric acid (EP, typical)")
        a.assign("cd.pot", [top], phil0="0")
        a.assign("cd.sym", sides)
        a.edit("assign", kind="cd.es", variant="moving_avg_primary", build=a.shape["build"], numbers=[bottom],
               fields=dict(phis=".05[V]", Eeq="0", iavg="2000[A/m^2]", M="55.845[g/mol]",
                           nel="2", rhom="7930[kg/m^3]", eff="1"))
        a.assign("mesh.mapped")
        a.assign("mesh.distribution", [bottom, top], n="20", ratio="1")
        a.assign("mesh.distribution", sides, n="16", ratio="1")
        a.interface("time")
        a.edit("configure-motion", study=a.science()["study"], interval="60[s]",
               outputs=3, substeps=1, integrator="heun", cfl=.3)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        profiles = [row["electrode_motion"][0]["profile"] for row in result["series"]]
        assert len(profiles) == 4
        start, end = profiles[0], profiles[-1]
        print(start, end)
        for row in profiles:
            assert row["i_avg"] == pytest.approx(2000., rel=1e-4)
        assert start["Ra"] == pytest.approx(10e-6/math.pi, rel=.03)
        assert start["Rq"] == pytest.approx(5e-6/math.sqrt(2), rel=.03)
        assert start["Rz"] == pytest.approx(10e-6, rel=.03)
        assert start["peak_to_mean"] > 1.05
        for key in ("Ra", "Rz", "peak_to_mean"):
            assert end[key] < start[key]
