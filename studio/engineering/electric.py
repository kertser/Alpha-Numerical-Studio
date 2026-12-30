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


def conductivity_table(deck):
    """Accept only the literal single-material table emitted by the Elmer solver."""
    lines = deck.splitlines()
    materials = [i for i, line in enumerate(lines) if re.fullmatch(r"Material [0-9]+", line.strip(), re.I)]
    entries = [i for i, line in enumerate(lines) if re.match(r"\s*Electric Conductivity\b", line, re.I)]
    if len(materials) != 1 or len(entries) != 1:
        return
    start, i = materials[0], entries[0]
    if (i <= start or "End" in lines[start:i] or lines[i:i+2] !=
            ["  Electric Conductivity = Variable Temperature", "    Real"]):
        return
    knots = []
    for line in lines[i+2:]:
        if line == "    End":
            if len(knots) >= 2:
                return np.asarray(knots).T
            return
        if not re.fullmatch(r"      [0-9.eE+-]+ [0-9.eE+-]+", line):
            return
        try:
            x, y = map(float, line.split())
        except ValueError:
            return
        if not (0 < x < np.inf and 0 < y < np.inf) or (knots and x <= knots[-1][0]):
            return
        knots.append((x, y))


def layout(sol, name):
    if name in ("conduction_current", "ohmic_loss") and isinstance(getattr(sol, "electric_coefficient", None), np.ndarray):
        return LAYOUT+" · σ(T)"
    return LAYOUT


def coefficient(deck, physics, material_constant):
    if "ec" in physics:
        value = material_constant(deck, "Electric Conductivity")
        if value is None and set(physics) == {"ec", "ht"}:
            return conductivity_table(deck)
        return value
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


def recover(sol, frame=0):
    physics = set(sol.meta.get("physics", ()))
    if (physics not in ({"ec"}, {"ec", "ht"}, {"es"})
            or not (sol.kind == "study.stationary" or sol.kind == "study.time" and physics == {"ec", "ht"})
            or sol.sdim not in (2, 3) or sol.moving or len(sol.topo.bulk) != 1
            or sol.meta.get("var_domains") or sol.meta.get("backend") == "openfoam"):
        return {}
    arrays = sol.arrays(frame)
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
    if isinstance(factor, np.ndarray):
        temperature = arrays.get("temperature")
        xs, ys = factor
        tolerance = 1e-8*(xs[-1]-xs[0])
        if (temperature is None or temperature.shape != v.shape or not np.isfinite(temperature).all()
                or temperature.min() < xs[0]-tolerance or temperature.max() > xs[-1]+tolerance):
            return data
        factor = np.interp(temperature, xs, ys)[:, None]
    if factor is not None:
        with np.errstate(over="ignore", invalid="ignore"):
            flux = factor*field
            product = (flux*field).sum(axis=1)
        if np.isfinite(product).all() and np.isfinite(flux).all():
            if "es" in physics:
                data.update(electric_displacement=flux, electric_energy=.5*product)
            else:
                data.update(conduction_current=flux, ohmic_loss=product)
    return data
