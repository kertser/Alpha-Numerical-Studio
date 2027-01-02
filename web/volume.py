"""Volume display samples from the same linear tetrahedra used for sections."""
import numpy as np

from studio.engineering.contracts import require
from studio.engineering.fields import volume_mesh_supported

from .projections import HEX8_SUBCELLS, SUB


def sample_volume(topo, values, resolution, domain=None):
    import pyvista as pv
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator
    from vtkmodules.vtkFiltersCore import vtkResampleWithDataSet

    require(volume_mesh_supported(topo, domain, hexahedra=True), "volume-unavailable")
    mesh = topo.bulk_grid()
    if domain is not None:
        mesh = mesh.extract_cells(np.flatnonzero(mesh.cell_data["dom"] == domain))
        values = values[mesh.point_data["vtkOriginalPointIds"]]
    xyz = mesh.points * topo.scale
    # Both subdivisions use VTK ordering and keep the native nodal values.
    vtk_cell_type = mesh.celltypes[0]
    if vtk_cell_type == pv.CellType.HEXAHEDRON:
        cells = mesh.cell_connectivity.reshape(-1, 8)[:, HEX8_SUBCELLS].reshape(-1, 4)
    elif vtk_cell_type == pv.CellType.QUADRATIC_TETRA:
        cells = mesh.cell_connectivity.reshape(-1, 10)[:, SUB].reshape(-1, 4)
    else:
        cells = mesh.cell_connectivity.reshape(-1, 4)
    grid = pv.UnstructuredGrid({10: cells}, xyz)
    span = np.ptp(xyz, axis=0)
    require(np.isfinite(span).all() and min(span) > 0, "volume-unavailable")
    dims = np.maximum(4, np.ceil((resolution-1)*span/max(span)).astype(int)+1)
    lo, hi = float(values.min()), float(values.max())
    width = hi-lo
    require(np.isfinite(width), "field-mismatch")
    grid.point_data["quantity"] = (values-lo)/width if width else np.full(len(values), .5)
    bounds_pad = 32 * np.finfo(float).eps * np.abs(xyz).max(axis=0)
    origin = xyz.min(axis=0) + bounds_pad
    spacing = (span-2*bounds_pad)/(dims-1)
    require(np.all(spacing > 0), "volume-unavailable")
    image = pv.ImageData(dimensions=dims, origin=origin, spacing=spacing)
    resampler = vtkResampleWithDataSet()
    resampler.SetSourceData(grid)
    resampler.SetInputDataObject(image)
    locator = vtkStaticCellLocator()
    if hasattr(resampler, "SetCellLocator"):
        resampler.SetCellLocator(locator)
    else:
        resampler.SetCellLocatorPrototype(locator)
    resampler.ComputeToleranceOff()
    resampler.SetTolerance(2*bounds_pad.max())
    if hasattr(resampler, "SnapToCellWithClosestPointOff"):
        resampler.SnapToCellWithClosestPointOff()
    resampler.Update()
    image = resampler.GetOutput()
    mask = vtk_to_numpy(image.GetPointData().GetArray("vtkValidPointMask")) != 0
    sampled = vtk_to_numpy(image.GetPointData().GetArray("quantity"))
    require(mask.size == int(np.prod(dims)) and np.isfinite(sampled[mask]).all(), "field-mismatch")
    # A convex linear sample is bounded by the source range. Omit any
    # out-of-range hits accepted by the locator at an exterior edge.
    mask &= (sampled >= -1e-8) & (sampled <= 1+1e-8)
    valid = int(mask.sum())
    require(valid > 0, "empty-volume")
    scalar = np.zeros(mask.size, dtype="<f4")
    scalar[mask] = np.clip(sampled[mask], 0, 1)
    return (dict(resolution=resolution, dimensions=dims.tolist(), origin=image.GetOrigin(), spacing=image.GetSpacing(),
                 valid=valid, minimum=lo, maximum=hi), scalar, mask.astype("u1")*255)
