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


def test_principal_stress_axes_follow_the_tensor_and_resolve_repeated_values():
    maximum = np.array([.6, .8, 0.])
    middle = np.array([-.8, .6, 0.])
    basis = np.column_stack((maximum, middle, [0.,0.,1.]))
    tensor = basis @ np.diag([50., 20., -10.]) @ basis.T
    voigt = tensor[[0, 1, 2, 0, 1, 0], [0, 1, 2, 1, 2, 2]]
    axes = fields.principal_stress_axes(voigt)
    for value, axis in zip((-10., 20., 50.), axes, strict=True):
        np.testing.assert_allclose(tensor @ axis, value*np.array(axis), atol=1e-12)
    assert abs(np.dot(axes[2], maximum)) == pytest.approx(1.)
    assert fields.principal_stress_axes([1e6, 0., 0., 0., 0., 0.]) == [None, None, [1., 0., 0.]]
    assert fields.principal_stress_axes([-1e6, 0., 0., 0., 0., 0.]) == [[1., 0., 0.], None, None]
    assert fields.principal_stress_axes([1e6, 1e6+.001, 1e6, 0., 0., 0.]) == [None, None, None]
