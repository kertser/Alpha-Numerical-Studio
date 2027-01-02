import json
import math
import struct
import time

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service
from studio.engineering.storage import transaction
from studio.engineering.sweeps import queue_state
from web.scene import Scene, render_data


def test_transient_heat_sweep_compares_physical_time(tmp_path):
    path = tmp_path/"heat-sweep"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("ht")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.edit("parameters", rows=[dict(name="heater", expr="2e6[W/m^3]"), dict(name="period", expr="0.05[s]")])
        a.prepare()
        a.assign("material", [1], rho="1000", Cp="1000", k="10")
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", [1], Q0="heater")
        a.size("4[mm]")
        a.interface("time")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="period", outputs=4, substeps=2, bdf="2")
        axes = [dict(name="heater", values=["2e6[W/m^3]", "4e6[W/m^3]"]),
                dict(name="period", values=["0.05[s]", "0.1[s]"])]
        with pytest.raises(Error, match="time-range"):
            a.edit("configure-sweep", study=study, mode="paired", axes=[dict(name="period", values=["-0.1[s]"])])
        a.edit("configure-sweep", study=study, mode="paired", axes=axes)
        revision = a.base
        original = a.call("snapshot")["model_hash"]
        assert a.science()["sweep"]["transient"]
        for index, step in enumerate((.05, .1)):
            job = run_job(a, "solve-sweep-case", study=study, case=index)
            assert job["intent"]["output_schedule"]["coordinates"] == pytest.approx([step*i for i in range(1, 5)])
            output = job["result"]
            assert output["convergence"] in ("converged", "unknown") and output["returncode"] == 0
            for i, frame in enumerate(output["series"], 1):
                assert frame["source"]["quantity"]["time_s"] == pytest.approx(i*step)
                assert frame["values"]["volume_mean"] == pytest.approx(300.+2*(index+1)*i*step, abs=1e-6)
        assert a.call("snapshot")["model_hash"] == original
        assert a.science()["time"]["seconds"] == .05
    with Service(path) as service:
        a = Author(service)
        default = a.call("sweep-response", study=study, revision=revision)
        assert default["time_s"] == pytest.approx(.2)
        assert default["coordinates_s"] == pytest.approx([.05, .1, .15, .2, .3, .4])
        common = a.call("sweep-response", study=study, revision=revision, time_s=.1)["points"]
        assert [point["source"]["quantity"]["frame"] for point in common] == [1, 0]
        assert [point["measures"][0]["value"] for point in common] == pytest.approx([300.2, 300.4])
        early = a.call("sweep-response", study=study, revision=revision, time_s=.05)["points"]
        assert early[0]["measures"] and early[1]["measures"] == [] and "source" not in early[1]
        with pytest.raises(Error, match="missing-sweep-frame"):
            a.call("sweep-response", study=study, revision=revision, time_s=.08)


def test_transient_species_sweep_uses_native_domain_monitor(tmp_path):
    with Service.blank(tmp_path/"species-sweep") as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        a.edit("parameters", rows=[dict(name="decay", expr="1[1/s]")])
        a.prepare()
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant="galerkin",
               fields=dict(D="1e-5[m^2/s]", ux="0", uy="0", uz="0"))
        a.assign("tds.init", c0="2[mol/m^3]")
        a.assign("tds.reac", [1], k="decay", R0="0[mol/(m^3*s)]")
        a.size("5[mm]")
        a.interface("time")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="0.05[s]", outputs=4, substeps=4, bdf="2")
        a.edit("configure-sweep", study=study, mode="cartesian",
               axes=[dict(name="decay", values=["1[1/s]", "2[1/s]"])])
        for case in range(2):
            job = run_job(a, "solve-sweep-case", study=study, case=case)
            assert job["intent"]["output_schedule"]["monitor"]["field"] == "concentration"
            assert job["result"]["returncode"] == 0
        response = a.call("sweep-response", study=study, revision=a.base, time_s=.15)
        assert response["axes"] == [dict(name="decay", unit="1/s")]
        for rate, point in enumerate(response["points"], 1):
            assert point["source"]["quantity"]["frame"] == 2
            mean = point["measures"][0]
            assert mean["name"] == "Concentration · Domain mean" and mean["unit"] == "mol/m^3"
            assert mean["value"] == pytest.approx(2*math.exp(-rate*.15), rel=8e-4)
            assert point["method"].endswith("volume-weighted mean")


