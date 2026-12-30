"""Extended ElmerStudio test_electrochemical_heating slab through supervised commands."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from tests.test_electrochemistry import KINETICS, exact_current


@pytest.mark.parametrize("voltage,activation", [(2., False), (1.5, True), (1.5, False)])
@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_slab(tmp_path, voltage, activation, dimension):
    path = tmp_path/"electrolyte"
    cooled = voltage == 2.
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for kind in (("cd", "ht") if cooled else ("ht", "cd")):
            a.interface(kind)
        a.insert("rectangle", w="5[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        assert any("Electrochemical Heating" in str(d) for d in a.science()["diagnostics"])
        a.interface("mp.ech")
        if not activation:
            a.edit("assign", kind="mp.ech", variant="electrolyte", build=a.shape["build"], fields={})
        a.assign("material", [1], sigma="20[S/m]", k="0.6[W/(m*K)]", rho="1000[kg/m^3]", Cp="4180[J/(kg*K)]")
        a.assign("cd.pot", [3], phil0="0")
        a.edit("assign", kind="cd.es", variant="bv", build=a.shape["build"], numbers=[2],
               fields=dict(phis=f"{voltage}[V]", Eeq="0", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.assign("ht.temperature", [2, 3] if cooled else [3], T0="293.15[K]")
        a.size("0.5[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = job["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            L = .01
            y = sol.topo.nodes[:, 1]*sol.scale
            current = exact_current(KINETICS["bv"], voltage, L, 20)
            q = current**2/20
            flux = current*(voltage-current*L/20) if activation else 0.
            rise = (L-y)*(q*(y if cooled else L+y)/2+flux)/.6
            T = sol.evaluate("T", 0)
            error = np.max(abs(T-293.15-rise))/max(rise)
            print(voltage, activation, max(T), max(rise)+293.15, error, result["electrodes"])
            assert error < (1e-3 if cooled else 2e-3)
            electrode = result["electrodes"][0]
            if dimension == "2Daxi":
                assert electrode["current_A"] == pytest.approx(current*np.pi*.005**2, rel=1e-3)
                assert "current_A_per_m" not in electrode
            else:
                assert electrode["current_A_per_m"] == pytest.approx(current*.005, rel=1e-3)
            assert np.allclose(sol.evaluate("cd.Qjh", 0), q, rtol=1e-3)


def test_competing_sources(tmp_path):
    with Service.blank(tmp_path/"overlap") as service:
        a = Author(service)
        for kind in ("ht", "cd", "mp.ech", "stationary"):
            a.interface(kind)
        a.insert("block", w="1[mm]", h="1[mm]", d="1[mm]")
        a.prepare()
        a.edit("assign", kind="cd.es", variant="linear", build=a.shape["build"], numbers=[1],
               fields=dict(phis="1[V]", Eeq="0", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.assign("ht.symmetry", [1])
        assert any("overlapping" in str(d) for d in a.science()["diagnostics"])
        a.edit("assign", kind="mp.ech", variant="electrolyte", build=a.shape["build"], fields={})
        assert not any("overlapping" in str(d) for d in a.science()["diagnostics"])
        a.assign("ht.source", [1], Q0="10[W/m^3]")
        assert any("competing volumetric" in str(d) for d in a.science()["diagnostics"])


def test_radial_heating(tmp_path):
    """Current spreads through concentric electrodes, with both surfaces cooled."""
    inner, outer, height, sigma, k = .001, .004, .002, 20., .6
    path = tmp_path/"coaxial"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        for kind in ("ht", "cd", "mp.ech"):
            a.interface(kind)
        a.insert("rectangle", x="1[mm]", w="3[mm]", h="2[mm]")
        a.prepare()
        a.interface("stationary")
        a.edit("assign", kind="mp.ech", variant="electrolyte", build=a.shape["build"], fields={})
        a.assign("material", [1], sigma="20[S/m]", k="0.6[W/(m*K)]", rho="1000[kg/m^3]", Cp="4180[J/(kg*K)]")
        edges = a.shape["entities"]["boundary"]
        anode, ground = [next(e["number"] for e in edges if max(abs(e["bounds"][i]-r) for i in (0, 3)) < 1e-9)
                         for r in (inner, outer)]
        a.assign("cd.pot", [ground], phil0="0")
        a.edit("assign", kind="cd.es", variant="bv", build=a.shape["build"], numbers=[anode],
               fields=dict(phis=".1[V]", Eeq="0", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.assign("ht.temperature", [anode, ground], T0="293.15[K]")
        a.size("0.1[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        result = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        source = result["result"]["source"]
        addr = dict(version=1, project=service.project, run=result["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            r = sol.topo.nodes[:, 0]*sol.scale
            rj = inner*exact_current(KINETICS["bv"], .1, inner*np.log(outer/inner), sigma)
            rise = rj**2/(2*sigma*k)*np.log(r/inner)*np.log(outer/r)
            error = np.max(abs(sol.evaluate("T", 0)-293.15-rise))/max(rise)
            flux_error = np.max(abs(sol.evaluate("cd.IlMag", 0)*r/rj-1))
            current = result["result"]["electrodes"][0]["current_A"]
            print(current, 2*np.pi*height*rj, error, flux_error)
            assert current == pytest.approx(2*np.pi*height*rj, rel=1e-3)
            assert error < 2e-3
            assert flux_error < 5e-3
