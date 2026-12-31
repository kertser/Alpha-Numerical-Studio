"""3D axial response using the legacy damped phasor benchmark and tolerances."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from tests.test_solid_dynamics import FREQS, F1, ALPHA, BETA, exact_tip
from web.scene import Scene, render_data


def test_rod(tmp_path):
    project = tmp_path/"rod"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="1[MPa]", Fy="0", Fz="0")
        with pytest.raises(Error, match="range"):
            a.assign("solid.damp", [1], alpha="-1[1/s]", beta="0")
        a.assign("solid.damp", [1], alpha=f"{ALPHA}[1/s]", beta=f"{BETA}[s]")
        a.size("30[mm]")
        a.interface("freq")
        study = a.science()["study"]
        for values, reason in [(["0"], "invalid-frequencies"), (["1[kHz]", "1000[Hz]"], "invalid-frequencies"),
                               (["1[m]"], "dimension")]:
            with pytest.raises(Error, match=reason):
                a.edit("configure-frequency", frequencies=values, study=study)
        frequencies = [f"{f}[Hz]" for f in FREQS]
        a.edit("configure-frequency", frequencies=frequencies, study=study)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        assert a.science()["frequency"] == frequencies
        result = a.call("run", run=job["run"])["result"]
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, (row, f) in enumerate(zip(result["series"], FREQS, strict=True)):
            field = next(record for record in row["fields"] if record["name"] == "displacement_phasor")
            assert field["axes"]["frequency_Hz"] == pytest.approx(f)
            query = dict(**addr, mesh=field["mesh"], field="displacement_phasor", checksum=field["hash"])
            stats = a.call("nodal-statistics", **query, frame=i)
            if i == 0:
                spec = dict(kind="profile", source=dict(query, name="Magnitude", derived=True, frame=0),
                            history_axis="frequency", phasor_view="polar", phasor="phase", phasor_axis="x", start_m=[1., .025, .025])
                samples = a.call("evaluate-analysis", spec=spec)["samples"]
                assert len(samples) == len(FREQS)
                for sample, hz in zip(samples, FREQS, strict=True):
                    expected = exact_tip(hz, ALPHA, BETA)
                    c = sample["complex"]
                    assert abs(c["real"] + 1j*c["imaginary"] - expected) <= 2e-4*abs(expected)
                    assert c["rms"] == pytest.approx(abs(expected)/np.sqrt(2), rel=2e-4)
                    assert sample["value"] == pytest.approx(np.angle(expected, deg=True), abs=.02)
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(spec, phasor_axis=None))
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(spec, phasor=None, phasor_axis=None))
                for key, unit, derivative in (
                    ("solid_velocity_phasor", "m/s", lambda w: 1j*w),
                    ("solid_acceleration_phasor", "m/s^2", lambda w: -w*w),
                ):
                    record = next(r for r in row["fields"] if r["name"] == key)
                    assert record["unit"] == unit
                    assert record["mesh"] == field["mesh"] and record["native"] == field["native"]
                    source = dict(spec["source"], field=key, checksum=record["hash"], name="Peak vector norm")
                    motion = a.call("evaluate-analysis", spec=dict(spec, source=source))
                    for entry, hz, saved in zip(motion["samples"], FREQS, result["series"], strict=True):
                        expected = derivative(2*np.pi*hz)*exact_tip(hz, ALPHA, BETA)
                        compare = entry["complex"]
                        assert abs(compare["real"]+1j*compare["imaginary"]-expected) <= 2e-4*abs(expected)
                        assert compare["rms"] == pytest.approx(abs(expected)/np.sqrt(2), rel=2e-4)
                        assert np.angle(np.exp(1j*np.radians(compare["phase"]-np.angle(expected, deg=True))),
                                        deg=True) == pytest.approx(0, abs=.02)
                        assert entry["source"]["evaluation"]["checksum"] == next(
                            d["hash"] for d in saved["fields"] if d["name"] == key)
                    sample = a.call("spatial-samples", **source, start_m=spec["start_m"])["samples"][0]
                    assert sample["value"] == pytest.approx(motion["samples"][0]["complex"]["amplitude"], rel=1e-9)
            tips = []
            for start in range(0, stats["total"], 1024):
                samples = a.call("native-samples", **query, frame=i, start=start,
                                 count=min(1024, stats["total"]-start))
                rows = np.frombuffer(base64.b64decode(samples["binary"]), dtype="<f8").reshape(-1, 9)
                tips.extend(rows[np.isclose(rows[:, 0], 1)])
            assert len(tips) >= 3
            u = np.mean([p[3]+1j*p[6] for p in tips])
            exact = exact_tip(f, ALPHA, BETA)
            print(f, u, abs(u-exact)/abs(exact), flush=True)
            assert abs(u-exact) <= 2e-4*abs(exact)
            if f == F1:
                assert abs(u.real) < .05*abs(u.imag)
                packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
                assert row["source"]["field_hash"].encode() in packet


def test_complex_reading():
    from studio.engineering.fields import complex_reading

    assert complex_reading([0, 0])["phase"] is None
    assert complex_reading([0, -1])["phase"] == -90.
    pair = complex_reading([-3., 4.])
    assert pair["amplitude"] == 5.
    assert pair["rms"] == pytest.approx(5 / np.sqrt(2))
    assert pair["phase"] == pytest.approx(126.86989764584402)


def test_motion_vector_peak():
    from studio.engineering.fields import POINT, nodal_columns

    key = "solid_acceleration_phasor"
    record = dict(name=key, components=POINT[key][2])
    # Circular motion has constant norm. A line has a larger peak than its RMS.
    arrays = np.array([[3., 0., 0., 0., -3., 0.], [0., 0., -3., 0., 0., 4.], [0.]*6])
    values = {name: column for name, column, _ in nodal_columns(record, arrays, np.zeros((3, 3)))}
    np.testing.assert_allclose(values["Peak vector norm"], [3., 5., 0.])
    np.testing.assert_allclose(values["Vector RMS"], [3., 5./np.sqrt(2), 0.])
