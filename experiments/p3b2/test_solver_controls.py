import pytest

from experiments.p3b2.test_science import author
from studio.engineering.contracts import Error
from studio.engineering import domain
from studio.engineering.storage import load
from experiments.p3b2.check_inputs import deck
from studio.core import meshing


def test_stationary_controls(author):
    a = author
    a.heat()
    cmd = dict(study=a.science()["study"], interface="ht", linear="iterative")
    with pytest.raises(Error):
        a.edit("configure-solver", **cmd, tolerance=.001)
    a.edit("configure-solver", **cmd, tolerance=1e-11, iterations=832, method="GMRES")
    assert a.science()["settings"][0]["iterations"] == 832
    assert a.science()["diagnostics"] == []
    with a.s.tx(False) as db:
        _, state = load(db)
    model = domain.model_at(state)
    text = str(deck(model, meshing.build_mesh(model)))
    assert "GMRES" in text and "832" in text and "1e-11" in text


def test_constant_functions(author):
    from studio.engineering import science
    a = author
    a.block()
    function = a.edit("define", kind="func.analytic", name="warm", expression="300[K]+rate*5[K/s]",
                      argument="rate", argument_unit="s", output_unit="K")
    assert a.call("sample", base=a.base, node=function, start="0[s]", end="2[s]", count=3)["y"] == [300, 305, 310]
    with pytest.raises(Error):
        a.edit("define", kind="func.analytic", name="loop", expression="loop(x)")
    a.edit("define", kind="func.interp", name="cool", table=[dict(x="0", y="289[K]"), dict(x="1", y="291[K]")])
    a.edit("define", kind="variables", name="low", expression="cool(0.5)")
    a.interface("ht")
    with pytest.raises(Error, match="dimension"):
        a.assign("ht.temperature", [1], T0="warm(2[m])")
    with pytest.raises(Error, match="outside-table"):
        a.assign("ht.temperature", [1], T0="cool(5)")
    a.assign("ht.temperature", [1], T0="warm(2[s])")
    a.assign("ht.temperature", [6], T0="low")
    a.assign("material", [1], library="Aluminum")
    a.size()
    a.interface("stationary")
    with a.s.tx(False) as db:
        _, state = load(db)
    model = domain.model_at(state)
    facts = science.evaluate(model)
    science.bind_constants(model, facts)
    text = str(deck(model, meshing.build_mesh(model)))
    assert "310" in text and "290" in text and "warm(" not in text and "cool(" not in text
