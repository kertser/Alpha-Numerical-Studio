"""Physical boundary and domain measures for native Gmsh simplex interpolation."""

import numpy as np

from .meridian import edge_rule


def face_rule(quadratic):
    # P2 geometry, stress and cross product of tangents give a moment
    # integrand of degree six. The square-to-triangle map adds one degree.
    t, w = np.polynomial.legendre.leggauss(4 if quadratic else 2)
    t, w = (t+1)/2, w/2
    u, v = np.meshgrid(t, t, indexing="ij")
    weights = ((1-u)*np.outer(w, w)).ravel()
    a, b = u.ravel(), ((1-u)*v).ravel()
    basis = np.array([1-a-b, a, b]).T
    grad = np.array([[-1., -1.], [1., 0.], [0., 1.]])
    return basis_rule(weights, basis, grad, quadratic, PAIRS[:3])


# Gmsh type 11. The last two midpoints have a different order in VTK.
PAIRS = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))


def tetrahedron_rule():
    # A quadratic interpolant times det(J) has degree at most five.
    # Duffy's map contributes at most two more powers in any coordinate.
    t, w = np.polynomial.legendre.leggauss(4)
    t, w = (t+1)/2, w/2
    u, v, z = np.meshgrid(t, t, t, indexing="ij")
    weights = ((1-u)**2*(1-v)*np.einsum("i,j,k->ijk", w, w, w)).ravel()
    a, b, c = u.ravel(), ((1-u)*v).ravel(), ((1-u)*(1-v)*z).ravel()
    basis = np.array([1-a-b-c, a, b, c]).T
    grad = np.vstack([-np.ones(3), np.eye(3)])
    return basis_rule(weights, basis, grad, True, PAIRS)


def basis_rule(weights, basis, grad, quadratic, sides):
    if not quadratic:
        return weights, basis, np.broadcast_to(grad, (len(weights), *grad.shape))
    shape = np.column_stack([basis*(2*basis-1), *(4*basis[:, i]*basis[:, j] for i, j in sides)])
    mid = np.stack([4*(basis[:, i, None]*grad[j]+basis[:, j, None]*grad[i]) for i, j in sides], axis=1)
    derivatives = np.concatenate([(4*basis[:, :, None]-1)*grad, mid], axis=1)
    return weights, shape, derivatives


def simplex_groups(groups):
    return bool(groups) and all(kind in (1, 2, 4, 8, 9, 11) for kind, _ in groups)


def weighted_basis(xyz, groups, revolved):
    """Native shape functions and physical quadrature measures, in bounded batches."""
    for kind, cells in groups:
        line = kind in (1, 8)
        if kind == 11:
            weights, shape, grad = tetrahedron_rule()
        elif kind != 4:
            weights, shape, grad = edge_rule(kind == 8) if line else face_rule(kind == 9)
        batch = 512 if kind == 11 else 2048
        for start in range(0, len(cells), batch):
            ids = cells[start:start+batch]
            points = xyz[ids]
            relative = points-points[:, :1]
            if kind == 4:
                measure = np.abs(np.linalg.det(relative[:, 1:]))[:, None]/6
                yield ids, measure, np.full((1, 4), .25)
                continue
            if kind == 11:
                det = np.linalg.det(np.einsum("qnk,cnd->cqkd", grad, relative))
                if not (det*det[:, :1] > 0).all():
                    raise ValueError("Folded or degenerate tetrahedron")
                jac = np.abs(det)
            elif line:
                jac = np.linalg.norm(grad @ relative, axis=2)
            else:
                tangents = np.einsum("qnk,cnd->cqkd", grad, relative)
                jac = np.linalg.norm(np.cross(tangents[:, :, 0], tangents[:, :, 1]), axis=2)
            if revolved:
                radius = points[:, :1, 0]+relative[:, :, 0] @ shape.T
                if np.any(radius < 0):
                    raise ValueError("Negative quadrature radius")
                jac *= 2*np.pi*radius
            yield ids, jac*weights, shape


def integrate(xyz, groups, values, revolved):
    """Preserve the midpoint degree of freedom on curved edges, triangles and tetrahedra."""
    if not simplex_groups(groups):
        return
    total, size = 0., 0.
    try:
        for ids, measure, basis in weighted_basis(xyz, groups, revolved):
            size += measure.sum()
            total += (measure*(values[ids] @ basis.T)).sum()
    except ValueError:
        return np.nan, np.nan
    return float(total), float(size)


def nodal_weights(xyz, groups, revolved):
    """Assemble the integral of every basis function once for a fixed mesh."""
    if not simplex_groups(groups):
        return None
    weights, size = np.zeros(len(xyz)), 0.
    try:
        for ids, measure, basis in weighted_basis(xyz, groups, revolved):
            np.add.at(weights, ids, measure @ basis)
            size += float(measure.sum())
    except ValueError:
        return weights, np.nan
    return weights, size
