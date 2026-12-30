"""Independent optical-cell fields and conservative segment-time exposure integration."""
from __future__ import annotations

from dataclasses import replace

import numpy as np


def chord_weights(mesh, start, end, duration, *, partial=False):
    """Return {cell: seconds} for a straight physical-time segment; no extrapolation."""
    m = mesh
    p, end = np.asarray(start, float), np.asarray(end, float)
    if not np.isfinite(duration) or duration < 0:
        raise ValueError("Exposure segment duration must be nonnegative and finite.")
    cell = int(m.locate(p[None, :])[0])
    if cell < 0:
        if partial:
            return {}
        raise ValueError("Particle segment begins outside the optical field.")
    delta = end-p
    length = float(np.linalg.norm(delta))
    if length == 0:
        return {cell: duration}
    direction = delta/length
    remaining, weights = length, {}
    for _ in range(m.n_cells * 2 + 4):
        plane = m.planes[cell]
        denominators = plane[:, :3] @ direction
        distances = np.divide(plane[:, 3] - plane[:, :3] @ p, denominators,
                              out=np.full(4, np.inf), where=denominators > 1e-14)
        distances[distances < -m.tolerance] = np.inf
        side = int(distances.argmin())
        distance = max(0.0, float(distances[side]))
        if not np.isfinite(distance):
            raise ValueError("Cannot resolve optical cell crossing on particle segment.")
        step = min(remaining, distance)
        weights[cell] = weights.get(cell, 0.0) + duration * step/length
        remaining -= step
        p = p + direction*step
        if remaining <= m.length*1e-13:
            weights[cell] += duration*remaining/length
            return weights
        cell = int(m.neighbours[cell, side])
        if cell < 0:
            if partial:
                return weights
            raise ValueError("Particle segment leaves the optical field; exposure cannot be extrapolated.")
    raise ValueError("Optical segment traversal failed to converge; inspect optical mesh topology.")


def chord_intervals(mesh, start, end, duration):
    """Return (cell, entry offset, dwell) in seconds, including re-entry after a gap."""
    if not duration:
        return []
    start, end = np.asarray(start, float), np.asarray(end, float)
    cells = chord_weights(mesh, start, end, duration, partial=True)
    if abs(sum(cells.values()) - duration) <= duration*1e-12:
        # Convex tetrahedra occur once, in traversal order.
        intervals, offset = [], 0.
        for cell, dwell in cells.items():
            intervals.append((cell, offset, dwell))
            offset += dwell
        return intervals

    delta = end - start
    if not np.any(delta):
        return []
    # The neighbour walk cannot see a later re-entry, or an initial approach
    # from outside. Clip the full chord against each candidate tetrahedron.
    from vtkmodules.vtkCommonCore import vtkIdList
    hits = vtkIdList()
    mesh._locator.FindCellsAlongLine(start, end, mesh.tolerance, hits)
    spans = []
    for k in range(hits.GetNumberOfIds()):
        cell = hits.GetId(k)
        planes = mesh.planes[cell]
        distance = planes[:, 3] - planes[:, :3] @ start
        speed = planes[:, :3] @ delta
        if np.any((speed == 0) & (distance < 0)):
            continue
        enter = speed < 0
        leave = speed > 0
        a = float(np.max(distance[enter] / speed[enter], initial=0.))
        b = float(np.min(distance[leave] / speed[leave], initial=1.))
        if b > a:
            spans.append((a, b, cell))
    intervals, cursor = [], 0.
    for a, b, cell in sorted(spans):
        # A chord coincident with a face can belong to two cells. Account
        # for each physical instant once, without filling a missing interval.
        a = max(a, cursor)
        if b > a:
            intervals.append((cell, duration*a, duration*(b-a)))
            cursor = b
    return intervals


