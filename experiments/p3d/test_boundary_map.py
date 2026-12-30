"""Archived face IDs, ordering, and display budget."""
from types import SimpleNamespace

import numpy as np

from studio.engineering.fields import boundary_map


def test_archived_surface():
    xyz = np.array([[0,0,0], [1,0,0], [0,1,0], [.5,0,.1], [.5,.5,0], [0,.5,0]])
    groups = {42: [(9, np.arange(6)[None, :])]}
    sol = SimpleNamespace(topo=SimpleNamespace(bnd=groups))
    scope = dict(dimension=3, boundary=[42])
    mesh = boundary_map(sol, scope, xyz)
    assert mesh["points"] == xyz.tolist()
    assert mesh["faces"] == [[42,0,3,5], [42,3,1,4], [42,4,2,5], [42,3,4,5]]
    for kind, cells in [(2, np.zeros((24001,3), dtype=int)), (3, np.arange(4)[None, :])]:
        groups[42].append((kind, cells))
        assert boundary_map(sol, scope, xyz) is None
        groups[42].pop()
