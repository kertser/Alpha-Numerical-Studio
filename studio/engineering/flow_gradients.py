"""Velocity gradients from native simplices, in metres and seconds."""

import numpy as np


QUANTITIES = {
    "vorticity": ("spf.omega", "1/s", ["x", "y", "z"]),
    "vorticity_theta": ("spf.omega_theta", "1/s", []),
    "vorticity_z": ("spf.omega_z", "1/s", []),
    "strain_rate": ("spf.shear", "1/s", []),
    "velocity_divergence": ("spf.div", "1/s", []),
    "rotation_q": ("spf.Q", "1/s^2", []),
}


def shape_gradients(dimension, quadratic):
    """Barycentric shape derivatives at interpolation nodes in VTK order."""
    barycentric = np.eye(dimension+1)
    gradients = np.vstack((-np.ones(dimension), np.eye(dimension)))
    if not quadratic:
        return np.broadcast_to(gradients, (dimension+1, *gradients.shape))
    edges = [(0,1), (1,2), (2,0)]
    if dimension == 3:
        edges.extend([(0,3), (1,3), (2,3)])
    mid = barycentric[np.asarray(edges)].mean(axis=1)
    result = []
    for weights in np.vstack((barycentric, mid)):
        corners = (4*weights[:, None]-1) * gradients
        sides = [4*(weights[a]*gradients[b]+weights[b]*gradients[a]) for a, b in edges]
        result.append(np.vstack((corners, sides)))
    return np.array(result)


def recovered_gradient(nodes, cells, velocity):
    """Average one-sided derivatives at shared nodes with local Jacobian weights."""
    dimension = nodes.shape[1]
    quadratic = cells.shape[1] > dimension+1
    derivatives = shape_gradients(dimension, quadratic)
    if len(derivatives) != cells.shape[1]:
        raise ValueError("Expected a linear or quadratic simplex.")
    total = np.zeros((len(nodes), dimension, dimension))
    weights = np.zeros(len(nodes))
    for start in range(0, len(cells), 2048):
        ids = cells[start:start+2048]
        x = nodes[ids]
        v = velocity[ids, :dimension]
        # Subtract a common origin to preserve small spatial and velocity differences.
        x -= x[:, :1].copy()
        v -= v[:, :1].copy()
        for i, d in enumerate(derivatives):
            jac = x.transpose(0, 2, 1) @ d
            det = np.linalg.det(jac)
            if i == 0:
                initial = np.sign(det)
            if not (det*initial > 0).all():
                return None
            gradient = (v.transpose(0, 2, 1) @ d) @ np.linalg.inv(jac)
            np.add.at(weights, ids[:, i], abs(det))
            np.add.at(total, ids[:, i], gradient*abs(det)[:, None, None])
    if not (weights > 0).all():
        return None
    return total / weights[:, None, None]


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


def recover(sol, velocity):
    """Fixed Elmer fields within one continuous fluid domain."""
    axial = sol.meta.get("axi")
    if (sol.moving or axial and sol.sdim != 2 or sol.meta.get("backend") == "openfoam"
            or sol.kind != "study.stationary" or len(sol.topo.bulk) != 1 or sol.sdim not in (2, 3)
            or (sol.sdim == 2 and np.any(velocity[:, 2] != 0))):
        return {}
    grid = sol.topo.bulk_grid()
    if len(grid.celltypes) == 0 or len(grid.celltypes) > 150000:
        return {}
    kind = grid.celltypes[0]
    widths = {5: 3, 22: 6} if sol.sdim == 2 else {10: 4, 24: 10}
    if kind not in widths or not np.all(grid.celltypes == kind):
        return {}
    nodes = sol.topo.nodes[:, :sol.sdim] * sol.scale
    cells = grid.cell_connectivity.reshape(-1, widths[kind])
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        try:
            gradient = recovered_gradient(nodes, cells, velocity)
        except np.linalg.LinAlgError:
            return {}
        if gradient is None:
            return {}
        result = cylindrical(gradient, nodes[:, 0], velocity) if axial else invariants(gradient)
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
