"""Inspect fields in the native face order of a sealed Foundation solution."""
import io
import math
import zipfile

import numpy as np

from .contracts import digest, require


def selected_wall(spec, result):
    report = result.get("foam", {}).get("wall", {})
    require(report.get("status") == "available" and report.get("face_hash"), "wall-source-unavailable")
    row = next((row for row in report["boundaries"] if row["boundary"] == spec.boundary), None)
    require(row is not None and (spec.quantity != "y_plus" or "y_plus" in row), "wall-quantity-unavailable")
    require((spec.reference_speed_m_s is not None) == (spec.quantity == "skin_friction"), "wall-reference-speed")
    if spec.quantity in ("friction_velocity", "skin_friction"):
        density = report.get("density_kg_m3")
        require(isinstance(density, (int, float)) and math.isfinite(density) and density > 0, "wall-density-unavailable")
    return report, row


def evaluate_wall(spec, result, blob):
    report, row = selected_wall(spec, result)
    entry = "work/std1/sol_0_0/wall-faces.npz"
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(entry in archive.namelist() and archive.getinfo(entry).file_size <= 32 << 20,
                "wall-source-unavailable")
        raw = archive.read(entry)
    require(digest(raw) == report["face_hash"], "wall-source-mismatch")
    key = "y_plus" if spec.quantity == "y_plus" else "shear_Pa"
    unit = {"shear": "Pa", "y_plus": "1", "friction_velocity": "m/s", "skin_friction": "1"}[spec.quantity]
    coordinates = dict(kind="wall", source=spec.source.model_dump(), boundary=spec.boundary, label=row["label"],
                       quantity=spec.quantity, unit=unit,
                       measure=row["measure"], measure_unit=report["measure_unit"],
                       face_hash=report["face_hash"], utility_hash=report["utility_hash"],
                       time_directory=report["time_directory"], count=row["faces"])
    method = ("Final saved OpenFOAM output. Each sample is associated with its native no-slip face. "
              + ("Wall traction projected onto the tangent plane using the archived fluid density."
                 if key == "shear_Pa" else "Dimensionless wall distance from the native turbulence model."))
    derived = spec.quantity in ("friction_velocity", "skin_friction")
    if not derived:
        coordinates["statistics"] = {field:row[key][field] for field in ("minimum", "mean", "maximum")}
        if row["faces"] > 24000:
            return dict(coordinates, method=method, axis=None, mesh=None, faces=None)
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        indices = np.flatnonzero(data["boundary"] == spec.boundary)
        require(indices.size == row["faces"] > 0, "wall-source-mismatch")
        centre, vertices, area, traction, native = (data[k][indices] for k in
            ("centre_m", "vertices_m", "measure", "traction_Pa", "native_face"))
        values = np.linalg.norm(traction, axis=1) if key == "shear_Pa" else data[key][indices]
    require(len(np.unique(native)) == len(indices) and np.all(area > 0)
            and all(np.isfinite(a).all() for a in (centre, vertices, area, traction, values)),
            "wall-source-mismatch")
    if derived:
        density = report["density_kg_m3"]
        coordinates["density_kg_m3"] = density
        if spec.quantity == "friction_velocity":
            with np.errstate(over="ignore", invalid="ignore"):
                values = np.sqrt(values / density)
            method += " Friction velocity is √(|τwall|/ρ), evaluated on each face before measure-weighted averaging."
        else:
            speed = spec.reference_speed_m_s
            pressure = 0.5 * density * speed**2
            require(math.isfinite(pressure) and pressure > 0, "wall-reference-speed")
            with np.errstate(over="ignore", invalid="ignore"):
                values = values / pressure
            coordinates.update(reference_speed_m_s=speed, reference_pressure_Pa=pressure)
            method += " Skin-friction magnitude is |τwall|/(ρ Uref²/2), evaluated with one declared reference speed."
        require(np.isfinite(values).all(), "wall-friction-range")
        peak = float(values.max())
        mean = float(np.average(values / peak, weights=area) * peak) if peak else 0.
        coordinates["statistics"] = dict(minimum=float(values.min()), maximum=peak, mean=mean)
        if row["faces"] > 24000:
            return dict(coordinates, method=method, axis=None, mesh=None, faces=None)
    axis, mesh = None, None
    if report["measure_unit"] == "m":
        spans = np.ptp(vertices.reshape(-1, 3), axis=0)
        axis = int(np.argmax(spans[:2]))
        order = np.argsort(centre[:, axis], kind="stable")
        require(spans[axis] > 0 and spans[1-axis] < 1e-9*spans[axis], "wall-source-mismatch")
    else:
        # A tetrahedral OpenFOAM wall face is an original triangle.
        require(vertices.shape == (len(indices), 3, 3), "wall-source-mismatch")
        points, inverse = np.unique(vertices.reshape(-1, 3), axis=0, return_inverse=True)
        mesh = dict(points=points.tolist(),
                    faces=np.column_stack((np.arange(len(indices))+1, inverse.reshape(-1, 3))).tolist())
        order = slice(None)
    return dict(coordinates, method=method, axis=axis, mesh=mesh,
                faces=dict(native_face=native[order].tolist(), centre_m=centre[order].tolist(),
                           measure=area[order].tolist(), traction_Pa=traction[order].tolist(),
                           values=values[order].tolist()))
