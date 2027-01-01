"""Exterior stress resultants in the reference coordinates of small-strain Elmer solves."""

import numpy as np

from .contracts import digest
from .meridian import edge_integral
from .quadrature import exterior_faces


def support_reactions(sol, solid):
    """Sum native nodal reactions on restrained degrees of freedom."""
    loads = sol.arrays(0).get("displacement loads")
    if loads is None or loads.shape != (len(sol.topo.nodes), 3) or not np.isfinite(loads).all():
        return
    if any(node.enabled and node.kind in ("solid.roller", "solid.symmetry") for node in solid.children):
        return
    counts = np.zeros(loads.shape, dtype=np.int32)
    constraints = []
    for node in solid.children:
        if not node.enabled or node.kind not in ("solid.fixed", "solid.disp") or not node.meta.get("assignment"):
            continue
        faces = sorted(node.selection.resolve(sol.topo.bnd))
        mask = sol._node_mask("boundary", faces)
        if mask is None or not mask.any():
            return
        ids = np.flatnonzero(mask)
        axes = [i for i, axis in enumerate("xyz") if node.kind == "solid.fixed" or node.get("on"+axis)]
        counts[np.ix_(ids, axes)] += 1
        constraints.append((node, faces, ids, axes))
    if not constraints:
        return
    rows = []
    for node, faces, ids, axes in constraints:
        values = [None, None, None]
        for i in axes:
            exclusive = ids[counts[ids, i] == 1]
            if len(exclusive):
                values[i] = float(loads[exclusive, i].sum())
        rows.append(dict(tag=node.tag, label=node.label, boundaries=faces, force_N=values))
    shared = [float(loads[counts[:, i] > 1, i].sum()) if (counts[:, i] > 1).any() else None for i in range(3)]
    numbers = [value for row in rows for value in row["force_N"] if value is not None]
    if np.isfinite(numbers + [value for value in shared if value is not None]).all():
        return dict(values=rows, shared_N=shared, field="displacement loads", checksum=digest(loads.astype("<f8").tobytes()))


def face_integral(xyz, bulk, faces, stresses, origin):
    total = np.zeros(6)

    def accumulate(ids, weights, shape, at, normal):
        nx, ny, nz = np.moveaxis(normal, 2, 0)
        xx, yy, zz, xy, yz, xz = np.moveaxis(shape @ stresses[ids], 2, 0)
        force = np.stack([xx*nx+xy*ny+xz*nz, xy*nx+yy*ny+yz*nz, xz*nx+yz*ny+zz*nz], axis=2)
        total[:3] += np.einsum("cqi,q->i", force, weights)
        total[3:] += np.einsum("cqi,q->i", np.cross(at-origin, force), weights)

    if exterior_faces(xyz, bulk, faces, accumulate) and np.isfinite(total).all():
        return total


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
