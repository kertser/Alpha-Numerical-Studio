"""Verify the normal contact evidence of a closed or open mortar pair."""

from pathlib import Path

import numpy as np

from studio.core import contact_coulomb
from .contracts import Error, digest, require
from .quadrature import nodal_weights


def contact_arrays(sol, pair):
    require(sol.sdim in (2, 3) and not sol.meta.get("axi") and len(sol.frames) == 1,
            "structural-contact-evidence")
    arrays = sol.arrays(0)
    names = {"gap": "distance", "pressure": "normalload", "weight": "weight", "active": "active"}
    if pair.get("sliding") or pair.get("sticking"):
        names["shear"] = "slipload"
    if pair.get("sticking"):
        names["stick"] = "stick"
    native = {name: arrays.get("displacement contact "+field) for name, field in names.items()}
    count = len(sol.topo.nodes)
    require(all(value is not None and value.shape == (count,) and np.isfinite(value).all()
                for value in native.values()), "structural-contact-evidence")
    source = sol._node_mask("boundary", pair["source"])
    destination = sol._node_mask("boundary", pair["destination"])
    require(source is not None and source.any() and destination is not None and destination.any()
            and not np.any(source & destination), "structural-contact-evidence")
    weights = native["weight"]
    selected = weights > 0
    require((weights >= 0).all() and np.array_equal(selected, source), "structural-contact-evidence")
    return arrays, native, source, destination


def checksums(native, residual):
    return {**{name: digest(value.astype("<f8").tobytes()) for name, value in native.items()},
            "contact_load": digest(residual.astype("<f8").tobytes())}


def gap_tolerance(sol):
    # The mortar projection enforces the gap weakly across the paired meshes.
    return 1e-7*np.ptp(sol.topo.nodes*sol.scale, axis=0).max()


