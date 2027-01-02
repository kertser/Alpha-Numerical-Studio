"""Exterior stress resultants in the reference coordinates of small-strain Elmer solves."""

import numpy as np

from .contracts import digest, require
from .meridian import edge_integral
from .quadrature import exterior_faces


def support_reactions(sol, solid, frame=0):
    """Sum native residual forces on restrained degrees of freedom."""
    arrays = sol.arrays(frame)
    loads = arrays.get("displacement loads")
    if loads is None or loads.shape != (len(sol.topo.nodes), 3) or not np.isfinite(loads).all():
        return
    if any(node.enabled and node.kind in ("solid.roller", "solid.symmetry") for node in solid.children):
        return
    revolved = sol.sdim == 2 and bool(sol.meta.get("axi"))
    per_depth = sol.sdim == 2 and not revolved
    finite = bool(solid.get("nlgeom"))
    active_axes = (1,) if revolved else tuple(range(sol.sdim))
    force_key, moment_key = ("force_N_per_m", "moment_N_m_per_m") if per_depth else ("force_N", "moment_N_m")
    counts = np.zeros(loads.shape, dtype=np.int32)
    constraints = []
    for node in solid.children:
        if not node.enabled or node.kind not in ("solid.fixed", "solid.disp") or not node.meta.get("assignment"):
            continue
        faces = sorted(node.selection.resolve(sol.topo.bnd))
        mask = sol._node_mask("boundary", faces)
        if mask is None or not mask.any():
            return
        ids = np.flatnonzero(mask)
        axes = [i for i in active_axes if node.kind == "solid.fixed" or node.get("on"+"xyz"[i])]
        if axes:
            counts[np.ix_(ids, axes)] += 1
            constraints.append((node, faces, ids, axes))
    if not constraints:
        return
    xyz = sol.topo.nodes*sol.scale
    if finite:
        displacement = arrays.get("displacement")
        if displacement is None or displacement.shape != xyz.shape or not np.isfinite(displacement).all():
            return
        xyz = xyz + displacement

    def resultant_components(groups):
        force = [None, None, None]
        moment = np.zeros(3)
        for axis, ids in enumerate(groups):
            if len(ids):
                values = loads[ids, axis]
                if revolved:
                    # Native meridional reactions include radius. The radial
                    # resultant and the moment at the axis cancel around Y.
                    force[axis] = float(2*np.pi*values.sum())
                else:
                    force[axis] = float(values.sum())
                    moment += np.cross(values @ xyz[ids], np.eye(3)[axis])
        return force, moment.tolist() if any(value is not None for value in force) else None

    rows = []
    for node, faces, ids, axes in constraints:
        force, moment = resultant_components([ids[counts[ids, i] == 1] if i in axes else [] for i in range(3)])
        rows.append(dict(tag=node.tag, label=node.label, boundaries=faces) | {force_key: force, moment_key: moment})
    shared, shared_moment = resultant_components([np.flatnonzero(counts[:, i] > 1) for i in range(3)])
    numbers = [value for row in rows for value in row[force_key] if value is not None]
    moments = [value for row in rows for value in (row[moment_key] or ())]
    if np.isfinite(numbers + [value for value in shared if value is not None] + moments + (shared_moment or [])).all():
        report = dict(values=rows, origin_m=[0., 0., 0.], field="displacement loads",
                      checksum=digest(loads.astype("<f8").tobytes()))
        if per_depth:
            report.update(shared_N_per_m=shared, shared_moment_N_m_per_m=shared_moment, per_depth=True)
        else:
            report.update(shared_N=shared, shared_moment_N_m=shared_moment)
        if revolved:
            report["revolved"] = True
        if finite:
            report["configuration"] = "deformed"
        return report


def archived_support_reactions(db, row, result, intent):
    """Recover moments for older force-only archives from their submitted constraints."""
    report = result.get("support_reactions")
    if not report or "origin_m" in report or intent.get("sweep"):
        return
    from .domain import model_at
    from .fields import solution_archive
    from .storage import load

    _, state = load(db, row["rev"])
    if digest(state) != intent.get("input_hash"):
        return
    model = model_at(state)
    solid = model.component.child("physics.solid")
    if not solid:
        return
    with solution_archive(row["artifact"], result["source"]) as sol:
        reactions = support_reactions(sol, solid)
    if reactions is None or reactions["checksum"] != report["checksum"] or reactions["shared_N"] != report["shared_N"]:
        return
    forces = [{key: value for key, value in support.items() if key != "moment_N_m"} for support in reactions["values"]]
    if forces == report["values"]:
        return reactions


