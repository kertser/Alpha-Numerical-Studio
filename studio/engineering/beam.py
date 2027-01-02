"""Endpoint reactions and equilibrated section actions of a stationary beam."""
import json

import numpy as np

from .contracts import digest, require


SECTION_LAYOUT = "Distal segment equilibrium in the local beam axes"
SECTION_FIELDS = {
    "beam_axial_force": ("beam.N", "N", []),
    "beam_shear_2": ("beam.V2", "N", []),
    "beam_shear_3": ("beam.V3", "N", []),
    "beam_torque": ("beam.M1", "N*m", []),
    "beam_bending_2": ("beam.M2", "N*m", []),
    "beam_bending_3": ("beam.M3", "N*m", []),
}


def reactions(sol):
    data = sol.arrays(0)
    names = [f"deflection loads {i}" for i in range(1, 7)]
    require(all(name in data and data[name].shape == (len(sol.topo.nodes),)
                and np.isfinite(data[name]).all() for name in names), "beam-evidence")
    return np.column_stack([data[name] for name in names])


def endpoint_nodes(sol, end):
    elements = [cells for domain in sol.topo.bulk.values() for _, cells in domain]
    incidence = np.bincount(np.concatenate(elements).ravel(), minlength=len(sol.topo.nodes))
    terminals = {}
    for boundary in sol.topo.bnd:
        points = np.flatnonzero(sol._node_mask("boundary", [boundary]))
        require(len(points) == 1, "beam-evidence")
        point = points.item()
        if incidence[point] == 1:
            terminals[boundary] = point
    require(len(terminals) == 2 and end in terminals, "beam-evidence")
    clamp = terminals.pop(end)
    tip, free = terminals.popitem()
    return tip, clamp, free


def distributed_actions(loads, axis, distance):
    """Integrate force and moment of each loaded span distal to the requested cuts."""
    force = np.zeros(distance.shape+(3,))
    moment = np.zeros_like(force)
    for load in loads:
        start, end = load["start_m"], load["end_m"]
        near = np.clip(distance, start, end)
        span_force = (end-near)[..., None]*np.asarray(load["load_N_m"])
        arm = ((near+end)/2-distance)[..., None]*axis
        force += span_force
        moment += np.cross(arm, span_force)
    return force, moment


def load_action_scales(loads, axis):
    force_scale = moment_scale = 0.
    for load in loads:
        start, end = load["start_m"], load["end_m"]
        force = (end-start)*np.asarray(load["load_N_m"])
        force_scale += np.linalg.norm(force)
        moment_scale += np.linalg.norm(np.cross(((start+end)/2)*axis, force))
    return force_scale, moment_scale


def terminal_report(sol, model, intent, fields):
    beam = model.component.child("physics.beam")
    fixed, = (node for node in beam.children if node.kind == "beam.fixed" and node.enabled
              and node.meta.get("assignment"))
    clamp, = fixed.selection.entities
    tip, root, terminal = endpoint_nodes(sol, clamp)
    direction = (sol.topo.nodes[terminal] - sol.topo.nodes[root]) * sol.scale
    native = reactions(sol)
    force, moment = native[root, :3], native[root, 3:]
    tip_load = next((n for n in beam.children if n.kind == "beam.tip" and n.enabled and n.meta.get("assignment")), None)
    entered = intent["inputs"][tip_load.tag] if tip_load else {}
    applied_force, applied_moment = (np.array([entered.get(prefix+axis, {}).get("si", 0.) for axis in "xyz"])
                                     for prefix in ("F", "M"))
    length = float(np.linalg.norm(direction))
    axis = direction/length
    coordinates = (sol.topo.nodes-sol.topo.nodes[root])*sol.scale @ axis
    spans = {}
    for domain in sol.topo.bulk:
        along = coordinates[sol._node_mask("domain", [domain])]
        spans[domain] = (float(along.min()), float(along.max()))
    arm_moment = np.cross(direction, applied_force)
    distributed = {}
    line_features = [n for n in beam.children if n.kind == "beam.line_load" and n.enabled
                     and n.meta.get("assignment") and n.selection.entities]
    loads = []
    for node in line_features:
        components = [intent["inputs"][node.tag]["q"+key]["si"] for key in "xyz"]
        for domain in node.selection.entities:
            start, end = spans[domain]
            loads.append(dict(domain=domain, tag=node.tag, label=node.label, start_m=start, end_m=end,
                              load_N_m=components))
    loads.sort(key=lambda row: row["start_m"])
    line_force, line_moment = distributed_actions(loads, axis, np.array(0.))
    if loads:
        distributed.update(line_force_N=line_force.tolist(), line_moment_N_m=line_moment.tolist())
        if len(line_features) == 1 and len(loads) == len(spans):
            distributed["line_load_N_m"] = loads[0]["load_N_m"]
        if len(spans) > 1:
            distributed["line_loads"] = loads
    force_residual = force + applied_force + line_force
    moment_residual = moment + applied_moment + arm_moment + line_moment
    line_force_scale, line_moment_scale = load_action_scales(loads, axis)
    force_scale = np.linalg.norm(applied_force) + line_force_scale
    moment_scale = np.linalg.norm(applied_moment) + np.linalg.norm(arm_moment) + line_moment_scale
    require(np.linalg.norm(force_residual) <= 1e-10 + 1e-5*force_scale
            and np.linalg.norm(moment_residual) <= 1e-10 + 1e-5*moment_scale, "beam-equilibrium")
    displacement, rotation = (fields[name][1] for name in ("beam_displacement", "beam_rotation"))
    require(np.array_equal(displacement[root], np.zeros(3)) and np.array_equal(rotation[root], np.zeros(3)), "beam-evidence")
    overrides = {domain: node for node in beam.children
                 if node.kind == "beam.segment_section" and node.enabled and node.meta.get("assignment")
                 for domain in node.selection.entities}
    sections = []
    if overrides or len(sol.topo.bulk) > 1:
        default = beam.child("beam.section")
        for domain, (start, end) in spans.items():
            node = overrides.get(domain, default)
            properties = intent["inputs"][node.tag]
            sections.append(dict(domain=domain, section=node.tag, label=node.label,
                                 start_m=start, end_m=end,
                                 area_m2=properties["A"]["si"], moment2_m4=properties["I2"]["si"],
                                 moment3_m4=properties["I3"]["si"], torsion_m4=properties["J"]["si"],
                                 shear_factor=properties["kappa"]["si"]))
        sections.sort(key=lambda row: row["start_m"])
    return dict(clamp=clamp, tip=tip, length_m=length,
                force_N=force.tolist(), moment_N_m=moment.tolist(),
                applied_force_N=applied_force.tolist(), applied_moment_N_m=applied_moment.tolist(),
                force_residual_N=force_residual.tolist(),
                moment_residual_N_m=moment_residual.tolist(),
                tip_displacement_m=displacement[terminal].tolist(), tip_rotation_rad=rotation[terminal].tolist(),
                reaction_sha256=digest(native.astype("<f8").tobytes()), **distributed,
                **({"sections": sections} if sections else {}))


