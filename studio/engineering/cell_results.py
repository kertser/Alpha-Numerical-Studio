"""Calculations on sealed OpenFOAM cell fields in original cell order."""
from contextlib import nullcontext
import io
import math
import re
import zipfile

import numpy as np

from studio.core import units

from .contracts import digest, require
from .flow_gradients import cell_gradient, invariants


SCALARS = {
    "p": ("pressure_Pa", "Pa", "Static pressure"),
    "alpha": ("liquid_fraction", "1", "Liquid volume fraction"),
    "p_kinematic": ("kinematic_pressure_m2_s2", "m^2/s^2", "Kinematic pressure"),
    "k": ("k_m2_s2", "m^2/s^2", "Turbulent kinetic energy"),
    "nut": ("nut_m2_s", "m^2/s", "Turbulent kinematic viscosity"),
    "nuTilda": ("nu_tilda_m2_s", "m^2/s", "Modified turbulent kinematic viscosity"),
    "epsilon": ("epsilon_m2_s3", "m^2/s^3", "Turbulent dissipation"),
    "omega": ("omega_per_s", "1/s", "Specific turbulent dissipation"),
}
WINDOW_FIELDS = {
    "p": ("Pa", "Static pressure"), "speed": ("m/s", "Speed"),
    "alpha": ("1", "Liquid volume fraction"),
    **{"u" + axis: ("m/s", "Velocity (" + axis + ")") for axis in "xyz"},
}
SOLUTION_ROOT = "work/std1/sol_0_0/"
CELL_DATA = SOLUTION_ROOT + "cells.npz"
FRAME_NAME = "cells-frame-{frame:04d}.npz"
QUANTILES = (0.05, 0.5, 0.95)
FACE_PAGE_SIZE = 1200


def _connectivity(data):
    if "tetrahedra" in data:
        return data["tetrahedra"], False
    if "spatial_hexahedra" in data:
        return data["spatial_hexahedra"], False
    return data["hexahedra"], True


def _geometry(data, centers):
    xyz = data["points_m"]
    cells, planar = _connectivity(data)
    tetrahedral = "tetrahedra" in data
    require(xyz.ndim == 2 and xyz.shape[1] == 3 and np.isfinite(xyz).all()
            and cells.shape == (len(centers), 4 if tetrahedral else 8)
            and np.issubdtype(cells.dtype, np.integer)
            and cells.min() >= 0 and cells.max() < len(xyz), "invalid-cell-geometry")
    corners = xyz[cells]
    if tetrahedral:
        measures = np.abs(np.linalg.det(corners[:, 1:] - corners[:, :1])) / 6
        edges = np.stack([np.hypot.reduce(corners[:, j] - corners[:, i], axis=1)
                          for i in range(4) for j in range(i+1, 4)], axis=1)
        return measures, "m^3", "Volume-weighted cell data", edges
    # Both block adapters store axis-aligned boxes. Check all eight distinct
    # corners before using the native area or volume.
    low, high = corners.min(axis=1), corners.max(axis=1)
    tolerance = 1e-9 * (high - low)
    at_low = np.abs(corners - low[:, None]) <= tolerance[:, None]
    at_high = np.abs(corners - high[:, None]) <= tolerance[:, None]
    codes = at_high @ np.array([1, 2, 4])
    require(np.logical_xor(at_low, at_high).all() and
            (np.sort(codes, axis=1) == np.arange(8)).all(), "invalid-cell-geometry")
    sizes = (high - low)[:, :2 if planar else 3]
    return (np.prod(sizes, axis=1), "m^2" if planar else "m^3",
            "Area-weighted cell data per unit depth" if planar else "Volume-weighted cell data", sizes)


def _edge_ratio(lengths, centers):
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ratios = lengths.max(axis=1) / lengths.min(axis=1)
    result, largest = _distribution(ratios)
    if largest is not None:
        result.update(worst_cell=largest, xyz_m=centers[largest].tolist())
    return result


