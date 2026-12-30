"""Stationary fields recovered from an archived potential on one homogeneous domain."""

import re

import numpy as np

from .gradients import on_simplices


QUANTITIES = {
    "electric_field": ("E", "V/m", ["x", "y", "z"]),
    "electric_displacement": ("D", "C/m^2", ["x", "y", "z"]),
    "electric_energy": ("w_e", "J/m^3", []),
    "conduction_current": ("J", "A/m^2", ["x", "y", "z"]),
    "ohmic_loss": ("Q_J", "W/m^3", []),
}
LAYOUT = "Recovered from potential · local Jacobian weighting"


def coefficient(deck, physics, material_constant):
    if "ec" in physics:
        return material_constant(deck, "Electric Conductivity")
    if "es" in physics:
        relative = material_constant(deck, "Relative Permittivity")
        values = re.findall(r"(?im)^[ \t]*Permittivity of Vacuum[ \t]*=[ \t]*Real[ \t]+([0-9.eE+-]+)[ \t]*\r?$", deck)
        if relative and len(values) == 1:
            try:
                absolute = float(values[0])*relative
            except ValueError:
                return
            if np.isfinite(absolute) and absolute > 0:
                return absolute


def recover(sol):
    physics = set(sol.meta.get("physics", ()))
    if (physics not in ({"ec"}, {"ec", "ht"}, {"es"}) or sol.kind != "study.stationary"
            or sol.sdim not in (2, 3) or sol.moving or len(sol.topo.bulk) != 1
            or sol.meta.get("var_domains") or sol.meta.get("backend") == "openfoam"):
        return {}
    arrays = sol.arrays(0)
    keys = [name for name in arrays if name == "potential" or name.startswith("potential constraintmode")]
    if len(keys) != 1 or keys[0] not in ("potential", "potential constraintmode1"):
        return {}
    v = arrays[keys[0]]
    if v.shape != (len(sol.topo.nodes),) or not np.isfinite(v).all():
        return {}
    gradient = on_simplices(sol, v[:, None])
    if gradient is None:
        return {}
    field = np.zeros((len(v), 3))
    field[:, :sol.sdim] = -gradient[:, 0, :]
    data = {"electric_field": field}
    factor = getattr(sol, "electric_coefficient", None)
    if factor:
        with np.errstate(over="ignore", invalid="ignore"):
            flux = factor*field
            product = (flux*field).sum(axis=1)
        if np.isfinite(product).all() and np.isfinite(flux).all():
            if "es" in physics:
                data.update(electric_displacement=flux, electric_energy=.5*product)
            else:
                data.update(conduction_current=flux, ohmic_loss=product)
    return data