def section_actions(sol, snapshot, report):
    """Distal exterior loads give the force and moment exerted on the root side of each cut."""
    from studio.core import units
    from studio.core.model import Model

    require(sol.sdim == 1 and sol.kind == "study.stationary" and sol.physics_kinds == ("beam",), "beam-evidence")
    model = Model.from_dict(json.loads(snapshot))
    interface = model.component.child("physics.beam")
    require(interface is not None and interface.child("beam.section") is not None, "beam-evidence")
    section = interface.child("beam.section")
    tip, root, terminal = endpoint_nodes(sol, report["clamp"])
    require(tip == report["tip"], "beam-evidence")
    native = reactions(sol)
    require(digest(native.astype("<f8").tobytes()) == report["reaction_sha256"], "beam-evidence")
    xyz = (sol.topo.nodes-sol.topo.nodes[root])*sol.scale
    length = np.linalg.norm(xyz[terminal])
    require(length > 0 and np.isclose(length, report["length_m"], rtol=1e-12, atol=0), "beam-evidence")
    axis = xyz[terminal]/length
    distance = xyz @ axis
    tolerance = 1e-10*length
    require(np.max(np.hypot.reduce(np.cross(xyz, axis), axis=1)) <= tolerance and
            distance.min() >= -tolerance and distance.max() <= length+tolerance, "beam-evidence")
    params = model.parameters()
    reference = np.array([float(units.evaluate(section.get("n"+key), params)) for key in "xyz"])
    second = reference - axis*(reference @ axis)
    transverse = np.linalg.norm(second)
    require(transverse > 1e-8*np.linalg.norm(reference), "beam-evidence")
    second /= transverse
    basis = np.vstack((axis, second, np.cross(axis, second)))
    force = np.array(report["applied_force_N"])
    moment = np.array(report["applied_moment_N_m"])
    tail = np.clip(length-distance, 0., length)[:, None]
    loads = report.get("line_loads")
    if loads and "line_load_N_m" not in report:
        distributed_force, distributed_moment = distributed_actions(loads, axis, distance)
        forces = force+distributed_force
        moments = moment+np.cross(axis, tail*force)+distributed_moment
        line_force_scale, line_moment_scale = load_action_scales(loads, axis)
        force_scale = np.linalg.norm(force) + line_force_scale
        moment_scale = np.linalg.norm(moment) + length*np.linalg.norm(np.cross(axis, force)) + line_moment_scale
    else:
        # Preserve the section fields and hashes of archived uniformly loaded beams.
        line = np.array(report.get("line_load_N_m", [0., 0., 0.]))
        forces = force+tail*line
        moments = moment+np.cross(axis, tail*force+.5*tail**2*line)
        force_scale = np.linalg.norm(force) + length*np.linalg.norm(line)
        moment_scale = np.linalg.norm(moment) + length*np.linalg.norm(np.cross(axis, force)) + .5*length**2*np.linalg.norm(np.cross(axis, line))
    require(np.linalg.norm(forces[root]+native[root, :3]) <= 1e-10 + 1e-5*force_scale
            and np.linalg.norm(moments[root]+native[root, 3:]) <= 1e-10 + 1e-5*moment_scale, "beam-equilibrium")
    values = np.column_stack((forces @ basis.T, moments @ basis.T)).T
    require(np.isfinite(values).all(), "beam-evidence")
    return dict(zip(SECTION_FIELDS, values, strict=True))
