import pytest
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from experiments.p3b2.test_science import Author


def test_personal(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    card = dict(name="Test", grade="", conditions="", citation="Local", properties={"E": "100"})
    with Service.blank(tmp_path/"A") as service:
        a = Author(service)
        assert a.call("personal-materials") == dict(revision=0, cards=[])
        for _ in range(2):
            assert a.call("save-materials", previous=0, cards=[card]) == dict(revision=1)
    with Service.blank(tmp_path/"B") as service:
        b = Author(service)
        assert b.call("personal-materials")["cards"] == [card]
        with pytest.raises(Error, match="library-changed"):
            b.call("save-materials", previous=0, cards=[])
        with pytest.raises(Error, match="invalid-property"):
            b.call("save-materials", previous=1, cards=[dict(card, properties={"mu": "-1"})])
        b.call("save-materials", previous=1, cards=[])
        assert b.call("personal-materials", revision=1)["cards"] == [card]
        assert b.call("personal-materials")["cards"] == []


def test_grade_snapshot(tmp_path):
    from studio.engineering.science import catalogue
    grades = [c for c in catalogue() if c.get("citation")]
    assert len(grades) == 109
    assert all(not g["assignable"] for g in grades)
    grade = next(c for c in grades if c["name"] == "1C45")
    assert "1.0503" in grade["grade"] and "k" not in grade["properties"]
    with Service.blank(tmp_path/"model") as service:
        a = Author(service)
        a.block()
        a.interface("solid")
        custom = {k: grade[k] for k in ("name", "citation", "grade", "conditions")}
        props = {k: v.split()[0] for k, v in grade["properties"].items()}
        a.edit("assign", build=a.shape["build"], kind="material", numbers=[1],
               fields=props, custom=dict(**custom, acknowledged=True))
        material = next(r for r in a.science()["rows"] if r["kind"] == "material")
        assert material["evaluated"]["E"]["si"] == 210e9
        assert "k" not in material["values"]
