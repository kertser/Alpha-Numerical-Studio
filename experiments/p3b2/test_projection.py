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
