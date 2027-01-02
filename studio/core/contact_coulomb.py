"""Select one Coulomb state on a coincident, small-sliding mortar interface."""
from itertools import product

import numpy as np


def matching_contact_nodes(source, destination, tolerance):
    if len(source) != len(destination):
        raise ValueError("Build matching mesh nodes on both sides of the contact.")
    origin = source.min(axis=0)
    source_keys = np.floor((source-origin)/tolerance).astype(int)
    target_keys = np.floor((destination-origin)/tolerance).astype(int)
    cells = {}
    for index, key in enumerate(target_keys):
        cells.setdefault(tuple(key), []).append(index)
    offsets = tuple(product((-1, 0, 1), repeat=2))
    indices = []
    for point, (u, v) in zip(source, source_keys, strict=True):
        candidates = [index for du, dv in offsets for index in cells.get((u+du, v+dv), ())]
        nearby = [i for i in candidates if np.linalg.norm(point-destination[i]) <= tolerance]
        if len(nearby) != 1:
            raise ValueError("Build matching mesh nodes on both sides of the contact.")
        indices.append(nearby[0])
    if len(set(indices)) != len(indices):
        raise ValueError("Build matching mesh nodes on both sides of the contact.")
    return indices


def contact_tolerance(sol):
    return 1e-7*np.ptp(sol.topo.nodes*sol.scale, axis=0).max()


def tangent_jump(sol, pair):
    source = sol._node_mask("boundary", pair["source"])
    destination = sol._node_mask("boundary", pair["destination"])
    if source is None or destination is None or not source.any() or not destination.any():
        raise ValueError("The contact solution lacks both original boundary meshes.")
    xyz = sol.topo.nodes*sol.scale
    axis = int(np.argmin(np.ptp(xyz[source], axis=0)))
    tangent = [key for key in range(3) if key != axis]
    indices = matching_contact_nodes(xyz[source][:, tangent], xyz[destination][:, tangent], contact_tolerance(sol))
    displacement = sol.arrays(0).get("displacement")
    if displacement is None or displacement.shape != xyz.shape or not np.isfinite(displacement).all():
        raise ValueError("The contact solution lacks the original displacement field.")
    jump = displacement[source]-displacement[destination][indices]
    jump[:, axis] = 0.
    return jump


def traction(sol, pair):
    source = sol._node_mask("boundary", pair["source"])
    data = sol.arrays(0)
    values = [data.get("displacement contact "+key) for key in ("active", "normalload", "slipload", "distance")]
    if (source is None or not source.any() or any(
            value is None or value.shape != source.shape or not np.isfinite(value).all() for value in values)):
        raise ValueError("The contact solution lacks finite contact tractions on the original mesh.")
    active, normal, shear, gap = (value[source] for value in values)
    if np.min(gap) < -contact_tolerance(sol):
        raise ValueError("The native contact gap exceeds the accepted penetration bound.")
    return active == 1., normal, shear


def trial_regime(sol, pair, coefficient):
    engaged, normal, shear = traction(sol, pair)
    if not engaged.any():
        return dict(regime="open", active_nodes=0)
    normal, shear = normal[engaged], shear[engaged]
    limit = coefficient*normal
    tolerance = max(1e-8, 1e-6*np.max(limit))
    if normal.min() < -tolerance:
        raise ValueError("The sticking trial has tensile traction on the active normal set.")
    excess = shear-limit
    if float(excess.max()) <= tolerance:
        state = "stick"
    elif float(excess.min()) > tolerance:
        state = "slide"
    else:
        raise ValueError("The Coulomb trial has mixed sticking and sliding zones.")
    return dict(regime=state, active_nodes=int(engaged.sum()), minimum_cone_excess_Pa=float(excess.min()),
                maximum_cone_excess_Pa=float(excess.max()))


def verify_sliding(jump, direction, tolerance):
    projection = jump @ direction
    cross = jump-projection[:, None]*direction
    if (not len(jump) or projection.min() <= tolerance
            or np.any(np.linalg.norm(cross, axis=1) > tolerance + 1e-3*projection)):
        raise ValueError("The sliding displacement is inconsistent with one motion direction.")
    return dict(minimum_slip_m=float(projection.min()), maximum_slip_m=float(projection.max()))
