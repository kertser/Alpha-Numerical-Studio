"""Local recovery and material eligibility independent of a particular solver run."""
from types import SimpleNamespace

import numpy as np
import pytest

from studio.engineering import electric, fields
from studio.engineering.gradients import recovered_gradient


def test_quadratic_voltage_gradient():
    x = np.array([[0., 0.], [2., 0.], [0., 4.], [1., 0.], [1., 2.], [0., 2.]])
    r, z = x.T
    voltage = (3*r**2 - 7*r*z + 2*z + 1)[:, None]
    grad = recovered_gradient(x, np.arange(6)[None, :], voltage)
    np.testing.assert_allclose(grad[:, 0, :], np.column_stack([6*r - 7*z, 2 - 7*r]))


def test_constant_material_only():
    base = "Constants\n Permittivity of Vacuum = Real 8.854e-12\nEnd\nMaterial 1\n Relative Permittivity = Real 4\nEnd\n"
    coefficient = lambda text: electric.coefficient(text, ["es"], fields.material_constant)
    assert coefficient(base) == pytest.approx(4*8.854e-12, abs=0)
    for invalid in (base + "Material 2\nEnd\n", base.replace("Real 4", "Variable temperature"),
                    base.replace("Real 4", "Real -1"), base.replace("8.854e-12", "1e999")):
        assert coefficient(invalid) is None


def test_exclude_multiple_domains_and_basis_solutions():
    sol = SimpleNamespace(meta={"physics": ["es"]}, sdim=2, moving=False, kind="study.stationary",
                          topo=SimpleNamespace(bulk={1: [], 2: []}))
    assert not electric.recover(sol)
    sol.topo.bulk.pop(2)
    sol.arrays = lambda frame: {"potential constraintmode1": [], "potential constraintmode2": []}
    assert not electric.recover(sol)


def test_archived_conductivity_table():
    deck = """Material 1
  Electric Conductivity = Variable Temperature
    Real
      280.0 112.0
      330.0 32.0
    End
End
"""
    for invalid in (deck+deck, deck.replace("330.0", "279.0"), deck.replace("112.0", "0"),
                    deck.replace("32.0", "1e999"), deck.replace("    End", ""), deck.replace("Real", "MATC")):
        assert electric.coefficient(invalid, ["ht", "ec"], fields.material_constant) is None
    assert electric.coefficient(deck, ["ec"], fields.material_constant) is None
    np.testing.assert_equal(electric.coefficient(deck, ["ht", "ec"], fields.material_constant),
                            np.array([[280., 330.], [112., 32.]]))