def test_transient_solid_sweep_compares_physical_time(tmp_path):
    path = tmp_path/"dynamic-sweep"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.edit("parameters", rows=[dict(name="traction", expr="1[MPa]"),
                                    dict(name="outputStep", expr="0.15[ms]")])
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="traction", Fy="0", Fz="0")
        a.assign("solid.damp", [1], alpha="1586[1/s]", beta="0")
        a.size("90[mm]")
        a.interface("time")
        study = a.science()["study"]
        a.edit("configure-dynamics", study=study, interval="outputStep", outputs=4, substeps=20, sine_frequency="630[Hz]")
        a.edit("configure-sweep", study=study, mode="paired",
               axes=[dict(name="traction", values=["1[MPa]", "2[MPa]"]),
                     dict(name="outputStep", values=["0.15[ms]", "0.30[ms]"])])
        revision = a.base
        original = a.call("snapshot")["model_hash"]
        for index, step in enumerate((.00015, .00030)):
            job = run_job(a, "solve-sweep-case", study=study, case=index)
            assert job["intent"]["output_schedule"]["coordinates"] == pytest.approx([step*i for i in range(1, 5)])
            assert job["result"]["returncode"] == 0
            assert job["result"]["series"][-1]["source"]["quantity"]["field"] == "displacement_norm"
        assert a.call("snapshot")["model_hash"] == original
    with Service(path) as service:
        a = Author(service)
        common = a.call("sweep-response", study=study, revision=revision, time_s=.0006)
        points = common["points"]
        assert [point["source"]["quantity"]["frame"] for point in points] == [3, 1]
        assert [point["source"]["quantity"]["time_s"] for point in points] == pytest.approx([.0006] * 2)
        amplitudes = []
        for point in points:
            metric = next(item for item in point["measures"] if item["name"] == "Displacement · x · Nodal maximum")
            archive = a.call("run", run=point["run"])["result"]
            frame = archive["series"][point["source"]["quantity"]["frame"]]
            assert metric["unit"] == "m"
            assert metric["value"] == frame["statistics"]["displacement"]["x"]["maximum"] > 1e-6
            amplitudes.append(metric["value"])
        assert amplitudes[1] / amplitudes[0] == pytest.approx(2., rel=.01)
        early = a.call("sweep-response", study=study, revision=revision, time_s=.00015)["points"]
        assert early[0]["measures"] and early[1]["measures"] == [] and "source" not in early[1]


def test_harmonic_solid_sweep_compares_shared_frequency(tmp_path):
    from tests.test_solid_dynamics import ALPHA, BETA, exact_tip

    path = tmp_path/"harmonic-sweep"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.edit("parameters", rows=[dict(name="probeFrequency", expr="600[Hz]"),
                                    dict(name="traction", expr="1[MPa]")])
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="traction", Fy="0", Fz="0")
        a.assign("solid.damp", [1], alpha=f"{ALPHA}[1/s]", beta=f"{BETA}[s]")
        a.size("50[mm]")
        a.interface("freq")
        study = a.science()["study"]
        a.edit("configure-frequency", study=study, frequencies=["probeFrequency", "1[kHz]"])
        with pytest.raises(Error, match="invalid-frequencies"):
            a.edit("configure-sweep", study=study, mode="paired",
                   axes=[dict(name="probeFrequency", values=["1000[Hz]"])])
        a.edit("configure-sweep", study=study, mode="paired", axes=[
            dict(name="traction", values=["1[MPa]", "2[MPa]"]),
            dict(name="probeFrequency", values=["600[Hz]", "800[Hz]"]),
        ])
        revision = a.base
        original = a.call("snapshot")["model_hash"]
        for index, hz in enumerate((600., 800.)):
            job = run_job(a, "solve-sweep-case", study=study, case=index)
            assert job["intent"]["output_schedule"] == dict(kind="frequency", coordinates=[hz, 1000.])
            assert job["result"]["returncode"] == 0
        assert a.call("snapshot")["model_hash"] == original
    with Service(path) as service:
        a = Author(service)
        shared = a.call("sweep-response", study=study, revision=revision)
        assert shared["frequencies_Hz"] == [600., 800., 1000.]
        assert shared["frequency_Hz"] == 1000.
        for factor, point in enumerate(shared["points"], 1):
            assert point["source"]["quantity"]["frame"] == 1
            assert point["source"]["quantity"]["frequency_Hz"] == 1000.
            metrics = {measure["name"]: measure["value"] for measure in point["measures"]}
            expected = factor * abs(exact_tip(1000., ALPHA, BETA))
            for name in ("x amplitude", "Cycle peak vector norm"):
                assert metrics[f"Displacement · {name} · Nodal maximum"] == pytest.approx(expected, rel=5e-4)
        partial = a.call("sweep-response", study=study, revision=revision, frequency_Hz=600)["points"]
        assert partial[0]["source"]["quantity"]["frame"] == 0 and partial[0]["measures"]
        assert not partial[1]["measures"] and "source" not in partial[1]
        with pytest.raises(Error, match="missing-sweep-frame"):
            a.call("sweep-response", study=study, revision=revision, frequency_Hz=700)
        with pytest.raises(Error, match="unexpected-frame"):
            a.call("sweep-response", study=study, revision=revision, time_s=.1)


