import base64
import math

import numpy as np
import pytest

from studio.core import geometry, tutorial_busbar, deps
from studio.engineering import cad
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service
from studio.engineering.storage import load
from web.scene import Scene, render_data

from .test_model import Editor


def near(x, y):
    np.testing.assert_allclose(x, y, rtol=1e-10, atol=1e-12)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_partition_preserves_domains_and_trims_cutting_tools(tmp_path, dimension):
    with Service.blank(tmp_path/"partition") as service:
        e = Editor(service)
        e.edit("component", dimension=dimension)
        if dimension == "3D":
            body = e.insert("block", w="100[mm]", d="20[mm]", h="10[mm]")
            cutter = e.insert("workplane", plane="yz", offset="35[mm]")
            e.insert("rectangle", cutter, x="-4[mm]", y="-5[mm]", w="28[mm]", h="20[mm]")
            volumes = [.000007, .000013]
            interface = .0002
        else:
            body = e.insert("rectangle", w="100[mm]", h="20[mm]")
            cutter = e.insert("paramcurve", npts=2, ctype="polyline",
                              xexpr="35[mm]", yexpr="-10[mm]+s*40[mm]")
            volumes = [.0007, .0013]
            interface = .02
        partition = e.insert("partition", input=[body], tools=[cutter])
        scene = e.build()
        domains = scene["entities"]["domain"]
        interior, = [edge for edge in scene["entities"]["boundary"] if len(edge["up"]) == 2]
        assert all(edge["up"] for edge in scene["entities"]["boundary"])
        assert all(domain["owners"] == [partition] for domain in domains)
        assert scene["entities"]["object"][0]["down"] == [1, 2]
        near([domain["measure"] for domain in domains], volumes)
        near(interior["measure"], interface)
        centre = scene["metrics"]["boundary"][interior["number"]-1]["centroid"]
        near(centre[0], 0.035)
        if dimension == "3D":
            e.edit("configure", node=cutter, fields=dict(plane="yz",offset="110[mm]"))
        else:
            e.edit("configure", node=cutter, fields=dict(xexpr="110[mm]"))
        with pytest.raises(Error, match="geometry-failed") as failure:
            e.build()
        assert "do not divide" in failure.value.details["reason"]


def test_composed_geometry_selections_recompute_after_parameter_change(tmp_path):
    with Service.blank(tmp_path/"sets") as service:
        e = Editor(service)
        e.edit("component", dimension="2D")
        e.edit("parameters", rows=[dict(name="secondX", expr="140[mm]")])
        e.insert("rectangle", w="100[mm]", h="40[mm]")
        e.insert("rectangle", x="secondX", y="80[mm]", w="10[mm]", h="10[mm]")
        left = e.insert("boxsel", level="boundary", xmax="20[mm]")
        bottom = e.insert("boxsel", level="boundary", ymax="10[mm]")
        crossing = e.insert("boxsel", level="boundary", xmax="10[mm]", cond="intersects")
        union = e.insert("setsel", level="boundary", operation="union", sets=[left, bottom])
        e.insert("setsel", level="boundary", operation="intersection", sets=[union, crossing])
        e.insert("setsel", level="boundary", operation="difference", sets=[union], subtract_sets=[left])
        e.insert("setsel", level="boundary", operation="complement", sets=[union])
        first = e.build()
        named = first["named"]
        original = set(named["setsel1"]["numbers"])
        assert len(original) == 2
        assert set(named["setsel2"]["numbers"]) == original
        assert named["setsel3"] == named["boxsel2"]
        assert set(named["setsel4"]["numbers"]) == set(range(1, 9)) - original
        with pytest.raises(Error, match="referenced-feature"):
            e.edit("delete", node=left)
        e.edit("selection", name="Reviewed ports", build=first["build"], level="boundary",
               numbers=sorted(original))
        e.edit("parameters", rows=[dict(name="secondX", expr="-40[mm]")])
        second = e.build()
        named = second["named"]
        assert len(named["setsel1"]["numbers"]) == 6
        assert named["setsel2"] == named["setsel1"]
        assert named["setsel3"] == named["boxsel2"]
        assert len(named["setsel4"]["numbers"]) == 2
        assert len(second["mappings"]["Reviewed ports"]) == 2


