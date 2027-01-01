"""Velocity gradients from native simplices, in metres and seconds."""

import numpy as np

from .gradients import on_simplices, recovered_gradient, shape_gradients


QUANTITIES = {
    "vorticity": ("spf.omega", "1/s", ["x", "y", "z"]),
    "vorticity_theta": ("spf.omega_theta", "1/s", []),
    "vorticity_z": ("spf.omega_z", "1/s", []),
    "strain_rate": ("spf.shear", "1/s", []),
    "velocity_divergence": ("spf.div", "1/s", []),
    "rotation_q": ("spf.Q", "1/s^2", []),
}


def invariants(gradient):
    transpose = gradient.transpose(0, 2, 1)
    symmetric = (gradient + transpose) * .5
    spin = (gradient - transpose) * .5
    s2 = (symmetric**2).sum(axis=(1, 2))
    w2 = (spin**2).sum(axis=(1, 2))
    result = dict(strain_rate=np.sqrt(2*s2), rotation_q=(w2-s2)*.5,
                  velocity_divergence=np.trace(gradient, axis1=1, axis2=2))
    if gradient.shape[1] == 2:
        result["vorticity_z"] = 2*spin[:, 1, 0]
    else:
        result["vorticity"] = 2*spin[:, [2, 0, 1], [1, 2, 0]]
    return result


def cylindrical(gradient, radius, velocity):
    """Embed the meridian in the right-handed (r, θ, axial) basis."""
    axis = radius == 0
    if (np.any(radius < 0) or np.any(velocity[:, 2] != 0) or
            np.any(abs(velocity[axis, 0]) > 1e-10*np.max(abs(velocity)))):
        return {}
    full = np.zeros((len(radius), 3, 3))
    full[:, ::2, ::2] = gradient
    # Smooth axis limit: u_r/r -> ∂u_r/∂r. Both odd shear terms vanish.
    full[:, 1, 1] = np.divide(velocity[:, 0], radius, where=~axis, out=gradient[:, 0, 0].copy())
    full[axis, 0, 2] = full[axis, 2, 0] = 0.
    result = invariants(full)
    result["vorticity_theta"] = result.pop("vorticity")[:, 1]
    return result


def fluid_domain(sol):
    regions = sol.meta.get("var_domains", {}).get("velocity", ())
    if len(regions) == 1 and sol.sdim in (2, 3) and set(regions) < set(sol.topo.bulk):
        return regions[0]
    return None


def recover(sol, velocity):
    """Fixed Elmer fields within one continuous fluid domain."""
    axial = sol.meta.get("axi")
    region = fluid_domain(sol)
    if (sol.moving or axial and sol.sdim != 2 or sol.meta.get("backend") == "openfoam"
            or sol.kind != "study.stationary" or (len(sol.topo.bulk) != 1 and region is None) or sol.sdim not in (2, 3)
            or (sol.sdim == 2 and np.any(velocity[:, 2] != 0))):
        return {}
    gradient = on_simplices(sol, velocity, domain=region)
    if gradient is None:
        return {}
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        result = cylindrical(gradient, sol.topo.nodes[:, 0]*sol.scale, velocity) if axial else invariants(gradient)
    return result if all(np.isfinite(v).all() for v in result.values()) else {}


def cell_gradient(centres, velocity, owner, neighbour, dimension):
    """Local inverse-distance-squared least squares across internal faces.

    Use a second ring only for cells without a well-conditioned first-ring
    system. Never bridge a solid gap by choosing neighbours in Euclidean space.
    """
    count = len(centres)
    if not len(owner) or (dimension == 2 and np.any(velocity[:, 2] != 0)):
        return None
    gram = np.zeros((count, dimension, dimension))
    rhs = np.zeros_like(gram)

    def accumulate(i, j, both):
        for start in range(0, len(i), 32768):
            a, b = i[start:start+32768], j[start:start+32768]
            dx = centres[b, :dimension] - centres[a, :dimension]
            du = velocity[b, :dimension] - velocity[a, :dimension]
            distance = np.linalg.norm(dx, axis=1)
            if not (distance > 0).all():
                return False
            unit = dx / distance[:, None]
            matrix = unit[:, :, None]*unit[:, None, :]
            product = (du/distance[:, None])[:, :, None]*unit[:, None, :]
            for index in ((a, b) if both else (a,)):
                np.add.at(gram, index, matrix)
                np.add.at(rhs, index, product)
        return True

    def deficient():
        eigen = np.linalg.eigvalsh(gram)
        return np.flatnonzero(eigen[:, 0] <= 1e-8*eigen[:, -1])

    if not accumulate(owner, neighbour, True):
        return None
    weak = deficient()
    if len(weak):
        # Both planar quads and tetrahedra have at most four adjacent cells.
        origin = np.r_[owner, neighbour]
        order = np.argsort(origin, kind="stable")
        degrees = np.bincount(origin, minlength=count)
        if degrees.max() > 4:
            return None
        slot = np.arange(len(origin)) - np.repeat(degrees.cumsum()-degrees, degrees)
        adjacent = np.full((count+1, 4), count, dtype=int)
        adjacent[origin[order], slot] = np.r_[neighbour, owner][order]
        for start in range(0, len(weak), 4096):
            ids = weak[start:start+4096]
            first = adjacent[ids]
            second = np.sort(adjacent[first].reshape(len(ids), 16), axis=1)
            keep = (second != count) & (second != ids[:, None])
            keep[:, 1:] &= second[:, 1:] != second[:, :-1]
            for direct in first.T:
                keep &= second != direct[:, None]
            row, col = np.nonzero(keep)
            if not accumulate(ids[row], second[row, col], False):
                return None
        if len(deficient()):
            return None
    gradient = rhs @ np.linalg.inv(gram)
    return gradient if np.isfinite(gradient).all() else None


PRESSURES = {"dynamic_pressure": ("spf.q", "Pa", []), "total_pressure": ("spf.pt", "Pa", [])}


def pressure_layout(sol):
    return f"Incompressible pressure · archived density {sol.flow_density:.12g} kg/m³"


def pressure_fields(sol, velocity, pressure):
    density = getattr(sol, "flow_density", None)
    if (density is None or not (0 < density < np.inf) or sol.moving or
            (len(sol.topo.bulk) != 1 and fluid_domain(sol) is None)
            or sol.kind != "study.stationary" or sol.meta.get("backend") == "openfoam"
            or "spf" not in sol.meta.get("physics", ()) or velocity.shape != (len(sol.topo.nodes), 3)
            or pressure.shape != (len(velocity),)):
        return {}
    with np.errstate(over="ignore", invalid="ignore"):
        q = (.5*density)*np.einsum("ij,ij->i", velocity, velocity)
        total = pressure+q
    return dict(dynamic_pressure=q, total_pressure=total) if np.isfinite(total).all() else {}
