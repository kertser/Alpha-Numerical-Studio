"""Display outlines retain the original per-patch ownership rules."""
import numpy as np
import pytest

from web.scene import outline


@pytest.mark.parametrize("patches,seam", [([1, 1], False), ([1, 2], True)])
def test_inner_edge(patches, seam):
    triangles = np.array([[0,1,2],[1,0,3]])
    expected = [[0,2],[0,3],[1,2],[1,3]]
    if seam:
        expected.insert(0, [0,1])
    np.testing.assert_array_equal(outline(None, triangles, patches), expected)


def test_free_edges_per_patch():
    rng = np.random.default_rng(821)
    for count in (0, 1, 1000):
        triangles = rng.integers(0, 12, (count, 3), dtype=np.int32)
        patches = rng.integers(1, 12, count)
        edges = np.concatenate([triangles[:, [i, (i+1)%3]] for i in range(3)])
        edges.sort(axis=1)
        unique, counts = np.unique(np.column_stack((edges, np.tile(patches, 3))), axis=0, return_counts=True)
        expected = np.unique(unique[counts == 1, :2], axis=0)
        np.testing.assert_array_equal(outline(None, triangles, patches), expected)