class OpticalExposure:
    """Stationary cell-average fluence; batches retain spatial correlations in dose uncertainty.

    Integrates the existing trajectory's piecewise-linear geometry, splitting every optical
    face crossing. No projection to CFD nodes or smoothing across optical interfaces.
    Curvature error belongs to the particle trajectory; refine its maximum time step separately.
    """
    unit = "W/m^2"

    def __init__(self, result, band=None, action_weights=None):
        result.require_resolved()
        self.mesh = result.mesh
        if band is not None and action_weights is not None:
            raise ValueError("Select either one spectral band or action-spectrum weights.")
        if band is not None and (not isinstance(band, int) or not 0 <= band < len(result.wavelengths_nm)):
            raise ValueError("Optical exposure band index is out of range.")
        if action_weights is not None:
            weights = np.asarray(action_weights, float)
            if (weights.shape != result.wavelengths_nm.shape or not np.isfinite(weights).all()
                    or np.any(weights < 0)):
                raise ValueError("Action weights must be finite nonnegative factors per spectral band.")
            self.batches = np.einsum("bwc,w->bc", result.scores[:, :, :, 0], weights)/self.mesh.volumes
        else:
            self.batches = result._samples("fluence_rate", band)
        self.mean = self.batches.mean(axis=0)
        self.metadata = {"unit": self.unit, "integrated_unit": "J/m^2", "stationary": True,
                         "case_sha256": result.metadata["case_sha256"],
                         "run_id": result.metadata.get("run_id"), "case_index": result.metadata.get("case_index"),
                         "kernel_sha256": result.metadata["kernel_sha256"], "band": band,
                         "action_weights": None if action_weights is None else list(action_weights),
                         "representation": "optical cell averages, exact chord/face splitting",
                         "uncertainty": "optical batch standard error; excludes trajectory/discretization error"}

    def evaluate(self, points, times=None):
        if times is not None and not np.isfinite(times).all():
            raise ValueError("Exposure evaluation times must be finite.")
        ids = self.mesh.locate(points)
        if np.any(ids < 0):
            raise ValueError("Particle location is outside the optical field.")
        return self.mean[ids]

    def segment_weights(self, start, end, duration):
        return chord_weights(self.mesh, start, end, duration)

    def integrate(self, points, times):
        """Cumulative mean exposure at saved positions and final optical standard error."""
        points, times = np.asarray(points, float), np.asarray(times, float)
        if (points.shape != (len(times), 3) or not len(times) or not np.isfinite(points).all()
                or not np.isfinite(times).all() or np.any(np.diff(times) < 0)):
            raise ValueError("Exposure needs finite N x 3 points and nondecreasing physical times.")
        self.evaluate(points[:1], times[:1])
        accumulated = np.zeros(len(self.batches))
        dose = np.zeros(len(points))
        for i, dt in enumerate(np.diff(times)):
            for cell, duration in self.segment_weights(points[i], points[i+1], dt).items():
                accumulated += duration*self.batches[:, cell]
            dose[i+1] = accumulated.mean()
        se = accumulated.std(ddof=1)/np.sqrt(len(accumulated))
        return dose, float(se)


def add_exposure(result, fields):
    """Return a TraceResult with additional integrals, preserving IDs, weights and statuses.

    Undefined optical domains raise an explicit error; the original TraceResult is unchanged.
    This also works with already-saved particle trajectories, without rerunning CFD or tracking.
    """
    import re
    from .particles import TraceResult
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) for name in fields):
        raise ValueError("Exposure names must be alphanumeric identifiers beginning with a letter.")
    particles, errors = [], {}
    for p in result.trajectories:
        if set(fields).intersection(p.integrals):
            raise ValueError("Optical exposure name duplicates an existing trajectory integral.")
        integrals = dict(p.integrals)
        for name, optical in fields.items():
            try:
                integrals[name], se = optical.integrate(p.position, p.time)
            except ValueError as exc:
                raise ValueError(f"Particle {p.particle_id}, exposure {name}: {exc}") from exc
            errors.setdefault(name, {})[str(p.particle_id)] = se
        particles.append(replace(p, integrals=integrals))
    return TraceResult(particles, {**result.metadata,
                                   "independent_fields": {name: f.metadata for name, f in fields.items()},
                                   "exposure_standard_error_J_m2": errors})