def test_radial_geometry_selections_use_native_centroids_and_box_extents(tmp_path):
    with Service.blank(tmp_path/"radial") as service:
        e = Editor(service)
        e.edit("component", dimension="3D")
        e.edit("parameters", rows=[dict(name="probeX", expr="0[mm]")])
        e.insert("block", w="20[mm]", d="10[mm]", h="10[mm]", y="-5[mm]", z="-5[mm]")
        e.insert("ballsel", r="1[mm]", x="probeX")
        e.insert("ballsel", r="1[mm]", x="probeX", cond="inside")
        e.insert("ballsel", r="1[mm]", x="probeX", cond="intersects")
        ring = e.insert("cylsel", level="point", axis="x", r="8[mm]", rin="6[mm]", zbot="-1[mm]", ztop="1[mm]")
        first = e.build()
        named = first["named"]
        left, = [face["number"] for face in first["entities"]["boundary"] if face["bounds"][3] < .001]
        assert named["ballsel1"]["numbers"] == named["ballsel3"]["numbers"] == [left]
        assert named["ballsel2"]["numbers"] == []
        assert named["cylsel1"]["numbers"] == [point["number"] for point in first["entities"]["point"]
                                               if point["bounds"][0] < .001]
        assert len(named["cylsel1"]["numbers"]) == 4
        e.edit("parameters", rows=[dict(name="probeX", expr="20[mm]")])
        second = e.build()
        right, = [face["number"] for face in second["entities"]["boundary"] if face["bounds"][0] > .019]
        assert second["named"]["ballsel1"]["numbers"] == [right]
        assert second["entities"] == first["entities"]
        e.edit("configure", node=ring, fields=dict(zbot="2[mm]"))
        with pytest.raises(Error, match="geometry-failed") as failure:
            e.build()
        assert "lower axial offset" in failure.value.details["reason"]


def busbar(e):
    e.edit("component", dimension="3D")
    e.edit("parameters", rows=[dict(name=k, expr=v) for k, v, _ in tutorial_busbar.PARAMS])
    wp = e.insert("workplane", plane="xz")
    a = e.insert("rectangle", wp, w="L+2*tbb", h="0.1")
    b = e.insert("rectangle", wp, w="L+tbb", h="0.1-tbb", y="tbb")
    cut = e.insert("difference", wp, input=[a], tools=[b])
    f = e.insert("fillet2d", wp, points="3", r="tbb", support=e.build(cut)["build"])
    e.insert("fillet2d", wp, points="6", r="2*tbb", support=e.build(f)["build"])
    first = e.insert("extrude", input=[wp], dist="wbb")
    plane = e.insert("workplane", ptype="face", face=8, support=e.build(first)["build"])
    e.insert("circle", plane, r="rad_1")
    second = e.insert("extrude", input=[plane], dist="-2*tbb")
    plane = e.insert("workplane", ptype="face", face=4, support=e.build(second)["build"])
    bolt = e.insert("circle", plane, x="-L/2+1.5[cm]", y="-wbb/4", r="rad_1")
    e.insert("copy", plane, input=[bolt], dy="wbb/2")
    e.insert("extrude", input=[plane], dist="-2*tbb")
    return e.build()


def compare(e, actual):
    original = tutorial_busbar.build_model()
    with geometry.session("reference"):
        ref = geometry.GeometryBuilder(original, original.component.child("geometry"))
        geo = ref.build(display=False)
        for name, frame in ref.wp_objects.items():
            near(actual["frames"][e.ids[name]], frame["frame"])
    for level, numbers in geo.numbers.items():
        entities = actual["entities"][level]
        assert [item["number"] for item in entities] == numbers
        for item in entities:
            i = item["number"]
            near(item["bounds"], geo.bbox_of[level][i])
            assert item["signature"] == geo.signature(level, i)
            assert item["up"] == geo.adj_up[level].get(i, [])
            assert item["down"] == geo.adj_down[level].get(i, [])
            near(item["measure"], geo.measure.get(level, {}).get(i, 0))
    assert {e.ids[name]: ds for name, ds in geo.object_domains.items()} == {
        o["owners"][0]: o["down"] for o in actual["entities"]["object"]}
    contacts = tutorial_busbar.bolt_contact_faces(geo)
    assert sorted(contacts) == [7, 14, 43]
    with e.s.tx(False) as db:
        m = cad.domain.model_at(load(db)[1])
    def sequence(model):
        return [(n.tag, n.kind, n.props, [k.tag for k in deps.uses(model, n)])
                for n in model.component.child("geometry").walk()]
    assert sequence(m) == sequence(original)


