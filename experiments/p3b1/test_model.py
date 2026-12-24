import pytest

from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


class Editor:
    def __init__(self, service):
        self.s = service
        self.refresh()

    def call(self, op, **kw):
        return self.s.execute(dict(version=1, project=self.s.project, op=op, **kw))

    def refresh(self):
        self.snap = self.call("snapshot")
        self.base = self.snap["revision"]
        self.ids = {n["tag"]: n["node"] for n in self.snap["nodes"]}

    def edit(self, op, **kw):
        request = dict(base=self.base, change=dict(op=op, **kw))
        preview = self.call("model-preview", **request)
        command = dict(**request, key=uid(), plan=preview["plan"])
        result = self.call("model-commit", **command)
        assert result == self.call("model-commit", **command)
        self.refresh()
        return result["focus"]

    def insert(self, kind, parent=None, support=None, **fields):
        return self.edit("insert", parent=parent or self.ids["geom1"], kind="geom."+kind,
                         fields=fields, support=support)

    def build(self, target=None):
        return self.call("construct", target=target or self.ids["geom1"], base=self.base, attempt=uid())


def test_model(tmp_path):
    with Service.blank(tmp_path/"cad") as service:
        e = Editor(service)
        assert "comp1" not in e.ids
        geom = e.edit("component", dimension="3D")
        choices = e.call("library", base=e.base, node=geom)
        assert "geom.block" in [k["kind"] for k in choices["kinds"]]
        e.edit("parameters", rows=[dict(name="side", expr="10[mm]")])
        a = e.insert("block", w="side")
        b = e.edit("duplicate", node=a)
        assert a != b
        e.edit("delete", node=b)
        assert e.insert("block") != b
        with pytest.raises(Error, match="dimension"):
            e.insert("block", w="1[s]")
        with pytest.raises(Error, match="parameters"):
            e.edit("parameters", rows=[dict(name="side", expr="side")])
        with pytest.raises(Error, match="unsupported-kind"):
            e.insert("circle")
        with pytest.raises(Error, match="unsupported-capability"):
            e.call("solve", base=e.base, study=a, key=uid())
        with pytest.raises(Error, match="stale"):
            e.call("library", base=1, node=geom)
        with pytest.raises(Error, match="forbidden"):
            service.agent(service.grant(e.base))(dict(version=1, project=service.project, op="snapshot"))
        assert e.call("snapshot") == e.snap
        e.call("undo", base=e.base, key=uid())
        e.refresh()
        assert b not in e.ids.values()
        e.call("undo", base=e.base, key=uid())
        assert len(e.call("snapshot")["nodes"]) == len(e.snap["nodes"])+1


def test_recover_after_writer_exit(tmp_path):
    import subprocess
    import sys

    root = tmp_path/"workspace"
    with Service.blank(root) as writer:
        e = Editor(writer)
        cmd = dict(base=e.base, change=dict(op="component", dimension="3D"))
        cmd.update(key=uid(), plan=e.call("model-preview", **cmd)["plan"])
        project = writer.project
    # Never close the writer. Simulate loss of the response just after commit.
    request = dict(project=project, version=1, op="model-commit", **cmd)
    code = """
import os, sys, json
from pathlib import Path
from studio.engineering.service import Service
s = Service(Path(sys.argv[1]))
s.execute(json.loads(sys.argv[2]))
os._exit(41)
"""
    import json
    assert subprocess.run([sys.executable, "-c", code, str(root), json.dumps(request)]).returncode == 41
    with Service(root) as writer:
        e = Editor(writer)
        assert e.base == 2
        assert writer.execute(request)["focus"] == e.ids["geom1"]
        with pytest.raises(Error, match="key-conflict"):
            writer.execute(dict(request, plan="0"*64))
        with pytest.raises(Error, match="stale"):
            writer.execute(dict(request, key=uid()))
        with pytest.raises(Error, match="forbidden"):
            writer.execute(dict(request, project=uid()))
        with pytest.raises(Error, match="malformed"):
            writer.execute(dict(request, patch={"props": {}}))
        assert e.snap == e.call("snapshot")


def test_descriptors_and_component_scope(tmp_path):
    from studio.engineering import contracts
    with Service.blank(tmp_path/"project") as s:
        e = Editor(s)
        solid = e.edit("component", dimension="3D")
        part = e.insert("block")
        build = e.build()
        e.edit("selection", build=build["build"], level="domain", name="First", numbers=[1])
        plane = e.insert("workplane")
        flat = e.edit("component", dimension="2D")
        for parent in (solid, plane, flat):
            lib = e.call("library", base=e.base, node=parent)
            contracts.CadLibrary.model_validate(lib)
            for kind in lib["kinds"]:
                menu = e.call("library", base=e.base, node=parent, kind=kind["kind"])
                contracts.CadLibrary.model_validate(menu)
        e.insert("rectangle", flat)
        other = e.build(flat)
        assert "First" not in other["mappings"]
        with pytest.raises(Error, match="missing-input"):
            e.insert("move", flat, input=[part])
        with pytest.raises(Error, match="build-previous-feature"):
            e.edit("selection", build=build["build"], name="Other", level="boundary", numbers=[1])
        contracts.CadBuild.model_validate(other)
        contracts.CadSnapshot.model_validate(e.snap)


