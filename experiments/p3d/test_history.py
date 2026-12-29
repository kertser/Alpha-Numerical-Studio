"""Persistent branching model history with immutable scientific revisions."""
import pytest

from experiments.p3b2.test_science import Author
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_model_history(tmp_path):
    path = tmp_path/"history"

    def move(direction, expected):
        request = dict(base=a.base, key=uid(), direction=direction)
        reply = a.call("model-history", **request)
        assert reply == a.call("model-history", **request)
        assert reply["revision"] == a.base+1
        assert reply["restored"] == expected
        a.refresh()
        assert a.snap["model_hash"] == a.call("revision", revision=expected)["model_hash"]

    with Service.blank(path) as service:
        a = Author(service)
        assert not a.snap["can_undo"] and not a.snap["can_redo"]
        with pytest.raises(Error, match="nothing-to-undo"):
            move("undo", 0)
        a.edit("component", dimension="2D")
        a.interface("tds")
        a.interface("time")
        assert a.base == 4
        move("undo", 3)
        move("undo", 2)
        assert a.snap["can_redo"] and a.snap["can_undo"]
        with pytest.raises(Error, match="stale"):
            a.call("model-history", base=4, direction="redo", key=uid())
    with Service(path) as service:
        a = Author(service)
        move("redo", 3)
        move("redo", 4)
        assert a.science()["time"]["bdf"] == "2"
        move("undo", 3)
        a.interface("stationary")
        branch = a.base
        assert not a.snap["can_redo"]
        with pytest.raises(Error, match="nothing-to-redo"):
            move("redo", 4)
        move("undo", 3)
        move("undo", 2)
        move("undo", 1)
        assert not a.snap["can_undo"]
        move("redo", 2)
        move("redo", 3)
        move("redo", branch)
        assert not a.snap["can_redo"]
        assert a.call("revision", revision=4)["model_hash"] != a.snap["model_hash"]


def test_stationary_coupling_history(tmp_path):
    path = tmp_path/"outer"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block", w="1[mm]", h="1[mm]", d="1[mm]")
        a.prepare()
        a.interface("stationary")
        study = a.science()["study"]
        assert a.science()["coupling"] is None
        settings = dict(iterations=50, tolerance=1e-8, relaxation=.65)
        with pytest.raises(Error, match="stationary-coupling-required"):
            a.edit("configure-coupling", study=study, **settings)
        a.interface("ec")
        a.interface("mp.jh")
        original = a.science()["coupling"]
        a.edit("configure-coupling", study=study, **settings)
        assert a.science()["coupling"] == dict(minimum=2, **settings)
        a.call("model-history", base=a.base, direction="undo", key=uid())
        a.refresh()
        assert a.science()["coupling"] == original
    with Service(path) as service:
        a = Author(service)
        a.call("model-history", base=a.base, direction="redo", key=uid())
        a.refresh()
        assert a.science()["coupling"] == dict(minimum=2, **settings)
