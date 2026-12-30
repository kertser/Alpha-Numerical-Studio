import pytest

from experiments.p3b2.test_science import Author
from studio.engineering import domain_monitor
from studio.engineering.contracts import Error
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
