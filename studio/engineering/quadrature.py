"""Physical boundary and domain measures for native Gmsh simplex interpolation."""

from collections import defaultdict

import numpy as np

from .meridian import edge_rule


def triangle_reference(quadratic):
    # P2 geometry, stress and cross product of tangents give a moment
    # integrand of degree six. The square-to-triangle map adds one degree.
    t, w = np.polynomial.legendre.leggauss(4 if quadratic else 2)
    t, w = (t+1)/2, w/2
    u, v = np.meshgrid(t, t, indexing="ij")
    weights = ((1-u)*np.outer(w, w)).ravel()
    a, b = u.ravel(), ((1-u)*v).ravel()
    basis = np.array([1-a-b, a, b]).T
    grad = np.array([[-1., -1.], [1., 0.], [0., 1.]])
    return weights, basis, grad


def face_rule(quadratic, *, native_boundary=False):
    if native_boundary:
        # Elmer's surface integration uses the symmetric 3- or 6-point rule.
        groups = ((.816847572980459, .091576213509771, .109951743655322),
                  (.108103018168070, .445948490915965, .223381589678011)) if quadratic else ((2/3, 1/6, 1/3),)
        basis = np.concatenate([b+(a-b)*np.eye(3) for a, b, _ in groups])
        weights = np.repeat([w/2 for _, _, w in groups], 3)
        grad = np.array([[-1., -1.], [1., 0.], [0., 1.]])
        return basis_rule(weights, basis, grad, quadratic, PAIRS[:3])
    return basis_rule(*triangle_reference(quadratic), quadratic, PAIRS[:3])


# Gmsh type 11. The last two midpoints have a different order in VTK.
PAIRS = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))


MAX_BALANCE_CELLS = 150_000
MAX_BALANCE_SIDES = 1024
TET_FACES = ((1, 2, 3), (0, 2, 3), (0, 1, 3), (0, 1, 2))
TRI_EDGES = ((1, 2), (2, 0), (0, 1))


def boundary_sides(topology):
    """Pair each tagged boundary with its adjacent simplex on each side."""
    if topology.sdim == 3:
        face_types, bulk_types, local_faces = (2, 9), (4, 11), TET_FACES
    elif topology.sdim == 2:
        face_types, bulk_types, local_faces = (1, 8), (2, 9), TRI_EDGES
    else:
        return
    corners = topology.sdim
    if sum(len(cells) for groups in topology.bulk.values() for _, cells in groups) > MAX_BALANCE_CELLS:
        return
    if len(topology.bnd) > MAX_BALANCE_SIDES:
        return
    faces = {}
    for boundary, groups in topology.bnd.items():
        for kind, cells in groups:
            if kind not in face_types:
                return
            for row in cells:
                key = tuple(sorted(row[:corners]))
                if key in faces:
                    return
                faces[key] = (boundary, kind, row, [])
    for domain, groups in topology.bulk.items():
        for block, (kind, cells) in enumerate(groups):
            if kind not in bulk_types:
                return
            for index, tet in enumerate(cells):
                for local_face in local_faces:
                    face = faces.get(tuple(sorted(tet[j] for j in local_face)))
                    if face:
                        face[3].append((domain, kind, (block, index), tet))
    sides = {}
    for boundary, face_kind, face, owners in faces.values():
        if len(owners) not in (1, 2) or len(owners) == 2 and owners[0][0] == owners[1][0]:
            return
        for index, (domain, tet_kind, cell, tet) in enumerate(owners):
            neighbor = owners[1-index][0] if len(owners) == 2 else 0
            triangles, tetrahedra = sides.setdefault((domain, boundary, neighbor), (defaultdict(list), defaultdict(dict)))
            triangles[face_kind].append(face)
            tetrahedra[tet_kind][cell] = tet
    if len(sides) <= MAX_BALANCE_SIDES:
        return sides


