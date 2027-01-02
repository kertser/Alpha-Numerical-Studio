"""Scientific job inputs, native asset checks and evidence for prepared CAD."""
from __future__ import annotations

from collections import deque

import io
import math
from pathlib import Path

import numpy as np

from studio.core import elmer, geometry, meshing, project, units
from studio.core.geometry import SHELL_PLANAR_SURFACES, SHELL_TRIANGULAR_SURFACES, shell_surface_kind
from studio.core.physics import plastic_materials
from studio.core.results import Topology

from . import domain, evidence, fields, jobs, meridian, science, formulations, shell, thermal
from .contracts import MeshTopology, decode, digest, encode, require
from .storage import transaction


def inputs(model, state):
    from .temperature_restart import geometry_key

    scope = science.current(state, model)
    return dict(mesh_key=science.mesh_key(state, model), topology=scope["inventory"],
                component=scope["source"]["component"], inputs=science.evaluate(model),
                temperature_geometry=geometry_key(state, model, scope),
                protocol=dict(version=science.VERSION, verification="independent controls only"))


def mesh_row(db, run, key):
    row = jobs.get(db, run)
    require(row["op"] == "mesh" and row["status"] == "completed" and jobs.valid(row), "invalid-mesh")
    require(decode(row["intent"]).get("mesh_key") == key, "stale-mesh")
    return row


def reservation(db, cmd, model, state):
    if cmd.op == "particle-dose":
        from . import dose
        return dose.reserve(db, cmd)
    if cmd.op == "solve-sweep-case":
        from . import sweeps
        require(sweeps.supported(model), "sweep-study-incompatible")
        study = model.studies()[0]
        time = study.child("study.time")
        require(not (time and time.meta.get("initial_temperature_run")), "initial-temperature-unavailable")
        require(cmd.study == state["ids"][study.tag], "missing-study")
        scope = science.current(state, model)
        trials = sweeps.cases(study.meta.get("sweep", dict(axes=[])))
        require(cmd.case < len(trials), "missing-sweep-case")
        revision, repair = sweeps.get_repair(db, cmd.base, cmd.study, cmd.case)
        schedule = {}
        if sweeps.series_quantity(model):
            trial = domain.model_at(state)
            sweeps.override(trial, trials[cmd.case])
            schedule["output_schedule"] = science.output_schedule(trial)
        return dict(op="solve", study=cmd.study, profile=jobs.binding()[1], topology=scope["inventory"],
                    component=scope["source"]["component"], policy="Rebuild and remesh the parameter case",
                    sweep=dict(index=cmd.case, parameters=trials[cmd.case], repair=revision), **schedule,
                    **({"case_repair": repair} if repair else {}))
    if cmd.op == "solve-foam" or cmd.op == "generate-mesh" and science.foam_study(model):
        from . import foam
        require(science.foam_study(model), "openfoam-required")
        study = model.studies()[0]
        study_id = state["ids"][study.tag]
        component = state["ids"][model.component.tag]
        mesh_only = cmd.op == "generate-mesh"
        if mesh_only:
            require(cmd.component == component, "wrong-component")
        else:
            require(cmd.study == study_id, "missing-study")
        problems = science.issues(state, model)
        require(not problems, "incomplete-model", diagnostics=problems)
        tetrahedral = foam.uses_tetrahedral_mesh(model, study)
        profile = foam.binding(foam.study_version(study), foam.study_processes(study),
                               tetrahedral=tetrahedral, tank=bool(foam.free_surface(study)))[1]
        if mesh_only:
            require(profile.get("checkMesh"), "openfoam-check-mesh-unavailable")
        return dict(op="mesh" if mesh_only else "solve", study=study_id, profile=profile,
                    policy="Gmsh tetrahedra checked by OpenFOAM" if tetrahedral else "OpenFOAM blockMesh",
                    inputs=science.evaluate(model), foam=True, component=component,
                    topology=science.current(state, model)["inventory"],
                    **({"foam_mesh_only": True} if mesh_only else {}))
    require(not science.foam_study(model), "independent-block-mesh")
    if cmd.op == "trace-rays":
        from . import optical
        require(model.component.child("physics.optics") and model.studies()
                and cmd.study == state["ids"][model.studies()[0].tag], "ray-optics-required")
        issues = science.issues(state, model)
        require(not issues, "incomplete-model", diagnostics=issues)
        step = model.studies()[0].child("study.raytrace")
        return dict(op="solve", study=cmd.study, profile=optical.profile(), policy="independent optical mesh",
                    inputs=science.evaluate(model), optical=step.meta["optical"],
                    topology=science.current(state, model)["inventory"])
    require(not model.component.child("physics.optics"), "independent-optical-mesh")
    common = inputs(model, state)
    imported = science.has_import(model)
    if imported:
        require(science.imported_elmer_study(model, state["science"]), "import-meshing-requires-supported-study")
        common["isolated_import"] = True
    if cmd.op == "generate-mesh":
        require(cmd.component == common["component"], "wrong-component")
        return dict(**common, op="mesh", study=None, profile=None,
                    policy="isolated CAD tetrahedra" if imported else "native Gmsh")
    issues = science.issues(state, model)
    require(not issues, "incomplete-model", diagnostics=issues)
    require(cmd.study == state["ids"][model.studies()[0].tag], "missing-study")
    row = mesh_row(db, cmd.mesh, common["mesh_key"])
    initial = {}
    time = model.studies()[0].child("study.time")
    if time and (run := time.meta.get("initial_temperature_run")):
        from . import temperature_restart
        require(temperature_restart.supported(model), "initial-temperature-unavailable")
        initial = dict(initial_temperature=temperature_restart.reference(
            db, run, digest(row["artifact"]), common["temperature_geometry"]))
    inst, profile = jobs.binding()
    solid = model.component.child("physics.solid")
    if solid and plastic_materials(solid):
        require(elmer.capabilities(inst)["j2_plasticity"], "plastic-umat-unavailable")
    return dict(**common, op="solve", study=cmd.study, profile=profile,
                policy="reuse pinned NPZ", mesh_run=cmd.mesh, mesh_artifact=digest(row["artifact"]), **initial)


def validate(mesh):
    require((mesh.sdim, mesh.order) in ((1, 1), (2, 1), (2, 2), (3, 1), (3, 2)) and np.isfinite(mesh.nodes).all()
            and mesh.nodes.shape == (len(mesh.nodes), 3) and 0 < len(mesh.nodes) <= 250000, "invalid-mesh")
    families = ({11: 10}, {9: 6}) if mesh.sdim == 3 else ({9: 6}, {8: 3})
    if mesh.sdim == 2 and mesh.order == 2 and {t for blocks in mesh.bulk.values() for t, _ in blocks} == {10}:
        families = ({10: 9}, {8: 3})
    if mesh.order == 1:
        families = {1: ({1: 2}, {15: 1}), 2: ({2: 3}, {1: 2}), 3: ({4: 4}, {2: 3})}[mesh.sdim]
    if mesh.sdim == 3 and mesh.order == 1 and {t for blocks in mesh.bulk.values() for t, _ in blocks} == {5}:
        families = ({5: 8}, {3: 4})
    if mesh.sdim == 2 and mesh.order == 1 and {t for blocks in mesh.bulk.values() for t, _ in blocks} == {3}:
        families = ({3: 4}, {1: 2})
    if mesh.sdim == 2 and mesh.stats.get("boundary_layers"):
        quad = 10 if mesh.order == 2 else 3
        require(any(t == quad for blocks in mesh.bulk.values() for t, _ in blocks), "missing-layer-elements")
        families[0].update({quad: 9 if mesh.order == 2 else 4})
    for (groups, level), family in zip(((mesh.bulk, "domain"), (mesh.bnd, "boundary")), families, strict=True):
        require(set(groups) == set(mesh.geometry.numbers[level]), "missing-group")
        for blocks in groups.values():
            require(blocks and len(blocks) == len({t for t, _ in blocks}) and set(t for t, _ in blocks) <= family.keys(),
                    "element-family")
            for typ, conn in blocks:
                require(conn.ndim == 2 and conn.shape[1] == family[typ] and len(conn)
                        and np.issubdtype(conn.dtype, np.integer) and 0 <= conn.min() and conn.max() < len(mesh.nodes)
                        and (np.diff(np.sort(conn, axis=1), axis=1) > 0).all(), "invalid-connectivity")
    if mesh.sdim == 1:
        require(mesh.bulk and mesh.scale > 0 and all(blocks[0][1].size == 1 for blocks in mesh.bnd.values()),
                "beam-mesh-topology")
        by_domain = {domain: blocks[0][1] for domain, blocks in mesh.bulk.items()}
        segments = np.concatenate(list(by_domain.values()))
        boundary_nodes = {boundary: blocks[0][1].item() for boundary, blocks in mesh.bnd.items()}
        attached = mesh.geometry.adj_up["boundary"]
        endpoint_nodes = [node for boundary, node in boundary_nodes.items() if len(attached[boundary]) == 1]
        require(len(endpoint_nodes) == 2 and len(set(boundary_nodes.values())) == len(boundary_nodes),
                "beam-mesh-topology")
        degrees = np.bincount(segments.ravel(), minlength=len(mesh.nodes))
        require(all(degrees[node] == len(attached[boundary])
                    and all(node in by_domain[domain] for domain in attached[boundary])
                    for boundary, node in boundary_nodes.items()), "beam-mesh-topology")
        lengths = np.linalg.norm(mesh.nodes[segments[:, 1]] - mesh.nodes[segments[:, 0]], axis=1)
        chord = np.linalg.norm(mesh.nodes[endpoint_nodes[1]] - mesh.nodes[endpoint_nodes[0]])
        require(len(segments) == len(mesh.nodes)-1 and set(np.flatnonzero(degrees == 1)) == set(endpoint_nodes)
                and np.isin(degrees, [1, 2]).all() and (lengths > 0).all()
                and np.isclose(lengths.sum(), chord, rtol=1e-10, atol=0), "beam-mesh-topology")
        return []
    worst = []
    for region, blocks in mesh.bulk.items():
        quality = mesh.quality.get(region)
        require(quality is not None and quality.shape == (sum(len(cells) for _, cells in blocks),) and np.isfinite(quality).all()
                and quality.min() > 0, "invalid-quality")
        offset = 0
        for _, cells in blocks:
            segment = quality[offset:offset+len(cells)]
            for i in np.argsort(segment)[:5]:
                worst.append(dict(region=region, cell=offset+int(i), quality=float(segment[i]), nodes=cells[i].tolist()))
            offset += len(cells)
    return sorted(worst, key=lambda v: v["quality"])[:5]


