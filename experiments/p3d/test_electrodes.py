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