def _distribution(values):
    indices = np.flatnonzero(np.isfinite(values))
    if not indices.size:
        return dict(undefined=len(values)), None
    valid = values[indices]
    largest = int(indices[valid.argmax()])
    minimum, maximum = float(valid.min()), float(values[largest])
    if math.isclose(minimum, maximum, rel_tol=1e-12):
        counts, edges = [len(valid)], [minimum, maximum]
    else:
        bins, limits = np.histogram(valid, bins=12, range=(minimum, maximum))
        counts, edges = bins.tolist(), limits.tolist()
    return dict(minimum=minimum, median=float(np.median(valid)),
                p95=float(np.percentile(valid, 95)), maximum=maximum, histogram=dict(edges=edges, counts=counts),
                undefined=len(values)-len(valid)), largest


def _physical_faces(data):
    """Recover internal and exterior faces from the sealed native cell connectivity."""
    cells, planar = _connectivity(data)
    face_slots = ((0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)) if cells.shape[1] == 4 else (
        (0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    faces = cells[:, face_slots].reshape(-1, len(face_slots[0]))
    signatures = np.sort(faces, axis=1)
    order = np.lexsort(signatures.T[::-1])
    keys = signatures[order]
    starts = np.r_[0, np.flatnonzero(np.any(keys[1:] != keys[:-1], axis=1))+1]
    counts = np.diff(np.r_[starts, len(keys)])
    if np.any(counts > 2):
        return None
    pairs = starts[counts == 2]
    singles = order[starts[counts == 1]]
    if planar:
        # Planar Foundation cases have two empty extrusion caps per cell.
        singles = singles[singles % len(face_slots) >= 2]
    return cells, faces, len(face_slots), planar, order[pairs], order[pairs+1], singles


def _face_quality(data, centers, *, adjacency=None):
    topology = _physical_faces(data)
    if topology is None:
        issue = dict(unavailable="More than two cells use a face.")
        return issue, issue
    cells, faces, per_cell, planar, first, second, singles = topology
    if adjacency is not None:
        adjacency.extend([first // per_cell, second // per_cell])
    xyz = data["points_m"]
    internal = _face_metrics(xyz, centers, cells, faces, first, per_cell, planar, second)
    boundary = _face_metrics(xyz, centers, cells, faces, singles, per_cell, planar)
    return internal, boundary


def _face_metrics(xyz, centers, cells, faces, first, per_cell, planar, second=None, *, selection=None, summary=False):
    boundary = second is None
    if not len(first):
        return dict(unavailable="No physical boundary faces." if boundary else "This mesh has no shared internal faces.")
    owner = first // per_cell
    neighbour = None if boundary else second // per_cell
    nodes = xyz[faces[first]]
    face_centres = nodes.mean(axis=1)
    local = nodes - nodes[:, :1]
    normals = np.cross(local, np.roll(local, -1, axis=1)).sum(axis=1)
    delta = face_centres - centers[owner]
    outward = np.einsum("ij,ij->i", normals, delta)
    normals[outward < 0] *= -1
    # The boundary angle measures geometric alignment with the owner centre.
    # It is distinct from the checkMesh internal non-orthogonality statistic.
    if boundary:
        between = delta
    else:
        between = centers[neighbour] - centers[owner]
    sine = np.linalg.norm(np.cross(normals, between), axis=1)
    cosine = np.einsum("ij,ij->i", normals, between)
    valid = (outward != 0) & ((sine != 0) | (cosine != 0))
    angles = np.where(valid, np.degrees(np.arctan2(sine, cosine)), np.nan)
    # Foundation primitiveMeshCheck.C uses the furthest node in the offset
    # direction and different lower bounds for shared and boundary faces.
    # https://cpp.openfoam.org/v13/primitiveMeshCheck_8C_source.html
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        direction = normals if boundary else between
        divisor = np.einsum("ij,ij->i", normals, direction)
        ratio = np.divide(np.abs(outward), divisor, where=valid & (divisor != 0), out=np.full(len(first), np.nan))
        intersection = ratio[:, None] * direction
        offset = delta - intersection
        magnitude = np.linalg.norm(offset, axis=1)
        unit = np.divide(offset, magnitude[:, None], where=magnitude[:, None] != 0, out=np.zeros_like(offset))
        projected = np.einsum("ijk,ik->ij", nodes - face_centres[:, None], unit)
        minimum = .4 * np.linalg.norm(intersection, axis=1) if boundary else .2 * np.linalg.norm(between, axis=1)
        reference = np.maximum(minimum, np.abs(projected).max(axis=1))
        skew = magnitude / reference

    def adjacent_at(index):
        adjacent = [int(owner[index])]
        if neighbour is not None:
            adjacent.append(int(neighbour[index]))
        return adjacent

    def geometry_at(index, adjacent):
        normal = normals[index]
        intersection_at = centers[adjacent[0]] + intersection[index]
        return dict(planar=planar, face_m=nodes[index].tolist(), centre_m=face_centres[index].tolist(),
                    unit_normal=(normal / np.linalg.norm(normal)).tolist(),
                    cells=[dict(cell=i, centre_m=centers[i].tolist(), vertices_m=xyz[cells[i]].tolist()) for i in adjacent],
                    intersection_m=intersection_at.tolist() if np.isfinite(intersection_at).all() else None,
                    offset_m=float(magnitude[index]) if np.isfinite(magnitude[index]) else None,
                    reference_m=float(reference[index]) if np.isfinite(reference[index]) else None)

    if selection is not None:
        values = angles if selection.metric == "angle" else skew
        valid = np.isfinite(values)
        matches = valid & (values >= selection.minimum)
        if selection.maximum is not None:
            matches &= values <= selection.maximum
        indices = np.flatnonzero(matches)
        population = dict(count=len(indices), undefined=int(len(values) - valid.sum()), total=len(values),
                          planar=planar)
        if summary:
            return population
        start = selection.page * FACE_PAGE_SIZE
        require(start < len(indices) or selection.page == 0, "invalid-face-page")
        ranked = indices[np.argsort(-values[indices], kind="stable")]
        page = ranked[start:start + FACE_PAGE_SIZE]
        if selection.inspect is not None:
            i = selection.inspect
            require(i in page, "invalid-face-selection")
            return dict(geometry=geometry_at(i, adjacent_at(i)))
        report = dict(population, page=selection.page, page_size=FACE_PAGE_SIZE,
                      bounds_m=[xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()],
                      faces=[dict(face=int(i), cells=adjacent_at(i), value=float(values[i]),
                                  vertices_m=np.unique(nodes[i, :, :2], axis=0).tolist() if planar else
                                  nodes[i].tolist()) for i in page])
        if len(indices):
            selected = nodes[indices].reshape(-1, 3)
            report["selection_bounds_m"] = [selected.min(axis=0).tolist(), selected.max(axis=0).tolist()]
        return report

    metrics = dict(count=len(first))
    for key, values in (("angle", angles), ("skewness", skew)):
        result, largest = _distribution(values)
        if largest is not None:
            centre = face_centres[largest]
            adjacent = adjacent_at(largest)
            result.update(mean=float(values[np.isfinite(values)].mean()), cells=adjacent,
                          xyz_m=[float(centre[0]), float(centre[1]), 0.] if planar else centre.tolist())
            result["geometry"] = geometry_at(largest, adjacent)
        metrics[key] = result
    return metrics


def cell_section(xyz, cells, planar, view, values):
    """Exact Cartesian polygons of piecewise constant native cells, in metres."""
    normal = 2 if planar else view.normal
    axes = [axis for axis in range(3) if axis != normal]
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    offset = low[normal] + (high[normal]-low[normal]) * (view.percent/100)
    if view.through_cell is not None:
        require(view.through_cell < len(cells), "invalid-cell-selection")
        offset = float(xyz[cells[view.through_cell], normal].mean())
    section = dict(index=view.index, planar=planar, axes=axes, offset=None if planar else float(offset),
                   bounds=[low[axes].tolist(), high[axes].tolist()], polygons=[])
    polygons = section["polygons"]
    if planar:
        # _geometry already proved that every extrusion is an axis-aligned box.
        xy = xyz[cells, :2]
        bounds = np.column_stack((xy.min(axis=1), xy.max(axis=1)))
        # Store two opposite corners instead of repeating all four.
        section["rectangles"] = np.column_stack((values, bounds)).tolist()
        return section

    heights = xyz[cells, normal]
    # A face lying exactly on the plane belongs to the positive half-space.
    ids = np.flatnonzero((heights.min(axis=1) <= offset) & (heights.max(axis=1) > offset))
    if cells.shape[1] == 8:
        xy = xyz[cells[ids]][:, :, axes]
        lower, upper = xy.min(axis=1), xy.max(axis=1)
        section["polygons"] = np.column_stack((ids, values[ids], lower, upper[:, 0], lower[:, 1],
                                             upper, lower[:, 0], upper[:, 1])).tolist()
        return section
    # Group by the signs of the four vertex distances. Vertices on the plane are
    # emitted once, including when the section coincides with a whole face.
    side = np.sign(heights[ids] - offset).astype(int)
    codes = (side+1) @ np.array([1,3,9,27])
    for code in np.unique(codes):
        indices = np.flatnonzero(codes == code)
        group = ids[indices]
        sign = side[indices[0]]
        pts = [xyz[cells[group, i]][:, axes] for i in np.flatnonzero(sign == 0)]
        for i in np.flatnonzero(sign < 0):
            a = xyz[cells[group, i]]
            for j in np.flatnonzero(sign > 0):
                b = xyz[cells[group, j]]
                fraction = (offset-a[:, normal]) / (b[:, normal]-a[:, normal])
                pts.append(a[:, axes]+fraction[:, None]*(b[:, axes]-a[:, axes]))
        if len(pts) < 3:
            continue
        xy = np.stack(pts, axis=1)
        delta = xy - xy.mean(axis=1, keepdims=True)
        order = np.argsort(np.arctan2(delta[:, :, 1], delta[:, :, 0]), axis=1)
        xy = np.take_along_axis(xy, order[:, :, None], axis=1)
        polygons.extend(np.column_stack((group, values[group], xy.reshape(len(group), -1))).tolist())
    return section


def _load_cells(blob, entry, checksum):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(entry in archive.namelist() and archive.getinfo(entry).file_size <= 64 << 20,
                "native-cell-data-unavailable")
        raw = archive.read(entry)
    require(digest(raw) == checksum, "field-mismatch")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def _sealed_data(result, blob):
    foam = result.get("foam_mesh") or result.get("foam", {})
    require("cell_hash" in foam, "native-cell-data-unavailable")
    return _load_cells(blob, CELL_DATA, foam["cell_hash"])


def selected_cell_frame(result, frame):
    foam = result["foam"]
    if frame is None:
        return result["source"], foam["cell_hash"], foam["time_directory"], CELL_DATA
    series = result.get("series", ())
    require(isinstance(series, list) and 0 <= frame < len(series), "native-cell-frame-unavailable")
    source = series[frame]["source"]
    coordinate = source["quantity"]
    require(coordinate["study"] == "time" and coordinate["frame"] == frame
            and source["mesh_hash"] == result["source"]["mesh_hash"], "field-mismatch")
    if frame == len(series) - 1:  # Final cell data was included before cell histories.
        return source, foam["cell_hash"], foam["time_directory"], CELL_DATA
    sample = next((row for row in foam.get("cell_frames", ()) if row["frame"] == frame), None)
    require(sample is not None, "native-cell-frame-unavailable")
    require(sample["time_s"] == coordinate["time_s"], "field-mismatch")
    return source, sample["cell_hash"], sample["time_directory"], SOLUTION_ROOT + FRAME_NAME.format(frame=frame)


def temporal_cell_frames(result, window):
    from .fields import series_axis

    require(result.get("foam", {}).get("cell_frames"), "native-cell-window-unavailable")
    times, _ = series_axis(result, "time")
    require(0 <= window.first < window.last < len(times), "temporal-field-window")
    return [selected_cell_frame(result, frame) for frame in range(window.first, window.last + 1)]


def _window_column(sample, quantity, count):
    if quantity in SCALARS:
        key = SCALARS[quantity][0]
        require(key in sample, "native-cell-window-field")
        values = sample[key]
    else:
        velocity = sample["velocity_m_s"]
        require(velocity.shape == (count, 3) and np.isfinite(velocity).all(), "field-mismatch")
        values = (np.hypot.reduce(velocity, axis=1) if quantity == "speed"
                  else velocity[:, "xyz".index(quantity[-1])])
    require(values.shape == (count,) and np.isfinite(values).all(), "field-mismatch")
    return values


def _window_statistics(blob, data, count, entries, quantity, window):
    from .temporal_field import statistics

    times = [source["quantity"]["time_s"] for source, _, _, _ in entries]

    def columns():
        for time, (_, checksum, _, entry) in zip(times, entries, strict=True):
            sample_data = nullcontext(data) if entry == CELL_DATA else _load_cells(blob, entry, checksum)
            with sample_data as sample:
                yield time, _window_column(sample, quantity, count)

    values = statistics(columns(), times[-1] - times[0], window.statistic)
    inputs = [dict(frame=source["quantity"]["frame"], time_s=time, cell_hash=checksum, time_directory=directory)
              for time, (source, checksum, directory, _) in zip(times, entries, strict=True)]
    info = dict(statistic=window.statistic, start_s=times[0], end_s=times[-1],
                inputs=inputs, inputs_sha256=digest(inputs),
                values_sha256=digest(values.astype("<f8").tobytes()))
    return values, info


def _centres(data, count):
    centers = data["centres_m"]
    require(0 < count <= 100000 and centers.shape == (count, 3)
            and np.isfinite(centers).all(), "invalid-cell-geometry")
    return centers


def face_range(result, blob, selection, *, summary=False):
    """Isolate an inclusive range of recovered faces without reading the fluid fields."""
    require(selection.maximum is None or selection.maximum >= selection.minimum, "invalid-face-range")
    with _sealed_data(result, blob) as data:
        foam = result.get("foam_mesh") or result["foam"]
        centers = _centres(data, foam["cells"])
        measures, _, _, _ = _geometry(data, centers)
        require(np.isfinite(measures).all() and (measures > 0).all(), "invalid-cell-geometry")
        topology = _physical_faces(data)
        require(topology is not None, "invalid-face-topology")
        cells, faces, per_cell, planar, first, second, singles = topology
        if selection.region == "boundary":
            first, second = singles, None
        require(len(first), "invalid-face-topology")
        measured = _face_metrics(data["points_m"], centers, cells, faces, first, per_cell, planar, second,
                                 selection=selection, summary=summary)
    return dict(source=result.get("source") or foam["source"], cell_hash=foam["cell_hash"], **measured)


def mesh_quality(foam, measures, measure_unit, lengths, centers, internal_faces, boundary_faces):
    return dict(check_mesh=foam.get("mesh_check"), edge_ratio=_edge_ratio(lengths, centers),
                internal_faces=internal_faces, boundary_faces=boundary_faces,
                measure_range=[float(measures.min()), float(measures.max())],
                measure_basis="cell volume" if measure_unit == "m^3" else "in-plane cell area")


def cell_distribution(values, measures, selection):
    """Use the original cell measure, with no interpolation between cell values."""
    low, high = float(values.min()), float(values.max())
    fractions = np.linspace(0, 1, selection.bins + 1)
    # Convex endpoint weights avoid subtracting extreme opposite-signed values.
    edges = np.unique((1 - fractions)*low + fractions*high) if low < high else np.array([low, high])
    intervals = np.searchsorted(edges[1:-1], values, side="right")
    measure = np.bincount(intervals, weights=measures, minlength=len(edges)-1)
    report = dict(index=selection.index, edges=edges.tolist(), intervals=measure.tolist(),
                  values_sha256=digest(values.astype("<f8").tobytes()), threshold=selection.threshold)
    if selection.threshold is not None:
        limit = selection.threshold
        report.update(below=float(measures[values < limit].sum()), equal=float(measures[values == limit].sum()),
                      above=float(measures[values > limit].sum()))
    return report


def _sample_quantities(sample_data, centers, lengths, measures, measure_unit, links, density):
    planar = measure_unit == "m^2"
    with sample_data as sample:
        available = {name: (sample[key], unit, label) for name, (key, unit, label) in SCALARS.items() if key in sample}
        velocity = sample["velocity_m_s"]
        if "density_kg_m3" in sample:
            density = sample["density_kg_m3"]
    require(velocity.shape == centers.shape and np.isfinite(velocity).all(), "field-mismatch")
    for axis, column in zip("xyz", velocity.T, strict=True):
        available["u"+axis] = (column, "m/s", f"Velocity ({axis})")
    ratios = lengths.max(axis=1) / lengths.min(axis=1)
    if np.isfinite(ratios).all():
        available["edge_ratio"] = (ratios, "1", "Longest / shortest edge")
    available["cell_measure"] = (measures, measure_unit, "In-plane area" if planar else "Cell volume")
    available["speed"] = (np.hypot.reduce(velocity, axis=1), "m/s", "Speed")
    derivatives = {}
    if links:
        with np.errstate(all="ignore"):
            try:
                gradient = cell_gradient(centers, velocity, *links, 3 if measure_unit == "m^3" else 2)
                if gradient is not None:
                    derivatives = invariants(gradient)
            except np.linalg.LinAlgError:
                pass
    if derivatives and all(np.isfinite(v).all() for v in derivatives.values()):
        if "vorticity" in derivatives:
            curl = derivatives["vorticity"]
            for axis, component in zip("xyz", curl.T, strict=True):
                available["curl_"+axis] = (component, "1/s", f"Vorticity ({axis})")
            available["vorticity"] = (np.hypot.reduce(curl, axis=1), "1/s", "Vorticity magnitude")
        else:
            available["curl_z"] = (derivatives["vorticity_z"], "1/s", "Vorticity (z)")
        available["shear_rate"] = (derivatives["strain_rate"], "1/s", "Shear rate")
        available["div_u"] = (derivatives["velocity_divergence"], "1/s", "Velocity divergence")
        available["rotation_q"] = (derivatives["rotation_q"], "1/s^2", "Q criterion")
    available["rho"] = (density, "kg/m^3", "Mixture density" if "alpha" in available else "Density")
    return available


def evaluate(result, blob, expressions, view=None, distribution=None, frame=None, window=None):
    """Evaluate expressions on cell samples. Integrals use the cellwise-constant representation."""
    with _sealed_data(result, blob) as data:
        foam = result.get("foam_mesh") or result["foam"]
        count = foam["cells"]
        centers = _centres(data, count)
        measures, measure_unit, method, lengths = _geometry(data, centers)
        require(np.isfinite(measures).all() and (measures > 0).all(), "invalid-cell-geometry")
        planar = measure_unit == "m^2"
        if view is not None:
            geometry = data["points_m"], _connectivity(data)[0]
        links = []
        internal_faces, boundary_faces = _face_quality(data, centers, adjacency=links)
        quality = mesh_quality(foam, measures, measure_unit, lengths, centers, internal_faces, boundary_faces)
        if "foam_mesh" in result:
            require(not expressions and view is None and distribution is None and frame is None and window is None,
                    "native-cell-data-unavailable")
            return dict(source=foam["source"], cell_hash=foam["cell_hash"], planar=planar, association="cell",
                        count=count, mesh_quality=quality, measure_unit=measure_unit)
        entries = temporal_cell_frames(result, window) if window else []
        source, checksum, time_directory, entry = entries[-1] if entries else selected_cell_frame(result, frame)
        window_report = None
        if window:
            require(frame is None and len(expressions) == 1 and expressions[0] in WINDOW_FIELDS, "native-cell-window-field")
            quantity = expressions[0]
            values, window_report = _window_statistics(blob, data, count, entries, quantity, window)
            available = {quantity: (values, *WINDOW_FIELDS[quantity])}
            statistic = "Time-weighted mean" if window.statistic == "mean" else "RMS deviation about the time-weighted mean"
            method = f"{statistic} at each original cell. Linear interpolation between saved samples. {method}."
        else:
            sample_data = nullcontext(data) if entry == CELL_DATA else _load_cells(blob, entry, checksum)
            available = _sample_quantities(sample_data, centers, lengths, measures, measure_unit, links, foam["rho"])
    names = {key: value for key, (value, _, _) in available.items()}
    require(all(np.ndim(v) == 0 or np.shape(v) == (count,) for v in names.values())
            and all(np.isfinite(v).all() for v in names.values()), "field-mismatch")
    formulas = {"q": "0.5*rho*speed^2"} if not window else {}
    if "p" in available and not window:
        formulas["p_total"] = "p+q"
    if "nut" in available and not window:
        formulas["mu_t"] = "rho*nut"
    labels = {
        "q": ("Pa", "Dynamic pressure"),
        "p_total": ("Pa", "Static plus local dynamic pressure" if "alpha" in available else
                    "Incompressible total pressure (archived static pressure reference)"),
        "mu_t": ("Pa*s", "Turbulent dynamic viscosity"),
    }
    with np.errstate(all="ignore"):
        for key, formula in formulas.items():
            values = units.evaluate(formula, names, float_literals=True)
            if np.isfinite(values).all():
                names[key] = values
                available[key] = (values, *labels[key])
    dims = {key: units.unit_dims(unit) for key, (_, unit, _) in available.items()}
    measure = float(measures.sum())
    require(np.isfinite(measure) and measure > 0, "invalid-cell-geometry")
    weights = measures / measure
    report = dict(source=source, cell_hash=checksum, association="cell",
                  planar=planar, selection="all cells", measure=measure, measure_unit=measure_unit,
                  method=method, count=count, time_directory=time_directory,
                  mesh_quality=quality,
                  quantities=[dict(symbol=k, unit=u, label=label, formula=formulas.get(k))
                              for k, (_, u, label) in available.items()],
                  quantile_method="Inverse empirical cumulative distribution weighted by native cell measure",
                  rows=[])
    if window_report:
        report["window"] = window_report
    if len(foam.get("cell_frames", ())) > 1:
        report["archived_frames"] = [dict(frame=row["frame"], time_s=row["time_s"]) for row in foam["cell_frames"]]
    if "shear_rate" in available:
        report["gradient_method"] = (
            "Cell-centre velocity gradients use inverse-distance-squared least squares across shared faces. "
            "A second ring supplements poorly conditioned stencils. Wall values are excluded. "
            "These estimates can be one-sided near boundaries. Check mesh sensitivity.")
        if any(re.search(r"\b(curl_[xyz]|vorticity|shear_rate|div_u|rotation_q)\b", e) for e in expressions):
            report["method"] += ". " + report["gradient_method"]
    for index, expression in enumerate(expressions):
        row = dict(expression=expression)
        report["rows"].append(row)
        try:
            with np.errstate(all="ignore"):
                data = np.asarray(units.evaluate(expression, names, float_literals=True))
            dim, _, issues = units.expr_dims(expression, dims, strict_sums=True)
        except (units.ExprError, ArithmeticError, TypeError, ValueError) as exc:
            row["error"] = str(exc)
            continue
        if issues or dim is None:
            row["error"] = "; ".join(issues) or "The result unit is undefined."
            continue
        if not np.isrealobj(data) or data.shape not in ((), (count,)) or not np.isfinite(data).all():
            row["error"] = "The expression is undefined or non-real in one or more cells."
            continue
        data = np.broadcast_to(data, (count,)).astype(float)
        lo, hi = int(data.argmin()), int(data.argmax())
        magnitude = max(abs(data[lo]), abs(data[hi]))
        with np.errstate(all="ignore"):
            normalized = data / magnitude if magnitude else data
            normalized_mean = np.average(normalized, weights=weights)
            average = float(normalized_mean * magnitude)
            integral = average * report["measure"]
            rms = float(np.sqrt(np.average(normalized**2, weights=weights)) * magnitude)
            spread = float(np.sqrt(np.average((normalized - normalized_mean)**2, weights=weights))
                           * magnitude)
        if not np.isfinite([average, integral, rms, spread]).all():
            row["error"] = "The weighted result exceeds the supported numerical range."
            continue
        ordered = np.argsort(data, kind="stable")
        cumulative = np.cumsum(weights[ordered])
        ranks = np.searchsorted(cumulative, np.asarray(QUANTILES) * cumulative[-1], side="left")
        if view is not None and index == view.index:
            report["section"] = cell_section(*geometry, planar, view, data)
        if distribution is not None and index == distribution.index:
            report["distribution"] = cell_distribution(data, measures, distribution)
        unit = available[expression][1] if expression in available else units.fmt_dim(dim)
        row.update(unit=unit, integral_unit=units.fmt_dim(dim * units.unit_dims(measure_unit)),
                   weighted_mean=average, weighted_rms=rms, weighted_standard_deviation=spread,
                   weighted_quantiles=[dict(fraction=q, value=float(data[ordered[i]]))
                                       for q, i in zip(QUANTILES, ranks, strict=True)], integral=integral,
                   minimum=dict(value=float(data[lo]), cell=lo, xyz_m=centers[lo].tolist()),
                   maximum=dict(value=float(data[hi]), cell=hi, xyz_m=centers[hi].tolist()))
    return report
