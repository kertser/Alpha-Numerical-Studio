"""Plane-stress resultants and face stresses from archived flat shell kinematics."""

import numpy as np

from . import plate, quadrature, strain
from .gradients import on_planar_quadrilaterals, on_simplices


FACES = ("shell_top", "shell_bottom")
QUANTITIES = {
    "shell_membrane_force": ("shell.N", "N/m", strain.PLANE),
    "shell_bending_moment": ("shell.M", "N", strain.PLANE),
    "shell_top": ("shell.sTop", "Pa", strain.PLANE),
    "shell_bottom": ("shell.sBottom", "Pa", strain.PLANE),
}
LAYOUT = "Flat shell membrane and director gradient · Jacobian-weighted nodal recovery"


def material(deck, constant, domain=None):
    expected = {'Procedure = "ShellSolver" "ShellSolver"', 'Large Deflection = Logical False'}
    if not expected <= {line.strip() for line in deck.splitlines()}:
        return
    young = constant(deck, "Youngs Modulus", domain=domain)
    poisson = constant(deck, "Poisson Ratio", positive=False, domain=domain)
    thickness = constant(deck, "Shell Thickness", domain=domain)
    if young and thickness and poisson is not None and -1 < poisson < .5:
        return young, poisson, thickness


def _flat_kinematics(sol):
    if (sol.kind != "study.stationary" or sol.sdim != 2 or sol.moving
            or sol.physics_kinds != ("shell",) or not (sol.topo.nodes[:, 2] == 0.).all()):
        return None
    native = sol.arrays(0)
    displacement, director = (native.get(name) for name in ("u", "dnu"))
    if any(row is None or row.shape != (len(sol.topo.nodes), 3) or not np.isfinite(row).all()
           for row in (displacement, director)):
        return None
    return np.column_stack((displacement[:, :2], director[:, :2]))


def recover(sol):
    props = getattr(sol, "shell_material", None)
    if not props or len(sol.topo.bulk) != 1:
        return {}
    values = _flat_kinematics(sol)
    if values is None:
        return {}
    triangles = all(kind == 2 for groups in sol.topo.bulk.values() for kind, _ in groups)
    gradients = (on_simplices(sol, values, all_components=True) if triangles
                 else on_planar_quadrilaterals(sol, values))
    return _resultants(gradients, props) if gradients is not None else {}


def _resultants(gradients, props):
    young, poisson, thickness = props
    mid = gradients[:, :2]
    x, y, xy = mid[:, 0, 0], mid[:, 1, 1], .5*(mid[:, 0, 1]+mid[:, 1, 0])
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        stress = (young/(1-poisson**2))*np.column_stack((x+poisson*y, y+poisson*x, (1-poisson)*xy))
        # In the native flat formulation the transverse shear is grad(w) − DNU.
        # The physical in-plane displacement varies as U − z·DNU.
        bending = plate.bending(gradients[:, 2:], *props)
        if not bending:
            return {}
        result = dict(shell_membrane_force=thickness*stress, shell_bending_moment=bending["plate_moment"],
                      shell_top=stress+bending["plate_top"], shell_bottom=stress+bending["plate_bottom"])
    return result if all(np.isfinite(value).all() for value in result.values()) else {}


def region_resultants(sol, deck, constant):
    values = _flat_kinematics(sol)
    if values is None or any(kind != 2 for groups in sol.topo.bulk.values() for kind, _ in groups):
        return {}
    xyz = sol.topo.nodes*sol.scale
    grid = sol.topo.bulk_grid()
    results = {}
    for domain, groups in sorted(sol.topo.bulk.items()):
        props = material(deck, constant, domain)
        if props is None:
            return {}
        gradients = on_simplices(sol, values, domain, grid=grid, all_components=True)
        if gradients is None:
            return {}
        weights, area = quadrature.nodal_weights(xyz, groups, False)
        if not np.isfinite(area) or area <= 0.:
            return {}
        # For linear triangles, the area integral of the locally recovered nodal
        # gradient equals the sum of the unaveraged element gradients times area.
        mean = np.einsum("n,nij->ij", weights, gradients)/area
        resultants = _resultants(mean[None, ...], props)
        if not resultants:
            return {}
        results[domain] = dict(area_m2=area, resultants={key: value[0].tolist() for key, value in resultants.items()})
    return results


def invariants(field, values=None):
    return plate.invariants("plate_top" if field in FACES else "plate_moment", values)
