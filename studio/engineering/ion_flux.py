"""Molar fluxes from migration or computed advection on archived Elmer nodes."""

import numpy as np

from studio.core.physics import F_CONST, R_CONST


UNIT = "mol/(m^2*s)"
QUANTITIES = {key: (alias, UNIT, ["x", "y", "z"]) for key, alias in (
    ("species_flux", "tds.Ntot"), ("convective_flux", "tds.Nc"),
    ("ion_flux", "tds.N"), ("diffusive_flux", "tds.Nd"), ("migration_flux", "tds.Nm"))}
LAYOUT = "Nernst–Planck · archived nodal diffusion and electrolyte potential gradient"


def coefficients(snapshot, sol):
    from studio.core.model import Model
    from . import science
    from .contracts import Error, decode

    try:
        model = Model.from_dict(decode(snapshot))
        if model.component.tag != sol.meta.get("comp"):
            return
        law = model.component.child("physics.tds").child("tds.tp")
        if not law.enabled or not law.get("mig") or law.get("usrc") != "user":
            return
        if any(str(law.get("u"+axis, "0")).strip() != "0" for axis in "xyz"):
            return
        inputs = science.evaluate(model)[law.tag]
        d, charge, temperature = (float(inputs[key]["si"]) for key in ("D", "z", "Tm"))
        if not (np.isfinite([d, charge, temperature]).all() and d > 0 and temperature > 0
                and charge and charge.is_integer()):
            return
        return -charge*d*F_CONST/(R_CONST*temperature)
    except (Error, ValueError, TypeError, AttributeError, KeyError, ArithmeticError, RecursionError):
        return  # Missing or legacy model data cannot establish the drift coefficient.


FLOW_LAYOUT = "Species transport · archived diffusion and computed velocity"


def layout(sol, name):
    return FLOW_LAYOUT if "spf" in sol.meta["physics"] else LAYOUT


def flow_vectors(sol, frame):
    if (not getattr(sol, "computed_transport", False) or sol.moving or len(sol.topo.bulk) != 1
            or sol.kind not in ("study.stationary", "study.time")
            or set(sol.meta.get("physics", ())) != {"tds", "spf"}
            or {"velocity", "concentration"}.intersection(sol.meta.get("var_domains", {}))):
        return {}
    raw = sol.arrays(frame)
    n = len(sol.topo.nodes)
    c, u, flux = (raw.get(k) for k in ("concentration", "velocity", "concentration flux"))
    if (c is None or c.shape != (n,) or
            any(v is None or v.shape != (n, 3) for v in (u, flux))):
        return {}
    with np.errstate(over="ignore", invalid="ignore"):
        advected = c[:, None]*u
        result = dict(convective_flux=advected, diffusive_flux=flux, species_flux=flux+advected)
    return result if all(np.isfinite(v).all() for v in result.values()) else {}


def recover(sol, frame=0):
    if "spf" in sol.meta.get("physics", ()):
        return flow_vectors(sol, frame)
    factor = getattr(sol, "ion_drift", None)
    if (factor is None or sol.kind != "study.stationary" or sol.moving or len(sol.topo.bulk) != 1
            or set(sol.meta.get("physics", ())) != {"cd", "tds"}):
        return {}
    raw = sol.arrays(0)
    count = len(sol.topo.nodes)
    c = raw.get("concentration")
    diffusion = raw.get("concentration flux")
    gradient = raw.get("phil grad")
    if (c is None or c.shape != (count,) or
            any(v is None or v.shape != (count, 3) for v in (diffusion, gradient))):
        return {}
    with np.errstate(over="ignore", invalid="ignore"):
        drift = factor*c[:, None]*gradient
        result = dict(ion_flux=diffusion+drift, diffusive_flux=diffusion, migration_flux=drift)
    return result if all(np.isfinite(v).all() for v in result.values()) else {}
