"""Velocity gradients from native simplices, in metres and seconds."""

import numpy as np


QUANTITIES = {
    "vorticity": ("spf.omega", "1/s", ["x", "y", "z"]),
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


def recover(sol, velocity):
    """Only fixed Cartesian Elmer fields within one continuous fluid domain."""
    if (sol.moving or sol.meta.get("axi") or sol.meta.get("backend") == "openfoam"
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
        result = invariants(gradient)
    return result if all(np.isfinite(v).all() for v in result.values()) else {}
