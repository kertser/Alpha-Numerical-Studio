"""Inspect fields in the native face order of a sealed Foundation solution."""
import io
import math
import zipfile

import numpy as np

from studio.core.backends.openfoam.case import time_name

from . import fields
from .contracts import digest, require
from .foam import WALL_FRAME

WALL_ROOT = "work/std1/sol_0_0/"
WALL_FACES = WALL_ROOT + "wall-faces.npz"
WALL_UNITS = {"shear": "Pa", "y_plus": "1", "friction_velocity": "m/s", "skin_friction": "1"}
WALL_NAMES = {"shear": "Mean wall shear magnitude", "y_plus": "Mean wall y⁺",
              "friction_velocity": "Mean friction velocity", "skin_friction": "Mean skin-friction magnitude"}


def selected_wall(spec, result):
    report = result.get("foam", {}).get("wall", {})
    require(report.get("status") == "available" and report.get("face_hash"), "wall-source-unavailable")
    row = next((row for row in report["boundaries"] if row["boundary"] == spec.boundary), None)
    require(row is not None and (spec.quantity != "y_plus" or "y_plus" in row), "wall-quantity-unavailable")
    require((spec.reference_speed_m_s is not None) == (spec.quantity == "skin_friction"), "wall-reference-speed")
    if spec.band:
        require(spec.band.lower_m < spec.band.upper_m and
                (spec.band.axis != "z" or report["measure_unit"] != "m"), "wall-face-range")
    if spec.quantity in ("friction_velocity", "skin_friction"):
        density = report.get("density_kg_m3")
        require(isinstance(density, (int, float)) and math.isfinite(density) and density > 0, "wall-density-unavailable")
    frames = report.get("frames", ())
    require(not (spec.history and spec.frame is not None) and
            (spec.plot_scale is None or spec.history and not spec.plot_scale.frequency), "wall-output-selection")
    if spec.history:
        require(len(frames) > 1, "wall-history-unavailable")
    if spec.frame is not None:
        require(any(frame["frame"] == spec.frame for frame in frames), "wall-frame-unavailable")
    return report, row


def _read(archive, entry, checksum):
    require(entry in archive.namelist() and archive.getinfo(entry).file_size <= 32 << 20,
            "wall-source-unavailable")
    raw = archive.read(entry)
    require(digest(raw) == checksum, "wall-source-mismatch")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def _verified_frame(report, result, entry):
    index = entry["frame"]
    series = result.get("series", ())
    require(0 <= index < len(series), "wall-source-mismatch")
    sample = series[index]["source"]["quantity"]
    require(sample.get("study") == "time" and sample["time_s"] == entry["time_s"]
            and entry["time_directory"] == time_name(entry["time_s"]), "wall-source-mismatch")
    if index == len(series)-1:
        require(entry["face_hash"] == report["face_hash"]
                and entry["time_directory"] == report["time_directory"], "wall-source-mismatch")


def _samples(archive, base, report, entry, indices, need_y_plus):
    if entry is None or entry["face_hash"] == report["face_hash"]:
        arrays = base
    else:
        arrays = _read(archive, WALL_ROOT + WALL_FRAME.format(frame=entry["frame"]), entry["face_hash"])
    try:
        traction = arrays["traction_Pa"]
        y_plus = arrays["y_plus"] if need_y_plus else None
        count = len(base["boundary"])
        require(traction.shape == (count, 3) and (y_plus is None or y_plus.shape == (count,)),
                "wall-source-mismatch")
        traction = traction[indices]
        y_plus = y_plus[indices] if y_plus is not None else None
        require(np.isfinite(traction).all() and (y_plus is None or
                (np.isfinite(y_plus).all() and np.all(y_plus >= 0))), "wall-source-mismatch")
        return traction, y_plus
    finally:
        if arrays is not base:
            arrays.close()


