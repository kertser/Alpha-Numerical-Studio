"""Deformation measures computed on the reference mesh from physical displacements."""

import numpy as np

from .gradients import on_simplices


FULL = ["xx", "yy", "zz", "xy", "yz", "xz"]
PLANE = ["xx", "yy", "xy"]
AXIAL = ["Radial", "Axial", "Hoop", "Radial–axial shear"]
VOLUME_RATIO = "volume_ratio"
QUANTITIES = {"small_strain": ("solid.eps", "1", FULL), "green_strain": ("solid.E", "1", FULL),
              VOLUME_RATIO: ("det(F)", "1", [])}
LAYOUT = "Displacement gradient · Jacobian-weighted nodal recovery"


def components(sol):
    return AXIAL if sol.meta.get("axi") else PLANE if sol.sdim == 2 else FULL


def axisymmetric_gradient(sol, displacement, gradient):
    if sol.sdim != 2:
        return None
    r = sol.topo.nodes[:, 0]*sol.scale
    if r.min() < 0 or r.max() == 0:
        return None
    # A regular radial displacement vanishes on the axis. The radial
    # derivative is the limiting circumferential strain there.
    radial = displacement[:, 0]
    axis = r == 0
    if np.any(abs(radial[axis]) > 1e-8*np.max(abs(radial))):
        return None
    hoop = np.divide(radial, r, out=gradient[:, 0, 0].copy(), where=~axis)
    result = np.pad(gradient, ((0, 0), (0, 1), (0, 1)))
    result[:, 2, 2] = hoop
    return result


def recover(sol):
    if (sol.kind != "study.stationary" or sol.sdim not in (2, 3) or sol.moving
            or set(sol.meta.get("physics", ())) not in ({"solid"}, {"solid", "ht"})
            or len(sol.topo.bulk) != 1 or sol.meta.get("var_domains")):
        return {}
    u = sol.arrays(0).get("displacement")
    if u is None or u.shape != (len(sol.topo.nodes), 3) or not np.isfinite(u).all():
        return {}
    gradient = on_simplices(sol, u)
    if gradient is None:
        return {}
    if sol.meta.get("axi"):
        gradient = axisymmetric_gradient(sol, u, gradient)
        if gradient is None:
            return {}
    result = measures(gradient, components(sol))
    if getattr(sol, "finite_volume_kinematics", False):
        with np.errstate(over="ignore", invalid="ignore"):
            ratio = np.linalg.det(np.eye(gradient.shape[1]) + gradient)
        if np.isfinite(ratio).all():
            result[VOLUME_RATIO] = ratio
    return result


def measures(gradient, names):
    transpose = gradient.transpose(0, 2, 1)
    indices = [(0, 0), (1, 1), (0, 1)] if names == PLANE else [
        (0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (0, 2)][:len(names)]
    with np.errstate(over="ignore", invalid="ignore"):
        linear = (gradient + transpose)*.5
        green = linear + .5*(transpose @ gradient)
    return {key: np.column_stack([tensor[:, i, j] for i, j in indices])
            for key, tensor in (("small_strain", linear), ("green_strain", green)) if np.isfinite(tensor).all()}


def invariants(names, values=None):
    planar = names == PLANE
    labels = (["Maximum in-plane principal", "Minimum in-plane principal", "In-plane trace"] if planar
              else ["Maximum principal", "Intermediate principal", "Minimum principal", "Trace"])
    if values is None:
        return labels
    if planar:
        x, y, xy = values.T
        tensor = np.stack((x, xy, xy, y), axis=1).reshape(-1, 2, 2)
    else:
        x, y, z, xy = values[:, :4].T
        yz, xz = values[:, 4:].T if names == FULL else (np.zeros_like(x), np.zeros_like(x))
        tensor = np.stack((x, xy, xz, xy, y, yz, xz, yz, z), axis=1).reshape(-1, 3, 3)
    principal = np.linalg.eigvalsh(tensor)
    return dict(zip(labels, [*principal.T[::-1], tensor.trace(axis1=1, axis2=2)], strict=True))
