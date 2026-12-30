"""Temperature gradients and the signed advective term in the heat equation."""

import numpy as np

from .gradients import on_simplices


QUANTITIES = {
    "temperature_gradient": ("ht.gradT", "K/m", ["x", "y", "z"]),
    "advective_rate": ("ht.DtT", "K/s", []),
    "heat_advection": ("ht.Qadv", "W/m^3", []),
}


def layout(sol, name):
    basis = "meridional" if sol.meta.get("axi") else "Cartesian"
    expression = {"temperature_gradient": "∇T", "advective_rate": "u · ∇T", "heat_advection": "ρ Cp u · ∇T"}
    return f"Temperature gradient · {basis} · {expression[name]}"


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
    g = on_simplices(sol, t.reshape(n, 1))
    if g is None:
        return {}
    grad = np.zeros((n, 3))
    grad[:, :sol.sdim] = g[:, 0, :]
    if sol.meta.get("axi"):
        if sol.sdim != 2 or sol.topo.nodes[:, 0].min() < 0:
            return {}
        # Smooth axisymmetric scalar. The radial derivative vanishes on the axis.
        grad[sol.topo.nodes[:, 0] == 0, 0] = 0
    result = {"temperature_gradient": grad}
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
        rho, cp = getattr(sol, "flow_density", None), getattr(sol, "fluid_cp", None)
        if rho and cp:
            advection = rho*cp*rate
            if np.isfinite(advection).all():
                result["heat_advection"] = advection
    return result
