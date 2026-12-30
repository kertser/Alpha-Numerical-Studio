"""Boundary integrals on stationary linear Elmer velocity triangles."""

import math

import numpy as np


def line_weights(points, revolved):
    """Exact integrals of each linear basis against ds or 2πr ds."""
    tangent = points[:, 1, :2]-points[:, 0, :2]
    length = np.hypot(tangent[:, 0], tangent[:, 1])
    if revolved:
        radius = points[:, :, 0]
        return (math.pi/3)*length[:, None]*(2*radius + radius[:, ::-1])
    return np.repeat((length*.5)[:, None], 2, axis=1)


def balance(sol, velocity, pressure):
    """Orient each exterior edge from its unique incident triangle."""
    if sol.sdim != 2 or sol.moving or len(sol.topo.bulk) != 1:
        return
    bulk = next(iter(sol.topo.bulk.values()))
    if not all(kind == 2 for kind, _ in bulk) or sum(len(block) for _, block in bulk) > 150000:
        return
    xyz = sol.topo.nodes * sol.scale
    revolved = bool(sol.meta.get("axi"))
    if revolved and np.any(xyz[:, 0] < 0):
        return
    exterior = {}
    for number, blocks in sol.topo.bnd.items():
        if number <= 0 or not all(kind == 1 for kind, _ in blocks):
            return
        for _, cells in blocks:
            for a, b in cells:
                key = (min(a, b), max(a, b))
                if key in exterior:
                    return
                exterior[key] = []
    for _, triangles in bulk:
        for a, b, c in triangles:
            for i, j, k in ((a,b,c), (b,c,a), (c,a,b)):
                adjacent = exterior.get((min(i, j), max(i, j)))
                if adjacent is not None:
                    adjacent.append(k)
    if not exterior or any(len(nodes) != 1 for nodes in exterior.values()):
        return
    rows = []
    for number, blocks in sorted(sol.topo.bnd.items()):
        cells = np.vstack([block for _, block in blocks])
        opposite = [exterior[min(a,b), max(a,b)][0] for a,b in cells]
        points = xyz[cells, :2]
        tangent = points[:, 1]-points[:, 0]
        normal = np.column_stack((tangent[:, 1], -tangent[:, 0]))
        inner = xyz[opposite, :2]-points[:, 0]
        orientation = np.sign((normal*inner).sum(axis=1))
        if not orientation.all():
            return
        normal *= (-orientation/np.linalg.norm(normal, axis=1))[:, None]
        weights = line_weights(points, revolved)
        measure = float(weights.sum())
        if measure == 0:
            continue  # the symmetry axis has zero revolved area
        speed = np.einsum("ijk,ik->ij", velocity[cells, :2], normal)
        flux = float((weights*speed).sum())
        mean = float((weights*pressure[cells]).sum()/measure)
        if not np.isfinite([measure, flux, mean]).all():
            return
        rows.append(dict(boundary=int(number), label=None, pressure_Pa=mean, outward=flux,
                         measure=measure))
    if rows:
        return dict(revolved=revolved, unit="m^3/s" if revolved else "m^2/s", boundaries=rows,
                    net_outward=math.fsum(r["outward"] for r in rows), pressure_drop_Pa=None)
