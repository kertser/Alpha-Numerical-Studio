"""Project display history must never advance the solver input revision."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.p3b2.test_science import Author
from studio.engineering.contracts import Error, PlotAnnotation, PlotDisplay, section_planes, uid
from studio.engineering.plots import validate, verified_annotation
from studio.engineering.service import Service


CAMERA = dict(position=[3., 2., 1.], target=[0., 0., 0.], up=[0., 0., 1.], scale=.2,
              angle=30., parallel=True, fitSpan=[.3, .2])


@pytest.mark.parametrize("options,reason", [
    (dict(title="  "), "invalid-plot-title"),
    (dict(camera=dict(CAMERA, position=[0, 0, 0])), "invalid-plot-camera"),
    (dict(camera=dict(CAMERA, position=[0, 0, 1])), "invalid-plot-camera"),
    (dict(plane=dict(normal=[1,0,0], position=.5, contours=8, outline=True, level=300)), "invalid-isosurface"),
    (dict(plane=dict(normal=[1,0,0], position=.5, contours=0, outline=True, level=300, additionalLevels=[300])),
     "invalid-isosurface"),
    (dict(plane=dict(normal=[1,0,0], position=.5, contours=0, outline=True, additionalLevels=[310])),
     "invalid-isosurface"),
    (dict(limits=[1, 1]), "invalid-range"),
    (dict(limits=[2**54, 2**54+1]), "invalid-range"),
    (dict(limits=[-1e308, 1e308]), "invalid-range"),
    (dict(limits=[0, 1], palette="Blue–red", center=1), "invalid-center"),
    (dict(plane=dict(normal=[0, 0, 0], position=.5, contours=8, outline=True)), "invalid-plane"),
    (dict(plane=dict(normal=[1, 0, 0], position=.25, additional=[.75], additionalNormals=[[-2, 0, 0]],
                     contours=0, outline=True)), "duplicate-section"),
    (dict(plane=dict(normal=[1, 0, 0], position=.25, additional=[.75], additionalNormals=[None, None],
                     contours=0, outline=True)), "invalid-plane"),
    (dict(annotation=dict(end="maximum", node=1), volume=dict(resolution=32)), "invalid-plot-annotation"),
    (dict(contourLevels=[1, 1.]), "invalid-contour-levels"),
    (dict(contourLevels=[2**54, 2**54+1]), "invalid-contour-levels"),
    (dict(contourLevels=[1, 2], divisions=4), "invalid-contour-levels"),
    (dict(contourLevels=[1, 2], volume=dict(resolution=32)), "volume-unavailable"),
    (dict(contourLevels=[1, 2], plane=dict(normal=[1,0,0], position=.5, contours=8, outline=False)),
     "invalid-contour-levels"),
    (dict(contourLevels=[1, 2], plane=dict(normal=[1,0,0], position=.5, contours=0, outline=False, level=300)),
     "invalid-contour-levels"),
])
def test_invalid_display(options, reason):
    with pytest.raises(Error, match=reason):
        validate(PlotDisplay(**options))


def test_saved_extremum_annotation_resolves_exact_mesh_and_first_tied_node():
    topology = SimpleNamespace(nodes=np.array([[0., 0., 0.], [2., 1., 0.], [2., 1., 1.]]), scale=1e-3)
    values = np.array([290., 310., 310.])
    source = dict(quantity=dict(study="time", configuration="undeformed", selection="all domains"))
    note = PlotAnnotation(end="maximum", node=1, label="Outlet temperature")
    assert verified_annotation(note, topology, values, source) == dict(
        end="maximum", node=1, label="Outlet temperature", value=310., xyz_m=[.002, .001, 0.],
    )
    with pytest.raises(Error, match="invalid-plot-annotation"):
        verified_annotation(note.model_copy(update=dict(node=2)), topology, values, source)
    with pytest.raises(Error, match="invalid-plot-annotation"):
        verified_annotation(note, topology, values, dict(quantity=dict(source["quantity"], selection="domain 1")))


def test_isosurfaces_keep_levels_areas_and_mesh_associations():
    from web.projections import isosurfaces, scalar_sections

    points = np.vstack((np.zeros(3), np.eye(3)))
    grid = SimpleNamespace(celltypes=[10], cell_connectivity=np.arange(4), cell_data={"dom": [7]})
    topology = SimpleNamespace(bulk_grid=lambda: grid, nodes=points, scale=1., order=1)
    values = 290 + 40 * points[:, 0]
    levels = [300, 320, 310]
    xyz, tri, domains, scalars, surfaces = isosurfaces(topology, values, [1, 0, 0], .5, levels, None)
    offsets = (np.array(levels) - 290) / 40
    np.testing.assert_array_equal(domains, [7, 7, 7])
    np.testing.assert_array_equal(scalars[tri], np.repeat(np.array(levels)[:, None], 3, axis=1))
    np.testing.assert_allclose(xyz[tri, 0], np.repeat(offsets[:, None], 3, axis=1))
    np.testing.assert_allclose([row["area"] for row in surfaces], (1-offsets)**2/2)
    assert [row["triangles"] for row in surfaces] == [1, 1, 1]
    with pytest.raises(Error, match="invalid-isosurface"):
        isosurfaces(topology, values, [1, 0, 0], .5, [300, 330], None)

    planes = [([1, 0, 0], position) for position in offsets]
    section_points, section_tri, _, _, sections = scalar_sections(topology, values, planes, None)
    np.testing.assert_allclose(section_points[section_tri, 0], xyz[tri, 0])
    np.testing.assert_allclose([row["area"] for row in sections], [row["area"] for row in surfaces])
    assert [row["position"] for row in sections] == list(offsets)

    planes = section_planes([1, 0, 0], .25, [.25, .25], [[0, 2, 0], [1, 1, 0]])
    xyz, tri, _, _, sections = scalar_sections(topology, values, planes, None)
    groups = np.split(tri, np.cumsum([section["triangles"] for section in sections[:-1]]))
    for cells, (normal, _), section in zip(groups, planes, sections, strict=True):
        np.testing.assert_allclose(xyz[cells] @ normal, section["offset"], rtol=0, atol=1e-14)
    np.testing.assert_allclose([s["area"] for s in sections], [.28125, .28125, .1875 * np.sqrt(2)])
    np.testing.assert_allclose([s["mean"] for s in sections], [300, 300, 295])


def test_volume_uses_only_the_archived_fluid_domain():
    import pyvista as pv

    from studio.engineering.fields import volume_plot_supported
    from web.volume import sample_volume

    points = np.vstack((np.zeros(3), np.eye(3), np.ones(3)))
    cells = np.array([[0, 1, 2, 3], [4, 1, 3, 2]])
    mesh = pv.UnstructuredGrid({10: cells}, points)
    mesh.cell_data["dom"] = [1, 2]
    topology = SimpleNamespace(bulk_grid=lambda: mesh, nodes=points, scale=.01, order=1, sdim=3,
                               bulk={i: [(4, row[None, :])] for i, row in enumerate(cells, 1)})
    source = dict(quantity=dict(study="time", configuration="undeformed", selection="domain 2"))
    assert volume_plot_supported(topology, source, 2)
    assert not volume_plot_supported(topology, source, 1)
    assert not volume_plot_supported(topology, source)
    slopes = np.array([2, 4, 6])
    values = 300 + points @ slopes
    values[0] = -50
    grid, scalar, mask = sample_volume(topology, values, 32, 2)
    assert (grid["minimum"], grid["maximum"]) == (302., 312.)
    axes = [start + np.arange(n)*dx for start, n, dx in zip(grid["origin"], grid["dimensions"], grid["spacing"], strict=True)]
    xyz = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3, order="F") / topology.scale
    apex = (xyz.sum(axis=1) - 1)/2
    barycentric = np.column_stack((xyz - apex[:, None], apex))
    np.testing.assert_array_equal(mask[barycentric.min(axis=1) > 1e-8], 255)
    np.testing.assert_array_equal(mask[barycentric.min(axis=1) < -1e-8], 0)
    expected = (300 + xyz[mask > 0] @ slopes - grid["minimum"]) / (grid["maximum"]-grid["minimum"])
    np.testing.assert_allclose(scalar[mask > 0], expected, atol=1e-7, rtol=0)


def test_hexahedral_volume_samples_nodal_values_and_masks_the_gap():
    import pyvista as pv

    from studio.engineering.fields import volume_mesh_supported, volume_plot_supported
    from web.volume import sample_volume

    cube = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
                     [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], dtype=float)
    points = np.vstack((cube, cube + [2., 0., 0.]))
    cells = np.arange(len(points)).reshape(2, 8)
    mesh = pv.UnstructuredGrid({pv.CellType.HEXAHEDRON: cells}, points)
    mesh.cell_data["dom"] = [1, 1]
    topology = SimpleNamespace(bulk_grid=lambda: mesh, nodes=points, scale=.01, order=1, sdim=3,
                               bulk={1: [(5, cells)]})
    source = dict(quantity=dict(study="time", configuration="undeformed", selection="all domains"))
    assert volume_plot_supported(topology, source)
    assert not volume_mesh_supported(topology)
    slopes = np.array([2, 4, 6])
    values = 300 + points @ slopes
    grid, scalar, mask = sample_volume(topology, values, 33)
    assert (grid["minimum"], grid["maximum"]) == (300., 316.)
    axes = [start + np.arange(n)*dx for start, n, dx in zip(grid["origin"], grid["dimensions"], grid["spacing"], strict=True)]
    xyz = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3, order="F") / topology.scale
    x = xyz[:, 0]
    np.testing.assert_array_equal(mask[(x > 1.) & (x < 2.)], 0)
    np.testing.assert_array_equal(mask[(x < 1.) | (x > 2.)], 255)
    expected = (300 + xyz[mask > 0] @ slopes - grid["minimum"]) / (grid["maximum"]-grid["minimum"])
    np.testing.assert_allclose(scalar[mask > 0], expected, atol=1e-7, rtol=0)


def check_history(path):
    with Service(path) as service:
        a = Author(service)
        run, = [r for r in a.science()["runs"] if r["op"] == "solve"]
        result = a.call("run", run=run["run"])["result"]
        stress, = [f for f in result["fields"] if f["name"] == "stress"]
        addr = dict(run=run["run"], revision=run["rev"], field="stress", checksum=stress["hash"],
                    artifact=result["source"]["artifact"], mesh=stress["mesh"],
                    name="von Mises stress", derived=True)
        history = a.call("plot-history", **addr)["revisions"]
        previous = history[0]["version"] if history else 0
        display = dict(palette="Cividis", plane=dict(normal=[1, 0, 0], position=.5, contours=0,
                                                   outline=False), limits=[900000, 1100000],
                       contourLevels=[975000., 1010000.5])
        request = dict(**addr, previous=previous, display=display, key=uid())
        with pytest.raises(Error, match="field-mismatch"):
            a.call("save-plot", **dict(request, previous=0, checksum="0"*64))
        entry = a.call("save-plot", **request)
        assert a.call("save-plot", **request) == entry
        with pytest.raises(Error, match="stale-plot"):
            a.call("save-plot", **dict(request, key=uid()))
        assert entry["version"] == previous+1
        shape = dict(palette="Cividis", deformation=dict(scale=5000, phase_deg=0, outline=True),
                     title="Bracket deformation", camera=CAMERA, edges=True, axes=False)
        shape_entry = a.call("save-plot", **dict(addr, previous=entry["version"], display=shape, key=uid()))
        assert shape_entry["version"] == entry["version"] + 1
        snapshot = a.snap
    with Service(path) as service:
        a = Author(service)
        assert a.snap["model_hash"] == snapshot["model_hash"] and a.base == snapshot["revision"]
        latest, section, *_ = a.call("plot-history", **addr)["revisions"]
        assert latest == dict(version=previous+2, display=shape)
        assert section == dict(version=previous+1, display=display)
        assert a.call("plot-history", **addr, before=section["version"])["revisions"] == history[:32]
        named, legacy = a.call("project-plots")["plots"][:2]
        assert named["title"] == shape["title"] and legacy["title"] is None
        for record, style in ((named, shape), (legacy, display)):
            reference = dict(plot=record["plot"], version=record["version"])
            archived = a.call("project-plots", entry=reference)
            assert archived["display"] == style
            source = archived["source"]
            assert source["run"] == addr["run"] and source["revision"] == addr["revision"]
            assert source["evaluation"]["checksum"] == addr["checksum"]
        with pytest.raises(Error, match="plot-unavailable"):
            a.call("project-plots", entry=dict(plot=named["plot"], version=previous+3))


if __name__ == "__main__":
    import sys
    check_history(Path(sys.argv[1]))