def build(root, model, state, intent, *, remesh=False, fds=()):
    import gmsh
    from . import cad
    from .cad_worker import entity
    scope = state["science"]
    require(scope["kernel"] == gmsh.__version__, "kernel-changed")
    require(all(intent[k] == v for k, v in inputs(model, state).items()), "input-mismatch")
    imported = science.has_import(model)
    require(imported == bool(intent.get("isolated_import")), "input-mismatch")
    if imported:
        require(not remesh and science.imported_elmer_study(model, scope), "import-meshing-requires-supported-study")
    if intent["op"] == "mesh" or remesh:
        mesh = cad.tetrahedral_mesh(root, state, model, fds, order=2) if imported else meshing.build_mesh(model)
    else:
        require(not science.issues(state, model), "incomplete-model")
        with transaction(root, False) as db:
            row = mesh_row(db, intent["mesh_run"], intent["mesh_key"])
            require(digest(row["artifact"]) == intent["mesh_artifact"], "artifact-mismatch")
            topo = Topology(io.BytesIO(row["artifact"]))
            if imported:
                require(decode(row["intent"]).get("isolated_import") is True, "mesh-import-provenance")
                cad.assets(db, state)
        geo = cad.reviewed_geometry(scope, topo) if imported else geometry.build_geometry(model, display=False)
        require(geo.scale == topo.scale and geo.unit == topo.unit, "mesh-units")
        mesh = meshing.MeshResult(topo.sdim, topo.unit, topo.scale, topo.nodes, topo.bulk, topo.bnd, topo.quality,
                                  topo.point_nodes, geometry=geo, order=topo.order)
        mesh.stats = decode(row["result"])["stats"]
    geo = mesh.geometry
    if imported:
        unit = model.component.child("geometry").get("unit")
        require(mesh.unit == unit and mesh.scale == units.unit_info(unit)[0], "mesh-units")
    else:
        groups = {level: [entity(geo, state["ids"], level, i) for i in geo.numbers[level]]
                  for level in scope["entities"]}
        require(digest(groups) == intent["topology"], "stale-topology")
        if pairs := science.assembly_pairs(scope):
            require(geo.pair_clearance_m == scope.get("mechanical_clearance_m", {}) and
                    science.qualified_assembly_pairs(geo.pairs, groups, geo.sdim, geo.scale, geo.pair_clearance_m) == pairs,
                    "stale-topology")
    require(mesh.order == (1 if science.linear_mesh(model.component) else 2), "element-order")
    validate(mesh)
    monitored_nodes = set()
    for monitor in intent.get("output_schedule", {}).get("heat_monitors", []):
        require(set(monitor["boundaries"]) <= mesh.bnd.keys(), "heat-monitor-selection")
        ids = {node for face in monitor["boundaries"] for _, conn in mesh.bnd[face] for node in conn.ravel()}
        require(ids and monitored_nodes.isdisjoint(ids), "heat-monitor-shared-nodes")
        monitored_nodes.update(ids)
    if mesh.sdim == 2:
        settings = model.component.child("mesh")
        mapped = settings.child("mesh.mapped")
        expected = {10 if mapped else 2 if mesh.order == 1 else 9}
        if model.component.get("sdim") == "2Dsurf":
            shell_kind = shell_surface_kind(model.component.child("geometry"))
            expected = {2} if shell_kind in SHELL_TRIANGULAR_SURFACES else {3}
        if (layers := settings.child("mesh.bl")) and layers.enabled:
            expected.add(3 if mesh.order == 1 else 10)
        require({t for blocks in mesh.bulk.values() for t, _ in blocks} == expected, "element-family")
        if mapped:
            require(sum(len(c) for blocks in mesh.bulk.values() for _, c in blocks)
                    == science.mapped_counts(model.component, scope), "mapped-count-mismatch")
    if meshing.structured_contact_mesh(model.component):
        require({t for blocks in mesh.bulk.values() for t, _ in blocks} == {5}, "element-family")
    if model.component.get("sdim") == "2Daxi":
        require(mesh.nodes[:, 0].min() >= -32*np.spacing(np.abs(mesh.nodes).max()), "negative-radius")
    require(digest(model.to_dict()) == digest(state["model"]), "input-mismatch")
    return mesh


def record(mesh, folder, intent):
    result, blob = evidence.mesh_record(mesh, folder)
    result["asset"] = MeshTopology(version=1, component=intent["component"], inventory=intent["topology"],
                                   native=digest(blob), frame="Cartesian", regions=sorted(mesh.bulk),
                                   unit=mesh.unit, family=result["mesh"]["family"], order=mesh.order,
                                   nodes=len(mesh.nodes), elements=mesh.stats["elements"]).model_dump(exclude_none=True)
    worst = validate(mesh)
    result.update(stats=dict(mesh.stats), worst=worst, index_base=0)
    if mesh.sdim == 1:
        (_, segments), = next(iter(mesh.bulk.values()))
        lengths = np.linalg.norm(mesh.nodes[segments[:, 1]] - mesh.nodes[segments[:, 0]], axis=1)*mesh.scale
        result["stats"].update(min_segment_m=float(lengths.min()), max_segment_m=float(lengths.max()))
    else:
        result["quality"] = "Gmsh minSICN"
    return result, blob


def revolved_volume_weights(sol):
    from . import quadrature

    if not sol.meta.get("axi"):
        return None
    groups = [group for domain in sol.topo.bulk.values() for group in domain]
    integral = quadrature.nodal_weights(sol.topo.nodes*sol.scale, groups, True)
    if integral is not None and np.isfinite(integral[1]) and integral[1] > 0:
        return integral[0]/integral[1]


def heat_values(sol, values, volume_weights):
    if volume_weights is not None:
        mean = np.dot(values, volume_weights)
        method = "Revolved volume · native shape functions with 2πr weighting"
    else:
        mean = sol.topo.affine_tet10_mean(values)
        method = "affine P2 tetrahedra" if mean is not None else "VTK integration"
    if mean is None:
        revolved = bool(sol.meta.get("axi"))
        mean = sol._integrate_values(values, average=True, revolved=revolved)
        if sol.sdim == 2:
            method = "Revolved volume · 2πr weighting" if revolved else "Planar area · uniform depth"
    data = dict(minimum=float(values.min()), maximum=float(values.max()),
                nodal_mean=float(values.mean()), volume_mean=float(mean))
    require(np.isfinite(list(data.values())).all(), "invalid-values")
    return data, method


def heat_reaction(sol, faces, mask, frame):
    key, _, scale = thermal.reaction_measure(sol)
    return {"boundaries": faces, key: -scale*float(thermal.reaction_values(sol, mask, frame).sum())}


def verify_assembly_cells(sol):
    """Coincident nodes on opposing contact sides must keep their native domain IDs."""
    import pyvista as pv

    actual = pv.read(sol.frames[0].file)
    expected = sol.topo.bulk_grid()
    require("GeometryIds" in actual.cell_data, "assembly-result-connectivity")
    native_domain = actual.cell_data["GeometryIds"]
    bulk = np.isin(actual.celltypes, expected.celltypes)
    require(bulk.sum() == expected.n_cells and set(native_domain[bulk]) == set(expected.cell_data["dom"]),
            "assembly-result-connectivity")
    for domain, blocks in sol.topo.bulk.items():
        _, connectivity = blocks[0]
        cells = bulk & (native_domain == domain)
        starts = actual.offset[:-1][cells]
        width = connectivity.shape[1]
        require(len(starts) == len(connectivity) and np.all(np.diff(actual.offset)[cells] == width),
                "assembly-result-connectivity")
        observed = np.sort(actual.cell_connectivity[starts[:, None] + np.arange(width)], axis=1)
        wanted = np.sort(connectivity, axis=1)
        require(np.array_equal(observed[np.lexsort(observed.T)], wanted[np.lexsort(wanted.T)]),
                "assembly-result-connectivity")


def assembly_contact_means(sol, values, contacts):
    from . import quadrature

    revolved = bool(sol.meta.get("axi"))
    xyz = sol.topo.nodes*sol.scale if revolved else None

    def integrate(boundaries):
        if not revolved:
            return sol._integral(values, "boundary", boundaries)
        groups = [group for boundary in boundaries for group in sol.topo.bnd[boundary]]
        result = quadrature.integrate(xyz, groups, values, True)
        require(result is not None, "assembly-result-connectivity")
        return result

    for item in contacts:
        source_total, source_measure = integrate(item["source"])
        target_total, target_measure = integrate(item["destination"])
        require(np.isfinite([source_total, source_measure, target_total, target_measure]).all()
                and source_measure > 0 and np.isclose(source_measure, target_measure, rtol=1e-6, atol=0),
                "assembly-result-connectivity")
        yield item, source_total/source_measure, target_total/target_measure, source_measure


def thermal_contact_report(sol, values, contacts, model):
    revolved = bool(sol.meta.get("axi"))
    reports = []
    for item, from_K, to_K, measure in assembly_contact_means(sol, values, contacts):
        resistance = item["resistance_m2K_W"]
        require(np.isfinite(resistance) and resistance > 0, "assembly-result-connectivity")
        flux = float((from_K - to_K) / resistance)
        power = flux * measure
        require(np.isfinite([flux, power]).all(), "invalid-values")
        pair = model.by_tag(item["pair"])
        reports.append(dict(**item, label=pair.label if pair else item["pair"],
                            source_K=from_K, destination_K=to_K, heat_flux_W_m2=flux,
                            measure=measure, heat_rate=power, rate_unit="W" if revolved or sol.sdim == 3 else "W/m",
                            **({"revolved": True} if revolved else {})))
    return reports


def electrical_contact_report(sol, contacts, model, potential, frame=0):
    require(potential is not None and potential.shape == (len(sol.topo.nodes),) and np.isfinite(potential).all(),
            "invalid-values")
    from studio.core import contact_joule

    revolved = bool(sol.meta.get("axi"))
    reports = []
    for item, from_V, to_V, measure in assembly_contact_means(sol, potential, contacts):
        if "resistance_law" in item:
            require(sol.kind == "study.stationary" or sol.meta.get("contact_transient_feedback"),
                    "contact-resistance-temperature-study")
            distribution = contact_joule.profile(sol.topo, potential, item, revolved=revolved,
                                                  temperature=sol.arrays(frame)["temperature"])
            resistance_result = dict(distribution.resistance_result)
            current = resistance_result.pop("current_A" if revolved or sol.sdim == 3 else "current_A_per_m")
            resistance = resistance_result.pop("mean_ohm_m2")
            density = current/measure
            row = dict(pair=item["pair"], source=item["source"], destination=item["destination"],
                       resistance_ohm_m2=resistance, resistance_result=resistance_result)
        else:
            resistance = item["resistance_ohm_m2"]
            require(np.isfinite(resistance) and resistance > 0, "assembly-result-connectivity")
            density = (from_V-to_V)/resistance
            current = density*measure
            row = item
        require(np.isfinite([density, current]).all(), "invalid-values")
        pair = model.by_tag(item["pair"])
        reports.append(dict(**row, label=pair.label if pair else item["pair"],
                            source_V=from_V, destination_V=to_V, current_density_A_m2=density, current=current,
                            measure=measure, current_unit="A" if revolved or sol.sdim == 3 else "A/m",
                            **({"revolved": True} if revolved else {})))
    return reports


