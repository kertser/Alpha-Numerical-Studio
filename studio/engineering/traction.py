"""Exterior stress resultants in the reference coordinates of small-strain Elmer solves."""

import numpy as np

from .meridian import edge_integral
from .quadrature import PAIRS, face_rule


def face_integral(xyz, bulk, faces, stresses, origin):
    if (not faces or not bulk or any(k not in (4, 11) for k, _ in bulk)
            or sum(len(cells) for _, cells in bulk) > 150000):
        return
    adjacent = {}
    for kind, cells in faces:
        if kind not in (2, 9):
            return
        for row in cells:
            key = tuple(sorted(row[:3]))
            if key in adjacent:
                return
            adjacent[key] = []
    if not adjacent:
        return
    for kind, cells in bulk:
        for tet in cells:
            for i in range(4):
                key = tuple(sorted(tet[j] for j in range(4) if i != j))
                entries = adjacent.get(key)
                if entries is not None:
                    mid = {tuple(sorted((tet[a], tet[b]))): tet[4+k] for k, (a, b) in enumerate(PAIRS)} if kind == 11 else {}
                    entries.append((tet[i], mid))
    if any(len(group) != 1 for group in adjacent.values()):
        return
    total = np.zeros(6)
    for kind, cells in faces:
        weights, shape, grad = face_rule(kind == 9)
        for start in range(0, len(cells), 1024):
            ids = cells[start:start+1024]
            opposite = []
            for row in ids:
                inner, mid = adjacent[tuple(sorted(row[:3]))][0]
                if bool(mid) != (kind == 9) or mid and any(
                        mid[tuple(sorted((row[a], row[b])))] != row[3+j] for j, (a, b) in enumerate(PAIRS[:3])):
                    return
                opposite.append(inner)
            points = xyz[ids]
            relative = points-points[:, :1]
            tangents = np.einsum("qnk,cnd->cqkd", grad, relative)
            normal = np.cross(tangents[:, :, 0], tangents[:, :, 1])
            at = points[:, :1]+shape @ relative
            side = np.sign((normal*(xyz[opposite, None]-at)).sum(axis=-1))
            if not side.all() or np.any(side != side[:, :1]):
                return
            nx, ny, nz = np.moveaxis(-normal*side[:, :, None], 2, 0)
            xx, yy, zz, xy, yz, xz = np.moveaxis(shape @ stresses[ids], 2, 0)
            force = np.stack([xx*nx+xy*ny+xz*nz, xy*nx+yy*ny+yz*nz, xz*nx+yz*ny+zz*nz], axis=2)
            total[:3] += np.einsum("cqi,q->i", force, weights)
            total[3:] += np.einsum("cqi,q->i", np.cross(at-origin, force), weights)
    return total if np.isfinite(total).all() else None


def resultant(sol, stress, ids, revolved, origin):
    if (not getattr(sol, "small_strain_solver", False) or sol.kind != "study.stationary" or sol.moving
            or len(sol.topo.bulk) != 1 or sol.sdim not in (2, 3) or bool(sol.meta.get("axi")) != revolved):
        return
    xyz = sol.topo.nodes*sol.scale
    bulk = next(iter(sol.topo.bulk.values()))
    faces = [group for entity in ids for group in sol.topo.bnd[entity]]
    origin = np.asarray(origin if origin is not None else [0., 0., 0.])

    def traction(at, normal, components):
        xx, yy, _, xy = np.moveaxis(components, 2, 0)
        nx, ny = np.moveaxis(normal, 2, 0)
        fx, fy = xx*nx+xy*ny, xy*nx+yy*ny
        if revolved:
            # Integration over azimuth cancels the radial component and
            # the moments about the axis origin (torsion-free solution).
            return fy[:, :, None]
        return np.stack([fx, fy, (at[:, :, 0]-origin[0])*fy-(at[:, :, 1]-origin[1])*fx], axis=2)

    if sol.sdim == 2:
        line = edge_integral(xyz, bulk, faces, stress, revolved, traction)
        if line is None:
            return
        if revolved:
            force, moment = np.array([0., line[0], 0.]), np.zeros(3)
        else:
            force, moment = np.array([line[0], line[1], 0.]), np.array([0., 0., line[2]])
        # The two-dimensional per-depth moment is about the section normal.
        if revolved:
            moment = -np.cross(origin, force)
        elif origin[2] != 0:
            return
    else:
        data = face_integral(xyz, bulk, faces, stress, origin)
        if data is None:
            return
        force, moment = data[:3], data[3:]
    if np.isfinite([force, moment]).all():
        return dict(force=force.tolist(), moment=moment.tolist(), origin_m=origin.tolist(),
                    per_depth=sol.sdim == 2 and not revolved)
