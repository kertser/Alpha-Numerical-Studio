"""Displacement gradients are measured in reference coordinates, before visual exaggeration."""
import numpy as np
import pytest

from studio.engineering import fields, strain


@pytest.mark.parametrize("dimension", [2, 3])
def test_rigid_rotation(dimension):
    names = strain.PLANE if dimension == 2 else strain.FULL
    rotation = np.eye(dimension)
    rotation[:2, :2] = [[0, -1], [1, 0]]
    values = strain.measures((rotation-np.eye(dimension))[None], names)
    np.testing.assert_allclose(values["green_strain"], 0)
    np.testing.assert_allclose(values["small_strain"][0, :2], -1)


def test_simple_shear():
    h = np.zeros((1, 3, 3))
    h[0, 0, 1] = .2
    values = strain.measures(h, strain.FULL)
    np.testing.assert_allclose(values["green_strain"], [[0, .02, 0, .1, 0, 0]])
    tensor = values["small_strain"]
    np.testing.assert_allclose(tensor, [[0, 0, 0, .1, 0, 0]])
    record = dict(name="small_strain", dimension=3, components=strain.FULL)
    columns = list(fields.nodal_columns(record, tensor, np.zeros((1, 3))))
    assert [k for k, _, _ in columns] == fields.quantity_names(record)
    assert all(derived for _, _, derived in columns)
    np.testing.assert_allclose([v[0] for _, v, _ in columns[:4]], [.1, 0, -.1, 0])


def test_plane_principals_exclude_unobserved_normal():
    result = strain.invariants(strain.PLANE, np.array([[.1, .2, 0]]))
    assert "Minimum principal" not in result
    assert result["Minimum in-plane principal"][0] == pytest.approx(.1)
