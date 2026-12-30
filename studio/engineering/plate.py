"""Stationary isotropic Mindlin plate bending from archived Elmer Smitc rotations."""

import numpy as np

from . import strain
from .gradients import on_simplices


FACES = ("plate_top", "plate_bottom")
QUANTITIES = {
    "plate_curvature": ("plate.kappa", "1/m", strain.PLANE),
    "plate_moment": ("plate.M", "N", strain.PLANE),
    "plate_top": ("plate.sTop", "Pa", strain.PLANE),
    "plate_bottom": ("plate.sBottom", "Pa", strain.PLANE),
    "plate_bending_energy": ("plate.Wb", "J/m^2", []),
}
LAYOUT = "Smitc rotation gradient · Jacobian-weighted nodal recovery"


def material(deck, constant):
    if 'Procedure = "Smitc" "SmitcSolver"' not in deck:
        return None
    e = constant(deck, "Youngs Modulus")
    nu = constant(deck, "Poisson Ratio", positive=False)
    h = constant(deck, "Thickness")
    if e and h and nu is not None and -1 < nu < .5:
        return e, nu, h


def recover(sol):
    data = getattr(sol, "plate_material", None)
    if (not data or sol.kind != "study.stationary" or sol.sdim != 2 or sol.moving
            or sol.meta.get("physics") != ["plate"] or sol.meta.get("axi") or len(sol.topo.bulk) != 1):
        return {}
    u = sol.arrays(0).get("deflection")
    if u is None or u.shape != (len(sol.topo.nodes), 3) or not np.isfinite(u).all():
        return {}
    g = on_simplices(sol, u[:, 1:])
    if g is None:
        return {}
    return bending(g, *data)


def bending(gradient, e, nu, h):
    # Elmer u_parallel = -z theta, M = -integral(z sigma dz). Tensor shear.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        x, y = gradient[:, 0, 0], gradient[:, 1, 1]
        xy = .5*(gradient[:, 0, 1]+gradient[:, 1, 0])
        k = np.column_stack((x, y, xy))
        d = np.float64(e)*h*h*h/(12*(1-nu*nu))
        if not np.isfinite(d) or d <= 0:
            return {}
        m = d*np.column_stack((x+nu*y, y+nu*x, (1-nu)*xy))
        stress = 6*m/h/h
        energy = .5*(m[:, 0]*x+m[:, 1]*y+2*m[:, 2]*xy)
    fields = dict(plate_curvature=k, plate_moment=m, plate_top=-stress, plate_bottom=stress,
                  plate_bending_energy=energy)
    return fields if all(np.isfinite(a).all() for a in fields.values()) else {}


def invariants(field, values=None):
    result = strain.invariants(strain.PLANE, values)
    if field not in FACES:
        return result
    if values is None:
        return ["von Mises stress", *result]
    x, y, xy = values.T
    vm = np.hypot(np.hypot(x-.5*y, np.sqrt(.75)*y), np.sqrt(3.)*xy)
    return {"von Mises stress": vm, **result}
