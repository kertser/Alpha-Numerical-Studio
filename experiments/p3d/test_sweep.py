import time

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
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
        for case in (2, 3):
            row = a.call("run", run=runs[case])
            assert row["status"] == "failed", row
            assert row["failure"]["code"] == "sweep-assignment-review"
            assert row["failure"]["diagnostics"]
        assert a.call("snapshot")["model_hash"] == original["model_hash"]
