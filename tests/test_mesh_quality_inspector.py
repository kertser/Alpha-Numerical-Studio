from types import SimpleNamespace

import numpy as np
from web.projections import metrics, quality_classes


def test_quality_counts_native_cells_and_isolates_selected_hulls():
    # A linear triangle per native cell. Region 2 has no recorded quality.
    cells = np.arange(18).reshape(6, 3)
    points = np.tile([[0, 0, 0], [1, 0, 0], [0, 1, 0]], (6, 1))
    points[:, 0] += 2 * np.repeat(np.arange(6), 3)
    domains = np.array([1, 1, 1, 1, 1, 2])
    topo = SimpleNamespace(
        bulk={1: [(2, cells[:5])], 2: [(2, cells[5:])]},
        quality={1: np.array([-.1, 0., .1, 1., np.inf])},
        nodes=points, scale=.001, sdim=2, order=1,
        bulk_grid=lambda: SimpleNamespace(
            celltypes=np.full(6, 5), cell_connectivity=cells.ravel(), cell_data={"dom": domains},
        ),
    )
    _, classes = quality_classes(topo)
    np.testing.assert_array_equal(classes, [0, 1, 2, 10, 11, 12])
    display, stats = metrics(topo, cells, domains, "quality")
    np.testing.assert_array_equal(display, classes)
    assert sum(stats["histogram"]) == 6
    assert stats["minimumQuality"] == -.1 and stats["maximumQuality"] == 1
    (xyz, regions, categories), stats = metrics(topo, cells, domains, "quality", (0, 1))
    assert stats["selectedElements"] == 2
    np.testing.assert_array_equal(xyz, points[:6] * .001)
    np.testing.assert_array_equal(categories, classes[:2])
    np.testing.assert_array_equal(regions, [1, 1])