def face_gradient(xyz, elements, faces, side_basis, quadratic, field):
    """Evaluate a scalar gradient in its owning simplex at each side quadrature point."""
    dimension = xyz.shape[1]
    corners = faces[:, :dimension, None] == elements[:, None, :dimension+1]
    barycentric = np.einsum("qi,cij->cqj", side_basis, corners)
    corner_gradients = np.vstack([-np.ones(dimension), np.eye(dimension)])
    derivatives = np.broadcast_to(corner_gradients, (*barycentric.shape[:2], dimension+1, dimension))
    if quadratic:
        derivatives = (4*barycentric[..., None]-1)*derivatives
        midpoints = np.stack([
            4*(barycentric[..., i, None]*corner_gradients[j] + barycentric[..., j, None]*corner_gradients[i])
            for i, j in (PAIRS if dimension == 3 else PAIRS[:3])
        ], axis=2)
        derivatives = np.concatenate([derivatives, midpoints], axis=2)
    points = xyz[elements]
    jacobian = np.einsum("cqnk,cnd->cqkd", derivatives, points-points[:, :1])
    determinant = np.linalg.det(jacobian)
    if not np.isfinite(determinant).all() or not (determinant*determinant[:, :1] > 0).all():
        return
    values = field[elements]
    reference_gradient = np.einsum("cqnk,cn->cqk", derivatives, values-values[:, :1])
    gradient = np.linalg.solve(jacobian, reference_gradient[..., None])[..., 0]
    if np.isfinite(gradient).all():
        return gradient


def exterior_faces(xyz, bulk, faces, accumulate, *, gradient_of=None):
    """Visit exterior batches with oriented normals and optional one-sided scalar gradients."""
    if (not faces or not bulk or any(k not in (4, 11) for k, _ in bulk)
            or sum(len(cells) for _, cells in bulk) > MAX_BALANCE_CELLS):
        return False
    adjacent = {}
    for kind, cells in faces:
        if kind not in (2, 9):
            return False
        for row in cells:
            key = tuple(sorted(row[:3]))
            if key in adjacent:
                return False
            adjacent[key] = []
    if not adjacent:
        return False
    for kind, cells in bulk:
        for tet in cells:
            for i in range(4):
                key = tuple(sorted(tet[j] for j in range(4) if i != j))
                entries = adjacent.get(key)
                if entries is not None:
                    mid = {tuple(sorted((tet[a], tet[b]))): tet[4+k] for k, (a, b) in enumerate(PAIRS)} if kind == 11 else {}
                    entries.append((tet[i], mid, tet))
    if any(len(group) != 1 for group in adjacent.values()):
        return False
    for kind, cells in faces:
        quadratic = kind == 9
        weights, barycentric, derivatives = triangle_reference(quadratic)
        _, shape, grad = basis_rule(weights, barycentric, derivatives, quadratic, PAIRS[:3])
        for start in range(0, len(cells), 1024):
            ids = cells[start:start+1024]
            opposite, owners = [], []
            for row in ids:
                inner, mid, tet = adjacent[tuple(sorted(row[:3]))][0]
                if bool(mid) != (kind == 9) or mid and any(
                        mid[tuple(sorted((row[a], row[b])))] != row[3+j] for j, (a, b) in enumerate(PAIRS[:3])):
                    return False
                opposite.append(inner)
                if gradient_of is not None:
                    owners.append(tet)
            points = xyz[ids]
            relative = points-points[:, :1]
            tangents = np.einsum("qnk,cnd->cqkd", grad, relative)
            normal = np.cross(tangents[:, :, 0], tangents[:, :, 1])
            at = points[:, :1]+shape @ relative
            side = np.sign((normal*(xyz[opposite, None]-at)).sum(axis=-1))
            if not side.all() or np.any(side != side[:, :1]):
                return False
            args = (ids, weights, shape, at, -normal*side[:, :, None])
            if gradient_of is None:
                accumulate(*args)
            else:
                try:
                    gradient = face_gradient(xyz, np.asarray(owners), ids, barycentric, quadratic, gradient_of)
                except np.linalg.LinAlgError:
                    return False
                if gradient is None:
                    return False
                accumulate(*args, gradient)
    return True



