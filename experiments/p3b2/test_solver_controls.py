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
