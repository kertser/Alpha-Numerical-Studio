"""Three resistances in a 3D cell with the diffusion layer filling the cell."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from tests.test_electrochemistry import F, R, T


@pytest.mark.parametrize("feedback", [False, True])
def test_faraday(tmp_path, feedback):
    sigma, V, length, lam, D, n, beta = 20., .02, 2e-6, 15e-6, 1e-9, 2., 2.
    cb = sigma * R * T / (n**2 * F**2 * D * beta)
    exchange = sigma * R * T / (F * lam)
    project = tmp_path/"cell"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("cd")
        a.interface("tds")
        a.insert("block", w="2[um]", d="2[um]", h="2[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6], phil0="0")
        build = a.shape["build"]
        a.edit("assign", kind="cd.es", variant="linear", build=build, numbers=[1],
               fields=dict(phis="0.02[V]", Eeq="0", aa=".5", ac=".5", T="298.15[K]", i0=str(exchange)))
        a.edit("assign", kind="tds.tp", variant="galerkin", build=build,
               fields=dict(D="1e-9", ux="0", uy="0", uz="0"))
        a.assign("tds.init", c0=str(cb))
        a.assign("tds.conc", [6], c0=str(cb))
        flux = a.assign("tds.esc", [2], nu="1", nel="2")
        assert "matching" in str(a.science()["diagnostics"])
        a.edit("assign", kind="tds.esc", variant="nernst" if feedback else "faraday",
               node=flux, build=build, numbers=[1],
               fields=dict(cb=str(cb), nel="2") if feedback else dict(nu="1", nel="2"))
        a.size("0.5[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        current = result["electrodes"][0]["current_A"]/4e-12
        concentration = next(iter(result["statistics"]["concentration"].values()))["maximum"]
        exact = sigma * V / (length + lam + (beta*length if feedback else 0))
        print(feedback, current, exact, concentration, cb)
        assert abs(current/exact - 1) < 1e-8
        assert abs((concentration-cb)/(exact*length/(n*F*D)) - 1) < 1e-6


def test_flux_contract(tmp_path):
    with Service.blank(tmp_path/"invalid") as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="2[um]", d="2[um]", h="2[um]")
        a.prepare()
        with pytest.raises(Error, match="electrolyte-interface-required"):
            a.assign("tds.esc", [1], nu="1", nel="2")
        a.interface("cd")
        with pytest.raises(Error, match="zero-stoichiometry"):
            a.assign("tds.esc", [1], nu="0", nel="2")
        with pytest.raises(Error, match="invalid-electron-count"):
            a.assign("tds.esc", [1], nu="-1", nel="1.5")
        with pytest.raises(Error, match="nonpositive"):
            a.edit("assign", kind="tds.esc", variant="nernst", numbers=[1], build=a.shape["build"],
                   fields=dict(cb="0", nel="2"))
        a.assign("tds.esc", [1], nu="-1", nel="2")
        a.assign("cd.es", [1], phis="0", Eeq="0")
        diagnostics = str(a.science()["diagnostics"])
        assert "matching" in diagnostics and "Galerkin" in diagnostics


@pytest.mark.parametrize("coupled", [False, True])
def test_concentration_bv(tmp_path, coupled):
    """Extended fixed strip and one-species cathodic concentration feedback."""
    import math
    from tests.test_electrochemistry import exact_current
    project = tmp_path/"concentration"
    L, V = (2e-6, .04) if coupled else (2e-4, .12)
    with Service.blank(project) as service:
        a = Author(service)
        if not coupled:
            a.edit("component", dimension="2D")
        a.interface("cd")
        if coupled:
            a.interface("tds")
            a.insert("block", w="2[um]", d="2[um]", h="2[um]")
        else:
            a.insert("rectangle", w="100[um]", h="200[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6 if coupled else 3], phil0="0")
        build = a.shape["build"]
        def electrode(cr):
            a.edit("assign", kind="cd.es", variant="bv_conc", build=build, numbers=[1 if coupled else 2],
                   fields=dict(phis=f"{V}[V]", Eeq="0", aa=".5", ac=".5", T="298.15[K]",
                               i0="50[A/m^2]", CO="2.5", CR=cr))
        for bad in ("1[mol/m^3]", "-1", "c/1000[V]"):
            with pytest.raises(Error):
                electrode(bad)
        electrode("c/100[mol/m^3]" if coupled else ".4")
        if coupled:
            a.edit("assign", kind="tds.tp", variant="galerkin", build=build,
                   fields=dict(D="1e-9", ux="0", uy="0", uz="0"))
            a.assign("tds.init", c0="100")
            a.assign("tds.conc", [6], c0="100")
            a.assign("tds.esc", [1], nu="1", nel="2")
        a.size("0.5[um]" if coupled else "20[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        def law(eta):
            current = (V-eta)*20/L
            cr = 1+current*L/(2*F*1e-9*100) if coupled else .4
            x = .5*F*eta/(R*T)
            return 50*(2.5*math.exp(x)-cr*math.exp(-x))
        exact = exact_current(law, V, L, 20)
        entry = result["electrodes"][0]
        print(coupled, exact, entry)
        assert entry["current_A" if coupled else "current_A_per_m"] == pytest.approx(exact*(4e-12 if coupled else 1e-4), rel=1e-8, abs=0)
        assert entry["kinetic_A_m2"] == pytest.approx([exact]*2, rel=1e-7)
        if coupled:
            peak = next(iter(result["statistics"]["concentration"].values()))["maximum"]
            assert peak-100 == pytest.approx(exact*L/(2*F*1e-9), rel=1e-6)