def report(sol, model, pair):
    arrays, native, source, destination = contact_arrays(sol, pair)
    weights = native["weight"]
    groups = [group for face in pair["source"] for group in sol.topo.bnd[face]]
    xyz = sol.topo.nodes*sol.scale
    if clearance := pair.get("initial_clearance_m"):
        require(sol.sdim == 3, "structural-contact-evidence")
        axis = int(np.argmin(np.ptp(xyz[source], axis=0)))
        reference = xyz[source, axis].mean()-xyz[destination, axis].mean()
        require(np.ptp(xyz[destination, axis]) <= gap_tolerance(sol)
                and np.isclose(abs(reference), clearance, rtol=1e-7, atol=1e-12), "structural-contact-evidence")
    if sol.sdim == 3:
        require(len(groups) == 1 and groups[0][0] == 3, "structural-contact-evidence")
        points = xyz[groups[0][1]]
        face_area = np.linalg.norm(np.cross(points[:, 1]-points[:, 0], points[:, 3]-points[:, 0]), axis=1)
        require((face_area > 0).all(), "structural-contact-evidence")
        measure = float(face_area.sum())
    else:
        expected = nodal_weights(xyz, groups, False)
        require(expected is not None, "structural-contact-evidence")
        measure = expected[1]
    require(np.isclose(weights.sum(), measure, rtol=1e-6, atol=0), "structural-contact-evidence")
    gap, pressure, active = (native[name][source] for name in ("gap", "pressure", "active"))
    require(np.all(np.isin(active, [-1., 0., 1.])), "structural-contact-evidence")
    tolerance = gap_tolerance(sol)
    force = float(weights[source] @ pressure)
    require(gap.min() >= -tolerance and force >= -1e-8, "structural-contact-evidence")
    residual = arrays.get("displacement contact load")
    require(residual is not None and residual.shape == (len(source), 3) and np.isfinite(residual).all(),
            "structural-contact-evidence")
    # Elmer reports the normal component in each side's local frame.
    signed = [float(np.sum(residual[mask, 0])) for mask in (source, destination)]
    require(np.allclose(np.abs(signed), force, rtol=1e-5, atol=1e-8), "structural-contact-balance")
    feature = model.by_tag(pair["pair"])
    totals = (dict(area_m2=float(weights.sum()), compressive_force_N=max(0., force)) if sol.sdim == 3
              else dict(length_m=float(weights.sum()), compressive_force_N_per_m=max(0., force)))
    if sliding := pair.get("sliding"):
        shear = native["shear"][source]
        resistance = float(weights[source] @ shear)
        coulomb_limit = max(0., sliding["coefficient"]*force)
        require(np.all(shear >= -1e-8) and resistance <= coulomb_limit + max(1e-8, 1e-6*coulomb_limit),
                "structural-contact-sliding")
        observed = [float(np.linalg.norm(residual[mask, 1:].sum(axis=0))) for mask in (source, destination)]
        require(np.allclose(observed, resistance, rtol=.005, atol=1e-8), "structural-contact-balance")
        totals["sliding"] = dict(sliding, resistance=max(0., resistance))
    if pair.get("sticking"):
        # Verify the no-slip constraint on matching nodes in the reference tangent plane.
        try:
            tangential = contact_coulomb.tangent_jump(sol, pair)
        except ValueError as error:
            raise Error("sticking-contact-mesh") from error
        engaged = active == 1.
        stick = native["stick"][source]
        require(np.all(np.isin(stick, [-1., 0., 1.])) and np.array_equal(stick == 1., engaged),
                "structural-contact-sticking")
        drift = float(np.max(np.linalg.norm(tangential[engaged], axis=1), initial=0.))
        shear = native["shear"][source]
        local = np.linalg.norm(residual[source, 1:], axis=1)
        resultant, opposite = (float(np.linalg.norm(residual[mask, 1:].sum(axis=0)))
                               for mask in (source, destination))
        require(drift <= tolerance and np.all(shear >= -1e-8)
                and np.allclose(local, weights[source]*shear, rtol=1e-5, atol=1e-8),
                "structural-contact-sticking")
        require(np.isclose(resultant, opposite, rtol=.005, atol=1e-8), "structural-contact-balance")
        totals["sticking"] = dict(maximum_tangential_jump_m=drift, resultant=resultant,
                                  integrated_shear=float(weights[source] @ shear),
                                  nodes=int(np.count_nonzero(engaged)))
    if coulomb := pair.get("coulomb"):
        coefficient = coulomb["coefficient"]
        try:
            if coulomb["regime"] == "slide":
                engaged, normal, shear = contact_coulomb.traction(sol, pair)
                require(engaged.any() and np.allclose(shear[engaged], coefficient*normal[engaged],
                                                       rtol=1e-6, atol=1e-8), "coulomb-contact-evidence")
                direction = np.asarray(pair["sliding"]["direction"])
                jump = contact_coulomb.tangent_jump(sol, pair)[engaged]
                slip = contact_coulomb.verify_sliding(jump, direction, tolerance)
                for filename, key in (("contact-stick-trial.vtu", "stick_trial_sha256"),
                                      ("contact-free-trial.vtu", "free_trial_sha256")):
                    path = Path(sol.folder)/filename
                    require(path.is_file() and digest(path.read_bytes()) == coulomb[key], "coulomb-contact-evidence")
            else:
                checked = contact_coulomb.trial_regime(sol, pair, coefficient)
                require(checked["regime"] == coulomb["regime"], "coulomb-contact-evidence")
                slip = {}
        except (KeyError, ValueError) as error:
            raise Error("coulomb-contact-evidence") from error
        totals["coulomb"] = dict(coulomb, **slip)
    return dict(pair, **totals, label=feature.label if feature else pair["pair"],
                status="engaged" if force > 1e-8 else "touching" if gap.min() <= tolerance else "open",
                minimum_gap_m=float(gap.min()), maximum_gap_m=float(gap.max()),
                mean_pressure_Pa=max(0., force)/weights.sum(), active_nodes=int(np.count_nonzero(active == 1)),
                nodes=int(np.count_nonzero(source)), inputs=checksums(native, residual))


