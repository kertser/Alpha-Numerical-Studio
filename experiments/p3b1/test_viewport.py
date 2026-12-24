"""Qualification gates for model operations behind CAD view controls."""
import pytest

from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service
from .test_model import Editor
from .test_imports import fixture, upload


def undo(e):
    e.call("undo", base=e.base, key=uid())
    e.refresh()


def test_transfer(tmp_path):
    with Service.blank(tmp_path/"cad") as s:
        e = Editor(s)
        source = e.edit("component", dimension="3D")
        e.edit("parameters", rows=[dict(name="side", expr="200[mm]")])
        a = e.insert("block", w="side")
        b = e.insert("cylinder")
        cut = e.insert("difference", input=[a], tools=[b])
        target = e.edit("component", dimension="3D")
        plane = e.edit("component", dimension="2D")
        def transfer(node, destination=target, mode="move"):
            return e.edit("transfer", node=node, destination=destination, mode=mode)
        start = e.base
        with pytest.raises(Error, match="referenced-feature"):
            transfer(a)
        with pytest.raises(Error, match="independent-feature"):
            transfer(cut)
        with pytest.raises(Error, match="incompatible-geometry"):
            transfer(a, plane, "copy")
        assert start == e.base
        clone = transfer(a, mode="copy")
        assert clone != a
        shape = e.build(target)
        assert shape["entities"]["domain"][0]["measure"] == pytest.approx(.2)
        assert shape["metrics"]["domain"][0]["centroid"] == pytest.approx([.1, .5, .5])
        assert sorted(abs(v) for v in shape["metrics"]["boundary"][0]["normal"]) == pytest.approx([0, 0, 1])
        e.edit("delete", node=cut)
        e.edit("configure", node=target, fields={"unit": "mm"})
        with pytest.raises(Error, match="incompatible-geometry"):
            transfer(a)
        undo(e)
        old = e.snap["nodes"]
        assert transfer(a) == a
        assert next(n for n in e.snap["nodes"] if n["node"] == a)["parent"] == target
        undo(e)
        assert old == e.snap["nodes"]
        assert source != target


def test_import_history(tmp_path):
    raw = fixture(tmp_path/"void.step", "void")
    with Service.blank(tmp_path/"cad") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        target = e.edit("component", dimension="3D")
        imp = e.insert("import", file=upload(e, raw, "step"))
        assert e.edit("transfer", node=imp, destination=target, mode="move") == imp
        shape = e.build(target)
        e.edit("selection", name="Shell", build=shape["build"], level="domain", numbers=[1])
        with pytest.raises(Error, match="named-reference"):
            e.edit("transfer", node=imp, destination=e.ids["geom1"], mode="move")
        e.edit("delete", node=imp)
        assert "Shell" in e.snap["selections"]
        with pytest.raises(Error, match="named-reference"):
            e.edit("delete", node=e.ids["comp2"])
        assert e.snap == e.call("snapshot")
        undo(e)
        assert imp in e.ids.values()
    with Service(tmp_path/"cad") as s:
        again = Editor(s).build(target)
        assert again["imports"][0]["asset"] == digest(raw)+".step"
        assert again["topology"] == shape["topology"]
        assert again["mappings"]["Shell"][0]["number"] == 1


def test_circular_metrics_and_disabled_prefix(tmp_path):
    import math

    with Service.blank(tmp_path/"inspection") as s:
        e = Editor(s)
        g = e.edit("component", dimension="3D")
        e.edit("configure", node=g, fields={"unit": "mm"})
        suppressed = e.insert("block")
        e.edit("disable", node=suppressed)
        part = e.insert("cylinder", r="3", h="8")
        shape = e.build(part)
        assert shape["metrics"]["domain"][0]["centroid"] == pytest.approx([0, 0, 4], abs=1e-10)
        circles = [i for i, m in enumerate(shape["metrics"]["edge"]) if m["radius"] is not None]
        assert len(circles) == 2
        for i in circles:
            assert shape["metrics"]["edge"][i]["radius"] == pytest.approx(3, abs=1e-10)
            assert shape["entities"]["edge"][i]["measure"] == pytest.approx(.006*math.pi, abs=1e-12)
        top = next(i for i, m in enumerate(shape["metrics"]["boundary"], 1)
                   if m["normal"] and m["centroid"][2] > 7)
        wp = e.insert("workplane", ptype="face", face=top, support=shape["build"])
        consumer = next(n for n in e.snap["nodes"] if n["node"] == wp)
        assert suppressed in consumer["uses"]
        with pytest.raises(Error, match="rebind-required"):
            e.edit("delete", node=suppressed)
        with pytest.raises(Error, match="rebind-required"):
            e.edit("delete-features", nodes=[suppressed, part])
        assert e.call("snapshot") == e.snap