def test_subtree_identity_and_enabled_state(tmp_path):
    with Service.blank(tmp_path/"project") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        plane = e.insert("workplane")
        one = e.insert("rectangle", plane)
        two = e.insert("circle", plane, x="0.5", y="0.5", r="0.1")
        cut = e.insert("difference", plane, input=[one], tools=[two])
        copy = e.edit("duplicate", node=plane)
        children = [n for n in e.snap["nodes"] if n["parent"] == copy]
        assert len(children) == 3
        new_ids = [n["node"] for n in children]
        assert set(new_ids).isdisjoint([one, two, cut])
        assert set(new_ids[:2]) <= set(children[-1]["uses"])
        e.edit("delete", node=plane)
        e.edit("rename", node=copy, label="Profile")
        e.edit("disable", node=copy)
        with pytest.raises(Error, match="invalid-build-target"):
            e.build(new_ids[-1])
        e.edit("enable", node=copy)
        assert e.build(new_ids[-1])["local"]
        assert any(n["label"] == "Profile" and n["node"] == copy for n in e.snap["nodes"])


def test_draft_quantities_are_scoped_read_only_and_match_native(tmp_path):
    with Service.blank(tmp_path/"draft") as writer:
        e = Editor(writer)
        g = e.edit("component", dimension="3D")
        e.edit("configure", node=g, fields={"unit": "mm"})
        table = [dict(name="span", expr="cos(0)*2[cm]", descr="Full width"),
                 dict(name="period", expr="3[s]"), dict(name="half", expr="span/2")]
        initial = e.snap
        draft = e.call("cad-evaluate", base=e.base, node=e.ids["param"], rows=table)
        assert draft["quantities"]["half"] == dict(unit="m", value=.01)
        assert e.call("snapshot") == initial
        e.edit("parameters", rows=table)
        kw = dict(node=g, base=e.base, kind="geom.block")
        q = e.call("cad-evaluate", **kw, expressions=dict(w="half", d="2", h="period", x="unknown"))
        assert q["quantities"] == dict(w=dict(value=10, unit="mm"), d=dict(value=2, unit="mm"))
        assert q["issues"]["h"] == "dimension" and "unknown" in q["issues"]["x"]
        with pytest.raises(Error, match="unknown-field"):
            e.call("cad-evaluate", **kw, expressions={"file":"0"})
        with pytest.raises(Error, match="dimension"):
            e.insert("block", w="period")
        e.insert("block", w="half", d="2")
        with pytest.raises(Error, match="stale"):
            e.call("cad-evaluate", **kw, expressions={"w":"1"})
    with Service(tmp_path/"draft") as writer:
        e = Editor(writer)
        assert e.snap["parameters"][0]["descr"] == "Full width"
        assert e.build()["entities"]["domain"][0]["measure"] == pytest.approx(20e-9)


def test_atomic_move_and_deletion_guards(tmp_path):
    root = tmp_path / "sequence"
    with Service.blank(root) as s:
        e = Editor(s)
        geom = e.edit("component", dimension="3D")
        a, b, c = e.insert("block"), e.insert("sphere"), e.insert("cylinder")
        cut = e.insert("difference", input=[a], tools=[c])
        plane = e.insert("workplane")
        circle = e.insert("circle", plane)
        start = e.base
        for node, anchor, side, error in [
            (a, cut, "after", "unavailable-input"), (a, circle, "after", "order"),
            (a, e.ids["fin"], "before", "order"), (geom, b, "after", "protected-node"),
        ]:
            with pytest.raises(Error, match=error):
                e.edit("reorder", node=node, anchor=anchor, side=side)
        with pytest.raises(Error, match="referenced-feature"):
            e.edit("delete", node=c)
        assert e.call("snapshot") == e.snap
        assert e.edit("reorder", node=c, anchor=a, side="before") == c
        assert e.base == start + 1
        expected = e.snap
    with Service(root) as s:
        e = Editor(s)
        assert e.snap == expected
        assert [n["node"] for n in e.snap["nodes"] if n["parent"] == geom][:3] == [c, a, b]
        e.call("undo", base=e.base, key=uid())
        e.refresh()
        assert [n["node"] for n in e.snap["nodes"] if n["parent"] == geom][:3] == [a, b, c]
        assert e.edit("delete", node=b) == c


def test_delete_component_scaffold(tmp_path):
    with Service.blank(tmp_path/"container") as service:
        e = Editor(service)
        geom = e.edit("component", dimension="3D")
        e.insert("block")
        e.edit("component", dimension="2D")
        old = dict(e.ids)
        for tag, code in (("comp1", "component-not-empty"), ("geom2", "protected-node"),
                          ("fin", "protected-node"), ("mesh2", "protected-node")):
            with pytest.raises(Error, match=code):
                e.edit("delete", node=e.ids[tag])
        assert e.edit("delete", node=old["comp2"]) == geom
        assert "geom2" not in e.ids
        e.call("undo", base=e.base, key=uid())
        e.refresh()
        assert old == e.ids
        e.edit("delete", node=old["comp2"])
        e.edit("component", dimension="2D")
        assert old["comp2"] != e.ids["comp2"]
        e.edit("delete", node=e.ids["comp2"])
        e.edit("delete", node=e.ids["blk1"])
        e.edit("delete", node=e.ids["comp1"])
        assert "comp1" not in e.ids
        e.edit("component", dimension="3D")
        assert e.ids["comp1"] != old["comp1"]
