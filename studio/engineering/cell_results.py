"""Calculations on sealed OpenFOAM cell fields in original cell order."""
import io
import zipfile

import numpy as np

from studio.core import units

from .contracts import digest, require


SCALARS = {
    "p": ("pressure_Pa", "Pa", "Static pressure"),
    "p_kinematic": ("kinematic_pressure_m2_s2", "m^2/s^2", "Kinematic pressure"),
    "k": ("k_m2_s2", "m^2/s^2", "Turbulent kinetic energy"),
    "nut": ("nut_m2_s", "m^2/s", "Turbulent kinematic viscosity"),
    "epsilon": ("epsilon_m2_s3", "m^2/s^3", "Turbulent dissipation"),
    "omega": ("omega_per_s", "1/s", "Specific turbulent dissipation"),
}
CELL_DATA = "work/std1/sol_0_0/cells.npz"


def _measures(data, centers):
    xyz = data["points_m"]
    linear = "tetrahedra" in data
    cells = data["tetrahedra" if linear else "hexahedra"]
    require(xyz.ndim == 2 and xyz.shape[1] == 3 and np.isfinite(xyz).all()
            and cells.shape == (len(centers), 4 if linear else 8)
            and np.issubdtype(cells.dtype, np.integer)
            and cells.min() >= 0 and cells.max() < len(xyz), "invalid-cell-geometry")
    corners = xyz[cells]
    if linear:
        measures = np.abs(np.linalg.det(corners[:, 1:] - corners[:, :1])) / 6
        return measures, "m^3", "Volume-weighted cell data"
    # The planar adapter stores a Cartesian extrusion. Prove every cell has
    # the eight distinct box corners before using the native in-plane measure.
    low, high = corners.min(axis=1), corners.max(axis=1)
    tolerance = 1e-9 * (high - low)
    at_low = np.abs(corners - low[:, None]) <= tolerance[:, None]
    at_high = np.abs(corners - high[:, None]) <= tolerance[:, None]
    codes = at_high @ np.array([1, 2, 4])
    require(np.logical_xor(at_low, at_high).all() and
            (np.sort(codes, axis=1) == np.arange(8)).all(), "invalid-cell-geometry")
    return np.prod((high - low)[:, :2], axis=1), "m^2", "Area-weighted cell data per unit depth"


def evaluate(result, blob, expressions):
    """Evaluate expressions on cell samples. Integrals use the cellwise-constant representation."""
    foam = result.get("foam", {})
    require("cell_hash" in foam, "native-cell-data-unavailable")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(CELL_DATA in archive.namelist() and archive.getinfo(CELL_DATA).file_size <= 64 << 20,
                "native-cell-data-unavailable")
        raw = archive.read(CELL_DATA)
    require(digest(raw) == foam["cell_hash"], "field-mismatch")
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        centers = data["centres_m"]
        count = foam["cells"]
        require(0 < count <= 100000 and centers.shape == (count, 3)
                and np.isfinite(centers).all(), "invalid-cell-geometry")
        measures, measure_unit, method = _measures(data, centers)
        require(np.isfinite(measures).all() and (measures > 0).all(), "invalid-cell-geometry")
        available = {name: (data[key], unit, label) for name, (key, unit, label) in SCALARS.items() if key in data}
        velocity = data["velocity_m_s"]
        require(velocity.shape == centers.shape and np.isfinite(velocity).all(), "field-mismatch")
        for axis, column in zip("xyz", velocity.T, strict=True):
            available["u"+axis] = (column, "m/s", f"Velocity ({axis})")
        available["speed"] = (np.hypot.reduce(velocity, axis=1), "m/s", "Speed")
        available["rho"] = (foam["rho"], "kg/m^3", "Density")
    names = {key: value for key, (value, _, _) in available.items()}
    require(all(np.ndim(v) == 0 or np.shape(v) == (count,) for v in names.values())
            and all(np.isfinite(v).all() for v in names.values()), "field-mismatch")
    dims = {key: units.unit_dims(unit) for key, (_, unit, _) in available.items()}
    report = dict(source=result["source"], cell_hash=foam["cell_hash"], association="cell",
                  selection="all cells", measure=float(measures.sum()), measure_unit=measure_unit,
                  method=method, count=count, time_directory=foam["time_directory"],
                  quantities=[dict(symbol=k, unit=u, label=label) for k, (_, u, label) in available.items()],
                  rows=[])
    for expression in expressions:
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
            average = float(np.average(data, weights=measures))
            integral = average * report["measure"]
            rms = float(np.sqrt(np.average((data / magnitude)**2, weights=measures)) * magnitude) if magnitude else 0.
        if not np.isfinite([average, integral, rms]).all():
            row["error"] = "The weighted result exceeds the supported numerical range."
            continue
        row.update(unit=units.fmt_dim(dim), integral_unit=units.fmt_dim(dim * units.unit_dims(measure_unit)),
                   weighted_mean=average, weighted_rms=rms, integral=integral,
                   minimum=dict(value=float(data[lo]), cell=lo, xyz_m=centers[lo].tolist()),
                   maximum=dict(value=float(data[hi]), cell=hi, xyz_m=centers[hi].tolist()))
    return report
