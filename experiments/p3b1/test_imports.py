"""Gmsh compatibility gate. Compare direct OCC, archived native assignments and CAD references."""
from __future__ import annotations

import math
from pathlib import Path

import gmsh
import pytest

from studio.core import builder, geometry, project
from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service

from .test_cad import upload
from .test_model import Editor


def fixture(path, case):
    with geometry.session("source") as g:
        occ = g.model.occ
        g.option.setString("Geometry.OCCTargetUnit", "MM")
        if case == "cavities":
            shell = occ.addSphere(0, 0, 0, 5)
            balls = [(3, occ.addSphere(x, 0, 0, .5)) for x in (-1, 1)]
            occ.cut([(3, shell)], balls)
        elif case == "void":
            outer = occ.addBox(0, 0, 0, 10, 10, 10)
            occ.cut([(3, outer)], [(3, occ.addBox(4, 4, 4, 2, 2, 2))])
        else:
            for x in (0, 4 if case == "touching" else 10):
                occ.addBox(x, 0, 0, 4, 4, 4)
        occ.synchronize()
        g.write(str(path))
        return path.read_bytes()


def check_native(path, data, volumes, count, rel):
    model = builder.new_model("3D", ["ht"])
    geom = model.component.child("geometry")
    geom.props["unit"] = "mm"
    imp = model.create("geom.import", geom, index=0, file=str(path))
    if path.suffix == ".iges":
        imp.props["heal"] = False
        assert geometry.build_geometry(model, display=False).count("domain") == 0
        imp.props["heal"] = True
    before = geometry.build_geometry(model, display=False)
    assert before.count("domain") == len(volumes)
    assert before.count("boundary") == count
    assert sorted(before.measure["domain"].values()) == pytest.approx(volumes, rel=rel)
    mat = builder.add_material(model, "Copper", [1])
    wall = builder.add_feature(model, model.component.child("physics.ht"), "ht.temperature",
                               before.numbers["boundary"], T0="300[K]")
    geometry.build_geometry(model, display=False)
    source = {n.tag: n.selection.to_dict() for n in (mat, wall)}
    for n in (mat, wall):
        assert n.selection.entities and len(n.selection.sig) == len(n.selection.entities)
    archive = str(path.with_suffix(".esm"))
    project.save(model, archive, None, include_solutions=False)
    path.rename(path.with_suffix(".original"))
    reopened, work = project.load(archive)
    try:
        assert Path(reopened.by_tag(imp.tag).get("file")).read_bytes() == data
        rebuilt = geometry.build_geometry(reopened, display=False)
        for tag, signature in source.items():
            node = reopened.by_tag(tag)
            assert not node.meta.get("lost") and node.selection.to_dict() == signature
        assert before.numbers == rebuilt.numbers and before.adj_up == rebuilt.adj_up
        assert before.adj_down == rebuilt.adj_down and before.object_domains == rebuilt.object_domains
        for k, nums in rebuilt.numbers.items():
            for i in nums:
                assert before.signature(k, i) == rebuilt.signature(k, i)
    finally:
        project.discard_workdir(work)
    return before, source


CASES = [
    ("cavities", "step", [4/3*math.pi*(125-2*.5**3)*1e-9], 3, 1e-6),
    ("void", "step", [992e-9], 12, 1e-9),
    ("apart", "iges", [64e-9, 64e-9], 12, 1e-6),
    ("touching", "iges", [64e-9, 64e-9], 11, 1e-6),
    ("void", "iges", [8e-9, 992e-9], 12, 1e-6),
]


def verify(tmp_path, case, ext, volumes, count, rel):
    path = tmp_path / (case+"."+ext)
    raw = fixture(path, case)
    native, source = check_native(path, raw, volumes, count, rel)
    with Service.blank(tmp_path/"cad") as writer:
        e = Editor(writer)
        geom = e.edit("component", dimension="3D")
        e.edit("configure", node=geom, fields={"unit": "mm"})
        imp = e.insert("import", file=upload(e, raw, ext))
        scene = e.build()
        assert scene["kernel"] == gmsh.__version__
        assert scene["imports"][0]["asset"] == digest(raw)+"."+ext
        assert scene["messages"] == native.messages
        for level, nums in native.numbers.items():
            items = scene["entities"][level]
            assert [item["number"] for item in items] == nums
            for item in items:
                i = item["number"]
                assert item["signature"] == native.signature(level, i)
                assert item["owners"] == [imp]
                assert item["up"] == native.adj_up[level].get(i, [])
                assert item["down"] == native.adj_down[level].get(i, [])
        for level in ("domain", "boundary"):
            e.edit("selection", name=level, level=level, build=scene["build"], numbers=native.numbers[level])
            scene = e.build()
        saved = e.snap
    with Service(tmp_path/"cad") as writer:
        e = Editor(writer)
        assert e.snap == saved
        again = e.build()
        assert again["topology"] == scene["topology"] and again["entities"] == scene["entities"]
        for level in ("domain", "boundary"):
            assert again["mappings"][level] == [dict(previous=i, number=i, status="unchanged")
                                                for i in native.numbers[level]]
        if ext == "iges":
            e.edit("configure", node=imp, fields=dict(heal=False))
            with pytest.raises(Error, match="unsupported-import-dimension"):
                e.build()
        if case == "touching":
            assert native.count("edge") == 20 and native.count("point") == 12
        return dict(case=case, format=ext, kernel=again["kernel"], imported=again["imports"][0],
                    bytes=len(raw), expected_m3=volumes, relative_tolerance=rel,
                    measured_m3=sorted(native.measure["domain"].values()),
                    counts={k: len(v) for k, v in native.numbers.items()},
                    signatures={k: digest([native.signature(k, n) for n in nums])
                                for k, nums in native.numbers.items()},
                    incidence=digest([native.adj_up, native.adj_down]), topology=again["topology"],
                    assignments_after_relocation={tag: dict(numbers=record["entities"], checksum=digest(record))
                                                  for tag, record in source.items()},
                    unchanged_after_reopen={k: [r["number"] for r in v] for k, v in again["mappings"].items()})


@pytest.mark.parametrize("case,ext,volumes,count,rel", CASES)
def test_import_identity(tmp_path, case, ext, volumes, count, rel):
    verify(tmp_path, case, ext, volumes, count, rel)
