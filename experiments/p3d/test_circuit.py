"""Stationary Elmer CircuitsAndDynamics through the shared command service."""
import pytest

from experiments.p3b2.test_science import Author
from experiments.p3d.test_magnetic import solve
from studio.engineering.service import Service
from studio.engineering.contracts import Error


@pytest.mark.parametrize("voltage", [True, False])
def test_series_loop(tmp_path, voltage):
    project = tmp_path/"circuit"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("mf")
        a.interface("cir")
        air = a.insert("rectangle", w=".2[m]", h=".2[m]")
        coil = a.insert("rectangle", x=".09[m]", y=".09[m]", w="20[mm]", h="20[mm]")
        a.insert("union", input=[air, coil])
        a.prepare()
        a.interface("stationary")
        inner, outer = sorted(a.shape["entities"]["domain"], key=lambda d: d["measure"])
        target = [inner["number"]]
        a.assign("material", target, library="Copper")
        a.assign("material", [outer["number"]], library="Air")
        with pytest.raises(Error):
            a.assign("mf.coil", target, N="100", I="5[A]", cross_section="4[cm^2]")
        a.assign("mf.coil", target, N="100", cross_section="4[cm^2]")
        assert any("one voltage" in d for d in a.science()["diagnostics"])
        with pytest.raises(Error, match="nonpositive"):
            a.assign("cir.resistor", R="-10[ohm]")
        a.assign("cir.resistor", R="10[ohm]")
        if voltage:
            a.assign("cir.vsource", target, V0="1[V]")
        else:
            a.assign("cir.isource", target, I0="-0.1[A]")
        a.size("5[mm]")
        job = solve(a)
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result.get("circuit"), result["energy_J_per_m"], flush=True)
        source, winding, resistor = result["circuit"]
        resistance = 100**2/(5.998e7*.0004)
        current = 1/(10+resistance) if voltage else -.1
        for entry in result["circuit"]:
            assert entry["current_A"] == pytest.approx(current, rel=1e-4)
        assert source["voltage_V"] == pytest.approx(current*(10+resistance), rel=1e-4)
        assert winding["voltage_V"] == pytest.approx(current*resistance, rel=1e-4)
        assert resistor["voltage_V"] == pytest.approx(current*10, rel=1e-4)
        assert winding["loss_W"] == pytest.approx(current**2*resistance, rel=1e-4)