def test_reference(tmp_path):
    with Service.blank(tmp_path/"new") as service:
        e = Editor(service)
        compare(e, busbar(e))


def test_independent(tmp_path):
    with Service.blank(tmp_path/"new") as service:
        e = Editor(service)
        e.edit("component", dimension="3D")
        e.edit("parameters", rows=[dict(name="width", expr="2[m]")])
        block = e.insert("block", w="width")
        hole = e.insert("cylinder", x="width/2", y="0.5", r="0.2", h="3", z="-1")
        near(e.build(block)["entities"]["domain"][0]["measure"], 2)
        cut = e.insert("difference", input=[block], tools=[hole])
        move = e.insert("move", input=[cut], dx="5")
        with pytest.raises(Error, match="unavailable-input"):
            e.edit("earlier", node=move)
        shape = e.build()
        near(shape["entities"]["domain"][0]["measure"], 2-math.pi*.04)
        near(shape["entities"]["domain"][0]["bounds"], [5, 0, 0, 7, 1, 1])
        e.edit("selection", name="Part", build=shape["build"], level="domain", numbers=[1])
        e.edit("earlier", node=hole)
        e.edit("parameters", rows=[dict(name="width", expr="3[m]")])
        good = e.build()
        near(good["entities"]["domain"][0]["measure"], 3-math.pi*.04)
        assert good["mappings"]["Part"][0]["status"] == "remapped"
        e.edit("configure", node=block, fields=dict(w="-1"))
        with pytest.raises(Error, match="geometry-failed"):
            e.build()
        packet = render_data(service, Scene(version=1, project=service.project, revision=good["revision"],
                                            build=good["build"], op="scene"))
        assert digest(packet) == good["packet"]
        with pytest.raises(Error, match="build-previous-feature"):
            e.edit("selection", name="Bad", build=good["build"], level="domain", numbers=[1])
        e.call("undo", base=e.base, key=uid())
        e.refresh()
        e.edit("delete", node=move)
        e.insert("move", input=[cut], dx="5")
        assert e.build()["mappings"]["Part"][0]["status"] == "lost-selection"


def cubes(path):
    with geometry.session("two bodies") as g:
        g.option.setString("Geometry.OCCTargetUnit", "MM")
        for x in (0, 20):
            g.model.occ.addBox(x, 0, 0, 10, 10, 10)
        g.model.occ.synchronize()
        g.write(str(path))
    return path.read_bytes()


def upload(e, data, fmt="step"):
    for offset in range(0, len(data), 30000):
        result = e.call("upload", base=e.base, format=fmt, offset=offset, checksum=digest(data),
                        chunk=base64.b64encode(data[offset:offset+30000]).decode(), final=offset+30000 >= len(data))
    return result["name"]


def test_assets(tmp_path):
    data = cubes(tmp_path/"two.step")
    with Service.blank(tmp_path/"new") as service:
        e = Editor(service)
        geom = e.edit("component", dimension="3D")
        e.edit("configure", node=geom, fields=dict(unit="mm"))
        with pytest.raises(Error, match="missing-asset"):
            e.insert("import", file=digest(data)+".step")
        asset = upload(e, data)
        imp = e.insert("import", file=asset)
        assert service.original_cad(service.project, e.base, imp) == data
        with pytest.raises(Error, match="forbidden"):
            service.original_cad(uid(), e.base, imp)
        with pytest.raises(Error, match="unsupported-kind"):
            service.original_cad(service.project, e.base, geom)
        with pytest.raises(Error, match="stale"):
            service.original_cad(service.project, e.base-1, imp)
        e.insert("move", input=[imp], dx="2[mm]")
        shape = e.build()
        assert shape["imports"][0]["heal"] and shape["imports"][0]["bodies"] == 2
        near(sum(o["measure"] for o in shape["entities"]["domain"]), 2e-6)
        near(shape["entities"]["domain"][0]["bounds"], [2, 0, 0, 12, 10, 10])
        with service.fork(tmp_path/"fork", e.base) as copy:
            assert copy.project != service.project and copy.lineage["project"] == service.project
            assert Editor(copy).build()["topology"] == shape["topology"]
        with pytest.raises(Error, match="asset-limit"):
            upload(e, b"x"*(cad.LIMIT+1))
        e.insert("import", file=upload(e, b"bad"))
        with pytest.raises(Error):
            e.build()
        e.call("undo", key=uid(), base=e.base)
    (tmp_path/"new").rename(tmp_path/"moved")
    with Service(tmp_path/"moved") as reopened:
        assert Editor(reopened).build()["topology"] == shape["topology"]
        with reopened.tx(False) as db:
            assert cad.assets(db, load(db)[1])[asset] == data