def _values(spec, report, traction, y_plus):
    if spec.quantity == "y_plus":
        return y_plus, {}
    values = np.linalg.norm(traction, axis=1)
    extra = {}
    if spec.quantity in ("friction_velocity", "skin_friction"):
        density = report["density_kg_m3"]
        extra["density_kg_m3"] = density
        with np.errstate(over="ignore", invalid="ignore"):
            if spec.quantity == "friction_velocity":
                values = np.sqrt(values / density)
            else:
                speed = spec.reference_speed_m_s
                pressure = 0.5 * density * speed**2
                require(math.isfinite(pressure) and pressure > 0, "wall-reference-speed")
                values = values / pressure
                extra.update(reference_speed_m_s=speed, reference_pressure_Pa=pressure)
    require(np.isfinite(values).all(), "wall-friction-range")
    return values, extra


def _mean(values, area):
    peak = float(values.max())
    return float(np.average(values / peak, weights=area) * peak) if peak else 0.


def _wall_indices(data, spec, row):
    indices = np.flatnonzero(data["boundary"] == spec.boundary)
    require(len(indices) == row["faces"] > 0, "wall-source-mismatch")
    if spec.band:
        position = data["centre_m"][indices, "xyz".index(spec.band.axis)]
        require(np.isfinite(position).all(), "wall-source-mismatch")
        indices = indices[(position >= spec.band.lower_m) & (position <= spec.band.upper_m)]
        require(len(indices) > 0, "wall-face-range-empty")
    return indices


def _history(spec, result, blob, report, row):
    times, _ = fields.series_axis(result, "time")
    dates = {entry["frame"]: entry for entry in report["frames"]}
    require(len(dates) == len(report["frames"]), "wall-source-mismatch")
    series = []
    with zipfile.ZipFile(io.BytesIO(blob)) as archive, _read(archive, WALL_FACES, report["face_hash"]) as base:
        indices = _wall_indices(base, spec, row)
        area = base["measure"][indices]
        require(np.isfinite(area).all() and np.all(area > 0), "wall-source-mismatch")
        for index, (time, frame) in enumerate(zip(times, result["series"], strict=True)):
            item = dict(frame=index, coordinate=time, source=frame["source"], value=None,
                        issue="Native wall data unavailable")
            if entry := dates.get(index):
                _verified_frame(report, result, entry)
                traction, y_plus = _samples(archive, base, report, entry, indices, spec.quantity == "y_plus")
                values, _ = _values(spec, report, traction, y_plus)
                item.update(value=_mean(values, area), issue=None, native_time=entry["time_directory"],
                            native_wall={key: value for key, value in entry.items() if key.endswith("_hash")})
            series.append(item)
    require(sum(item["value"] is not None for item in series) > 1, "wall-history-unavailable")
    by_wall = dict(label=WALL_NAMES[spec.quantity], unit=WALL_UNITS[spec.quantity], boundary=spec.boundary,
                   boundary_label=row["label"], measure=row["measure"], measure_unit=report["measure_unit"],
                   utility_hash=report["utility_hash"])
    if spec.reference_speed_m_s is not None:
        by_wall["reference_speed_m_s"] = spec.reference_speed_m_s
    method = ("Spatial mean over the same native no-slip wall faces at each saved OpenFOAM output. "
              "Wall length weights planar faces and wall area weights spatial faces. "
              "Each face quantity is evaluated before averaging.")
    if spec.band:
        by_wall.update(measure=float(area.sum()), band=spec.band.model_dump())
        method += " The inclusive coordinate range selects complete faces by their original centres."
    answer = dict(kind="series", axis="time", axis_unit="s", source=result["source"],
                  samples=series, native_wall=by_wall, method=method)
    if statistics := fields.time_statistics(series):
        answer["time_statistics"] = statistics
    return answer