def reaction_history(spec, result):
    from .fields import series_axis, time_statistics

    times, axis_unit = series_axis(result, "time")
    origin = result["source"]
    axis = "xyz".index(spec.axis)
    samples, selected = [], None
    for frame, (time, entry) in enumerate(zip(times, result["series"], strict=True)):
        source = entry["source"]
        require(all(source[key] == origin[key] for key in ("project", "revision", "run", "artifact", "mesh_hash")),
                "analysis-source-changed")
        report = entry.get("support_reactions")
        require(report and report.get("field") == "displacement loads", "support-reaction-history-unavailable")
        per_depth = bool(report.get("per_depth"))
        unit = "N/m" if per_depth else "N"
        suffix = "N_per_m" if per_depth else "N"
        if spec.support == "shared":
            tag, label, boundaries = "shared", "Shared constrained nodes", []
            force = report.get("shared_"+suffix)
        else:
            row = next((row for row in report["values"] if row["tag"] == spec.support), None)
            require(row, "support-reaction-selection")
            tag, label, boundaries = row["tag"], row["label"], row["boundaries"]
            force = row.get("force_"+suffix)
        require(force and len(force) == 3 and force[axis] is not None and np.isfinite(force[axis]),
                "support-reaction-selection")
        definition = dict(tag=tag, label=label+" · "+spec.axis.upper(), boundaries=boundaries,
                          axis=spec.axis, unit=unit, revolved=bool(report.get("revolved")))
        if selected is None:
            selected = definition
        require(definition == selected, "analysis-source-changed")
        samples.append(dict(frame=frame, coordinate=time, value=force[axis], issue=None, source=source,
                            support_checksum=report["checksum"]))
    return dict(kind="series", axis="time", axis_unit=axis_unit, source=origin, samples=samples,
                support_reaction=selected, time_statistics=time_statistics(samples),
                method="Signed native force on the selected restrained component across the retained solution frames.")


def face_integral(xyz, bulk, faces, stresses, origin):
    total = np.zeros(6)

    def accumulate(ids, weights, shape, at, normal):
        nx, ny, nz = np.moveaxis(normal, 2, 0)
        xx, yy, zz, xy, yz, xz = np.moveaxis(shape @ stresses[ids], 2, 0)
        force = np.stack([xx*nx+xy*ny+xz*nz, xy*nx+yy*ny+yz*nz, xz*nx+yz*ny+zz*nz], axis=2)
        total[:3] += np.einsum("cqi,q->i", force, weights)
        total[3:] += np.einsum("cqi,q->i", np.cross(at-origin, force), weights)

    if exterior_faces(xyz, bulk, faces, accumulate) and np.isfinite(total).all():
        return total


def resultant(sol, stress, ids, revolved, origin, *, domain=None):
    if (not getattr(sol, "small_strain_solver", False) or sol.kind != "study.stationary" or sol.moving
            or sol.sdim not in (2, 3) or bool(sol.meta.get("axi")) != revolved):
        return
    if domain is None:
        if len(sol.topo.bulk) != 1:
            return
        bulk = next(iter(sol.topo.bulk.values()))
    elif sol.sdim != 3 or not (bulk := sol.topo.bulk.get(domain)):
        return
    xyz = sol.topo.nodes*sol.scale
    faces = [group for entity in ids for group in sol.topo.bnd[entity]]
    origin = np.asarray(origin if origin is not None else [0., 0., 0.])

    def traction(at, normal, components):
        xx, yy, _, xy = np.moveaxis(components, 2, 0)
        nx, ny = np.moveaxis(normal, 2, 0)
        fx, fy = xx*nx+xy*ny, xy*nx+yy*ny
        if revolved:
            # Integration over azimuth cancels the radial component and
            # the moments about the axis origin (torsion-free solution).
            return fy[:, :, None]
        return np.stack([fx, fy, (at[:, :, 0]-origin[0])*fy-(at[:, :, 1]-origin[1])*fx], axis=2)

    if sol.sdim == 2:
        line = edge_integral(xyz, bulk, faces, stress, revolved, traction)
        if line is None:
            return
        if revolved:
            force, moment = np.array([0., line[0], 0.]), np.zeros(3)
        else:
            force, moment = np.array([line[0], line[1], 0.]), np.array([0., 0., line[2]])
        # The two-dimensional per-depth moment is about the section normal.
        if revolved:
            moment = -np.cross(origin, force)
        elif origin[2] != 0:
            return
    else:
        data = face_integral(xyz, bulk, faces, stress, origin)
        if data is None:
            return
        force, moment = data[:3], data[3:]
    if np.isfinite([force, moment]).all():
        return dict(force=force.tolist(), moment=moment.tolist(), origin_m=origin.tolist(),
                    per_depth=sol.sdim == 2 and not revolved,
                    **({"stress_domain": domain} if domain is not None else {}))
