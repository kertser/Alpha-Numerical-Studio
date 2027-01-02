"""Time derivatives of saved displacement on a fixed structural mesh."""

import numpy as np


QUANTITIES = {
    "solid_velocity": ("solid.v", "m/s", ["x", "y", "z"]),
    "solid_acceleration": ("solid.a", "m/s^2", ["x", "y", "z"]),
}


def supported(sol):
    return (sol.kind == "study.time" and sol.sdim in (2, 3) and sol.meta.get("physics") == ["solid"]
            and not sol.moving and not sol.meta.get("var_domains"))


def sample_window(outputs, frame):
    # Shorter windows near either end limit one-sided amplification.
    count = min(3 if frame < 2 or frame + 2 >= outputs else 5, outputs)
    first = max(0, min(frame - count//2, outputs - count))
    return range(first, first + count)


def differentiate(times, values, at):
    """Differentiate the polynomial through adjacent saved values at one node or many."""
    if len(times) < 2 or not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        return {}
    delta = times - times[at]
    scale = np.abs(delta).max()
    if not np.isfinite(scale) or scale <= 0:
        return {}
    powers = np.vander(delta/scale, increasing=True).T
    orders = min(len(times)-1, 2)
    targets = np.zeros((len(times), orders))
    targets[1, 0] = 1
    if orders == 2:
        targets[2, 1] = 2
    try:
        if np.linalg.cond(powers) > 1e7:
            return {}
        weights = np.linalg.solve(powers, targets).T
    except np.linalg.LinAlgError:
        return {}
    # Remove the constant contribution before differentiation.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        changes = values - values[at]
        derivatives = np.tensordot(weights, changes, axes=1)/scale
        if orders == 2:
            derivatives[1] /= scale
    return {name: derivative for name, derivative in zip(QUANTITIES, derivatives)
            if np.isfinite(derivative).all()}


def recover(sol, frame):
    if not supported(sol):
        return {}
    indices = sample_window(len(sol.frames), frame)
    times = np.array([sol.frames[i].value for i in indices])
    shape = (len(sol.topo.nodes), 3)
    displacement = [sol.arrays(i).get("displacement") for i in indices]
    if any(u is None or u.shape != shape or u.dtype != np.float64 or not np.isfinite(u).all() for u in displacement):
        return {}
    return differentiate(times, np.stack(displacement), frame-indices.start)


def layout(sol, field):
    measure = "du/dt" if field == "solid_velocity" else "d²u/dt²"
    count = min(5, len(sol.frames))
    scheme = "secant" if count == 2 else f"local polynomial through up to {count} outputs"
    return f"Archived displacement · {measure} · {scheme}"
