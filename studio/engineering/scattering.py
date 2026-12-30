"""Kirchhoff–Helmholtz integral for a total-field solution on a radiation sphere."""

import numpy as np

from .contracts import require


def triangle_rule():
    """Degree-five Dunavant rule, normalized to unit weight."""
    yield (1/3, 1/3, 1/3), .225
    for x, weight in ((.470142064105115, .132394152788506), (.101286507323456, .125939180544827)):
        for i in range(3):
            yield np.roll([x, x, 1-2*x], i), weight


def tri6(point):
    """Quadratic shape functions and derivatives in coordinates b and c."""
    a, b, c = point
    shape = [a*(2*a-1), b*(2*b-1), c*(2*c-1), 4*a*b, 4*b*c, 4*c*a]
    db = [1-4*a, 4*b-1, 0, 4*(a-b), 4*c, -4*c]
    dc = [1-4*a, 0, 4*c-1, -4*b, 4*b, 4*(a-c)]
    return shape, db, dc


def scattered_pressure(op, frame, targets):
    """Subtract the incident wave at quadrature points before applying the outgoing flux."""
    require(op.sol.sdim == 3 and len(op.incident) == 1 and op.bnds, "exterior-source-required")
    amplitude, direction = op.incident[0]
    condition = op.bc.get(op.bnds[0])
    require(condition and condition[0] == "swr" and all(op.bc.get(b) == condition for b in op.bnds),
            "exterior-source-required")
    centre = np.asarray(condition[1])
    xyz = op.sol.topo.nodes * op.sol.scale
    triangles = np.vstack([op.sol.topo.bnd[b][0][1] for b in op.bnds])
    require(triangles.shape[1] == 6, "element-family")
    k = op.wavenumber(frame)
    data = op.sol.arrays(frame)["pressure wave"]
    values = data[:, 0] + 1j*data[:, 1]
    targets = np.asarray(targets, dtype=float)
    result = np.zeros(len(targets), complex)

    # Bound the point-by-face working set even for long angular sweeps.
    for start in range(0, len(triangles), 4096):
        ids = triangles[start:start+4096]
        nodes = xyz[ids]
        for point, weight in triangle_rule():
            shape, db, dc = tri6(point)
            y = np.einsum("i,tij->tj", shape, nodes)
            normal = np.cross(np.einsum("i,tij->tj", db, nodes), np.einsum("i,tij->tj", dc, nodes))
            normal *= np.sign(np.sum((y-centre)*normal, axis=1))[:, None]
            area = np.linalg.norm(normal, axis=1)
            radius = np.linalg.norm(y-centre, axis=1)
            require((area > 0).all() and (radius > 0).all(), "invalid-radiation-surface")
            pressure = values[ids] @ shape - amplitude * np.exp(-1j*k*(y @ direction))
            flux = -(1j*k + 1/radius)*pressure
            batch = max(1, 131072 // len(ids))
            for j in range(0, len(targets), batch):
                delta = targets[j:j+batch, None, :] - y
                r = np.linalg.norm(delta, axis=2)
                require((r > 0).all(), "exterior-point-required")
                cosine_area = np.einsum("xtj,tj->xt", delta, normal) / r
                integrand = (1/r + 1j*k)*cosine_area*pressure - flux*area
                result[j:j+batch] += weight/(8*np.pi) * (np.exp(-1j*k*r)/r * integrand).sum(axis=1)
    return result
