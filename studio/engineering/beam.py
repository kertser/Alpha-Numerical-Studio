"""Global endpoint quantities from the native stationary beam solution."""
import numpy as np

from .contracts import digest, require


def terminal_report(sol, model, intent, fields):
    beam = model.component.child("physics.beam")
    fixed, = (node for node in beam.children if node.kind == "beam.fixed" and node.enabled
              and node.meta.get("assignment"))
    end, = fixed.selection.entities
    tip, = set(sol.topo.bnd) - {end}
    clamp, free = (np.flatnonzero(sol._node_mask("boundary", [i])) for i in (end, tip))
    require(len(clamp) == len(free) == 1, "beam-evidence")
    root, terminal = clamp.item(), free.item()
    direction = (sol.topo.nodes[terminal] - sol.topo.nodes[root]) * sol.scale
    data = sol.arrays(0)
    names = [f"deflection loads {i}" for i in range(1, 7)]
    require(all(name in data and data[name].shape == (len(sol.topo.nodes),)
                and np.isfinite(data[name]).all() for name in names), "beam-evidence")
    reactions = np.column_stack([data[name] for name in names])
    force, moment = reactions[root, :3], reactions[root, 3:]
    tip_load = next((n for n in beam.children if n.kind == "beam.tip" and n.enabled and n.meta.get("assignment")), None)
    entered = intent["inputs"][tip_load.tag] if tip_load else {}
    applied_force, applied_moment = (np.array([entered.get(prefix+axis, {}).get("si", 0.) for axis in "xyz"])
                                     for prefix in ("F", "M"))
    length = float(np.linalg.norm(direction))
    arm_moment = np.cross(direction, applied_force)
    distributed = {}
    line_load = next((n for n in beam.children if n.kind == "beam.line_load" and n.enabled
                      and n.meta.get("assignment") and n.selection.entities), None)
    line_force, line_moment = np.zeros(3), np.zeros(3)
    if line_load is not None:
        components = np.array([intent["inputs"][line_load.tag]["q"+axis]["si"] for axis in "xyz"])
        line_force = length*components
        line_moment = np.cross(direction/2, line_force)
        distributed = dict(line_load_N_m=components.tolist(), line_force_N=line_force.tolist(),
                           line_moment_N_m=line_moment.tolist())
    force_residual = force + applied_force + line_force
    moment_residual = moment + applied_moment + arm_moment + line_moment
    force_scale = np.linalg.norm(applied_force) + np.linalg.norm(line_force)
    moment_scale = np.linalg.norm(applied_moment) + np.linalg.norm(arm_moment) + np.linalg.norm(line_moment)
    require(np.linalg.norm(force_residual) <= 1e-10 + 1e-5*force_scale
            and np.linalg.norm(moment_residual) <= 1e-10 + 1e-5*moment_scale, "beam-equilibrium")
    displacement, rotation = (fields[name][1] for name in ("beam_displacement", "beam_rotation"))
    require(np.array_equal(displacement[root], np.zeros(3)) and np.array_equal(rotation[root], np.zeros(3)), "beam-evidence")
    return dict(clamp=end, tip=tip, length_m=length,
                force_N=force.tolist(), moment_N_m=moment.tolist(),
                applied_force_N=applied_force.tolist(), applied_moment_N_m=applied_moment.tolist(),
                force_residual_N=force_residual.tolist(),
                moment_residual_N_m=moment_residual.tolist(),
                tip_displacement_m=displacement[terminal].tolist(), tip_rotation_rad=rotation[terminal].tolist(),
                reaction_sha256=digest(reactions.astype("<f8").tobytes()), **distributed)
