import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering import domain_monitor
from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service


def test_monitor_plan_and_opt_out(tmp_path):
    with Service.blank(tmp_path/"trial") as service:
        a = Author(service)
        a.heat()
        study = a.science()["study"]
        a.edit("change-study", study=study, kind="time")
        grid = dict(study=study, interval="(50[ms])*4/2", outputs=5, substeps=4, bdf="2")
        a.edit("configure-time", **grid, monitor=True)
        plan = a.science()["output_schedule"]
        assert plan["coordinates"][-1] == .5
        assert plan["monitor"] == dict(count=20, interval_s=.025, field="temperature", unit="K", measure="volume")
        a.edit("configure-time", **grid, monitor=False)
        a.edit("change-study", study=study, kind="stationary")
        a.edit("change-study", study=study, kind="time")
        assert "monitor" not in a.science()["output_schedule"]


def test_monitor_data_are_checked(tmp_path):
    plan = dict(count=2, interval_s=.1, field="temperature")
    folder = tmp_path/"results"
    folder.mkdir()
    log = folder/"monitor.dat"
    names = folder/"monitor.dat.names"
    names.write_text("Variables in columns of matrix:\n 1: value: time scalar variable\n"
                     " 2: min: temperature\n 3: int mean: temperature\n 4: max: temperature\n")
    first = ".1 300 301 302\n"
    log.write_text(first+".2 300 30")
    assert domain_monitor.read(tmp_path, plan, partial=True) == [[.1, 300, 301, 302]]
    for last in ("", ".1 300 300 300", ".2 300 nan 300", ".2 301 300 299", ".2 300 301"):
        log.write_text(first+last)
        with pytest.raises(Error, match="monitor-mismatch"):
            domain_monitor.read(tmp_path, plan)
    log.write_text(first+".2 300 302 304\n")
    assert domain_monitor.read(tmp_path, plan)[1] == [.2, 300, 302, 304]
    names.write_text(names.read_text().replace("temperature", "pressure"))
    with pytest.raises(Error, match="monitor-mismatch"):
        domain_monitor.read(tmp_path, plan)


def test_native_boundary_heat_monitors_have_independent_substep_output(tmp_path):
    with Service.blank(tmp_path/"heat-monitors") as service:
        a = Author(service)
        a.heat()
        view = a.science()
        study = view["study"]
        material = next(n for n in view["rows"] if n["kind"] == "material")
        a.assign("material", [1], node=material["node"], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="1[J/(kg*K)]")
        monitors = [node["node"] for node in a.science()["rows"] if node["kind"] == "ht.temperature"]
        assert len(monitors) == 2
        a.edit("change-study", study=study, kind="time")
        config = dict(study=study, interval="2[s]", outputs=3, substeps=4, monitor=False, bdf="2")
        with pytest.raises(Error, match="heat-monitor-selection"):
            a.edit("configure-time", **config, heat_monitors=monitors[:1]*2)
        a.edit("configure-time", **config, heat_monitors=monitors)
        view = a.science()
        plan = view["output_schedule"]
        assert plan["coordinates"] == [2, 4, 6] and "monitor" not in plan
        assert [item["node"] for item in view["time"]["heat_monitors"] if item["selected"]] == monitors
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=study, mesh=mesh)
        assert job["intent"]["output_schedule"] == plan
        history = job["result"]["heat_monitors"]
        assert len(history) == 2
        for monitor, result in zip(plan["heat_monitors"], history, strict=True):
            assert all(result[key] == value for key, value in monitor.items())
            assert monitor["unit"] == "W"
            assert [row[0] for row in result["samples"]] == [i/2 for i in range(1, 13)]
            assert result["checksum"] == digest(result["samples"])
        assert history[0]["samples"][-1][1] == pytest.approx(-.4, rel=.01)
        assert history[1]["samples"][-1][1] == pytest.approx(.4, rel=.01)
        assert "domain_history" not in job["result"]
        source = dict(run=job["run"], revision=job["revision"], artifact=job["result"]["source"]["artifact"])
        spec = dict(kind="thermal-reaction", monitor=history[0]["tag"], source=source, quantity="power")
        report = a.call("evaluate-analysis", spec=spec)
        assert report["heat_monitor"]["checksum"] == history[0]["checksum"]
        assert [sample["frame"] for sample in report["samples"]] == [-1, -1, -1, 0, -1, -1, -1, 1, -1, -1, -1, 2]
        assert [sample["value"] for sample in report["samples"]] == [value for _, value in history[0]["samples"]]
        energy = a.call("evaluate-analysis", spec=dict(spec, quantity="energy"))
        assert energy["thermal_reaction"]["unit"] == "J" and energy["samples"][0]["value"] == 0
        assert energy["samples"][-1]["value"] == pytest.approx(sum(
            (previous[1]+current[1])/2*(current[0]-previous[0])
            for previous, current in zip(history[0]["samples"], history[0]["samples"][1:])))
        a.edit("configure-time", **config, heat_monitors=[])
        assert "heat_monitors" not in a.science()["output_schedule"]
