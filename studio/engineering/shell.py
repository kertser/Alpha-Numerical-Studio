"""Plane-stress resultants and face stresses from archived flat shell kinematics."""

import numpy as np

from . import plate, strain
from .gradients import on_planar_quadrilaterals, on_simplices


FACES = ("shell_top", "shell_bottom")
QUANTITIES = {
    "shell_membrane_force": ("shell.N", "N/m", strain.PLANE),
    "shell_bending_moment": ("shell.M", "N", strain.PLANE),
    "shell_top": ("shell.sTop", "Pa", strain.PLANE),
    "shell_bottom": ("shell.sBottom", "Pa", strain.PLANE),
}
LAYOUT = "Flat shell membrane and director gradient · Jacobian-weighted nodal recovery"


def material(deck, constant):
    expected = {'Procedure = "ShellSolver" "ShellSolver"', 'Large Deflection = Logical False'}
    if not expected <= {line.strip() for line in deck.splitlines()}:
        return
    young = constant(deck, "Youngs Modulus")
    poisson = constant(deck, "Poisson Ratio", positive=False)
    thickness = constant(deck, "Shell Thickness")
    if young and thickness and poisson is not None and -1 < poisson < .5:
        return young, poisson, thickness


def recover(sol):
    props = getattr(sol, "shell_material", None)
    if (not props or sol.kind != "study.stationary" or sol.sdim != 2 or sol.moving
            or sol.physics_kinds != ("shell",) or len(sol.topo.bulk) != 1
            or not (sol.topo.nodes[:, 2] == 0.).all()):
        return {}
    native = sol.arrays(0)
    displacement, director = (native.get(name) for name in ("u", "dnu"))
    if any(row is None or row.shape != (len(sol.topo.nodes), 3) or not np.isfinite(row).all()
           for row in (displacement, director)):
        return {}
    values = np.column_stack((displacement[:, :2], director[:, :2]))
    triangles = all(kind == 2 for groups in sol.topo.bulk.values() for kind, _ in groups)
    gradients = (on_simplices(sol, values, all_components=True) if triangles
                 else on_planar_quadrilaterals(sol, values))
    if gradients is None:
        return {}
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


def invariants(field, values=None):
    return plate.invariants("plate_top" if field in FACES else "plate_moment", values)