def test_shared_volume_ownership(tmp_path):
    import math

    with Service.blank(tmp_path/"overlap") as service:
        e = Editor(service)
        e.edit("component", dimension="3D")
        block = e.insert("block")
        cylinder = e.insert("cylinder", x=".5", y=".5", z="-.4", r=".32", h="1.8")
        shape = e.build()
        entities = shape["entities"]
        faces, domains = entities["boundary"], entities["domain"]
        assert len(domains) == 4 and len(faces) == 13
        assert sum(len(f["up"]) == 2 for f in faces) == 3
        for d in domains:
            assert sorted(d["down"]) == [f["number"] for f in faces if d["number"] in f["up"]]
        parts = {o["owners"][0]: set(o["down"]) for o in entities["object"]}
        common = parts[block] & parts[cylinder]
        assert len(common) == 1
        area = math.pi * .32**2
        for group, expected in ((common, area), (parts[block], 1), (parts[cylinder], area*1.8)):
            actual = sum(d["measure"] for d in domains if d["number"] in group)
            assert actual == pytest.approx(expected, abs=1e-10)
        assert e.call("snapshot") == e.snap


def test_atomic_feature_selection(tmp_path):
    with Service.blank(tmp_path/"group") as service:
        e = Editor(service)
        g = e.edit("component", dimension="3D")
        a = e.insert("block")
        b = e.insert("cylinder")
        union = e.insert("union", input=[a, b])
        other = e.insert("block", x="2")
        e.edit("reorder", node=other, anchor=union, side="before")
        assert next(n for n in e.snap["nodes"] if n["node"] == union)["operands"]["input"] == [a, b]
        before = e.snap
        for selected, reason in [([a, b], "referenced-feature"), ([other, g], "protected-node")]:
            with pytest.raises(Error, match=reason):
                e.edit("delete-features", nodes=selected)
            assert before == e.call("snapshot")
        assert e.edit("delete-features", nodes=[a, union, b, a]) == g
        assert e.base == before["revision"] + 1
        assert other in e.ids.values() and not {a, union, b}.intersection(e.ids.values())
        undo(e)
        assert before["nodes"] == e.snap["nodes"]
        wp = e.insert("workplane")
        child = e.insert("rectangle", parent=wp)
        with pytest.raises(Error, match="select-nested-features"):
            e.edit("delete-features", nodes=[other, wp])
        e.edit("delete-features", nodes=[other, wp, child])
        assert not {other, wp, child}.intersection(e.ids.values())


def test_group_import_history(tmp_path):
    raw = fixture(tmp_path/"void.step", "void")
    with Service.blank(tmp_path/"imports") as service:
        e = Editor(service)
        e.edit("component", dimension="3D")
        imp = e.insert("import", file=upload(e, raw, "step"))
        block = e.insert("block", x="2")
        before = e.build()
        e.edit("delete-features", nodes=[imp, block])
        undo(e)
        after = e.build()
        assert before["topology"] == after["topology"]
        assert after["imports"][0]["asset"] == digest(raw)+".step"


def test_partition_hints_preserve_native_edges(tmp_path):
    with Service.blank(tmp_path/"edges") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        e.insert("block")
        e.insert("cylinder", x=".5", y=".5", z="-.4", r=".32", h="1.8")
        shape = e.build()
        edges = shape["entities"]["edge"]
        assert len(edges) == 19
        rims = [edge for edge in edges if len(edge["up"]) == 4]
        assert len(rims) == 2
        for rim in rims:
            pairs = shape["smooth"][str(rim["number"])]
            assert sorted(i for pair in pairs for i in pair) == sorted(rim["up"])
        assert digest(shape["entities"]) == shape["topology"]
        e.insert("cone", x=".5", y=".5", z="-.1", h="1.3")
        triple = e.build()
        assert len(triple["entities"]["object"]) == 3
        assert digest(triple["entities"]) == triple["topology"]
