"""Stress resultants from boundary representations with known orientation and moments."""
from types import SimpleNamespace

import numpy as np
import pytest

from studio.engineering.traction import face_integral, resultant
from studio.engineering.quadrature import outward_weights


@pytest.mark.parametrize("reverse", [True, False])
def test_quadratic_traction(reverse):
    # z=0, outward normal -z. σxz=x² and σzz=6.
    corners = np.array([[0.,0,0], [1.,0,0], [0.,1,0], [0.,0,1]])
    mid = corners[[[0,1], [1,2], [2,0], [0,3], [2,3], [1,3]]].mean(axis=1)
    xyz = np.vstack([corners, mid])
    stresses = np.zeros((10, 6))
    stresses[:, 5] = xyz[:, 0]**2
    stresses[:, 2] = 6
    bulk = [(11, np.arange(10)[None])]
    face = [0,2,1,6,5,4] if reverse else [0,1,2,4,5,6]
    boundary = [(9, np.array([face]))]
    vector = face_integral(xyz, bulk, boundary, stresses, np.zeros(3))
    np.testing.assert_allclose(vector, [-1/12, 0, -3, -1, 1, 1/60], atol=1e-14)
    weights = outward_weights(xyz, bulk, boundary)
    assert weights[:, 2] @ xyz[:, 0]**2 == pytest.approx(-1/12)
    assert outward_weights(xyz, bulk*2, boundary) is None
    assert face_integral(xyz, bulk*2, boundary, stresses, np.zeros(3)) is None
    assert face_integral(xyz, bulk, boundary*2, stresses, np.zeros(3)) is None
    face[3] = 7
    assert face_integral(xyz, bulk, [(9, np.array([face]))], stresses, np.zeros(3)) is None


def test_edge_and_revolution():
    topology = SimpleNamespace(nodes=np.array([[1.,0,0],[2.,0,0],[2.,1,0]]),
                               bulk={1: [(2, np.array([[0,1,2]]))]}, bnd={7: [(1, np.array([[1,0]]))]})
    sol = SimpleNamespace(topo=topology, meta={}, sdim=2, scale=1., small_strain_solver=True,
                          moving=False, kind="study.stationary")
    stress = np.tile([0.,2.,1.,3.], (3,1))
    line = resultant(sol, stress, [7], False, [1.,0,0])
    assert line["force"] == pytest.approx([-3., -2., 0])
    assert line["moment"] == pytest.approx([0., 0., -1.])
    sol.meta["axi"] = True
    assert resultant(sol, stress, [7], False, None) is None
    ring = resultant(sol, stress, [7], True, [1.,0,0])
    assert ring["force"] == pytest.approx([0, -6*np.pi, 0])
    assert ring["moment"] == pytest.approx([0, 0, 6*np.pi])
    sol.small_strain_solver = False
    assert resultant(sol, stress, [7], True, None) is None


def test_midpoint_quadrature():
    from studio.engineering.quadrature import integrate
    xyz = np.array([[0.,0,0], [1.,0,0], [0.,1,0], [0.,0,1],
                    [.5,0,0], [.5,.5,0], [0,.5,0], [0,0,.5], [0,.5,.5], [.5,0,.5]])
    x = xyz[:, 0]
    for kind, ids, integral, size in [(8, [0,1,4], 1/3, 1),
                                      (9, [0,1,2,4,5,6], 1/12, .5),
                                      (11, list(range(10)), 1/60, 1/6)]:
        data = [(kind, np.array([ids]))]
        assert integrate(xyz, data, x*x, False) == pytest.approx((integral, size), abs=1e-13)
        if kind == 8:
            assert integrate(xyz, data, x*x, True) == pytest.approx((np.pi/2, np.pi))
        if kind == 9:
            assert integrate(xyz, data, x*x, True) == pytest.approx((np.pi/10, np.pi/3))
    assert integrate(xyz, [(4, np.array([[0,1,2,3]]))], x, False) == pytest.approx((1/24, 1/6))