def dynamic_contact_heat(sol, contacts, model, frame, potential_record, temperature_record, clamp):
    """Integrate the native current-driven boundary load on each saved frame."""
    from studio.core import contact_joule
    from . import quadrature

    raw = sol.arrays(frame)
    current = raw.get("volume current")
    potential, temperature = raw["potential"], raw["temperature"]
    require(current is not None and current.shape == (len(temperature), 3) and np.isfinite(current).all(),
            "contact-joule-current-evidence")
    xyz = sol.topo.nodes*sol.scale
    pairs = []
    direct = []
    for contact in contacts:
        axis = contact["normal_axis"]
        reference = contact_joule.profile(sol.topo, potential, contact, temperature=temperature)
        share = contact["source_heat_fraction"]
        powers, field_sources = [], []
        for side, portion in (("source", share), ("destination", 1-share)):
            groups = [segment for boundary in contact[side] for segment in sol.topo.bnd[boundary]]
            nodes = np.unique(np.concatenate([cells.ravel() for _, cells in groups]))
            flux = np.zeros(len(xyz))
            local = temperature[nodes]
            if law := contact.get("resistance_law"):
                samples = np.asarray(law["samples"])
                require(local.min() >= samples[0, 0]-1e-8 and local.max() <= samples[-1, 0]+1e-8,
                        "contact-resistance-law-evidence")
                resistance = np.interp(local, *samples.T)
            else:
                resistance = contact["resistance_ohm_m2"]
            flux[nodes] = portion * resistance * current[nodes, axis]**2
            integrated = quadrature.integrate(xyz, groups, flux, False)
            require(integrated is not None and np.isfinite(integrated[0])
                    and np.isclose(integrated[0], portion*reference.power, rtol=.005, atol=1e-9),
                    "contact-joule-current-evidence")
            powers.append(integrated[0])
            field_sources.append(dict(side=side, boundaries=contact[side], weights=portion,
                                      checksum=contact_joule.potential_checksum(flux[nodes])))
            if clamp is not None and clamp[nodes].any():
                weights = quadrature.nodal_weights(xyz, groups, False, test_field=clamp)
                require(weights is not None and np.isfinite(weights[0]).all(), "contact-joule-balance")
                direct.append(float(weights[0] @ flux))
        pairs.append(dict(pair=contact["pair"], label=model.by_tag(contact["pair"]).label,
                          source=contact["source"], destination=contact["destination"], source_fraction=share,
                          source_power_W_per_m=powers[0], destination_power_W_per_m=powers[1],
                          power_W_per_m=math.fsum(powers), profile_sha256=digest(field_sources)))
    result = dict(pairs=pairs, revolved=False, native_current_feedback=True,
                  potential_sha256=potential_record["hash"], temperature_sha256=temperature_record["hash"],
                  volume_current_sha256=contact_joule.potential_checksum(current),
                  partition="equal" if all(row["source_fraction"] == .5 for row in pairs) else "prescribed",
                  total_W_per_m=math.fsum(row["power_W_per_m"] for row in pairs))
    if direct:
        result["contact_heat_at_prescribed_W_per_m"] = math.fsum(direct)
    return result


def boundary_impedances(model, step, inputs):
    from studio.core.acoustics import impedance_samples

    hz = step.meta["hz"]
    frames = [[] for _ in hz]
    for boundary in model.component.child("physics.acpr").children:
        if boundary.kind != "acpr.imp" or not boundary.enabled or not boundary.meta.get("assignment"):
            continue
        if table := boundary.meta.get("acoustic_impedance"):
            resistance, reactance = impedance_samples(table["samples_hz"], hz)
            provenance = table["citation"]
        else:
            facts = inputs[boundary.tag]
            resistance = [facts["Z"]["si"]] * len(hz)
            reactance = [facts.get("Zimag", {}).get("si", 0)] * len(hz)
            provenance = None
        for frame, real, imag in zip(frames, resistance, reactance, strict=True):
            frame.append(dict(tag=boundary.tag, label=boundary.label, boundaries=list(boundary.selection.entities),
                              resistance_Pa_s_m=float(real), reactance_Pa_s_m=float(imag), citation=provenance))
    return frames


def acoustic_sources(model, inputs):
    return [dict(tag=node.tag, label=node.label, domains=list(node.selection.entities),
                 source_real_per_s=inputs[node.tag]["source_real"]["si"],
                 source_imag_per_s=inputs[node.tag]["source_imag"]["si"])
            for node in model.component.child("physics.acpr").children
            if node.kind == "acpr.src" and node.enabled and node.meta.get("assignment")]


def validate_radiation(model, mesh, inputs):
    """Validate radiating boundaries on the actual solver mesh."""
    if surfaces := science.enclosure_nodes(model.component):
        thermal.validate_enclosure(mesh, surfaces)
    ph = model.component.child("physics.acpr") or model.component.child("physics.es")
    if not ph:
        return
    xyz = mesh.nodes * mesh.scale
    for wave in ph.children:
        if wave.kind not in ("acpr.swr", "es.infinity"):
            continue
        center = (np.zeros(3) if wave.kind == "es.infinity" else
                  np.array([inputs[wave.tag][key]["si"] for key in ("x0", "y0", "z0")]))
        triangles = np.vstack([mesh.bnd[b][0][1] for b in wave.selection.entities])
        distance = np.linalg.norm(xyz-center, axis=1)
        radii = distance[triangles[:, :3]]
        radius = radii.mean()
        require(radius > 0 and np.allclose(radii, radius, rtol=1e-6, atol=0)
                and distance.max() <= radius*(1+1e-6), "outer-sphere-required")
        edges = np.vstack([triangles[:, pair] for pair in ((0,1), (1,2), (2,0))])
        _, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
        require(np.all(counts == 2), "open-radiation-surface")
        for point in ph.children:
            if point.kind == "acpr.efc" and point.selection.entities == wave.selection.entities:
                location = [inputs[point.tag][key]["si"] for key in ("px", "py", "pz")]
                require(np.linalg.norm(location-center) > radius*(1+1e-6), "exterior-point-required")


def circuit_results(model, sol, frame=0):
    """Read each series loop from the same SaveScalars rows as field energy."""
    from studio.core.physics import _cir_source_name
    circuit = model.component.child("physics.cir")
    coil = model.component.child("physics.mf").child("mf.coil")
    source = circuit.child("cir.vsource") or circuit.child("cir.isource")
    data = sol.scalars()
    harmonic = sol.kind == "study.freq"

    def scalar(key):
        column = data.get("res: "+key.lower())
        require(column is not None and len(column) == len(sol.frames)
                and np.isfinite(column[frame]), "missing-circuit-result")
        return float(column[frame])

    if sol.kind == "study.time":
        require(np.isclose(scalar("time"), sol.frames[frame].value, rtol=1e-10, atol=0), "circuit-time-mismatch")
    entries = []
    for node in [source, coil, *(n for n in circuit.children if n.kind == "cir.resistor")]:
        stem = "component(1)" if node is coil else _cir_source_name(node)
        row = dict(tag=node.tag, label=node.label)
        for quantity, key in (("current_A", "i_"), ("voltage_V", "v_")):
            row[quantity] = scalar(key+stem+(" re" if harmonic else ""))
            if harmonic:
                row["imag_"+quantity] = scalar(key+stem+" im")
        if node is coil and sol.kind == "study.stationary":
            row["loss_W"] = scalar("p_dc_"+stem)
        entries.append(row)
    for prefix in (("", "imag_") if harmonic else ("",)):
        current, voltage = prefix+"current_A", prefix+"voltage_V"
        require(all(np.isclose(row[current], entries[0][current], rtol=1e-4, atol=1e-12)
                    for row in entries[1:]), "circuit-current-imbalance")
        require(np.isclose(sum(row[voltage] for row in entries[1:]), entries[0][voltage],
                           rtol=1e-4, atol=1e-12), "circuit-voltage-imbalance")
    return entries


def conversion_sample(sol, arrays, rate, weights, frame=None):
    first, second = [arrays[fields.SPECIES_FIELDS[name]] for name in ("c", "c2")]
    amounts = [float(np.dot(weights, values)) if weights is not None else sol._integrate_values(values)
               for _, values in (first, second)]
    require(np.isfinite(amounts).all(), "invalid-species-conversion")
    return dict(precursor=amounts[0], product=amounts[1], total=sum(amounts), rate=rate*amounts[0],
                precursor_sha256=first[0]["hash"], product_sha256=second[0]["hash"],
                **({"time_s": frame} if frame is not None else {}))