def evaluate_wall(spec, result, blob):
    report, row = selected_wall(spec, result)
    if spec.history:
        return _history(spec, result, blob, report, row)
    entry = next((frame for frame in report.get("frames", ()) if frame["frame"] == spec.frame), None)
    if entry:
        _verified_frame(report, result, entry)
    key = "y_plus" if spec.quantity == "y_plus" else "shear_Pa"
    unit = WALL_UNITS[spec.quantity]
    coordinates = dict(kind="wall", source=spec.source.model_dump(), boundary=spec.boundary, label=row["label"],
                       quantity=spec.quantity, unit=unit,
                       measure=row["measure"], measure_unit=report["measure_unit"],
                       face_hash=report["face_hash"], utility_hash=report["utility_hash"],
                       time_directory=report["time_directory"], count=row["faces"])
    if entry:
        coordinates.update(time_directory=entry["time_directory"], face_hash=entry["face_hash"],
                           stress_hash=entry["stress_hash"], y_plus_hash=entry.get("y_plus_hash"))
    method = ((f"Saved OpenFOAM output at {entry['time_directory']} s. " if entry else "Final saved OpenFOAM output. ")
              + "Each sample is associated with its native no-slip face. "
              + ("Wall traction projected onto the tangent plane using the archived fluid density."
                 if key == "shear_Pa" else "Dimensionless wall distance from the native turbulence model."))
    derived = spec.quantity in ("friction_velocity", "skin_friction")
    if not derived and entry is None and spec.band is None:
        coordinates["statistics"] = {field:row[key][field] for field in ("minimum", "mean", "maximum")}
    with zipfile.ZipFile(io.BytesIO(blob)) as archive, _read(archive, WALL_FACES, report["face_hash"]) as data:
        if not derived and entry is None and spec.band is None and row["faces"] > 24000:
            return dict(coordinates, method=method, axis=None, mesh=None, faces=None)
        indices = _wall_indices(data, spec, row)
        centre, vertices, area, native = (data[k][indices] for k in
            ("centre_m", "vertices_m", "measure", "native_face"))
        traction, y_plus = _samples(archive, data, report, entry, indices, key == "y_plus")
    require(len(np.unique(native)) == len(indices) and np.all(area > 0)
            and all(np.isfinite(a).all() for a in (centre, vertices, area)),
            "wall-source-mismatch")
    values, extra = _values(spec, report, traction, y_plus)
    coordinates.update(extra)
    if spec.band:
        coordinates.update(band=spec.band.model_dump(), count=len(indices), measure=float(area.sum()))
        method += " The inclusive coordinate range selects complete faces by their original centres."
    if derived:
        if spec.quantity == "friction_velocity":
            method += " Friction velocity is √(|τwall|/ρ), evaluated on each face before measure-weighted averaging."
        else:
            method += " Skin-friction magnitude is |τwall|/(ρ Uref²/2), evaluated with one declared reference speed."
    if derived or entry or spec.band:
        coordinates["statistics"] = dict(minimum=float(values.min()), maximum=float(values.max()), mean=_mean(values, area))
    if len(indices) > 24000:
        return dict(coordinates, method=method, axis=None, mesh=None, faces=None)
    axis, mesh = None, None
    if report["measure_unit"] == "m":
        spans = np.ptp(vertices.reshape(-1, 3), axis=0)
        axis = int(np.argmax(spans[:2]))
        order = np.argsort(centre[:, axis], kind="stable")
        require(spans[axis] > 0 and spans[1-axis] < 1e-9*spans[axis], "wall-source-mismatch")
    else:
        # Split block faces for display, keeping one native ID and reading per face.
        require(vertices.ndim == 3 and vertices.shape in ((len(indices), 3, 3), (len(indices), 4, 3)),
                "wall-source-mismatch")
        points, inverse = np.unique(vertices.reshape(-1, 3), axis=0, return_inverse=True)
        connectivity = inverse.reshape(len(indices), vertices.shape[1])
        face_ids = np.arange(len(indices)) + 1
        triangles = np.column_stack((face_ids, connectivity[:, :3]))
        if vertices.shape[1] == 4:
            triangles = np.concatenate((triangles, np.column_stack((face_ids, connectivity[:, [0, 2, 3]]))))
        mesh = dict(points=points.tolist(), faces=triangles.tolist())
        order = slice(None)
    return dict(coordinates, method=method, axis=axis, mesh=mesh,
                faces=dict(native_face=native[order].tolist(), centre_m=centre[order].tolist(),
                           measure=area[order].tolist(), traction_Pa=traction[order].tolist(),
                           values=values[order].tolist()))