def exterior_edges(xyz, bulk, edges, accumulate, *, gradient_of):
    """Visit a planar edge using the gradient and outward normal of its incident triangle."""
    if not edges or not bulk or any(kind not in (2, 9) for kind, _ in bulk):
        return False
    adjacent = {}
    for kind, cells in edges:
        if kind not in (1, 8):
            return False
        for row in cells:
            key = tuple(sorted(row[:2]))
            if key in adjacent:
                return False
            adjacent[key] = []
    for kind, cells in bulk:
        for triangle in cells:
            for i, (a, b) in enumerate(TRI_EDGES):
                entries = adjacent.get(tuple(sorted((triangle[a], triangle[b]))))
                if entries is not None:
                    # The opposite corner is i. Gmsh midpoints follow (0,1), (1,2), (2,0).
                    midpoint = triangle[3+(i+1)%3] if kind == 9 else None
                    entries.append((triangle, triangle[i], midpoint))
    if any(len(entries) != 1 for entries in adjacent.values()):
        return False
    for kind, cells in edges:
        quadratic = kind == 8
        weights, shape, derivative = edge_rule(quadratic)
        t = shape[:, 1]+.5*shape[:, 2] if quadratic else shape[:, 1]
        linear = np.column_stack((1-t, t))
        for start in range(0, len(cells), 1024):
            ids = cells[start:start+1024]
            triangles, opposite = [], []
            for row in ids:
                triangle, inner, midpoint = adjacent[tuple(sorted(row[:2]))][0]
                if (quadratic and midpoint != row[2]) or (not quadratic and midpoint is not None):
                    return False
                triangles.append(triangle)
                opposite.append(inner)
            points = xyz[ids]
            relative = points-points[:, :1]
            tangent = derivative @ relative
            normal = np.stack((tangent[..., 1], -tangent[..., 0]), axis=-1)
            at = points[:, :1]+shape @ relative
            orientation = np.sign(np.sum(normal*(xyz[opposite, None]-at), axis=-1))
            if not orientation.all() or np.any(orientation != orientation[:, :1]):
                return False
            try:
                gradient = face_gradient(xyz, np.asarray(triangles), ids, linear, quadratic, gradient_of)
            except np.linalg.LinAlgError:
                return False
            if gradient is None:
                return False
            accumulate(ids, weights, shape, at, -normal*orientation[:, :, None], gradient)
    return True


def outward_weights(xyz, bulk, faces):
    """Assemble linear vector-flux weights in native node order."""
    nodal = np.zeros_like(xyz)

    def accumulate(ids, weights, shape, at, normals):
        contributions = np.einsum("q,qn,cqd->cnd", weights, shape, normals)
        np.add.at(nodal, ids, contributions)

    if exterior_faces(xyz, bulk, faces, accumulate) and np.isfinite(nodal).all():
        return nodal


def tetrahedron_rule(*, native_mass=False):
    # Elmer's Tet10 heat mass uses 27 points with the collapsed direction
    # along W. General field integration uses 64 points for curved geometry.
    t, w = np.polynomial.legendre.leggauss(3 if native_mass else 4)
    t, w = (t+1)/2, w/2
    u, v, z = np.meshgrid(t, t, t, indexing="ij")
    weights = ((1-u)**2*(1-v)*np.einsum("i,j,k->ijk", w, w, w)).ravel()
    a, b, c = u.ravel(), ((1-u)*v).ravel(), ((1-u)*(1-v)*z).ravel()
    if native_mass:
        a, c = c, a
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


def weighted_basis(xyz, groups, revolved, *, product=False, native_mass=False, native_boundary=False):
    """Native shape functions and physical quadrature measures, in bounded batches."""
    for kind, cells in groups:
        line = kind in (1, 8)
        if kind == 11:
            weights, shape, grad = tetrahedron_rule(native_mass=native_mass)
        elif kind != 4:
            if line:
                weights, shape, grad = edge_rule(kind == 8, native_boundary=native_boundary)
            else:
                weights, shape, grad = face_rule(kind == 9, native_boundary=native_boundary)
        batch = 512 if kind == 11 else 2048
        for start in range(0, len(cells), batch):
            ids = cells[start:start+batch]
            points = xyz[ids]
            relative = points-points[:, :1]
            if kind == 4:
                measure = np.abs(np.linalg.det(relative[:, 1:]))[:, None]/6
                if product:
                    diagonal = np.sqrt(5.)/5
                    basis = (1-diagonal)/4 + diagonal*np.eye(4)
                    yield ids, np.broadcast_to(measure/4, (len(ids), 4)), basis
                else:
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


def nodal_weights(xyz, groups, revolved, *, test_field=None, native_mass=False, native_boundary=False):
    """Assemble the integral of every basis function once for a fixed mesh."""
    if not simplex_groups(groups):
        return None
    weights, size = np.zeros(len(xyz)), 0.
    try:
        for ids, measure, basis in weighted_basis(xyz, groups, revolved, product=test_field is not None,
                                                  native_mass=native_mass, native_boundary=native_boundary):
            if test_field is not None:
                measure = measure*(test_field[ids] @ basis.T)
            np.add.at(weights, ids, measure @ basis)
            size += float(measure.sum())
    except ValueError:
        return weights, np.nan
    return weights, size
