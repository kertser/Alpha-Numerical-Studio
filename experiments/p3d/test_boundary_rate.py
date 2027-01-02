"""Signed flux of the archived vector, independent of the scalar being graphed."""
import math

import numpy as np
import pytest

from studio.engineering.fields import port_flux
from studio.engineering.meridian import outward_flux


@pytest.mark.parametrize("reverse", [False, True])
def test_isoparametric_rate(reverse):
    # t in [0,1]. The edge is x=1+t², y=t and the interior lies to its right.
    # Rotated outward tangent (-1, 2t). Vector (t, t²) gives -t + 2t³.
    # Per-depth integral vanishes. Multiplication by 2π(1+t²) gives π/6.
    points = np.array([[1, 0], [2, 1], [3, 0], [1.25, .5], [2.5, .5], [2, 0]])
    vectors = np.column_stack([points[:, 1], points[:, 1]**2])
    triangles = [(9, np.arange(6).reshape(1, 6))]
    edge = [(8, np.array([[1, 0, 3] if reverse else [0, 1, 3]]))]
    assert outward_flux(points, triangles, edge, vectors, False) == pytest.approx(0., abs=1e-14)
    assert outward_flux(points, triangles, edge, vectors, True) == pytest.approx(math.pi/6)
    assert outward_flux(points, triangles, edge*2, vectors, True) is None
    assert outward_flux(points, triangles, [(8, np.array([[0, 1, 4]]))], vectors, True) is None


def test_linear_edges():
    points = np.array([[0., 0], [1., 0], [1., 1], [0., 1]])
    triangles = [(2, np.array([[0, 1, 2], [0, 2, 3]]))]
    def flux(edges):
        return outward_flux(points, triangles, [(1, np.array(edges))], np.ones_like(points), False)
    assert flux([[1, 0]]) == pytest.approx(-1.)
    assert flux([[0, 1], [2, 1], [3, 2], [3, 0]]) == pytest.approx(0., abs=1e-14)
    assert flux([[0, 2]]) is None


def test_planar_face():
    xyz = np.array([[0., 0, 1], [1., 0, 1], [0., 1, 1], [0., 0, 2]])
    vectors = np.tile([2., 3., 4.], (4, 1))
    face = [(2, np.array([[0, 1, 2]]))]
    assert port_flux(xyz, face, np.ones(4), vectors)["flux"] == pytest.approx(-2.)
