"""Planar Elmer CircuitsAndDynamics through the shared command service."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author
from experiments.p3d.test_magnetic import solve
from studio.engineering.service import Service
from studio.engineering.contracts import Error


def prepare_coil(a, study, circuit=True):
    a.interface("mf")
    if circuit:
        a.interface("cir")
    air = a.insert("rectangle", w=".2[m]", h=".2[m]")
    coil = a.insert("rectangle", x=".09[m]", y=".09[m]", w="20[mm]", h="20[mm]")
    a.insert("union", input=[air, coil])
    a.prepare()
    a.interface(study)
    inner, outer = sorted(a.shape["entities"]["domain"], key=lambda d: d["measure"])
    target = [inner["number"]]
    a.assign("material", target, library="Copper")
    a.assign("material", [outer["number"]], library="Air")
    return target


@pytest.mark.parametrize("voltage", [True, False])
def test_series_loop(tmp_path, voltage):
    project = tmp_path/"circuit"
    with Service.blank(project) as service:
        a = Author(service)
        target = prepare_coil(a, "stationary")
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


def coil_run(project, study):
    with Service.blank(project) as service:
        a = Author(service)
        target = prepare_coil(a, study, circuit=study != "stationary")
        a.assign("mf.coil", target, N="100", cross_section="4[cm^2]", **({"I":"1[A]"} if study == "stationary" else {}))
        if study != "stationary":
            a.assign("cir.resistor", R="10[ohm]")
            a.assign("cir.vsource", target, V0="1[V]")
            if study == "freq":
                a.edit("configure-frequency", study=a.science()["study"], frequencies=["50[Hz]", "100[Hz]"])
            else:
                a.edit("configure-time", study=a.science()["study"], interval="50[us]", outputs=30, substeps=1, bdf="2")
        a.size("10[mm]")
        job = solve(a)
    with Service(project) as service:
        return Author(service).call("run", run=job["run"])["result"]


@pytest.fixture(scope="module")
def inductance(tmp_path_factory):
    return 2*coil_run(tmp_path_factory.mktemp("inductance")/"wire", "stationary")["energy_J_per_m"]


def test_harmonic_impedance(tmp_path, inductance):
    rows = coil_run(tmp_path/"ac", "freq")["series"]
    for row, f in zip(rows, (50, 100), strict=True):
        source, winding, resistor = row["circuit"]
        current = complex(winding["current_A"], winding["imag_current_A"])
        expected = complex(10 + 100**2/(5.998e7*.0004), 2*math.pi*f*inductance)
        print(f, 1/current, expected, flush=True)
        assert (1/current).real == pytest.approx(expected.real, rel=1e-3)
        assert (1/current).imag == pytest.approx(expected.imag, rel=1e-2)
        assert abs(current) == pytest.approx(1/abs(expected), rel=1e-3)
        assert sum(complex(r["voltage_V"], r["imag_voltage_V"]) for r in (winding, resistor)) == pytest.approx(1, rel=1e-6)
        assert row["energy_J_per_m"] == pytest.approx(.5*inductance*abs(current)**2, rel=.01)


def test_transient_rl(tmp_path, inductance):
    rows = coil_run(tmp_path/"rl", "time")["series"]
    t = np.array([r["source"]["quantity"]["time_s"] for r in rows])
    i = np.array([r["circuit"][1]["current_A"] for r in rows])
    resistance = 10 + 100**2/(5.998e7*.0004)
    expected = (1 - np.exp(-t*resistance/inductance))/resistance
    print(inductance, np.max(abs(i-expected))*resistance, i[-1], expected[-1], flush=True)
    assert len(t) == 30 and t[-1] == pytest.approx(.0015)
    assert np.max(abs(i-expected)) < .01/resistance
    assert i[-1] == pytest.approx(expected[-1], rel=.01)


def test_circuit_requires_conductor_and_one_source(tmp_path):
    with Service.blank(tmp_path/"invalid") as service:
        a = Author(service)
        a.interface("mf")
        a.interface("cir")
        a.insert("rectangle", w="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Air")
        a.assign("mf.coil", [1], N="100", cross_section="4[cm^2]")
        a.assign("cir.isource", [1], I0="1[A]")
        a.assign("cir.vsource", [1], V0="1[V]")
        diagnostics = a.science()["diagnostics"]
        assert any("positive conductivity" in d for d in diagnostics)
        assert any("exactly one" in d for d in diagnostics)


def test_massive_conductor(tmp_path):
    project = tmp_path/"massive"
    with Service.blank(project) as service:
        a = Author(service)
        target = prepare_coil(a, "stationary")
        def winding(area, node=None):
            a.edit("assign", kind="mf.coil", variant="massive", numbers=target, node=node,
                   build=a.shape["build"], fields={"cross_section":area})
        winding("1[cm^2]")
        assert any("domain area" in d for d in a.science()["diagnostics"])
        node = next(r["node"] for r in a.science()["rows"] if r["kind"] == "mf.coil")
        winding("4[cm^2]", node)
        a.assign("cir.resistor", R=".001[ohm]")
        a.assign("cir.vsource", target, V0="1[V]")
        a.size("5[mm]")
        job = solve(a)
    with Service(project) as service:
        a = Author(service)
        row = next(r for r in a.science()["rows"] if r["kind"] == "mf.coil")
        assert row["variant"] == "massive" and list(row["fields"]) == ["cross_section"]
        source, coil, resistor = a.call("run", run=job["run"])["result"]["circuit"]
        current = 1/(.001+1/(5.998e7*.0004))
        print(coil, current, flush=True)
        assert coil["current_A"] == pytest.approx(current, rel=1e-4)
        assert resistor["voltage_V"] == pytest.approx(.001*current, rel=1e-4)
