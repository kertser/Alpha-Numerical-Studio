import json
import struct
import time

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service
from studio.engineering.storage import transaction
from studio.engineering.sweeps import queue_state
from web.scene import Scene, render_data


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