def test_plane_selection(tmp_path):
    with Service.blank(tmp_path/"new") as service:
        e = Editor(service)
        e.edit("component", dimension="2D")
        r = e.insert("rectangle", w="2", h="0.4")
        shape = e.build()
        near(shape["entities"]["domain"][0]["measure"], .8)
        e.edit("selection", name="Right", build=shape["build"], level="boundary", numbers=[4])
        e.edit("configure", node=r, fields=dict(w="3"))
        e.insert("circle", x="-0.5", r="0.1")
        right = e.build()["mappings"]["Right"][0]
        assert right["status"] == "remapped" and right["number"] != 4


@pytest.mark.parametrize("kind", ["fillet3d", "chamfer3d"])
def test_edge_guard(tmp_path, kind):
    with Service.blank(tmp_path/"shape") as service:
        e = Editor(service)
        e.edit("component", dimension="3D")
        part = e.insert("block")
        prefix = e.build(part)
        e.insert(kind, input=[part], edges="1", support=prefix["build"])
        shape = e.build()
        assert len(shape["entities"]["boundary"]) == 7
        expected = .99+math.pi*.0025 if kind == "fillet3d" else .995
        near(shape["entities"]["domain"][0]["measure"], expected)
        e.edit("configure", node=part, fields={"w": "2"})
        with pytest.raises(Error, match="rebind-required"):
            e.build()


@pytest.mark.parametrize("action", ["cancel", "commit"])
def test_interrupted_build(tmp_path, monkeypatch, action):
    """Interleave an actual worker with a second request while the writer is free."""
    with Service.blank(tmp_path/"cad") as writer:
        e = Editor(writer)
        geom = e.edit("component", dimension="3D")
        part = e.insert("block")
        good = e.build()
        # An in-process caller must not be able to forge provenance on the next command.
        good["entities"]["boundary"][0]["number"] = 700
        with pytest.raises(Error, match="selection-limit"):
            e.edit("selection", level="boundary", numbers=[700], build=good["build"], name="spoof")

        communicate = cad.subprocess.Popen.communicate
        attempt = uid()

        def interleave(proc, *args, **kwargs):
            with pytest.raises(Error, match="build-busy"):
                e.build()
            status = e.call("build-activity", attempt=attempt, base=e.base)
            assert status["attempt"] == attempt and status["revision"] == e.base
            with pytest.raises(Error, match="inactive"):
                e.call("build-activity", attempt=uid(), base=e.base)
            if action == "cancel":
                with pytest.raises(Error, match="inactive"):
                    e.call("cancel-build", attempt=uid())
                assert e.call("cancel-build", attempt=attempt)["cancelled"]
            else:
                e.edit("configure", node=part, fields={"w": "2"})
            return communicate(proc, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(cad.subprocess.Popen, "communicate", interleave)
            with pytest.raises(Error, match="cancelled" if action == "cancel" else "stale"):
                e.call("construct", base=e.base, target=geom, attempt=attempt)
        assert list(writer.cad.cache) == [good["build"]]
        assert e.build()["entities"]["domain"][0]["measure"] == pytest.approx(1 if action == "cancel" else 2)


def test_corrupt_asset_is_not_parsed(tmp_path):
    with Service.blank(tmp_path/"cad") as writer:
        e = Editor(writer)
        e.edit("component", dimension="3D")
        name = upload(e, cubes(tmp_path/"part.step"))
        e.insert("import", file=name)
        good = e.build()
        with writer.tx() as db:
            db.execute("UPDATE assets SET data=? WHERE name=?", (b"damaged", name))
        with pytest.raises(Error, match="asset-integrity"):
            e.build()
        assert digest(writer.cad.lookup(good["build"], e.base, binary=True)) == good["packet"]
