"""Temperature gradients and the signed advective term in the heat equation."""

import numpy as np

from .gradients import on_simplices


QUANTITIES = {
    "temperature_gradient": ("ht.gradT", "K/m", ["x", "y", "z"]),
    "advective_rate": ("ht.advT", "K/s", []),
    "local_temperature_rate": ("ht.dTdt", "K/s", []),
    "material_temperature_rate": ("ht.DtT", "K/s", []),
    "heat_advection": ("ht.Qadv", "W/m^3", []),
}


TEMPORAL = {"local_temperature_rate": "∂T/∂t", "material_temperature_rate": "∂T/∂t + u · ∇T"}


def layout(sol, name):
    if name in TEMPORAL:
        scheme = "secant" if len(sol.frames) == 2 else "three outputs"
        return f"Temporal derivative · {TEMPORAL[name]} · {scheme}"
    basis = "meridional" if sol.meta.get("axi") else "Cartesian"
    expression = {"temperature_gradient": "∇T", "advective_rate": "u · ∇T", "heat_advection": "ρ Cp u · ∇T"}
    return f"Temperature gradient · {basis} · {expression[name]}"


def local_rate(sol, frame):
    """Differentiate the local quadratic through three adjacent saved states."""
    n = len(sol.frames)
    if n < 2:
        return
    start = max(0, min(frame-1, n-3))
    indices = range(start, min(n, start+3))
    times = np.array([sol.frames[i].value for i in indices])
    if not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        return
    states = []
    for i in indices:
        t = sol.arrays(i).get("temperature")
        count = len(sol.topo.nodes)
        if t is None or t.shape not in ((count,), (count, 1)) or not np.isfinite(t).all():
            return
        states.append(t.reshape(count))
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        rate = (states[1] - states[0]) / (times[1] - times[0])
        if n >= 3:
            end = (states[2] - states[1]) / (times[2] - times[1])
            weight = ((times[frame-start]-times[0]) + (times[frame-start]-times[1])) / (times[2]-times[0])
            rate = rate + weight*(end - rate)
        if np.isfinite(rate).all():
            return rate


def recover(sol, frame=0):
    physics = set(sol.meta.get("physics", ()))
    if ("ht" not in physics or sol.kind not in ("study.stationary", "study.time") or sol.moving or sol.sdim not in (2, 3)
            or sol.meta.get("backend") == "openfoam" or len(sol.topo.bulk) != 1
            or "temperature" in sol.meta.get("var_domains", {})):
        return {}
    arrays = sol.arrays(frame)
    t = arrays.get("temperature")
    n = len(sol.topo.nodes)
    if t is None or t.shape not in ((n,), (n, 1)) or not np.isfinite(t).all():
        return {}
    result = {}
    local = local_rate(sol, frame) if sol.kind == "study.time" else None
    if local is not None:
        result["local_temperature_rate"] = local
    g = on_simplices(sol, t.reshape(n, 1))
    if g is None:
        return result
    grad = np.zeros((n, 3))
    grad[:, :sol.sdim] = g[:, 0, :]
    if sol.meta.get("axi"):
        if sol.sdim != 2 or sol.topo.nodes[:, 0].min() < 0:
            return {}
        # Smooth axisymmetric scalar. The radial derivative vanishes on the axis.
        grad[sol.topo.nodes[:, 0] == 0, 0] = 0
    result["temperature_gradient"] = grad
    if (physics != {"spf", "ht"} or not getattr(sol, "computed_convection", False)
            or "velocity" in sol.meta.get("var_domains", {})):
        return result
    u = arrays.get("velocity")
    if (u is None or u.shape != grad.shape or not np.isfinite(u).all()
            or (sol.sdim == 2 and np.any(u[:, 2] != 0))):
        return result
    with np.errstate(over="ignore", invalid="ignore"):
        rate = np.sum(u*grad, axis=1)
        if not np.isfinite(rate).all():
            return result
        result["advective_rate"] = rate
        if local is not None and np.isfinite(material := local + rate).all():
            result["material_temperature_rate"] = material
        rho, cp = getattr(sol, "flow_density", None), getattr(sol, "fluid_cp", None)
        if rho and cp:
            advection = rho*cp*rate
            if np.isfinite(advection).all():
                result["heat_advection"] = advection
    return result