def edge_profile(result, blob, tag):
    from .fields import solution_archive

    contact = next((row for row in result.get("mechanical_contacts", ()) if row["pair"] == tag), None)
    require(contact is not None, "structural-contact-pair")
    field = result["source"]
    with solution_archive(blob, field) as sol:
        pairs = sol.meta.get("mechanical_contacts", ())
        native_pair = next((row for row in pairs if row["pair"] == tag), None)
        require(native_pair is not None and all(native_pair.get(side) == contact.get(side)
                                                for side in ("source", "destination", "initial_clearance_m")),
                "structural-contact-evidence")
        require(bool(native_pair.get("sticking")) == bool(contact.get("sticking")), "structural-contact-evidence")
        sliding = native_pair.get("sliding", {})
        signed_record = contact.get("sliding", {})
        require(all(sliding.get(key) == signed_record.get(key) for key in ("coefficient", "direction")),
                "structural-contact-evidence")
        arrays, native, mask, _ = contact_arrays(sol, native_pair)
        residual = arrays.get("displacement contact load")
        require(residual is not None and checksums(native, residual) == contact["inputs"],
                "structural-contact-evidence")
        indices = np.flatnonzero(mask)
        xyz = sol.topo.nodes[indices]*sol.scale
        if sol.sdim == 3:
            return face_profile(sol, field, contact, native, indices, xyz)
        axis = int(np.argmax(np.ptp(xyz[:, :2], axis=0)))
        order = np.argsort(xyz[:, axis])
        indices, xyz = indices[order], xyz[order]
        distances = xyz[:, axis]-xyz[0, axis]
        require(len(distances) >= 2 and (np.diff(distances) > 0).all()
                and np.isclose(distances[-1], contact["length_m"], rtol=1e-6, atol=0),
                "structural-contact-evidence")
        return dict(axis="xy"[axis], edge=contact["source"][0], pair=tag, inputs=contact["inputs"],
                    gap_tolerance_m=gap_tolerance(sol),
                    mesh_hash=field["mesh_hash"], samples=[
                        dict(index=int(node), coordinate_m=float(distance), xyz_m=point.tolist(),
                             pressure_Pa=float(native["pressure"][node]), gap_m=float(native["gap"][node]),
                             weight_m=float(native["weight"][node]), active=int(native["active"][node]),
                             **({"stick": int(native["stick"][node])} if "stick" in native else {}),
                             **({"shear_Pa": float(native["shear"][node])} if "shear" in native else {}))
                        for node, point, distance in zip(indices, xyz, distances, strict=True)])


def face_profile(sol, field, contact, native, indices, xyz):
    face, = contact["source"]
    (kind, cells), = sol.topo.bnd[face]
    require(kind == 3 and len(indices) <= 16000, "contact-face-display-limit")
    span = np.ptp(xyz, axis=0)
    fixed = int(np.argmin(span))
    require(span[fixed] <= 1e-10*span.max(), "structural-contact-evidence")
    axes = [axis for axis in range(3) if axis != fixed]
    coords = xyz[:, axes] - xyz[:, axes].min(axis=0)
    local = np.searchsorted(indices, cells)
    require(local.max() < len(indices) and np.array_equal(indices[local], cells), "structural-contact-evidence")
    return dict(face=face, pair=contact["pair"], axes=["xyz"[axis] for axis in axes], inputs=contact["inputs"],
                mesh_hash=field["mesh_hash"], cells=local.tolist(), gap_tolerance_m=gap_tolerance(sol), samples=[
                    dict(index=int(node), uv_m=contact_point.tolist(), xyz_m=point.tolist(),
                         pressure_Pa=float(native["pressure"][node]), gap_m=float(native["gap"][node]),
                         weight_m2=float(native["weight"][node]), active=int(native["active"][node]),
                         **({"stick": int(native["stick"][node])} if "stick" in native else {}),
                         **({"shear_Pa": float(native["shear"][node])} if "shear" in native else {}))
                    for node, point, contact_point in zip(indices, xyz, coords, strict=True)])