@pytest.mark.parametrize("dimension", ("2D", "3D"))
def test_acoustic_sweep_compares_pressure_amplitude_and_rms(tmp_path, dimension):
    with Service.blank(tmp_path/"acoustic-sweep") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="1[m]", h="50[mm]")
        else:
            a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.edit("parameters", rows=[dict(name="lowFrequency", expr="100[Hz]"),
                                    dict(name="inletPressure", expr="1[Pa]")])
        a.prepare()
        a.interface("acpr")
        a.assign("material", [1], library="Air")
        ends = sorted(a.shape["entities"]["boundary"], key=lambda face: face["bounds"][0]+face["bounds"][3])
        a.assign("acpr.pressure", [ends[0]["number"]], p0="inletPressure")
        a.assign("acpr.pwr", [ends[-1]["number"]])
        a.size("50[mm]")
        a.interface("freq")
        study = a.science()["study"]
        a.edit("configure-frequency", study=study, frequencies=["lowFrequency", "200[Hz]"])
        a.edit("configure-sweep", study=study, mode="paired", axes=[
            dict(name="inletPressure", values=["1[Pa]", "2[Pa]"]),
            dict(name="lowFrequency", values=["100[Hz]", "150[Hz]"]),
        ])
        for index, hz in enumerate((100., 150.)):
            job = run_job(a, "solve-sweep-case", study=study, case=index)
            assert job["intent"]["output_schedule"] == dict(kind="frequency", coordinates=[hz, 200.])
            assert job["result"]["returncode"] == 0
        report = a.call("sweep-response", study=study, revision=a.base)
        assert report["frequencies_Hz"] == [100., 150., 200.] and report["frequency_Hz"] == 200.
        for amplitude, point in enumerate(report["points"], 1):
            assert point["source"]["quantity"]["field"] == "pressure_amplitude"
            assert point["source"]["quantity"]["frame"] == 1
            measures = {item["name"]: item["value"] for item in point["measures"]}
            for extreme in ("minimum", "maximum"):
                assert measures[f"Acoustic pressure · Amplitude · Nodal {extreme}"] == pytest.approx(amplitude, rel=1e-3)
                assert measures[f"Acoustic pressure · RMS · Nodal {extreme}"] == pytest.approx(amplitude/math.sqrt(2), rel=1e-3)
        partial = a.call("sweep-response", study=study, revision=a.base, frequency_Hz=150)["points"]
        assert not partial[0]["measures"] and "source" not in partial[0]
        assert partial[1]["source"]["quantity"]["frame"] == 0


