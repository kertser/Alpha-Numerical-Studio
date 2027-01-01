"""Local Jacobian-weighted gradient recovery on archived Elmer simplices."""

import numpy as np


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


def recovered_gradient(nodes, cells, values):
    """Average one-sided derivatives at shared nodes with local Jacobian weights."""
    dimension = nodes.shape[1]
    quadratic = cells.shape[1] > dimension+1
    derivatives = shape_gradients(dimension, quadratic)
    if len(derivatives) != cells.shape[1]:
        raise ValueError("Expected a linear or quadratic simplex.")
    total = np.zeros((len(nodes), min(dimension, values.shape[1]), dimension),
                     dtype=np.result_type(np.float64, values.dtype))
    weights = np.zeros(len(nodes))
    for start in range(0, len(cells), 2048):
        ids = cells[start:start+2048]
        x = nodes[ids]
        v = values[ids, :dimension]
        # Subtract a common origin to preserve small spatial and field differences.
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


def on_simplices(sol, values, domain=None, *, grid=None):
    if grid is None:
        grid = sol.topo.bulk_grid()
    if len(grid.celltypes) == 0 or len(grid.celltypes) > 150000:
        return None
    kind = grid.celltypes[0]
    widths = {5: 3, 22: 6} if sol.sdim == 2 else {10: 4, 24: 10}
    if kind not in widths or not np.all(grid.celltypes == kind):
        return None
    nodes = sol.topo.nodes[:, :sol.sdim] * sol.scale
    cells = grid.cell_connectivity.reshape(-1, widths[kind])
    ids = None
    if domain is not None:
        cells = cells[np.asarray(grid.cell_data["dom"]) == domain]
        if not len(cells):
            return None
        ids, local = np.unique(cells, return_inverse=True)
        cells = local.reshape(cells.shape)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        try:
            gradient = recovered_gradient(nodes[ids] if ids is not None else nodes, cells,
                                          values[ids] if ids is not None else values)
        except np.linalg.LinAlgError:
            return None
        if gradient is None or not np.isfinite(gradient).all():
            return None
        if ids is None:
            return gradient
        padded = np.zeros((len(nodes), *gradient.shape[1:]), dtype=gradient.dtype)
        padded[ids] = gradient
        return padded
