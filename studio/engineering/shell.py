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


def material(deck, constant, domain=None):
    expected = {'Procedure = "ShellSolver" "ShellSolver"', 'Large Deflection = Logical False'}
    if not expected <= {line.strip() for line in deck.splitlines()}:
        return
    young = constant(deck, "Youngs Modulus", domain=domain)
    poisson = constant(deck, "Poisson Ratio", positive=False, domain=domain)
    thickness = constant(deck, "Shell Thickness", domain=domain)
    if young and thickness and poisson is not None and -1 < poisson < .5:
        return young, poisson, thickness


def _flat_surface(sol):
    return (sol.sdim == 2 and not sol.moving and sol.physics_kinds == ("shell",)
            and (sol.topo.nodes[:, 2] == 0.).all())


def _kinematics(sol, frame, suffix=""):
    native = sol.arrays(frame)
    displacement, director = (native.get(name+suffix) for name in ("u", "dnu"))
    if any(row is None or row.shape != (len(sol.topo.nodes), 3) or not np.isfinite(row).all()
           for row in (displacement, director)):
        return None
    return np.column_stack((displacement[:, :2], director[:, :2]))


def recover(sol):
    props = getattr(sol, "shell_material", None)
    if not props or sol.kind != "study.stationary" or len(sol.topo.bulk) != 1 or not _flat_surface(sol):
        return {}
    values = _kinematics(sol, 0)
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


def prepare_regions(sol, deck, constant):
    if not _flat_surface(sol) or sol.kind not in ("study.stationary", "study.time", "study.freq"):
        return {}
    xyz = sol.topo.nodes[:, :2]*sol.scale
    regions = {}
    for domain, groups in sorted(sol.topo.bulk.items()):
        props = material(deck, constant, domain)
        if props is None or not groups or any(kind not in (2, 3) for kind, _ in groups):
            return {}
        # Green's theorem gives each region's mean gradient exactly for linear
        # edge traces. Contributions on shared edges cancel for either cell order.
        weights = np.zeros_like(xyz)
        area = 0.
        for _, cells in groups:
            xy = xyz[cells]
            local = xy-xy[:, :1]
            after = np.roll(local, -1, axis=1)
            signed = .5*np.sum(local[:, :, 0]*after[:, :, 1]-local[:, :, 1]*after[:, :, 0], axis=1)
            if not np.isfinite(signed).all() or np.any(signed == 0.):
                return {}
            edges = (after-local) * np.sign(signed)[:, None, None]
            outward = np.stack((edges[:, :, 1], -edges[:, :, 0]), axis=2) / 2
            np.add.at(weights, cells, outward+np.roll(outward, 1, axis=1))
            area += np.abs(signed).sum()
        if not np.isfinite(area) or area <= 0.:
            return {}
        boundary = np.flatnonzero(np.any(weights != 0., axis=1))
        if not len(boundary):
            return {}
        regions[domain] = (props, float(area), boundary, weights[boundary]/area)
    return regions


def region_resultants(sol, regions, frame=0):
    real = _kinematics(sol, frame)
    imaginary = _kinematics(sol, frame, " im") if sol.kind == "study.freq" else None
    if real is None or (sol.kind == "study.freq" and imaginary is None):
        return {}
    reports = {}
    for domain, (props, area, boundary, weights) in regions.items():
        report = dict(area_m2=area)
        for key, values in (("resultants", real), ("imag_resultants", imaginary)):
            if values is None:
                continue
            values = values[boundary]-values[boundary[0]]
            resultants = _resultants((values.T @ weights)[None, ...], props)
            if not resultants:
                return {}
            report[key] = {name: value[0].tolist() for name, value in resultants.items()}
        reports[domain] = report
    return reports


def invariants(field, values=None):
    return plate.invariants("plate_top" if field in FACES else "plate_moment", values)
