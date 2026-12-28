"""Extruded strip using the legacy 1D kinetic controls and reaction-load tolerances."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from tests.test_electrochemistry import KINETICS, exact_current


@pytest.mark.parametrize("kin", [*KINETICS, "tafel_c"])
def test_strip(tmp_path, kin):
    with Service.blank(tmp_path/"electrolyte") as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6], phil0="0")
        voltage = -.1 if kin == "tafel_c" else .1
        fields = dict(phis=f"{voltage}[V]", Eeq="0")
        if kin != "primary":
            fields["i0"] = "50[A/m^2]"
            if kin.startswith("tafel"):
                fields["Aa" if kin == "tafel_a" else "Ac"] = "0.118[V]"
            else:
                fields.update(aa=".5", ac=".5", T="298.15[K]")
            if kin == "lim":
                fields["ilim"] = "100[A/m^2]"
        a.edit("assign", kind="cd.es", variant=kin, build=a.shape["build"], numbers=[1], fields=fields)
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        law = "tafel_a" if kin == "tafel_c" else kin
        expected = 1e4 if kin == "primary" else exact_current(KINETICS[law], .1, .0002, 20)
        if voltage < 0:
            expected *= -1
        measured = result["electrodes"][0]["current_A"]/1e-8
        print(kin, expected, measured, result["convergence"], flush=True)
        assert measured == pytest.approx(expected, rel=1e-9)
        assert result["convergence"] == "converged"
        assert result["statistics"]["phil"]["phil"]["maximum" if voltage > 0 else "minimum"] == pytest.approx(expected*.0002/20, rel=1e-8)


@pytest.mark.parametrize("density", [400., -250.])
def test_current(tmp_path, density):
    import math
    from tests.test_electrochemistry import f
    project = tmp_path/"controlled"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        fields = dict(phis="0[V]", Eeq="0", Iset=f"{density*1e-8}[A]", aa=".5", ac=".5",
                      T="298.15[K]", i0="50[A/m^2]")
        a.edit("assign", kind="cd.es", variant="current_bv", build=a.shape["build"], numbers=[1], fields=fields)
        second = a.edit("assign", kind="cd.es", variant="current_bv", build=a.shape["build"], numbers=[6], fields=fields)
        assert "one electrode only" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=second)
        a.assign("cd.pot", [6], phil0="0")
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        run = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["run"]
    with Service(project) as service:
        result = Author(service).call("run", run=run)["result"]
        electrode, = result["electrodes"]
        expected = 2/f*math.asinh(density/100) + density*.0002/20
        print(expected, electrode, flush=True)
        assert result["convergence"] == "converged"
        assert electrode["target_A"] == density*1e-8
        assert electrode["current_A"] == pytest.approx(density*1e-8, rel=1e-6)
        assert electrode["solved_V"] == pytest.approx(expected, abs=1e-6)


def test_current_source(tmp_path):
    with Service.blank(tmp_path/"source") as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6], phil0="0")
        a.assign("cd.ncd", [1], **{"in": "100[A/m^2]"})
        a.assign("cd.source", [1], Ql="1e5[A/m^3]")
        a.assign("cd.sym", [2])
        a.assign("cd.init", phil0="-1[mV]")
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        field = result["statistics"]["phil"]["phil"]
        print(field)
        assert result["convergence"] == "converged"
        length = .0002
        assert field["minimum"] == pytest.approx(0, abs=1e-10)
        assert field["maximum"] == pytest.approx((100*length + 1e5*length**2/2)/20, rel=1e-8)
