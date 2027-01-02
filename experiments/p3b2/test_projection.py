"""Control the display interpolation independently of the solver."""
from types import SimpleNamespace

import numpy as np
import pytest
from studio.engineering.contracts import Error
from web.projections import cut, isolines


def test_cut_disconnected_tet10():
    corners = np.array([[0.,0,0],[1,0,0],[0,1,0],[0,0,1]])
    mid = np.mean(corners[[[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]]], axis=1)
    points = np.vstack([corners,mid])
    points = np.vstack([points,points+[0,3,0]])
    grid = SimpleNamespace(celltypes=[24,24], cell_connectivity=np.arange(20), cell_data={"dom":[1,2]})
    topo = SimpleNamespace(bulk_grid=lambda:grid,nodes=points,scale=1,order=2)
    samples = 310 - 200*points[:,0] + 10*points[:,2]
    for fraction in [.25,.5,.75]:
        xyz, tri, ids, values, stats = cut(topo, samples, [1,0,0], fraction)
        assert stats["span_m"] == [0., 1.]
        assert stats["area"] == pytest.approx((1-fraction)**2)
        assert stats["mean"] == pytest.approx(310-200*fraction+10*(1-fraction)/3)
        assert np.allclose(xyz[:,0], fraction)
        assert set(ids)=={1,2}
        assert not np.any((xyz[:,1]>1)&(xyz[:,1]<3))
        p, t = isolines(xyz,values,tri,5)
        assert len(t)>0 and np.allclose(t,310-200*p[:,0]+10*p[:,2])
    with pytest.raises(Error, match="invalid-plane"):
        cut(topo,samples,[0,0,0],.5)
    with pytest.raises(Error, match="empty-section"):
        cut(topo,samples,[0,1,0],.5)


def test_signed_section_offset_on_scaled_mesh():
    nodes = np.array([[0., -3, 0], [10, -3, 0], [0, 7, 0], [0, -3, 10]])
    grid = SimpleNamespace(celltypes=[10], cell_connectivity=np.arange(4), cell_data={"dom": [1]})
    topo = SimpleNamespace(bulk_grid=lambda: grid, nodes=nodes, scale=.001, order=1)
    for sign in [1, -1]:
        normal = [0, 2*sign, 0]
        *_, info = cut(topo, nodes[:, 1], normal, .5)
        low, high = info["span_m"]
        assert (low, high) == pytest.approx(sorted([-.003*sign, .007*sign]))
        xyz, _, _, values, _ = cut(topo, nodes[:, 1], normal, (.001*sign-low)/(high-low))
        np.testing.assert_allclose(xyz[:,1], .001)
        np.testing.assert_allclose(values, 1.)


@pytest.mark.parametrize("order", [1, 2])
def test_isosurface_on_separate_domains(order):
    corners = np.array([[0.,0,0],[1,0,0],[0,1,0],[0,0,1]])
    mid = np.mean(corners[[[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]]], axis=1)
    nodes = corners if order == 1 else np.vstack((corners, mid))
    nodes = np.vstack((nodes, nodes+[0,4,0]))
    grid = SimpleNamespace(celltypes=[10 if order == 1 else 24]*2, cell_connectivity=np.arange(len(nodes)),
                           cell_data={"dom":[1,2]})
    topo = SimpleNamespace(bulk_grid=lambda:grid, nodes=nodes, scale=.001, order=order)
    field = 25 - nodes[:,0] * 40
    original = field.copy()
    for level in [5, 0, -5]:
        xyz, tri, ids, values, stats = cut(topo, field, [1,1,0], .5, level=level)
        x = (25-level)/40
        np.testing.assert_allclose(xyz[:,0], x*.001)
        np.testing.assert_equal(values, level)
        assert stats["area"] == pytest.approx(1e-6*(1-x)**2)
        assert set(ids) == {1,2}
        assert not np.any((xyz[:,1]>.001)&(xyz[:,1]<.004))
    np.testing.assert_equal(field, original)
    for level in [-15,25,26,np.inf]:
        with pytest.raises(Error, match="invalid-isosurface"):
            cut(topo, field, [1,0,0], .5, level=level)


def test_isosurface_counts_a_coincident_face_once():
    nodes = np.array([[0.,0,0],[1,0,0],[0,1,0],[0,0,1],[0,0,-1],[0,0,2]])
    grid = SimpleNamespace(celltypes=[10]*3, cell_connectivity=np.array([0,1,2,3,0,1,2,4,1,2,3,5]),
                           cell_data={"dom":[1,1,1]})
    topo = SimpleNamespace(bulk_grid=lambda:grid, nodes=nodes, scale=1, order=1)
    xyz, tri, *_ = cut(topo, np.array([0.,0,0,1,1,-1]), [0,1,0], .5, level=0)
    assert np.count_nonzero((xyz[tri,2] == 0).all(axis=1)) == 1


def test_velocity_cut_keeps_coincident_disconnected_passages_separate():
    # Coincident geometry with different connectivity must retain distinct vectors.
    corners = np.array([[0.,0,0],[1,0,0],[0,1,0],[0,0,1]])
    mid = np.mean(corners[[[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]]], axis=1)
    nodes = np.tile(np.vstack([corners,mid]), (2, 1))
    grid = SimpleNamespace(celltypes=[24,24], cell_connectivity=np.arange(20), cell_data={"dom":[1,2]})
    topo = SimpleNamespace(bulk_grid=lambda:grid, nodes=nodes, scale=1., order=2)
    velocity = nodes.copy()
    velocity[10:] *= -1
    for fraction in (.25, .5, .75):
        xyz, tri, ids, values, stats, vectors = cut(topo, nodes[:,0], [1,1,1], fraction, vectors=velocity)
        np.testing.assert_allclose(xyz.sum(1), fraction)
        np.testing.assert_allclose(values, xyz[:,0])
        assert stats["area"] == pytest.approx(np.sqrt(3)*fraction**2)
        assert not np.intersect1d(tri[ids==1], tri[ids==2]).size
        if fraction == .75:
            assert len(xyz) < tri.size
        for domain, sign in [(1, 1), (2, -1)]:
            indices = tri[ids==domain]
            np.testing.assert_allclose(vectors[indices], sign*xyz[indices], atol=1e-15)


def test_section_through_nodes_avoids_roundoff_cracks():
    vertices = np.array([[0.,0,0], [1,0,0], [0,1,0], [0,0,1]])
    midpoints = np.mean(vertices[[[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]]], axis=1)
    points = np.vstack((vertices, midpoints))
    grid = SimpleNamespace(celltypes=[24], cell_connectivity=np.arange(10), cell_data={"dom":[1]})
    topo = SimpleNamespace(bulk_grid=lambda:grid, nodes=points, scale=.001, order=2)
    samples = points[:,0]
    def section(z):
        return cut(topo, samples, [0,0,1], z, vectors=points)
    exact = section(.5)
    for target in (0., 1.):
        rounded = section(np.nextafter(.5, target))
        np.testing.assert_array_equal(rounded[1], exact[1])
        np.testing.assert_allclose(rounded[0], exact[0], atol=1e-17)
        np.testing.assert_array_equal(rounded[5], exact[5])
