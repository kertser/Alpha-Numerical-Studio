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
    np.testing.assert_allclose(stats["qualityPercentiles"], [-.097, -.085, .05, .865, .973])
    assert np.isclose(stats["meanQuality"], .25)
    assert stats["zeroQuality"] == 1
    np.testing.assert_allclose(stats["edgeRatio"], np.full(4, np.sqrt(2)))
    assert stats["unavailableEdgeRatio"] == 0
    (xyz, regions, categories), stats = metrics(topo, cells, domains, "quality", (0, 1))
    assert stats["selectedElements"] == 2
    np.testing.assert_array_equal(xyz, points[:6] * .001)
    np.testing.assert_array_equal(categories, classes[:2])
    np.testing.assert_array_equal(regions, [1, 1])


def test_mixed_planar_quality_preserves_native_counts_and_cell_values():
    from studio.core.results import Topology
    from web.scene import surface

    points = np.array([[0., 0., 0.], [2., 0., 0.], [2., 1., 0.], [0., 1., 0.], [3., .5, 0.]])
    topo = Topology(mesh_result=SimpleNamespace(
        nodes=points, scale=1., unit="m", sdim=2, order=1, bnd={},
        bulk={1: [(3, np.array([[0, 1, 2, 3]])), (2, np.array([[1, 4, 2]]))]},
        quality={1: np.array([.15, .8])},
    ))
    _, faces, regions = surface(topo)
    values, stats = metrics(topo, faces, regions, "quality")
    assert len(faces) == 3
    assert stats["elements"] == sum(stats["histogram"]) == 2
    _, classes = quality_classes(topo)
    np.testing.assert_array_equal(values, [classes[1], classes[0], classes[0]])
    (hull, selected, labels), stats = metrics(topo, faces, regions, "quality", (int(classes[0]), int(classes[0])))
    assert stats["selectedElements"] == 1 and len(hull) == 6
    np.testing.assert_array_equal(selected, [1, 1])
    np.testing.assert_array_equal(labels, [classes[0], classes[0]])


def test_quality_section_counts_parent_cells_and_retains_discrete_classes():
    corners = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
    pairs = np.array([(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)])
    tet = np.vstack((corners, corners[pairs].mean(axis=1)))
    points = np.vstack((tet, tet + [0, 2, 0]))
    cells = np.arange(20).reshape(2, 10)
    domains = np.array([1, 2])
    topo = SimpleNamespace(
        bulk={1: [(11, cells[:1])], 2: [(11, cells[1:])]},
        quality={1: np.array([-.1]), 2: np.array([.85])},
        nodes=points, scale=1., sdim=3, order=2,
        bulk_grid=lambda: SimpleNamespace(
            celltypes=np.full(2, 24), cell_connectivity=cells.ravel(), cell_data={"dom": domains},
        ),
    )
    section = SimpleNamespace(normal=[1., 0., 0.], position=.25)
    tri = np.empty((0, 3), dtype=int)
    face = np.empty(0, dtype=int)
    (xyz, regions, classes), stats = metrics(topo, tri, face, "quality", quality_section=section)
    np.testing.assert_allclose(xyz[:, 0], .25)
    assert stats["selectedElements"] == 2
    assert len(regions) > 2
    np.testing.assert_array_equal(classes, np.where(regions == 1, 0, 9))
    (_, selected, classes), stats = metrics(topo, tri, face, "quality", (0, 0), section)
    assert stats["selectedElements"] == 1
    assert stats["sectionElements"] == 2 and sum(stats["histogram"]) == 2
    np.testing.assert_array_equal(selected, np.ones(len(selected)))
    np.testing.assert_array_equal(classes, np.zeros(len(selected)))

    (xyz, regions, values), stats = metrics(topo, tri, face, None, quality_section=section)
    assert values is None
    np.testing.assert_allclose(xyz[:, 0], .25)
    assert stats["selectedElements"] == 2
    np.testing.assert_array_equal(np.unique(regions), [1, 2])


    # The Y section excludes the second tetrahedron. Percentiles, count and bars use one parent.
    cross = SimpleNamespace(normal=[0., 1., 0.], position=.1)
    for name in ("quality", "scaledJacobian", "aspectRatio", "edgeRatio"):
        (_, selected, classes), stats = metrics(topo, tri, face, name, quality_section=cross)
        assert stats["elements"] == 2 and stats["sectionElements"] == 1
        assert sum(stats["histogram"]) == stats["histogram"][int(classes[0])] == 1
        assert stats["minimumQuality"] == stats["maximumQuality"]
        np.testing.assert_array_equal(selected, np.ones(len(selected)))


def test_corner_quality_normalization_and_orientation():
    from web.projections import corner_metric

    v = np.array([[0., 0., 0.], [1., 0., 0.], [.5, np.sqrt(3)/2, 0.],
                  [.5, np.sqrt(3)/6, np.sqrt(2/3)]])
    for planar, corners in [(True, v[:3]), (False, v)]:
        xyz = np.stack((corners, corners*1e-5, corners[[1, 0, *range(2, len(corners))]]))
        np.testing.assert_allclose(corner_metric("scaledJacobian", xyz, planar), [1., 1., -1.])
        np.testing.assert_allclose(corner_metric("aspectRatio", xyz, planar), 1.)
    quad = np.array([[[0., 0., 0.], [2., 0., 0.], [2., 1., 0.], [0., 1., 0.]]])
    np.testing.assert_allclose(corner_metric("angleSkew", quad, True), [0.])
    np.testing.assert_allclose(corner_metric("scaledJacobian", quad, True), [1.])
    right = quad[:, [0, 1, 3]]
    np.testing.assert_allclose(corner_metric("angleSkew", right, True), [1-np.arctan(.5)/(np.pi/3)])
    np.testing.assert_allclose(corner_metric("aspectRatio", right, True), [np.sqrt(3)*5/4])
    quad[0, 2] = [.25, .25, 0.]
    assert np.isnan(corner_metric("angleSkew", quad, True)).all()
    assert corner_metric("scaledJacobian", quad, True)[0] < 0


def test_edge_ratios_and_collapsed_elements_use_native_counts():
    cells = np.arange(12).reshape(4, 3)
    points = np.array([[0., 0., 0.], [3., 0., 0.], [0., 4., 0.],
                       [0., 0., 0.], [10., 0., 0.], [0., 1., 0.],
                       [0., 0., 0.], [1., 0., 0.], [2., 0., 0.],
                       [0., 0., 0.], [0., 0., 0.], [0., 1., 0.]])
    domains = np.ones(4, dtype=int)
    topo = SimpleNamespace(
        nodes=points, scale=1., sdim=2, order=1,
        bulk_grid=lambda: SimpleNamespace(
            celltypes=np.full(4, 5), cell_connectivity=cells.ravel(), cell_data={"dom": domains},
        ),
    )
    q, stats = metrics(topo, cells, domains, "edgeRatio")
    np.testing.assert_array_equal(q, [8, 0, 7, 11])
    np.testing.assert_allclose(stats["maximumQuality"], np.sqrt(101))
    (_, selected, classes), stats = metrics(topo, cells, domains, "aspectRatio", (0, 1))
    assert stats["selectedElements"] == 1 and stats["histogram"][11] == 2
    assert len(selected) == 1 and classes[0] == 1
    q, stats = metrics(topo, cells, domains, "scaledJacobian")
    assert q[2] == 1 and q[3] == 11 and stats["zeroQuality"] == 1
