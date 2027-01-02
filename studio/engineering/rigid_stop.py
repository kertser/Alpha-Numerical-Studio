"""Clearance and reaction of one native Elmer displacement limiter."""

import numpy as np

from . import quadrature
from .contracts import digest, require


def report(sol, face, axis, sign, clearance):
    masked = sol._node_mask("boundary", [face])
    arrays = sol.arrays(0)
    displacement = arrays.get("displacement")
    loads = arrays.get("displacement contact load")
    shape = (len(sol.topo.nodes), 3)
    require(masked is not None and masked.any() and displacement is not None and loads is not None
            and displacement.shape == loads.shape == shape and np.isfinite(displacement).all()
            and np.isfinite(loads).all(), "rigid-stop-evidence")
    revolved = sol.sdim == 2 and sol.meta.get("axi")
    per_depth = sol.sdim == 2 and not revolved
    points = sol.topo.nodes*sol.scale
    integral = quadrature.nodal_weights(points, sol.topo.bnd[face], bool(revolved))
    require(integral is not None and np.isfinite(integral[1]) and integral[1] > 0, "rigid-stop-evidence")
    _, measure = integral
    margin = clearance - sign*displacement[masked, axis]
    tolerance = 1e-9*max(np.ptp(points[:, axis]), abs(clearance))
    scale = 2*np.pi if revolved else 1.
    outward = sign*scale*float(loads[masked, axis].sum())
    reaction_tolerance = 1e-9*max(scale*np.abs(loads[:, axis]).sum(), 1e-12)
    require(margin.min() >= -tolerance and outward <= reaction_tolerance, "rigid-stop-evidence")
    engaged = outward < -reaction_tolerance
    require(not engaged or margin.min() <= tolerance, "rigid-stop-evidence")
    compression = -outward if engaged else 0.
    return dict(boundary=face, axis="xyz"[axis], outward_sign=sign, clearance_m=clearance,
                minimum_gap_m=float(margin.min()), maximum_gap_m=float(margin.max()),
                status="engaged" if engaged else "touching" if margin.min() <= tolerance else "open",
                compressive_force=compression, force_unit="N/m" if per_depth else "N",
                measure=measure, measure_unit="m" if per_depth else "m²",
                mean_pressure_Pa=compression/measure, revolved=bool(revolved),
                contact_load_sha256=digest(loads.astype("<f8").tobytes()),
                displacement_sha256=digest(displacement.astype("<f8").tobytes()))
