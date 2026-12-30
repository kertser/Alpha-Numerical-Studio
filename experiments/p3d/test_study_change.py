import pytest

from experiments.p3b2.test_science import Author
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_restore_study_inputs(tmp_path):
    root = tmp_path/"heater"
    with Service.blank(root) as service:
        a = Author(service)
        a.heat()
        a.interface("ec")
        a.interface("mp.jh")
        study = a.science()["study"]
        controls = dict(iterations=45, tolerance=1e-8, relaxation=.6)
        a.edit("configure-coupling", study=study, **controls)
        assert a.edit("change-study", study=study, kind="time") == study
        assert a.science()["coupling"] is None
        a.edit("configure-time", study=study, interval="0.02[s]", outputs=13, substeps=3, bdf="1")
        grid = a.science()["time"]
        with pytest.raises(Error, match="incompatible-study"):
            a.edit("change-study", study=study, kind="time")
        a.edit("change-study", study=study, kind="stationary")
        assert a.science()["coupling"] == dict(minimum=2, **controls)
    with Service(root) as service:
        a = Author(service)
        a.edit("change-study", study=study, kind="time")
        assert a.science()["time"] == grid
        a.call("model-history", base=a.base, direction="undo", key=uid())
        a.refresh()
        assert a.science()["coupling"] == dict(minimum=2, **controls)


def test_keep_active_sweep(tmp_path):
    with Service.blank(tmp_path/"series") as service:
        a = Author(service)
        a.heat()
        study = a.science()["study"]
        axes = [dict(name="length", values=["90[mm]", "105[mm]"])]
        a.edit("configure-sweep", study=study, mode="paired", axes=axes)
        assert "blocked" in a.science()["study_alternative"]
        with pytest.raises(Error, match="incompatible-study"):
            a.edit("change-study", study=study, kind="time")
        assert a.science()["sweep"]["axes"] == axes
        a.edit("configure-sweep", study=study, mode="paired", axes=[])
        assert a.science()["study_alternative"] == dict(kind="time")
        a.edit("change-study", study=study, kind="time")
        assert not a.science()["diagnostics"]
