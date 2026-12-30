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
        heat = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics.ht")
        currents = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics.ec")
        coupling_node = next(n for n in a.snap["nodes"] if n["kind"] == "mp.jh")
        coupling = coupling_node["node"]
        a.edit("disable", node=currents)
        projected = a.science()
        assert projected["solve_scope"]["node"] == currents
        assert projected["solve_scope"]["active_id"] == heat
        assert projected["coupling"] is None
        assert [s["interface"] for s in projected["settings"]] == ["ht"]
        assert not any("Enable Electric Currents" in message for message in projected["diagnostics"])
        assert coupling in {n["node"] for n in a.snap["nodes"]}
        a.edit("enable", node=currents)
        before = a.snap["model_hash"]
        assert any(coupling_node["label"] in effect for effect in a.science()["physics_lifecycle"][currents]["effects"])
        a.edit("remove-input", node=currents)
        nodes = {n["node"] for n in a.snap["nodes"]}
        assert {heat, study} <= nodes and not {currents, coupling} & nodes
        assert a.science()["coupling"] is None
        a.call("model-history", base=a.base, direction="undo", key=uid())
        a.refresh()
        assert a.snap["model_hash"] == before
        assert {heat, study, currents, coupling} <= {n["node"] for n in a.snap["nodes"]}
        a.edit("disable", node=coupling)
        assert a.science()["coupling"] is None
        assert any(coupling_node["label"] in message for message in a.science()["diagnostics"])
        a.edit("remove-input", node=coupling)
        nodes = {n["node"] for n in a.snap["nodes"]}
        assert {heat, currents, study} <= nodes and coupling not in nodes
        assert any("Add Joule heating" in message for message in a.science()["diagnostics"])


def test_standalone_physics_lifecycle_after_independent_edit(tmp_path):
    path = tmp_path / "solid-physics"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", h="10[mm]", d="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("solid.fixed", [1])
        a.edit("parameters", rows=[dict(name="probe_offset", expr="5[mm]")])
        a.prepare()
        solid = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics.solid")
        study = a.science()["study"]
        fixed = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "solid.fixed")
        a.edit("disable", node=solid)
        assert not a.science()["physics_lifecycle"][solid]["enabled"]
        assert any("Enable Solid Mechanics" in message for message in a.science()["diagnostics"])
        a.edit("enable", node=solid)
        prior = a.base
        a.edit("remove-input", node=solid)
        assert a.science()["study"] == study
        assert not {solid, fixed} & {n["node"] for n in a.snap["nodes"]}
    with Service(path) as service:
        a = Author(service)
        a.call("model-history", base=a.base, direction="undo", key=uid())
        a.refresh()
        assert {solid, fixed} <= {n["node"] for n in a.snap["nodes"]}
        assert a.snap["model_hash"] == a.call("revision", revision=prior)["model_hash"]
        a.call("model-history", base=a.base, direction="redo", key=uid())
        a.refresh()
        assert not {solid, fixed} & {n["node"] for n in a.snap["nodes"]}
        assert a.science()["study"] == study
