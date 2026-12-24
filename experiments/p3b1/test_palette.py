"""Native reference and analytic checks for the registry-driven feature palette."""
import math

import pytest

from studio.core import builder, geometry
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from .test_cad import cubes, near, upload
from .test_model import Editor


@pytest.fixture
def solid(tmp_path):
    with Service.blank(tmp_path/"project") as writer:
        e = Editor(writer)
        e.edit("component", dimension="3D")
        yield e


def volumes(e):
    return sorted(d["measure"] for d in e.build()["entities"]["domain"])


def test_solids(solid):
    ref = builder.new_model("3D", study=None)
    for i, kind in enumerate(["sphere", "cone", "cylinder", "torus", "ellipsoid"]):
        solid.insert(kind, x=str(5*i))
        ref.create("geom."+kind, ref.component.child("geometry"), index=-1, x=str(5*i))
    actual = volumes(solid)
    assert len(actual) == 5
    near(actual, sorted(geometry.build_geometry(ref, display=False).measure["domain"].values()))


@pytest.mark.parametrize("op,fields,expected", [
    ("intersection", {}, [.5]), ("union", {"interior": False}, [1.5]), ("union", {}, [.5]*3)
])
def test_partitions(solid, op, fields, expected):
    left = solid.insert("block")
    right = solid.insert("block", x="0.5")
    solid.insert(op, input=[left, right], **fields)
    near(volumes(solid), expected)


def test_transforms(solid):
    part = solid.insert("block", y="2")
    rot = solid.insert("rotate", input=[part], angle="90")
    scale = solid.insert("scale", input=[rot], factor="0.5")
    mirror = solid.insert("mirror", input=[scale])
    with pytest.raises(Error, match="array-limit"):
        solid.insert("array", input=[mirror], ny=200)
    solid.insert("array", input=[scale, mirror], nx=1, ny=2)
    near(volumes(solid), [.125]*4)


def test_revolution(solid):
    sketch = solid.insert("workplane", plane="xz")
    solid.insert("rectangle", sketch, x="1")
    solid.insert("revolve", input=[sketch])
    near(volumes(solid), [3*math.pi])


def test_profile_conversion(tmp_path):
    with Service.blank(tmp_path/"profile") as writer:
        e = Editor(writer)
        e.edit("component", dimension="2D")
        e.insert("polygon")
        near(volumes(e), [1])
        segments = [e.insert("paramcurve", xexpr=x, yexpr=y, npts=2)
                    for x, y in (("2+s", "0"), ("3", "s"), ("3-s", "1"), ("2", "1-s"))]
        e.insert("tosolid", input=segments)
        near(volumes(e), [1, 1])


@pytest.mark.parametrize("suffix", ["stp", "igs", "brep"])
def test_extensions(solid, tmp_path, suffix):
    data = cubes(tmp_path/("body."+suffix))
    solid.edit("configure", node=solid.ids["geom1"], fields=dict(unit="mm"))
    node = solid.insert("import", file=upload(solid, data, suffix))
    near(volumes(solid), [1e-6]*2)
    assert solid.s.original_cad(solid.s.project, solid.base, node) == data
