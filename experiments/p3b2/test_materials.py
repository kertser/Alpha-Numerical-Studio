"""Targeted assignment tests through the real transactional editor."""
import pytest

from experiments.p3b2.test_science import Author
from studio.engineering import science
from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service


@pytest.fixture
def model(tmp_path):
    with Service.blank(tmp_path/"new") as service:
        editor = Author(service)
        editor.block()
        editor.interface("ht")
        yield editor


def assigned(model):
    return next(r for r in model.science()["rows"] if r["kind"] == "material")


@pytest.mark.parametrize("name", ["Copper", "Titanium beta-21S", "Aluminum"])
def test_preserve_material_snapshots(model, monkeypatch, name):
    original = dict(science.LIBRARY[name])
    node = model.assign("material", [1], library=name)
    row = assigned(model)
    assert row["values"] == row["snapshot"] == original
    assert row["source"] == dict(library=name, digest=digest(original), overrides=[])
    monkeypatch.setitem(science.LIBRARY, name, dict(original, k="123"))
    model.assign("material", [1], node=node, library=name, E="68e9", nu="-0.1", eps="0", alpha="-1e-6")
    changed = assigned(model)
    assert changed["values"]["k"] == original["k"]
    assert changed["snapshot"] == original
    assert changed["source"]["overrides"] == ["E", "alpha", "eps", "nu"]
    assert changed["evaluated"]["E"]["si"] == 68e9
    monkeypatch.delitem(science.LIBRARY, name)
    model.assign("material", [1], node=node, library=name)
    assert assigned(model)["values"] == original
    with pytest.raises(Error, match="unsupported-library"):
        model.assign("material", [1], library=name)
    for bad in (dict(E="1[m]"), dict(nu="0.5"), dict(eps="1.1"), dict(alpha="2[K]"), dict(mu="4")):
        with pytest.raises(Error):
            model.assign("material", [1], node=node, library=name, **bad)
    assert assigned(model)["values"] == original


def test_unverified_snapshot(model):
    origin = dict(name="Limestone", grade="18_11", citation="RIBuild · 177", conditions="Unspecified",
                  acknowledged=False)
    properties = dict(rho="2684.5", k="2.8803", Cp="826")
    change = dict(kind="material", build=model.shape["build"], numbers=[1], custom=origin, fields=properties)
    with pytest.raises(Error, match="invalid-material-origin"):
        model.edit("assign", **dict(change, custom=dict(origin, citation=" ")))
    with pytest.raises(Error, match="invalid-material-origin"):
        model.edit("assign", **change, library="Copper")
    model.edit("assign", **change)
    row = assigned(model)
    assert row["source"]["custom"] == origin and not row["source"]["library"]
    assert row["source"]["digest"] == digest(row["values"])
    assert row["evaluated"]["k"]["si"] == 2.8803
    assert row["values"]["Cp"] == "826[J/(kg*K)]"
    model.interface("ec")
    assert "Domain 1 needs sigma" in model.science()["diagnostics"]
