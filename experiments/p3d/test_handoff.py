"""Final topology is projected without writing, and committed with the first edit."""
import pytest

from experiments.p3b2.test_science import Author
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_handoff(tmp_path):
    project = tmp_path / "beam"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        stamp = a.build()["build"]
        view = a.call("science", base=a.base, final_build=stamp)
        assert view["pending_build"] == stamp and view["domains"] == [1]
        assert "k" not in view["required"] and "Cp" not in view["required"]
        assert not a.science()["ready"]
        change = dict(op="assign", kind="material", build=stamp, numbers=[1],
                      fields=dict(E="100[GPa]", nu="0.3", rho="7800[kg/m^3]"))
        request = dict(base=a.base, final_build=stamp, change=change)
        with pytest.raises(Error, match="missing-target"):
            a.call("model-preview", **dict(request, change=dict(change, numbers=[2])))
        plan = a.call("model-preview", **request)["plan"]
        assert not a.science()["ready"]
        a.call("model-commit", **request, key=uid(), plan=plan)
        a.refresh()
        assert "pending_build" not in a.science()
        with pytest.raises(Error, match="stale"):
            a.call("model-preview", **request)
    with Service(project) as service:
        a = Author(service)
        row = next(r for r in a.science()["rows"] if r["kind"] == "material")
        assert row["evaluated"]["E"]["si"] == 1e11
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert not a.science()["ready"]


def test_only_changed_solid_requires_review(tmp_path):
    with Service.blank(tmp_path / "two") as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block")
        second = a.insert("block", x="3[m]")
        a.prepare()
        a.assign("material", [1], library="Copper")
        a.assign("material", [2], library="Aluminum")
        with pytest.raises(Error, match="material-overlap"):
            a.assign("material", [1, 2], library="Copper")
        a.edit("configure", node=second, fields={"x": "4[m]"})
        assert not a.science()["ready"]
        stamp = a.build()["build"]
        view = a.call("science", base=a.base, final_build=stamp)
        materials = {r["label"]: r for r in view["rows"] if r["kind"] == "material"}
        assert materials["Aluminum"]["review"]["entities"] == [2]
        assert materials["Copper"]["selection"]["entities"] == [1]
        assert not materials["Copper"]["review"]


def test_named_replacement_and_topology(tmp_path):
    with Service.blank(tmp_path / "named") as service:
        a = Author(service)
        a.interface("ht")
        block = a.insert("block")
        first = a.build()
        a.edit("selection", name="Hot", build=first["build"], level="boundary", numbers=[1])
        a.prepare()
        temp = a.assign("ht.temperature", named="Hot", T0="310[K]")
        a.assign("material", [1], library="Copper")
        a.insert("block", x="3[m]")
        a.prepare()

        def temperature():
            return next(r for r in a.science()["rows"] if r["node"] == temp)

        assert temperature()["assignment"]["named"] == "Hot"
        a.edit("selection", name="Hot", build=a.build()["build"], level="boundary", numbers=[2])
        assert temperature()["review"]["named"] == "Hot"
        assert not temperature()["selection"]["entities"]
        a.assign("ht.temperature", node=temp, named="Hot", T0="310[K]")
        assert temperature()["selection"]["entities"] == [2]
        a.edit("configure", node=block, fields={"w": "2[m]"})
        a.prepare()
        assert temperature()["repairable"]
        repair = dict(kind="ht.temperature", build=a.shape["build"], node=temp, numbers=[3],
                      fields={"T0": "310[K]"})
        with pytest.raises(Error, match="stale-selection"):
            a.edit("assign", **repair, repair_named="Other")
        a.edit("assign", **repair, repair_named="Hot")
        assert temperature()["assignment"]["named"] == "Hot"
        assert a.science()["named"]["Hot"]["numbers"] == [3]
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert temperature()["review"]["entities"] == [2]