def test_parameter_sweep_pins_cases_and_rechecks_assignments(tmp_path):
    root = tmp_path / "sweep"
    with Service.blank(root) as service:
        a = Author(service)
        a.heat()
        a.edit("parameters", rows=[
            dict(name="length", expr="100[mm]"),
            dict(name="hotend", expr="310[K]"),
        ])
        a.prepare()
        hot = next(row for row in a.science()["rows"]
                   if row["kind"] == "ht.temperature" and row["fields"]["T0"] == "310[K]")
        a.assign("ht.temperature", hot["selection"]["entities"], node=hot["node"], T0="hotend")
        study = a.science()["study"]
        hot_axis = dict(name="hotend", values=["310[K]", "330[K]"])
        width_axis = dict(name="length", values=["100[mm]", "120[mm]"])
        with pytest.raises(Error, match="sweep-parameter-units"):
            a.edit("configure-sweep", study=study, mode="paired", axes=[dict(name="hotend", values=["3[m]"])])
        with pytest.raises(Error, match="unpaired-sweep"):
            a.edit("configure-sweep", study=study, mode="paired",
                   axes=[hot_axis, dict(width_axis, values=["100[mm]"])])
        a.edit("configure-sweep", study=study, mode="cartesian", axes=[width_axis, hot_axis])
        view = a.science()
        assert len(view["sweep"]["cases"]) == 4
        original = a.snap
        first = run_job(a, "solve-sweep-case", study=study, case=0)
        args = dict(base=a.base, key=uid(), study=study, action="run")
        queued = a.call("control-sweep", **args)
        assert a.call("control-sweep", **args) == queued
        assert a.call("control-sweep", base=a.base, key=uid(), study=study, action="pause")["status"] == "paused"
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        with transaction(root, False) as db:
            status = queue_state(db)
            if status["attempt_status"] == "completed":
                assert db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 2
                break
        time.sleep(.2)
    assert status["status"] == "paused" and status["attempt_status"] == "completed", status
    with Service(root) as service:
        a = Author(service)
        assert a.call("control-sweep", base=a.base, key=uid(), study=study, action="resume")["status"] == "running"
    # Both topology-changed cases must be attempted even when there is no client or host session.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        with transaction(root, False) as db:
            status = queue_state(db)
        if status["status"] == "completed":
            break
        time.sleep(.2)
    assert status["status"] == "completed", status
    with Service(root) as service:
        a = Author(service)
        view = a.science()
        assert len(view["sweep"]["cases"]) == 4
        runs = {item["sweep"]["index"]: item["run"] for item in view["runs"] if "sweep" in item}
        assert set(runs) == {0, 1, 2, 3}
        assert first["run"] == runs[0] and queued["run"] == runs[1]
        for case, expected in [(0, 300.), (1, 310.)]:
            result = a.call("run", run=runs[case])
            assert result["result"]["values"]["volume_mean"] == pytest.approx(expected, abs=1e-5)
            assert result["result"]["convergence"] == "converged"
            assert result["result"]["sweep"]["si"]["hotend"] == 2 * expected - 290
            source = result["result"]["source"]
            scene = render_data(service, Scene(
                version=1, op="scene", project=service.project, revision=a.base,
                run=result["run"], artifact=source["artifact"],
            ))
            assert scene
            if case == 1:
                cut = dict(normal=[1, 0, 0], position=.5, additional=[.25, .75])
                sections = render_data(service, Scene(
                    version=1, op="scene", project=service.project, revision=a.base,
                    run=result["run"], artifact=source["artifact"], cut=cut,
                    evaluation=dict(field="temperature", checksum=source["field_hash"], name="temperature", derived=False),
                ))
                size, = struct.unpack_from("<I", sections)
                manifest = json.loads(sections[4:4+size])
                assert manifest["hash"] == digest(sections[4+size:])
                assert manifest["representation"] == "Parallel sections"
                assert sum(row["triangles"] for row in manifest["sections"]) == manifest["triangles"]
                assert [row["offset"] for row in manifest["sections"]] == pytest.approx([.05, .025, .075])
                assert [row["area"] for row in manifest["sections"]] == pytest.approx([.0002] * 3)
                assert [row["mean"] for row in manifest["sections"]] == pytest.approx([310., 320., 300.])
                volume = render_data(service, Scene(
                    version=1, op="scene", project=service.project, revision=a.base,
                    run=result["run"], artifact=source["artifact"], volume=48,
                ))
                size, = struct.unpack_from("<I", volume)
                manifest = json.loads(volume[4:4+size])
                grid = manifest["volumeGrid"]
                nx, ny, nz = grid["dimensions"]
                assert nx == 48 and grid["valid"] == nx*ny*nz
                assert manifest["hash"] == digest(volume[4+size:])
                tail = len(volume) - 5*nx*ny*nz
                for i in range(nx):
                    index = i + nx*(ny//2 + ny*(nz//2))
                    normalized, = struct.unpack_from("<f", volume, tail + 4*index)
                    x = grid["origin"][0] + grid["spacing"][0]*i
                    assert 290 + 40*normalized == pytest.approx(330 - 400*x, abs=3e-6)
                assert all(value == 255 for value in volume[-nx*ny*nz:])
        for case in (2, 3):
            row = a.call("run", run=runs[case])
            assert row["status"] == "failed", row
            assert row["failure"]["code"] == "sweep-assignment-review"
            assert row["failure"]["diagnostics"]
        review = a.call("sweep-review", run=runs[2])
        build = review["build"]
        packet = render_data(service, Scene(version=1, op="scene", project=service.project, revision=a.base,
                                            build=build["build"], sweep_review=runs[2]))
        assert digest(packet) == build["packet"]
        inputs = {row["node"]: row for row in view["rows"]}
        choices = {}
        for row in review["rows"]:
            if row["level"] == "domain":
                choices[row["node"]] = [1]
            else:
                field = inputs[row["node"]]["fields"]["T0"]
                x = 0 if field == "hotend" else .12
                choices[row["node"]] = [boundary["number"] for boundary in build["entities"]["boundary"]
                                        if abs(boundary["bounds"][0]-x) < 1e-9 and abs(boundary["bounds"][3]-x) < 1e-9]
        saved = a.call("save-sweep-repair", base=a.base, key=uid(), run=runs[2], previous=0, selections=choices)
        assert saved == {"case": 2, "version": 1}
        with pytest.raises(Error, match="stale-case-repair"):
            a.call("save-sweep-repair", base=a.base, key=uid(), run=runs[2], previous=0, selections=choices)
        retry = run_job(a, "solve-sweep-case", study=study, case=2)
        assert retry["result"]["values"]["volume_mean"] == pytest.approx(300., abs=1e-5)
        assert a.call("run", run=runs[3])["status"] == "failed"
        assert a.call("snapshot")["model_hash"] == original["model_hash"]
        chart = a.call("sweep-response", revision=a.base, study=study)
        assert chart["axes"] == [dict(name="length", unit="m"), dict(name="hotend", unit="K")]
        assert chart["mode"] == "cartesian"
        assert [point["status"] for point in chart["points"]] == ["converged"]*3 + ["failed"]
        for point, expected in zip(chart["points"], (300., 310., 300.)):
            assert point["si"]["hotend"] == 2*expected - 290.
            assert point["measures"][0]["value"] == pytest.approx(expected, abs=1e-5)
            assert point["measures"][0]["unit"] == "K"
            assert point["measures"][-1]["value"] == pytest.approx(point["si"]["hotend"], abs=1e-5)
        assert chart["points"][2]["run"] == retry["run"]
        assert chart["points"][2]["repair"] == 1
        assert chart["points"][3]["measures"] == []
        result = a.call("run", run=runs[0])["result"]
        field = result["fields"][0]
        source = dict(run=runs[0], revision=a.base, artifact=result["source"]["artifact"],
                      field=field["name"], mesh=field["mesh"], checksum=field["hash"], name="temperature", derived=False)
        options = a.call("analysis-references", source=source)
        assert options["primary_case"]["index"] == 0
        ref = next(r["source"] for r in options["references"] if r["case"]["index"] == 1)
        profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, reference=ref,
                         start_m=[0, .01, .005], end_m=[.1, .01, .005], count=11, comparison_view="difference"))
        stats = profile["difference_statistics"]
        assert stats["max_absolute_index"] == 0
        assert stats["max_absolute"] == pytest.approx(20.)
        assert stats["mean_absolute"] == pytest.approx(10., abs=1e-5)
        with transaction(root, True) as db:
            previous = db.execute("SELECT seal FROM jobs WHERE run=?", (retry["run"],)).fetchone()[0]
            db.execute("UPDATE jobs SET seal='damaged' WHERE run=?", (retry["run"],))
        try:
            with pytest.raises(Error, match="integrity"):
                a.call("sweep-response", revision=a.base, study=study)
        finally:
            with transaction(root, True) as db:
                db.execute("UPDATE jobs SET seal=? WHERE run=?", (previous, retry["run"]))
