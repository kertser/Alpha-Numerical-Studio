"""One-sided complex power from the native Helmholtz pressure field."""

from collections import defaultdict

import numpy as np

from . import quadrature


MAX_FACE_SAMPLES = 250_000


def prepare(sol, deck):
    from .fields import material_constant

    if sol.sdim != 3 or len(sol.topo.bulk) < 2:
        return
    sides = quadrature.boundary_sides(sol.topo)
    if not sides or {domain for domain, _, _ in sides} != set(sol.topo.bulk):
        return
    nfaces = sum(len(cells) for triangles, _ in sides.values() for cells in triangles.values())
    if nfaces * len(sol.frames) > MAX_FACE_SAMPLES:
        return
    densities = {domain: material_constant(deck, "Density", domain=domain) for domain in sol.topo.bulk}
    if any(density is None for density in densities.values()):
        return
    return [
        (domain, boundary, neighbor, densities[domain],
         [(kind, np.asarray(cells)) for kind, cells in triangles.items()],
         [(kind, np.asarray(list(cells.values()))) for kind, cells in tetrahedra.items()])
        for (domain, boundary, neighbor), (triangles, tetrahedra) in sorted(sides.items())
    ]


def balance(sol, frame, pressure, sides):
    xyz = sol.topo.nodes * sol.scale
    omega = 2*np.pi*sol.frames[frame].value
    if not np.isfinite(omega) or omega <= 0:
        return
    values = pressure[:, 0] + 1j*pressure[:, 1]
    shared = defaultdict(complex)
    exterior = 0j
    rows = []
    for domain, boundary, neighbor, density, faces, owners in sides:
        area = 0.
        outward = 0j

        def integrate(ids, weights, shape, _at, normals, gradient):
            nonlocal area, outward
            area += float(np.sum(np.linalg.norm(normals, axis=-1)*weights))
            face_pressure = values[ids] @ shape.T
            normal_velocity = 1j*np.einsum("cqd,cqd->cq", gradient, normals)/(omega*density)
            outward += complex(.5*np.einsum("q,cq,cq->", weights, face_pressure, normal_velocity.conj()))

        if not quadrature.exterior_faces(xyz, owners, faces, integrate, gradient_of=values):
            return
        if area <= 0 or not np.isfinite([area, outward]).all():
            return
        rows.append(dict(domain=domain, boundary=boundary, neighbor=neighbor or None,
                         density_kg_m3=density, area_m2=area, active_W=outward.real, reactive_W=outward.imag))
        if neighbor:
            shared[(boundary, min(domain, neighbor), max(domain, neighbor))] += outward
        else:
            exterior += outward
    residual = max(map(abs, shared.values()), default=None)
    if np.isfinite(exterior) and (residual is None or np.isfinite(residual)):
        return dict(exterior_active_W=exterior.real, max_interface_imbalance_W=residual, boundaries=rows)