def measure(folder, model, mesh, intent, work, cancel=lambda: False):
    from studio.core import builder
    from studio.core.physics import maxwell_materials
    from . import plasticity
    route = formulations.route(model)
    path = Path(folder)
    interfaces = builder.physics_nodes(model)
    physics = [n.kind[8:] for n in interfaces]
    induction = set(physics) == science.INDUCTION_INTERFACES
    volume_weights = None
    extra = ({"initial_temperature": dict(intent["initial_temperature"], **intent.get("temperature_transfer", {}))}
             if "initial_temperature" in intent else {})
    timed = model.studies()[0].child("study.time")
    solid = model.component.child("physics.solid")
    maxwell = maxwell_materials(solid) if solid and timed else ()
    plastic = plastic_materials(solid) if solid and timed else ()
    modal = model.studies()[0].child("study.eigen")
    harmonic = model.studies()[0].child("study.freq")
    step = harmonic or modal or timed
    if timed:
        species = science.dissolved_species(model)
        for kind, channel in (("ht", "heat_schedules"), ("ec", "electrical_schedules"),
                              ("tds", "species_schedules"), ("solid", "load_schedules"),
                              ("beam", "load_schedules"), ("shell", "load_schedules"), ("acpr", "load_schedules")):
            schedules = []
            for interface in (n for n in interfaces if n.kind == "physics."+kind):
                inputs = intent["inputs"]
                laws = science.time_tables(interface, inputs)
                if kind == "acpr":
                    end = timed.meta["seconds"]*timed.meta["outputs"]
                    key = "injection_derivative"
                    for node in interface.children:
                        if node.enabled and node.kind == "acpr.pulse" and "si" in (law := inputs.get(node.tag, {}).get(key, {})):
                            laws.append((node, key, dict(unit=law["unit"], samples=[[0., law["si"]], [end, law["si"]]])))
                for node, key, law in laws:
                    report = dict(label=node.label, field=science.TIME_TABLE_FIELDS[node.kind, key],
                                  level=node.selection.level, entities=node.selection.entities,
                                  unit=law["unit"], samples=law["samples"])
                    if law.get("dependencies"):
                        report["table"] = law["dependencies"][0]
                    if kind == "tds" and (len(species) > 1 or interface.get("species", "c") != "c"):
                        report["species"] = interface.get("species", "c")
                    if "spatial_multiplier" in law:
                        report["spatial_multiplier"] = law["spatial_multiplier"]
                    schedules.append(dict(report, checksum=digest(report)))
            if schedules:
                extra[channel] = schedules
        if route == "pde":
            pde = model.component.child("physics.pde")
            tables = science.pde_time_tables(pde, intent["inputs"], mesh.bulk)
            schedules = [dict(label=node.label, field=science.TIME_TABLE_FIELDS[node.kind, key],
                              level=node.selection.level, entities=entities, table=law["dependencies"][0],
                              unit=law["unit"], samples=law["samples"])
                         for node, key, law, entities in tables]
            if schedules:
                extra["pde_schedules"] = [dict(report, checksum=digest(report)) for report in schedules]
    if route or timed or induction:
        from studio.core.results import Solution
        sol = Solution(str(path))
        meta = sol.meta
        if "ht" in physics:
            volume_weights = revolved_volume_weights(sol)
        params = model.parameters()
        if route == "cd" and not timed:
            for surface in model.component.child("physics.cd").children:
                if surface.kind == "cd.es" and surface.get("control") in ("current", "avg_current"):
                    key = "phis_"+surface.tag
                    potential = meta["params"].get(key)
                    require(key not in params and isinstance(potential, (int, float)) and np.isfinite(potential),
                            "missing-electrode-potential")
                    params[key] = potential
        moving = bool(timed and "motion" in timed.meta)
        require(sol.moving == moving, "frame-mismatch")
        if moving:
            require(not meta["remeshes"] and meta["solves"] == len(meta["motion_solves"])
                    and meta["integrator"] == timed.meta["motion"]["integrator"], "frame-mismatch")
            for index, solve in enumerate(meta["motion_solves"]):
                log = (path/f"step_{index}_solver.log").read_text(errors="replace")
                require(solve["returncode"] == 0 and evidence.convergence(solve, log)[0] == "converged",
                        "motion-convergence")
            extra["motion"] = dict(solves=meta["solves"], steps=meta["steps"], integrator=meta["integrator"])
        count = (len(harmonic.meta["hz"]) if harmonic else modal.get("neig") if modal
                 else timed.meta["outputs"] + int(moving) if timed else 1)
        require(meta["returncode"] == 0 and meta["status"] == "converged" and meta["convergence"]
                and meta["physics"] == [n.tag for n in interfaces] and sol.physics_kinds == tuple(physics)
                and meta["params"] == params
                and sol.kind == (step.kind if step else "study.stationary") and meta["comp"] == model.component.tag
                and meta["step_index"] == 0 and len(sol.frames) == count
                and np.array_equal(sol.topo.nodes, mesh.nodes), "evidence-mismatch")
        terminal = route == "es" and model.component.child("physics.es").child("es.terminal")
        names = ["temperature"] if not route else ("terminal_potential",) if terminal else formulations.ROUTES[route].fields
        shell_regions = {}
        if route == "shell" and shell_surface_kind(model.component.child("geometry")) in SHELL_PLANAR_SURFACES:
            names = ("shell_displacement", "shell_normal_displacement", "shell_director_change")
            if harmonic or timed or len(mesh.bulk) > 1 or any(
                    n.enabled and n.kind == "shell.local_section" for n in interfaces[0].children):
                deck = (path/"case.sif").read_text()
                sections = [dict(domain=domain, thickness_m=fields.material_constant(deck, "Shell Thickness", domain=domain))
                            for domain in sorted(mesh.bulk)]
                require(all(section["thickness_m"] is not None for section in sections), "shell-section-evidence")
                if not modal and (harmonic or timed or len(mesh.bulk) > 1):
                    shell_regions = shell.prepare_regions(sol, deck, fields.material_constant)
                if shell_regions and not (harmonic or timed):
                    regional = shell.region_resultants(sol, shell_regions)
                    for section in sections:
                        section.update(regional.get(section["domain"], {}))
                extra["shell_sections"] = sections
        if maxwell:
            if route == "solid":
                names = ("displacement",)
            extra["maxwell"] = [dict(domain=domain, viscosity_Pa_s=intent["inputs"][node.tag]["eta"]["si"])
                                for node in maxwell for domain in node.selection.entities]
        if plastic:
            require(meta.get("j2_plasticity"), "plastic-state-unavailable")
            if meta.get("axi"):
                names = ("displacement",)
            names = (*names, *plasticity.QUANTITIES)
        if route == "tds":
            names = tuple(fields.SPECIES_FIELDS[ph.get("species", "c")] for ph in science.dissolved_species(model))
        if timed and "ht" in physics:
            if "ec" in physics:
                names.append("potential")
            if "spf" in physics:
                names.extend(("pressure", "velocity"))
            if "solid" in physics:
                names.extend(("displacement",) if maxwell else formulations.ROUTES["solid"].fields)
        if route == "spf" and science.turbulent(model.component):
            names = (*names, "kinetic_energy", "dissipation_rate")
        if route == "cd" and "tds" in physics:
            names = (*formulations.ROUTES["tds"].fields, *names)
        if route == "tds" and "spf" in physics:
            names = (*names, *formulations.ROUTES["spf"].fields)
        if modal:
            from studio.core.results import has_uniform_acoustic_mode, mode_shape_problems
            buckling = modal.get("analysis") == "buckling"
            eigenvalues = meta.get("eigen", [])
            if raw_acoustic := meta.get("native_acoustic_eigen"):
                require((route, meta.get("acoustic_modes")) == ("acpr", "hard")
                        and len(raw_acoustic) == len(eigenvalues) and eigenvalues == [0., *raw_acoustic[1:]]
                        and np.isfinite(raw_acoustic[0]) and has_uniform_acoustic_mode(str(path)), "mode-mismatch")
                extra["acoustic_uniform_mode"] = dict(native_eigenvalue=raw_acoustic[0])
            nonzero_values = eigenvalues[1:] if raw_acoustic else eigenvalues
            require(meta["analysis"] == modal.get("analysis") and len(eigenvalues) == len(sol.frames)
                    and all(np.isfinite(v) and (v != 0 if buckling else v > 0) for v in nonzero_values)
                    and Path(sol.frames[0].file).stat().st_size <= 64 << 20, "mode-mismatch")
            facet_eigen = meta.get("native_eigen", ())
            if meta.get("facet_shell_buckling"):
                require(route == "shell" and buckling and [-value for value in facet_eigen] == eigenvalues,
                        "mode-mismatch")
            require(not mode_shape_problems(str(path), len(sol.frames), facet_eigen=facet_eigen), "empty-mode")
        if harmonic:
            require(len(meta["freqs"]) == count and np.allclose(meta["freqs"], harmonic.meta["hz"], rtol=1e-12, atol=0)
                    and sum(Path(f.file).stat().st_size for f in sol.frames) <= 128 << 20, "frame-mismatch")
        if timed:
            if plan := intent.get("output_schedule", {}).get("monitor"):
                from . import domain_monitor
                require(intent["output_schedule"] == science.output_schedule(model), "monitor-mismatch")
                history = domain_monitor.read(path, plan)
                revolved = plan.get("revolved")
                require(not revolved or volume_weights is not None, "monitor-mismatch")
                for index, row in enumerate(history[timed.get("substeps", 1)-1::timed.get("substeps", 1)]):
                    data = sol.arrays(index)[plan["field"]]
                    require(np.allclose((row[1], row[3]), (data.min(), data.max()), rtol=1e-8, atol=1e-12),
                            "monitor-mismatch")
                    if revolved:
                        require(np.isclose(row[2], np.dot(data, volume_weights), rtol=1e-8, atol=1e-12), "monitor-mismatch")
                extra["domain_history"] = history
            if monitors := intent.get("output_schedule", {}).get("heat_monitors"):
                from . import domain_monitor

                require(intent["output_schedule"] == science.output_schedule(model), "monitor-mismatch")
                steps = timed.get("substeps", 1)
                histories = []
                _, _, scale = thermal.reaction_measure(sol)
                for monitor in monitors:
                    mask = sol._node_mask("boundary", monitor["boundaries"])
                    require(mask is not None and mask.any(), "heat-monitor-selection")
                    history = domain_monitor.read_heat(path, monitor)
                    for index, (_, rate) in enumerate(history[steps-1::steps]):
                        native_power = -scale*float(thermal.reaction_values(sol, mask, index).sum())
                        require(np.isclose(native_power, rate, rtol=1e-8, atol=1e-10), "monitor-mismatch")
                    histories.append(dict(**monitor, samples=history, checksum=digest(history)))
                extra["heat_monitors"] = histories
            times = [timed.meta["seconds"]*(i+1-int(moving)) for i in range(count)]
            require(len(meta.get("times", [])) == len(times)
                    and np.allclose(meta["times"], times, rtol=1e-12, atol=0)
                    and sum(Path(f.file).stat().st_size for f in sol.frames) <= 128 << 20, "frame-mismatch")
    else:
        sol, values = evidence.temperature(folder, model, mesh, physics)
        meta = sol.meta
        names = ["temperature", "potential"] if "ec" in physics else ["temperature"]
        if "cd" in physics:
            names.extend((*formulations.ROUTES["cd"].fields, "electrolyte_heat"))
        if "spf" in physics:
            names.extend(("pressure", "velocity"))
        if "solid" in physics:
            names.extend(formulations.ROUTES["solid"].fields)
        volume_weights = revolved_volume_weights(sol)
        data, extra["volume_method"] = heat_values(sol, values, volume_weights)
    contacts = meta.get("thermal_contacts")
    electrical_contacts = meta.get("electrical_contacts")
    bulk_heat = None
    if mesh.geometry.pairs:
        verify_assembly_cells(sol)
        if contacts and not timed:
            extra["thermal_contacts"] = thermal_contact_report(sol, values, contacts, model)
        if electrical_contacts and not timed:
            extra["electrical_contacts"] = electrical_contact_report(
                sol, electrical_contacts, model, sol.arrays(0).get("potential"))
        if mechanical_contacts := meta.get("mechanical_contacts"):
            from . import structural_contact

            extra["mechanical_contacts"] = [structural_contact.report(sol, model, pair)
                                            for pair in mechanical_contacts]
    if induction:
        bulk_heat = thermal.bulk_heat_weights(sol)
    elif set(physics) == {"ec", "ht"}:
        from .quadrature import simplex_groups

        if mesh.geometry.pairs or extra.get("electrical_schedules") and all(map(simplex_groups, sol.topo.bulk.values())):
            bulk_heat = thermal.bulk_heat_weights(sol)
            if not timed:
                extra["bulk_joule_heat"] = thermal.bulk_joule_heat(sol, bulk_heat, 0)
    contact_heat = meta.get("contact_joule_heat")
    dynamic_contact = bool(meta.get("contact_transient_feedback"))
    contact_drive = meta.get("contact_joule_drive")
    terminal_samples = None
    independent_drive = bool(contact_drive and "tables" in contact_drive)
    mixed_programs = contact_drive.get("mixed_programs") if independent_drive else None
    contact_capacity = None
    if dynamic_contact:
        require(timed and electrical_contacts and bulk_heat is not None and not contact_heat
                and not contact_drive and not meta.get("axi") and sol.sdim == 2, "contact-joule-current-evidence")
        for contact in electrical_contacts:
            if law := contact.get("resistance_law"):
                authored = intent["inputs"][contact["pair"]]["electrical_resistance"]
                require(law == dict(table=authored["dependencies"][0], samples=authored["samples"]),
                        "contact-resistance-law-evidence")
    if contact_heat:
        from studio.core import contact_joule

        if contact_drive:
            predictor = path/"contact-potential.npy"
            shape = (2, len(mesh.nodes)) if independent_drive else (len(mesh.nodes),)
            require(timed and predictor.is_file() and predictor.stat().st_size <= 8*math.prod(shape)+512,
                    "contact-joule-predictor")
            contact_reference_potential = np.load(predictor, allow_pickle=False)
            require(contact_reference_potential.shape == shape
                    and contact_reference_potential.dtype == np.float64
                    and np.isfinite(contact_reference_potential).all()
                    and contact_joule.potential_checksum(contact_reference_potential) == meta["contact_potential_sha256"],
                    "contact-joule-predictor")
            schedule = np.asarray(contact_drive["samples"])
            require(schedule.ndim == 2 and schedule.shape[1] == (3 if independent_drive else 2) and len(schedule) >= 2
                    and np.isfinite(schedule).all() and (np.diff(schedule[:, 0]) > 0).all(),
                    "contact-joule-predictor")
            if independent_drive:
                drive_tables = contact_drive["tables"]
                require(len(drive_tables) == 2 and sol.sdim in (2, 3) and not meta.get("axi"), "contact-joule-predictor")
                scales = np.ones(2)
                if mixed_programs:
                    require([row["table"] for row in mixed_programs] == drive_tables
                            and {row["quantity"] for row in mixed_programs} == {"voltage_V", "current_density_A_m2"},
                            "contact-joule-predictor")
                    scales = np.array([row["scale"] for row in mixed_programs])
                    require(np.isfinite(scales).all() and np.all(scales > 0.)
                            and np.array_equal(scales, abs(schedule[:, 1:]).max(axis=0)), "contact-joule-predictor")
                matrix_by_pair = {}
            else:
                drive_quantity, drive_table = (("voltage_V", "voltage_table") if "reference_voltage_V" in contact_drive
                                              else ("current_density_A_m2", "current_density_table"))
                reference_drive = contact_drive["reference_"+drive_quantity]
                require(np.interp(contact_drive["reference_time_s"], *schedule.T) == reference_drive,
                        "contact-joule-predictor")
                if terminals := contact_drive.get("terminals"):
                    terminal_samples = np.asarray(contact_drive["terminal_samples"])
                    require(len(terminals) == 2 and drive_quantity == "voltage_V"
                            and terminal_samples.shape == (len(schedule), 3) and np.isfinite(terminal_samples).all()
                            and np.array_equal(terminal_samples[:, 0], schedule[:, 0])
                            and np.array_equal(terminal_samples[:, 1]-terminal_samples[:, 2], schedule[:, 1]),
                            "contact-joule-predictor")
                    reference_offset = np.interp(contact_drive["reference_time_s"], terminal_samples[:, 0], terminal_samples[:, 2])
        else:
            contact_reference_potential = sol.arrays(0).get("potential")
        require(contact_reference_potential is not None and bulk_heat is not None, "contact-joule-evidence")
        staged = {entry["pair"]: entry for entry in contact_heat}
        require(staged.keys() == {entry["pair"] for entry in electrical_contacts}, "contact-joule-evidence")
        revolved = bool(meta.get("axi"))
        spatial = sol.sdim == 3
        power_suffix = "W" if revolved or spatial else "W_per_m"
        power_key = "power_"+power_suffix
        power = []
        for contact in electrical_contacts:
            transferred = staged[contact["pair"]]
            if independent_drive:
                recover = contact_joule.independent_face_profile if spatial else contact_joule.independent_edge_profile
                distribution = recover(sol.topo, contact_reference_potential, contact)
                profile = distribution.record(normalized=bool(mixed_programs))
                matrix_by_pair[contact["pair"]] = distribution.power_matrix
            else:
                temperature = sol.arrays(0).get("temperature") if "resistance_law" in contact else None
                profile = contact_joule.profile(sol.topo, contact_reference_potential, contact, revolved=revolved,
                                               scheduled_edge=bool(contact_drive) and not (spatial or revolved),
                                               temperature=temperature).record()
            same_split = profile["source_fraction"] == transferred["source_fraction"]
            if independent_drive:
                matrix_key = "power_matrix_"+power_suffix+("" if mixed_programs else "_V2")
                arrays = (matrix_key, "jump_coefficients", "maximum_relative_trace_error")
                require(profile.keys() == transferred.keys()
                        and all(profile[key] == transferred[key] for key in profile.keys()-set(arrays))
                        and all(np.allclose(profile[key], transferred[key], rtol=1e-9, atol=1e-12) for key in arrays),
                        "contact-joule-evidence")
                face = dict(maximum_relative_trace_error=transferred["maximum_relative_trace_error"])
                if spatial:
                    face["area_m2"] = transferred["area_m2"]
            elif spatial:
                require(profile["tangent_axes"] == transferred["tangent_axes"]
                        and profile["origin_m"] == transferred["origin_m"]
                        and profile["spans_m"] == transferred["spans_m"] and same_split
                        and np.allclose(profile["jump_coefficients_V"], transferred["jump_coefficients_V"],
                                        rtol=1e-7, atol=1e-9)
                        and np.isclose(profile["power_W"], transferred["power_W"], rtol=1e-7, atol=1e-12)
                        and np.allclose(profile["flux_scale"], transferred["flux_scale"], rtol=1e-7, atol=1e-9),
                        "contact-joule-evidence")
                face = dict(area_m2=transferred["area_m2"], maximum_trace_error_V=transferred["maximum_trace_error_V"])
                if "resistance_law" in contact:
                    require(profile["resistance_samples"] == transferred["resistance_samples"]
                            and np.allclose(profile["temperature_coefficients_K"], transferred["temperature_coefficients_K"],
                                            rtol=1e-7, atol=1e-7)
                            and np.isclose(profile["maximum_relative_flux_error"],
                                           transferred["maximum_relative_flux_error"], rtol=1e-6, atol=1e-7),
                            "contact-resistance-law-evidence")
                    face["maximum_relative_flux_error"] = transferred["maximum_relative_flux_error"]
            else:
                require(profile["coordinates_m"] == transferred["coordinates_m"] and same_split
                        and np.allclose(profile["flux_density_W_m2"], transferred["flux_density_W_m2"], rtol=1e-7, atol=1e-7)
                        and ("jump_coefficients_V" in profile) == ("jump_coefficients_V" in transferred),
                        "contact-joule-evidence")
                face = {}
                if "jump_coefficients_V" in profile:
                    require(np.allclose(profile["jump_coefficients_V"], transferred["jump_coefficients_V"],
                                        rtol=1e-7, atol=1e-9)
                            and np.allclose(profile["flux_scale"], transferred["flux_scale"], rtol=1e-7, atol=1e-9)
                            and np.isclose(profile["maximum_trace_error_V"], transferred["maximum_trace_error_V"],
                                           rtol=1e-7, atol=1e-9)
                            and np.isclose(profile[power_key], transferred[power_key], rtol=1e-7, atol=1e-12),
                            "contact-joule-evidence")
                    face["maximum_trace_error_V"] = transferred["maximum_trace_error_V"]
            if "resistance_law" in contact:
                law = intent["inputs"][contact["pair"]]["electrical_resistance"]
                require(contact["resistance_law"] == dict(table=law["dependencies"][0], samples=law["samples"]),
                        "contact-resistance-law-evidence")
                recovered = profile["resistance_result"]
                applied = transferred["resistance_result"]
                require(recovered["table"] == applied["table"]
                        and all(np.allclose(recovered[key], applied[key], rtol=1e-7, atol=1e-10)
                                for key in recovered.keys()-{"table"}),
                        "contact-resistance-law-evidence")
            power.append(dict(pair=contact["pair"], label=model.by_tag(contact["pair"]).label,
                              source=contact["source"], destination=contact["destination"],
                              source_fraction=transferred["source_fraction"],
                              profile_sha256=digest(transferred), **face, **{power_key: transferred.get(power_key, 0.)}))
        partition = "equal" if all(row["source_fraction"] == .5 for row in power) else "prescribed"
        contact_report = dict(pairs=power, revolved=revolved,
                                           **({"spatial": True} if spatial else {}),
                                           potential_sha256=contact_joule.potential_checksum(contact_reference_potential),
                                           precursor_sha256=meta["contact_potential_sha256"],
                                           partition=partition, **{"total_"+power_suffix: sum(row[power_key] for row in power)})
        if feedback := meta.get("contact_conductivity_feedback"):
            history, tolerance = feedback["history"], feedback["potential_tolerance_V"]
            require(not timed and contact_drive is None and 2 <= len(history) <= 25
                    and [row["iteration"] for row in history] == list(range(len(history)))
                    and all(math.isfinite(row["power"]) and row["power"] >= 0 for row in history)
                    and tolerance == 1e-10 + 1e-10*float(np.ptp(contact_reference_potential))
                    and 0 <= history[-1]["maximum_potential_change_V"] <= tolerance
                    and history[-1]["potential_sha256"] == contact_report["potential_sha256"]
                    and history[-2]["potential_sha256"] == contact_report["precursor_sha256"]
                    and np.isclose(history[-1]["power"], contact_report["total_"+power_suffix], rtol=1e-7, atol=1e-10),
                    "contact-conductivity-feedback-evidence")
            contact_report["conductivity_feedback"] = dict(iterations=len(history),
                initial_contact_power=history[0]["power"], potential_tolerance_V=tolerance,
                maximum_potential_change_V=history[-1]["maximum_potential_change_V"])
            if any("resistance_law" in contact for contact in electrical_contacts):
                temperature = sol.arrays(0)["temperature"]
                bound = feedback["temperature_tolerance_K"]
                change = history[-1]["maximum_temperature_change_K"]
                require(bound == 1e-8 + 1e-10*float(np.ptp(temperature)) and 0 <= change <= bound
                        and history[-1]["temperature_sha256"] == digest(temperature.astype("<f8").tobytes()),
                        "contact-resistance-law-evidence")
                contact_report["conductivity_feedback"].update(maximum_temperature_change_K=change,
                    temperature_tolerance_K=bound, temperature_sha256=history[-1]["temperature_sha256"],
                    precursor_temperature_sha256=history[-2]["temperature_sha256"])
        extra["contact_joule_heat"] = contact_report
    if timed and (contact_heat or dynamic_contact):
        capacity_laws = {domain: law["samples"] for material in model.component.child("materials").children
                         if material.enabled and material.meta.get("assignment")
                         if (law := intent["inputs"].get(material.tag, {}).get("Cp", {})).get("variable") == "T"
                         for domain in material.selection.resolve(mesh.bulk)}
        contact_capacity = thermal.contact_heat_capacity((path/"case.sif").read_text(), bulk_heat, len(mesh.nodes),
                                                         capacity_laws)
        if contact_capacity is not None:
            reference_temperature = sol.evaluate("T", 0)
            energy_history = deque(maxlen=3)
            temperature_history = deque(maxlen=3)
            _, power_unit, _ = thermal.reaction_measure(sol)
            power_suffix = "W_per_m" if power_unit == "W/m" else "W"
            energy_unit = "J/m" if power_unit == "W/m" else "J"
            volume_sources = thermal.contact_volume_sources(model, intent["inputs"], bulk_heat)
            bdf = int(timed.get("bdf", "2"))
            substeps = int(timed.get("substeps", 1))
    reaction_scope = None
    enclosure = science.enclosure_nodes(model.component)
    if "ht" in physics:
        coupling = model.component.child("multiphysics")
        electrochemical = coupling and coupling.child("mp.ech")
        heated_stack = electrochemical and electrochemical.enabled and electrochemical.get("solid_heat")
        if enclosure and not timed:
            extra["radiation_enclosure"] = thermal.enclosure_summary(sol, enclosure, intent["inputs"])
        if (induction or enclosure or contacts or contact_heat or dynamic_contact or science.conjugate_heat(model.component)
                or heated_stack and bool(sol.meta.get("axi"))
                or ("ec" in physics or heated_stack) and sol.sdim == 3 and len(mesh.bulk) > 1):
            # Dirichlet reactions use the union of the prescribed faces.
            faces = sorted({entity for node in model.component.child("physics.ht").children
                            if node.enabled and node.kind == "ht.temperature" and node.meta.get("assignment")
                            for entity in node.selection.entities})
            if faces:
                mask = sol._node_mask("boundary", faces)
                require(mask is not None and mask.any(), "heat-reaction-missing")
                reaction_scope = faces, mask
                if not step:
                    extra["thermal_reaction"] = heat_reaction(sol, faces, mask, 0)
                    if contact_heat and not any(
                            node.enabled and node.meta.get("assignment") and node.kind in
                            ("ht.source", "ht.heatflux", "ht.radiation", "ht.enclosure")
                            for node in model.component.child("physics.ht").children):
                        summary = extra["contact_joule_heat"]
                        outward_key = "outward_"+power_suffix
                        outward = extra["thermal_reaction"][outward_key]
                        total = summary["total_"+power_suffix] + extra["bulk_joule_heat"]["generated"]
                        direct = thermal.contact_heat_at_prescribed_boundaries(sol, contact_heat, mask)
                        if direct:
                            outward += direct
                            summary["contact_heat_at_prescribed_"+power_suffix] = direct
                        require(np.isclose(outward, total, rtol=1e-3, atol=1e-7), "contact-joule-balance")
                        summary.update({outward_key: outward, "residual_"+power_suffix: total-outward,
                                        "reaction_boundaries": faces})
        laws = []
        conjugate = science.conjugate_heat(model.component)
        fluid = set(conjugate.selection.entities) if conjugate else set(mesh.bulk)
        temperatures = {}
        for material in model.component.child("materials").children:
            if not material.enabled or not material.meta.get("assignment"):
                continue
            definitions = [(key, body) for key, body in intent["inputs"].get(material.tag, {}).items()
                           if key in science.TEMPERATURE_LAWS and body.get("variable") == "T"
                           and (key != "E" or "solid" in physics)]
            regions = set(material.selection.resolve(mesh.bulk))
            for key, definition in definitions:
                domains = frozenset(regions & fluid if key == "mu" else regions)
                if not domains:
                    continue
                if domains not in temperatures:
                    ids = np.unique(np.concatenate([conn.ravel() for d in domains for _, conn in mesh.bulk[d]]))
                    interval = [float("inf"), -float("inf")]
                    for i in range(len(sol.frames)):
                        temperature = sol.evaluate("T", i)[ids]
                        interval = [min(interval[0], float(temperature.min())), max(interval[1], float(temperature.max()))]
                    temperatures[domains] = interval
                interval = temperatures[domains]
                low, high = definition["interval_K"]
                tolerance = 1e-8*(high-low)
                require(low-tolerance <= interval[0] <= interval[1] <= high+tolerance,
                        science.TEMPERATURE_LAWS[key][1]+"-outside-table", material=material.label, interval_K=interval,
                        valid_interval_K=[low, high])
                record = dict(material=material.label, property=key, interval_K=interval, valid_interval_K=[low, high])
                if key == "E":
                    samples = np.asarray(definition["samples"])
                    knots = samples[(samples[:, 0] > interval[0]) & (samples[:, 0] < interval[1]), 0]
                    evaluated = np.interp([*interval, *knots], *samples.T)
                    record["value_interval_Pa"] = [float(evaluated.min()), float(evaluated.max())]
                laws.append(record)
        if laws:
            extra["thermal_laws"] = laws
            # Keep conductivity evidence available to existing clients.
            conductivity = [{k: v for k, v in law.items() if k != "property"} for law in laws if law["property"] == "k"]
            if conductivity:
                extra["conductivity"] = conductivity
    if contact_capacity is not None:
        prescribed_nodes = reaction_scope[1] if reaction_scope else None
        boundary_conditions = thermal.contact_boundary_conditions(model, intent["inputs"], sol, prescribed_nodes)
    if (reference := meta.get("pressure_reference_m")) is not None:
        extra["pressure_reference_m"] = reference
    if "cd" in physics and (metal := model.component.child("physics.cd").child("cd.electrode")):
        domains = set(sol.topo.bulk)
        solid = set(metal.selection.entities)
        active = meta.get("var_domains", {})
        require(len(domains) == 2 and len(solid) == 1 and solid < domains
                and active.get("phis") == sorted(solid) and active.get("phil") == sorted(domains-solid),
                "field-mismatch")
        names = (*names, "phis", *fields.ELECTRODE_CURRENTS)
    require(bool(meta.get("axi")) == (model.component.get("sdim") == "2Daxi"), "coordinate-system-mismatch")
    section_basis = meridian.boundary_weights(sol) if timed and "spf" in physics else None
    if section_basis:
        section_labels = meridian.boundary_labels(model.component.child("physics.spf"))
        deck = (path/"case.sif").read_text()
        fluid_domain = meridian.fluid_domain(sol)
        section_density = fields.material_constant(deck, "Density", domain=fluid_domain)
        section_capacity = fields.material_constant(deck, "Heat Capacity", domain=fluid_domain) if "ht" in physics else None
    from studio.core.physics import tds_conversions

    conversions = [reaction for ph in science.dissolved_species(model) for reaction in tds_conversions(ph)]
    conversion, conversion_weights = None, None
    if conversions:
        from .quadrature import nodal_weights

        reaction, = conversions
        rate = intent["inputs"][reaction.tag]["k"]["si"]
        domain_id, = reaction.selection.entities
        require(set(sol.topo.bulk) == {domain_id}, "invalid-species-conversion")
        revolved = sol.sdim == 2 and bool(sol.meta.get("axi"))
        basis = nodal_weights(sol.topo.nodes*sol.scale, sol.topo.bulk[domain_id], revolved)
        if basis is not None:
            conversion_weights, measure = basis
            require(np.isfinite(measure) and measure > 0, "invalid-species-conversion")
        require(not revolved or basis is not None, "invalid-species-conversion")
        conversion = dict(domain=domain_id, rate_s_inv=rate, samples=[],
                          amount_unit="mol/m" if sol.sdim == 2 and not revolved else "mol")
        if revolved:
            conversion["revolved"] = True
        extra["species_conversion"] = conversion
    pde_diffusion = None
    if route == "pde":
        from . import pde_results

        pde_diffusion = pde_results.prepare(sol, model, intent)
    quantity = evidence.FIELD
    if step:
        if modal:
            names = {"acpr": ("acoustic_mode",), "plate": ("plate_mode",), "beam": tuple(fields.BEAM_MODES),
                     "shell": tuple(fields.SHELL_MODES)}.get(route, ("mode_shape",))
            if route == "shell" and sol.meta.get("facet_shell_surface") != "geom.shellCylinder":
                names = tuple(name for name in names if name != "shell_radial_mode")
        elif harmonic and route == "solid":
            names = ("displacement_phasor",)
        elif harmonic and route == "beam":
            names = tuple(fields.BEAM_PHASORS)
        elif harmonic and route == "shell":
            names = tuple(fields.SHELL_PHASORS)
        if harmonic and (route == "mf" or induction):
            names = ("az_phasor", "eddy_loss", "temperature") if induction else ("az_phasor", "eddy_loss")
        if route == "spf":
            names = ("pressure", "velocity")
        if route == "acpr" and timed:
            names = ("transient_acoustic_pressure",)
            initial = interfaces[0].child("acpr.start")
            resistances = meta.get("acoustic_resistances", [])
            if (initial and initial.enabled) or resistances:
                names = (*names, "acoustic_pressure_rate")
            if resistances:
                extra["transient_acoustic_impedance"] = resistances
            if initial and initial.enabled:
                extra["acoustic_initial_state"] = dict(pressure=initial.get("initial_pressure"),
                                                       pressure_rate=initial.get("initial_pressure_rate"))
            deck = (path/"case.sif").read_text()
            diffusivity = {region: value for material in model.component.child("materials").children
                           if material.enabled and material.meta.get("assignment")
                           if (value := intent["inputs"].get(material.tag, {}).get("sound_diffusivity", {}).get("si", 0)) > 0
                           for region in material.selection.resolve(mesh.bulk)}
            if diffusivity:
                require(all(fields.material_constant(deck, "Sound Damping", domain=region) == value
                            for region, value in diffusivity.items()), "acoustic-diffusivity-evidence")
                extra["acoustic_diffusivity"] = [dict(domain=region, diffusivity_m2_s=value)
                                               for region, value in sorted(diffusivity.items())]
        primary = names[0]
        field_name = {"az_phasor": "az_amplitude", "acoustic_phasor": "pressure_amplitude", "mode_shape": "mode_norm", "beam_mode": "beam_mode_norm", "shell_mode": "shell_mode_norm", "displacement": "displacement_norm",
                      "displacement_phasor": "displacement_amplitude", "beam_displacement_phasor": "beam_displacement_amplitude",
                      "shell_displacement_phasor": "shell_displacement_amplitude", "beam_displacement": "beam_displacement_norm",
                      "shell_displacement": "shell_displacement_norm",
                      "temperature": "T"}.get(primary, primary)
        selected = len(sol.frames)-1 if timed else 0
        extra["series"] = []
        observers = []
        impedances = None
        acoustic_sides = None
        if route == "acpr" and harmonic:
            from . import acoustic_power
            from studio.core.acoustics import efc_operators
            operators = efc_operators(model, sol, mesh.geometry)
            impedances = boundary_impedances(model, harmonic, intent["inputs"])
            acoustic_sides = acoustic_power.prepare(sol, (path/"case.sif").read_text(),
                                                   acoustic_sources(model, intent["inputs"]))
            from studio.core.physics import INCIDENT_DIRS
            waves = [w for w in model.component.child("physics.acpr").children
                     if w.kind == "acpr.swr" and w.enabled and w.get("incident") == "plane"]
            if waves:
                wave, = waves
                speed = fields.material_constant((path/"case.sif").read_text(), "Sound Speed")
                require(speed, "single-acoustic-speed-required")
                incident = dict(amplitude_Pa=intent["inputs"][wave.tag]["p0"]["si"], speed_m_s=speed,
                                direction=wave.get("dir"))
                for operator in operators.values():
                    require(operator.incident == [(incident["amplitude_Pa"], INCIDENT_DIRS[wave.get("dir")])]
                            and np.isclose(operator.c, speed, rtol=1e-12, atol=0), "incident-field-mismatch")
                (path/"incident.json").write_text(encode(incident), encoding="utf-8")
                sol.incident_wave = incident
                names = (*names, *fields.SCATTERING)
            for point in model.component.child("physics.acpr").children:
                if point.kind == "acpr.efc":
                    require(point.tag in operators, "missing-exterior-field")
                    observers.append((point, [intent["inputs"][point.tag][k]["si"] for k in ("px", "py", "pz")]))
        if moving and route == "cd":
            from studio.core.study_runner import CurrentControl
            control = CurrentControl(model, model.component, timed, {}, allow_deforming=True)
            require(len(meta["frame_params"]) == count, "frame-mismatch")
            from studio.core.nodes import bind_results
            bind_results(model, sol, mesh.geometry)
        mode_extent = np.linalg.norm(np.ptp(sol.topo.nodes, axis=0))*sol.scale if route in ("beam", "shell") and modal else None
        for i in range(len(sol.frames)):
            arrays = {k: fields.field_record(sol, k, intent["component"], i, with_array=True) for k in names}
            if conversion:
                conversion["samples"].append(conversion_sample(sol, arrays, conversion["rate_s_inv"],
                                                                conversion_weights, sol.frames[i].value))
            record, array = arrays[primary]
            scalar = np.hypot.reduce(array, axis=1) if record["components"] else array
            entry = dict(fields=[r for r, _ in arrays.values()], values=None,
                         field_hash=digest(scalar.astype("<f8").tobytes()),
                         statistics={k: fields.summary(v, r, fields.field_nodes(sol, r)) for k, (r, v) in arrays.items()})
            if shell_regions:
                regional = shell.region_resultants(sol, shell_regions, i)
                require(regional.keys() == shell_regions.keys(), "shell-resultant-evidence")
                entry["shell_sections"] = [dict(section, **regional[section["domain"]]) for section in sections]
            if mode_extent is not None:
                rotation = np.hypot.reduce(arrays[names[1]][1], axis=1).max()
                require(max(scalar.max(), mode_extent*rotation) > 0, "empty-mode")
                if scalar.max() < 1e-8*mode_extent*rotation:
                    entry[route+"_translation_negligible"] = True
            if pde_diffusion and (balance := pde_results.frame_balance(sol, record, array, pde_diffusion)):
                entry["pde_diffusion"] = balance
            if intent.get("sweep") and primary == "displacement_phasor":
                from .harmonic import cycle_norm

                peak, _ = cycle_norm(array[:, :3], array[:, 3:])
                entry["harmonic_displacement"] = {
                    **{axis+" amplitude · Nodal maximum": float(amplitude.max())
                       for axis, amplitude in zip("xyz", np.hypot(array[:, :3], array[:, 3:]).T, strict=True)},
                    "Cycle peak vector norm · Nodal maximum": float(peak.max()),
                }
            if intent.get("sweep") and primary == "acoustic_phasor":
                minimum, maximum = float(scalar.min()), float(scalar.max())
                entry["harmonic_pressure"] = {
                    "Amplitude · Nodal maximum": maximum,
                    "Amplitude · Nodal minimum": minimum,
                    "RMS · Nodal maximum": maximum / np.sqrt(2),
                    "RMS · Nodal minimum": minimum / np.sqrt(2),
                }
            if reaction_scope and (timed or induction):
                entry["thermal_reaction"] = heat_reaction(sol, *reaction_scope, i)
            if enclosure:
                entry["radiation_enclosure"] = thermal.enclosure_summary(sol, enclosure, intent["inputs"], i)
            if contacts:
                entry["thermal_contacts"] = thermal_contact_report(sol, scalar, contacts, model)
            if electrical_contacts and timed:
                entry["electrical_contacts"] = electrical_contact_report(
                    sol, electrical_contacts, model, arrays["potential"][1], i)
            if bulk_heat is not None:
                entry["bulk_joule_heat"] = thermal.bulk_joule_heat(sol, bulk_heat, i)
                if dynamic_contact:
                    entry["contact_joule_heat"] = dynamic_contact_heat(
                        sol, electrical_contacts, model, i, arrays["potential"][0], arrays["temperature"][0],
                        reaction_scope[1] if reaction_scope else None)
                elif contact_heat:
                    potential_record, potential = arrays["potential"]
                    expected = contact_reference_potential
                    report = contact_report
                    if independent_drive:
                        values = np.array([np.interp(times[i], schedule[:, 0], column) for column in schedule[:, 1:].T])
                        coefficients = values/scales
                        expected = coefficients @ contact_reference_potential
                        pairs = [dict(pair, **{power_key: max(0., float(coefficients @ matrix_by_pair[pair["pair"]] @ coefficients))})
                                 for pair in report["pairs"]]
                        programs = ({"drive_programs": [dict(table=row["table"], quantity=row["quantity"], value=float(value))
                                                        for row, value in zip(mixed_programs, values, strict=True)]}
                                    if mixed_programs else {"voltage_programs": [
                                        dict(table=name, voltage_V=float(value)) for name, value in zip(drive_tables, values, strict=True)]})
                        report = dict(report, pairs=pairs, **programs,
                                      **{"total_"+power_suffix: math.fsum(row[power_key] for row in pairs)})
                    elif contact_drive:
                        drive_value = float(np.interp(times[i], *schedule.T))
                        ratio = drive_value/reference_drive if reference_drive else 0.
                        expected = contact_reference_potential*ratio
                        if terminal_samples is not None:
                            voltages = [float(np.interp(times[i], terminal_samples[:, 0], law))
                                        for law in terminal_samples[:, 1:].T]
                            expected = (contact_reference_potential-reference_offset)*ratio + voltages[1]
                            drive_source = dict(voltage_terminals=[
                                dict(tag=row["tag"], label=row["label"], table=row.get("table"), voltage_V=value)
                                for row, value in zip(terminals, voltages, strict=True)])
                        else:
                            drive_source = {drive_table: contact_drive["table"]}
                        scaled_pairs = [dict(pair, **{power_key: pair[power_key]*ratio**2}) for pair in report["pairs"]]
                        report = dict(report, pairs=scaled_pairs, **{
                            drive_quantity: drive_value, **drive_source,
                            "reference_"+drive_quantity: reference_drive,
                            "total_"+power_suffix: sum(row[power_key] for row in scaled_pairs)})
                    require(np.allclose(potential, expected, rtol=1e-7, atol=1e-9),
                            "contact-joule-time-drive")
                    entry["contact_joule_heat"] = dict(report, potential_sha256=potential_record["hash"])
                if contact_capacity is not None:
                    report = entry["contact_joule_heat"]
                    temperature_record, temperature = arrays["temperature"]
                    tabulated = bool(contact_capacity[1])
                    if tabulated:
                        temperature_history.append(temperature)
                        derivative = thermal.archived_bdf_rate(temperature_history, timed.meta["seconds"], bdf, substeps)
                        stored, rate = thermal.contact_heat_storage(
                            sol, contact_capacity, reference_temperature, temperature, derivative)
                    else:
                        stored = float(contact_capacity[0] @ (temperature-reference_temperature))
                        require(np.isfinite(stored), "field-mismatch")
                    energy_history.append(stored)
                    enthalpy_rate = thermal.archived_bdf_rate(energy_history, timed.meta["seconds"], bdf, substeps)
                    if not tabulated:
                        rate = enthalpy_rate
                    energy = dict(stored=stored, energy_unit=energy_unit, power_unit=power_unit,
                                  reference_time_s=times[0], bdf=bdf, substeps=substeps,
                                  temperature_sha256=temperature_record["hash"], storage_rate=rate)
                    if tabulated:
                        energy.update(storage_method="tabulated_heat_capacity", enthalpy_rate=enthalpy_rate)
                    if rate is not None and volume_sources is not None and boundary_conditions is not None:
                        bulk_reaction = entry.get("thermal_reaction", {}).get("outward_"+power_suffix, 0.)
                        volume_power = math.fsum(measure*thermal.prescribed_heat_value(law, times[i])
                                                 for measure, law in volume_sources)
                        inward, convective, radiative, shared = thermal.contact_surface_heat(
                            sol, boundary_conditions, prescribed_nodes, temperature, times[i])
                        # Native loads use the bulk equations. At prescribed-temperature nodes subtract
                        # the contribution of adjacent flux faces assembled with the same test functions.
                        temperature_outward = bulk_reaction-shared+report.get("contact_heat_at_prescribed_"+power_suffix, 0.)
                        outward = temperature_outward+convective+radiative-inward
                        bulk = entry["bulk_joule_heat"]["generated"]
                        joint = report["total_"+power_suffix]
                        balance = dict(outward=outward, bulk_joule=bulk, contact_joule=joint,
                                       volumetric=volume_power, residual=bulk+joint+volume_power-outward-rate)
                        if any(boundary_conditions):
                            balance.update(temperature_outward=temperature_outward,
                                           prescribed_inward=inward, convective_outward=convective,
                                           shared_surface_outward=shared)
                        if boundary_conditions[1]:
                            balance["radiative_outward"] = radiative
                        energy["balance"] = balance
                    entry["contact_thermal_energy"] = energy
                if induction:
                    report = entry["bulk_joule_heat"]
                    key, _, _ = thermal.reaction_measure(sol)
                    outward = entry["thermal_reaction"][key]
                    require(report["checksum"] == arrays["eddy_loss"][0]["hash"]
                            and np.isclose(outward, report["generated"], rtol=1e-5, atol=1e-8),
                            "induction-heat-balance")
                    report.update(outward=outward, residual=report["generated"] - outward,
                                  reaction_boundaries=reaction_scope[0])
                    if meta.get("induction_feedback"):
                        report["feedback"] = True
                    entry["values"], entry["volume_method"] = heat_values(sol, arrays["temperature"][1],
                                                                         volume_weights)
            if maxwell or plastic:
                from .traction import support_reactions

                reactions = support_reactions(sol, solid, i)
                require(reactions is not None, "support-reactions-unavailable")
                entry["support_reactions"] = reactions
            if plastic:
                entry["plastic_state"] = plasticity.report(sol, i)
            if section_basis and (ports := meridian.port_inputs(entry["fields"])):
                values = {name: arrays[name][1] for name in ports}
                flow = meridian.frame_balance(sol, section_basis, ports, values, section_density, section_labels,
                                              heat_capacity=section_capacity)
                if flow is not None:
                    entry["elmer_balance"] = flow
            if impedances and impedances[i]:
                entry["boundary_impedance"] = impedances[i]
            if acoustic_sides:
                balance = acoustic_power.balance(sol, i, array, acoustic_sides)
                if balance:
                    entry["acoustic_power"] = dict(balance, pressure={key: record[key] for key in ("name", "hash", "mesh")})
            if moving and route == "cd":
                entry["electrode_motion"] = []
                for surface in model.component.child("physics.cd").children:
                    if surface.kind != "cd.es":
                        continue
                    mask = sol.boundary_lumped(surface.selection.entities) > 0
                    distances = np.linalg.norm((sol.topo.nodes[mask]-mesh.nodes[mask])*mesh.scale, axis=1)
                    current = float(sol.evaluate(f"cd.{surface.tag}.Itot", i)[0])
                    integral = sol.integrate("cd.iloc", i, "boundary", surface.selection.entities)
                    require(distances.size and np.isfinite(distances).all() and np.isfinite(current)
                            and np.isclose(integral, current, rtol=1e-9, atol=1e-14), "field-mismatch")
                    entry["electrode_motion"].append(dict(label=surface.label, current_A_per_m=current,
                                                maximum_motion_m=float(distances.max())))
                    if len(surface.selection.entities) == 1:
                        # A profile needs a single edge that is a graph over its major axis.
                        from studio.core.electrochem import electrode_kpis
                        points = sol.topo.nodes[mask, :2]
                        axis = int(np.argmax(np.ptp(points, axis=0)))
                        edges = sol.topo.bnd[surface.selection.entities[0]]
                        projected = sol.topo.nodes[:, axis]
                        if all(np.all((projected[c[:, 0]]-projected[c[:, 2]]) *
                                      (projected[c[:, 1]]-projected[c[:, 2]]) < 0) for _, c in edges):
                            span = float(np.ptp(points[:, axis]))
                            length = sum(float(abs(projected[c[:, 0]]-projected[c[:, 1]]).sum()) for _, c in edges)
                            if span > 0 and np.isclose(length, span, rtol=1e-10, atol=0):
                                kpi = electrode_kpis(sol, surface.selection.entities, i, itot=current)
                                report = {key: kpi[key] for key in ("Ra", "Rq", "Rz", "i_avg", "i_min", "i_max")}
                                require(np.isfinite(list(report.values())).all(), "field-mismatch")
                                if kpi["i_avg"] > 1e-30:
                                    report["peak_to_mean"] = kpi["uniformity_ratio"]
                                entry["electrode_motion"][-1]["profile"] = report
                    if surface is control.node:
                        control.begin_step(times[i])
                        potential = meta["frame_params"][i].get(control.param)
                        require(isinstance(potential, (int, float)) and np.isfinite(potential), "missing-electrode-potential")
                        actual = control.observable(sol, i, current)
                        require(control.update(actual), "current-target-mismatch")
                        entry["electrode_motion"][-1].update(solved_V=potential, average_A_m2=actual,
                                                            target_A_m2=control.target)
            if primary == "temperature":
                entry["values"], entry["volume_method"] = heat_values(sol, scalar, volume_weights)
            for point, coords in observers:
                require(not cancel(), "cancelled")
                pressure = fields.exterior_pressure(operators[point.tag], i, [coords])[0]
                require(np.isfinite(pressure), "invalid-exterior-pressure")
                entry.setdefault("exterior", []).append(dict(tag=point.tag, label=point.label, point_m=coords, scattered=bool(operators[point.tag].incident),
                                                               pressure_Pa=[float(pressure.real), float(pressure.imag)]))
            if "cir" in physics:
                entry["circuit"] = circuit_results(model, sol, i)
                energy = sol.scalar("mf.W_mag", i)
                require(energy is not None and np.isfinite(energy) and energy >= 0, "magnetic-energy-unavailable")
                entry["energy_J_per_m"] = energy
            extra["series"].append(entry)
            if i == selected:
                quantity = dict(evidence.FIELD, field=field_name, unit=record["unit"])
                if moving:
                    quantity["configuration"] = "moving"
                values, descriptors, data = scalar, entry["fields"], entry["values"]
                extra["statistics"] = entry["statistics"]
                if "volume_method" in entry:
                    extra["volume_method"] = entry["volume_method"]
                for key in ("thermal_reaction", "thermal_contacts", "radiation_enclosure", "bulk_joule_heat",
                            "electrical_contacts", "contact_joule_heat", "contact_thermal_energy",
                            "support_reactions", "plastic_state", "shell_sections"):
                    if key in entry:
                        extra[key] = entry[key]
                if "boundary_impedance" in entry:
                    extra["boundary_impedance"] = entry["boundary_impedance"]
    else:
        arrays = {name: fields.field_record(sol, name, intent["component"], with_array=True) for name in names}
        descriptors = [record for record, _ in arrays.values()]
        if conversion:
            conversion["samples"].append(conversion_sample(sol, arrays, conversion["rate_s_inv"], conversion_weights))
        extra["statistics"] = {k: fields.summary(v, r, fields.field_nodes(sol, r)) for k, (r, v) in arrays.items()}
        if "solid" in physics:
            from . import rigid_stop
            from .traction import support_reactions

            solid = model.component.child("physics.solid")
            if solid.get("nlgeom"):
                extra["finite_material"] = solid.get("finite_material", "saint-venant-kirchhoff")
                if meta.get("load_continuation"):
                    extra["load_continuation"] = meta["load_continuation"]
            reactions = support_reactions(sol, solid)
            if reactions:
                extra["support_reactions"] = reactions
            stops = [node for node in solid.children if node.kind == "solid.stop" and node.enabled
                     and node.meta.get("assignment")]
            if stops:
                from studio.core.sif import flow_axis

                stop, = stops
                face, = stop.selection.entities
                geometry = mesh.geometry
                adjacent, = geometry.adj_up["boundary"][face]
                frame = flow_axis(geometry.bbox_of["boundary"][face], geometry.bbox_of["domain"][adjacent], mesh.sdim)
                require(frame is not None, "rigid-stop-evidence")
                extra["rigid_stop"] = rigid_stop.report(sol, face, *frame, intent["inputs"][stop.tag]["gap"]["si"])
    if route and not step:
        primary = names[0] if route != "spf" else "pressure"
        record, array = arrays[primary]
        values = np.linalg.norm(array, axis=1) if primary in ("displacement", "beam_displacement", "shell_displacement") else array
        if route == "beam":
            from . import beam

            extra["beam"] = beam.terminal_report(sol, model, intent, arrays)
        if pde_diffusion and (balance := pde_results.frame_balance(sol, record, values, pde_diffusion)):
            extra["pde_diffusion"] = balance
        field_name = primary + "_norm" if primary in ("displacement", "beam_displacement", "shell_displacement") else primary
        quantity = dict(evidence.FIELD, field=field_name,
                        unit=record["unit"], selection=fields.selection(record))
        data = None
        if terminal:
            matrix = sol.capacitance_matrix
            require(matrix is not None and matrix.shape == (1, 1) and np.isfinite(matrix).all()
                    and matrix[0, 0] > 0, "missing-capacitance")
            # StatElecSolver integrates the meridian per radian. Keep the
            # original matrix in the archive and identify both quantities.
            axisymmetric = model.component.get("sdim") == "2Daxi"
            require(bool(sol.meta.get("axi")) == axisymmetric, "coordinate-system-mismatch")
            extra["capacitance_F"] = float(matrix[0, 0])
            if axisymmetric:
                extra["capacitance_F_per_rad"] = extra["capacitance_F"]
                extra["capacitance_F"] *= 2*np.pi
            elif sol.sdim == 2:
                extra["capacitance_F_per_m"] = extra.pop("capacitance_F")
    if route == "mf" and not step:
        energy = sol.scalar("mf.W_mag", 0)
        require(energy is not None and np.isfinite(energy) and energy >= 0, "magnetic-energy-unavailable")
        axial = model.component.get("sdim") == "2Daxi"
        require(bool(sol.meta.get("axi")) == axial, "coordinate-system-mismatch")
        # Solution.scalar already integrates over the full revolution.
        extra["energy_J" if axial else "energy_J_per_m"] = energy
        if "cir" in physics:
            extra["circuit"] = circuit_results(model, sol)
    if "cd" in physics and not timed:
        from studio.core.nodes import bind_results
        from studio.core.physics import _cd_backend
        ph = model.component.child("physics.cd")
        bind_results(model, sol, mesh.geometry)
        if "ht" in physics and heated_stack:
            interfaces = [node for node in ph.children if node.enabled and node.kind == "cd.ies"
                          and node.meta.get("assignment")]
            extra["electrochemical_heat"] = thermal.electrochemical_stack_heat(sol, interfaces)
        extra["electrolyte_backend"] = _cd_backend(ph)
        extra["electrode_geometry"] = model.component.get("sdim")
        extra["electrodes"] = []
        for surface in ph.children:
            if surface.kind in ("cd.es", "cd.ies") and surface.meta.get("assignment"):
                current = float(sol.evaluate(f"cd.{surface.tag}.Itot", 0)[0])
                require(np.isfinite(current), "field-mismatch")
                planar = model.component.get("sdim") == "2D"
                entry = dict(tag=surface.tag, label=surface.label)
                entry["current_A_per_m" if planar else "current_A"] = current
                if surface.kind == "cd.ies":
                    extra["electrodes"].append(entry)
                    continue
                if surface.get("control") in ("current", "avg_current"):
                    from studio.core.study_runner import CurrentControl
                    control = CurrentControl(model, model.component, model.studies()[0].child("study.stationary"), {})
                    measured = control.observable(sol, 0, current)
                    require(control.node is surface and control.update(measured), "current-target-mismatch")
                    entry["solved_V"] = params[control.param]
                    if control.average:
                        entry.update(target_A_m2=control.target, average_A_m2=measured)
                    else:
                        entry["target_A_per_m" if planar else "target_A"] = control.target
                if surface.child("cd.er") or surface.get("kin") == "bv_conc" or surface.get("film_on"):
                    mask = sol.boundary_lumped(surface.selection.entities) > 0
                    require(mask.any(), "field-mismatch")
                    def extrema(key):
                        field = sol.evaluate(f"cd.{surface.tag}.{key}", 0)[mask]
                        require(np.isfinite(field).all(), "field-mismatch")
                        return [float(field.min()), float(field.max())]
                if surface.get("kin") == "bv_conc":
                    entry["kinetic_A_m2"] = extrema("iloc")
                if surface.child("cd.er"):
                    entry.update(main_A_m2=extrema("iloc_main"), efficiency=extrema("ceff"),
                                 dissolution_m_s=extrema("vdis"),
                                 reactions=[dict(label=r.label, tag=r.tag, current_A_m2=extrema(r.tag+".iloc"))
                                            for r in surface.children if r.kind == "cd.er" and r.enabled])
                if surface.get("film_on"):
                    for key in ("dphi_film", "eta_eff"):
                        entry[key+"_V"] = extrema(key)
                extra["electrodes"].append(entry)
    if "spf" in physics and (release := model.studies()[0].meta.get("particle")):
        extra["trajectory"] = fields.trace(sol, model, release, cancel)
    source = {k: intent[k] for k in ("project", "revision", "study", "run", "attempt", "input_hash")}
    source.update(mesh_hash=digest((path/"mesh.npz").read_bytes()), quantity=quantity,
                  field_hash=digest(values.astype("<f8").tobytes()))
    require(source["mesh_hash"] == intent["mesh_artifact"], "mesh-mismatch")
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    source["artifact"] = digest(blob)
    if step:
        for i, entry in enumerate(extra["series"]):
            entry["source"] = dict(source, field_hash=entry.pop("field_hash"),
                                   quantity=dict(quantity, study=step.kind.split(".")[1], frame=i, **entry["fields"][0]["axes"]))
        source = extra["series"][selected]["source"]
    log = (path/"solver.log").read_text(errors="replace")
    status, criteria = evidence.convergence(meta, log,
                                            one_pass=bool(timed or harmonic and (induction or route in ("mf", "beam", "shell"))))
    if (harmonic or timed) and route == "shell":
        from studio.core.elmer import RunState

        history = RunState()
        for line in log.splitlines():
            history.feed(line)
        residuals = [value for _, equation, kind, value, _ in history.conv
                     if equation.lower() == "shell equations" and kind == "NS"]
        tolerance, = (entry["nl_tol"] for entry in criteria["solvers"] if entry["equation"] == "shell equations")
        substeps = int(timed.get("substeps", 1)) if timed else 1
        require(status == "converged" and len(residuals) == len(sol.frames)*substeps
                and all(np.isfinite(r) and 0 <= r <= tolerance for r in residuals), "shell-dynamic-residual")
        criteria["relative_linear_residual"] = dict(tolerance=tolerance, values=residuals)
    if plastic:
        criteria.update(plasticity.nonlinear_history(log, timed.meta["outputs"]*timed.get("substeps", 1)))
        status = "converged"
    if induction and meta.get("induction_feedback"):
        require(status == "converged" and criteria["iteration_kind"] == "SS", "induction-feedback-convergence")
    return dict(**extra, source=source, values=data, mesh=evidence.mesh_metadata(mesh), fields=descriptors,
                execution="completed", returncode=meta["returncode"], convergence=status,
                criteria=criteria, diagnostics=meta["diagnostics"], environment=meta["computational_environment"],
                elapsed=meta["elapsed"], verification="not evaluated", physical_validation="unknown",
                deck=(path/"case.sif").read_text()), blob
