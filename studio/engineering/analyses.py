"""Saved engineering queries over immutable solution archives."""
from contextlib import suppress
import math
import time

import numpy as np

from . import acoustic_power, cell_results, domain, electric, fields, flow_gradients, ion_flux, jobs, meridian, pde_results, plate, shell, strain, streamlines, thermal, traction
from .contracts import (AcousticPowerAnalysis, AnalysisField, CartesianGridAnalysis, CellAnalysis, DetectorAnalysis, DifferenceAnalysis, DistributionAnalysis, Error, FoamDomainFlowAnalysis, FoamFlowAnalysis, IntegralAnalysis, NodalStatistics, ParticleAnalysis, PdeDiffusionAnalysis, PhotochemicalAnalysis, SaveAnalysis, SectionPortAnalysis, SpatialSamples, StreamlineAnalysis, SupportReactionAnalysis, TemporalFieldAnalysis, ThermalReactionAnalysis, WallAnalysis,
                        decode, digest, encode, require)
from .storage import event, load


def prepare(db):
    db.execute("""CREATE TABLE IF NOT EXISTS analyses (
        id TEXT PRIMARY KEY, version INTEGER NOT NULL, active INTEGER NOT NULL,
        title TEXT NOT NULL, spec TEXT NOT NULL, modified REAL NOT NULL)""")


def record(row):
    return dict(analysis=row["id"], version=row["version"], title=row["title"],
                spec=decode(row["spec"]), modified=row["modified"])


def listing(db):
    return dict(analyses=[record(row) for row in db.execute(
        "SELECT * FROM analyses WHERE active=1 ORDER BY modified DESC,id")])


def verified_run(db, address, project):
    row = jobs.get(db, address.run)
    require(row["status"] == "completed" and row["op"] == "solve" and jobs.valid(row),
            "analysis-source-unavailable", run=address.run)
    result = jobs.display_result(row)
    source = result.get("source", {})
    require(source.get("project") == project and source.get("artifact") == address.artifact
            and row["rev"] == address.revision, "analysis-source-changed", run=address.run)
    return result, row["artifact"], decode(row["intent"])


def descriptor(result, address):
    frame = fields.frame_result(result, address.frame)
    source = frame["source"]
    field = next((item for item in frame.get("fields", ()) if item["name"] == address.field), None)
    require(field and field["hash"] == address.checksum and field["mesh"] == address.mesh == source["mesh_hash"],
            "analysis-field-unavailable", field=address.field)
    return source, field


def archived_selections(state, intent):
    from . import science

    if intent.get("sweep") or intent.get("input_hash") != digest(state):
        return []
    scope = state.get("science") or {}
    if not scope.get("named") or not intent.get("component") or scope["inventory"] != intent.get("topology"):
        return []
    model = domain.model_at(state)
    scope = science.current(state, model)
    if scope["source"]["component"] != intent["component"] or scope["source"]["project"] != intent["project"]:
        return []
    catalogue = science.named_catalogue(state, model, scope)
    return [dict(label=group["label"], level=group["level"], numbers=group["numbers"],
                 checksum=digest([name, group])) for name, group in catalogue.items()
            if group["level"] in ("domain", "boundary") and 0 < len(group["numbers"]) <= 512]


# Only sealed primary fields are persisted in the job table. Resolve additional
# fields from that same archive when selecting a comparison source.
RECOVERED = {
    **dict.fromkeys(thermal.QUANTITIES, ("temperature",)),
    **dict.fromkeys(plate.QUANTITIES, ("deflection",)),
    **dict.fromkeys(shell.QUANTITIES, ("shell_displacement",)),
    **dict.fromkeys(strain.QUANTITIES, ("displacement",)),
    **dict.fromkeys(electric.QUANTITIES, ("potential", "terminal_potential")),
    **dict.fromkeys(flow_gradients.PRESSURES, ("pressure",)),
    **dict.fromkeys(flow_gradients.QUANTITIES, ("velocity",)),
    **dict.fromkeys(ion_flux.QUANTITIES, ("concentration",)),
    **{key: (entry[0],) for key, entry in fields.TRANSPORT.items()},
}


DROPS = {"pressure": "Pressure drop", "total_pressure": "Total pressure drop", "potential": "Voltage drop"}


def comparison_frame(quantity):
    return quantity["study"], quantity.get("time_s"), quantity.get("frequency_Hz")


DIFFERENCE_FIELDS = frozenset(("temperature", "displacement", "stress", "small_strain", "deflection",
                               "velocity", *fields.SPECIES_FIELDS.values()))


def comparison_basis(db, result, intent, address, *, identical_mesh=False):
    source, field = descriptor(result, address)
    quantity = source["quantity"]
    # Only quantities with a shared physical reference can be compared here.
    # Pressure can depend on the run's gauge datum. Modal amplitudes are arbitrary.
    allowed = ("temperature", "displacement", "stress", "strain", "velocity", *fields.SPECIES_FIELDS.values(),
               "kinetic_energy", "dissipation_rate", "flux_density", "deflection", *DROPS, *RECOVERED)
    fluid = fields.is_fluid_field(field)
    require(field["name"] in allowed
            and quantity["study"] != "eigen" and quantity["configuration"] == "undeformed"
            and (fluid or fields.selection(field) == "all domains"), "analysis-comparison-basis")
    _, state = load(db, address.revision)
    model = domain.model_at(state)
    # Sweeps construct the mesh inside the worker. Older intents therefore
    # carry the component only in the sealed output field descriptor.
    component_id = intent.get("component")
    if component_id is None and intent.get("sweep"):
        component_id = field.get("component")
    require(component_id and field.get("component") == component_id, "analysis-comparison-basis")
    component = domain.resolve(model, state["ids"], component_id)
    require(component.kind == "component", "analysis-comparison-basis")
    species_id = None
    if field["name"] in fields.SPECIES_FIELDS.values():
        # A concentration symbol can be reused after an interface is removed.
        # Bind it to the interface ID in this archived model revision.
        owners = [node for node in component.children if node.kind == "physics.tds" and node.enabled
                  and fields.SPECIES_FIELDS.get(node.get("species", "c")) == field["name"]]
        require(len(owners) == 1, "analysis-comparison-basis")
        species_id = state["ids"][owners[0].tag]
    if identical_mesh:
        require(field["name"] in DIFFERENCE_FIELDS and fields.fixed_snapshot(source)
                and field["association"] == "point" and fields.selection(field) == "all domains"
                and field["coordinates"] == "Cartesian" and component.get("sdim") in ("2D", "3D"),
                "analysis-comparison-basis")
    solid = component.child("physics.solid")
    fluid_scope = None
    if fluid:
        geometry = result.get("sweep", {}).get("geometry") or state.get("science")
        require(geometry and geometry.get("inventory") and len(field["regions"]) == 1,
                "analysis-comparison-basis")
        # Match the authored fluid geometry and membership. A new finite
        # element mesh of the same body is evaluated on its own elements.
        fluid_scope = (geometry["inventory"], field["regions"][0])
    # Compare in the same coordinate system and configuration. The native mesh
    # identity may vary, because each field is interpolated on its own elements.
    return dict(frame=comparison_frame(quantity),
                component=(intent["study"], component_id, (intent.get("profile") or {}).get("solver"),
                           component.get("sdim"), (solid.get("nlgeom"), solid.get("plane")) if solid else None),
                field=(field["name"], field["unit"], field["association"], field.get("layout"),
                       tuple(field["components"]), species_id),
                fluid_scope=fluid_scope, mesh=address.mesh if identical_mesh else None)


def references(db, cmd):
    result, _, intent = verified_run(db, cmd.source, cmd.project)
    basis = comparison_basis(db, result, intent, cmd.source, identical_mesh=cmd.identical_mesh)
    found = []
    # Keep working sets small when comparison metadata requires recovering a
    # field. Page by stable run identity so new solves do not shift the list.
    page = 4 if cmd.source.field in RECOVERED else 64
    more = {}
    previous = None
    rows = db.execute("""SELECT run,rev,result,intent FROM jobs
        WHERE status='completed' AND op='solve' AND run<>?
        AND json_extract(intent,'$.study')=?
        AND (? IS NULL OR rowid < (SELECT rowid FROM jobs WHERE run=?))
        ORDER BY rowid DESC LIMIT ?""",
        (cmd.source.run, intent["study"], cmd.before_run, cmd.before_run, page+1))
    for index, row in enumerate(rows):
        if index == page:
            more = dict(before_run=previous)
            break
        previous = row["run"]
        other_result, other_intent = decode(row["result"]), decode(row["intent"])
        if cmd.source.field in RECOVERED:
            native = {f["name"] for f in other_result.get("fields", ())}
            if cmd.source.field not in native:
                if not native.intersection(RECOVERED[cmd.source.field]):
                    continue
                archive = jobs.get(db, row["run"])
                if not jobs.valid(archive):
                    continue
                other_result = jobs.display_result(archive)
                del archive
        series = other_result.get("series") or [other_result]
        for entry in series:
            with suppress(Error, KeyError):
                source = entry["source"]
                quantity = source["quantity"]
                if comparison_frame(quantity) != basis["frame"]:
                    continue
                field = next((item for item in entry.get("fields", ()) if item["name"] == cmd.source.field), None)
                if not field:
                    continue
                address = AnalysisField(run=row["run"], revision=row["rev"], artifact=source["artifact"],
                                        mesh=source["mesh_hash"], field=field["name"], checksum=field["hash"],
                                        name=cmd.source.name, derived=cmd.source.derived,
                                        frame=quantity["frame"] if other_result.get("series") else None)
                if comparison_basis(db, other_result, other_intent, address, identical_mesh=cmd.identical_mesh) == basis:
                    found.append(dict(source=address.model_dump(exclude_none=True),
                                      requested=other_intent.get("requested"), case=other_intent.get("sweep")))
                    break
    if intent.get("sweep"):
        more["primary_case"] = intent["sweep"]
    return dict(references=found, **more)


def cell_analysis_sources(db, cmd):
    """List equivalent CFD scopes without loading every solution archive."""
    result, blob, intent = verified_run(db, cmd.source, cmd.project)
    del blob
    require(result.get("foam", {}).get("cell_hash"), "native-cell-data-unavailable")

    def basis(result, intent):
        foam = result.get("foam", {})
        field = next(iter(result.get("fields", ())), {})
        return (intent.get("component") or field.get("component"), field.get("dimension"), field.get("coordinates"),
                bool(foam.get("tank")), result["source"]["quantity"]["study"])

    scope = basis(result, intent)
    require(all(scope[:3]), "native-cell-data-unavailable")
    window = cmd.window
    if window:
        original = cell_results.temporal_cell_frames(result, window)
        times = tuple(original[i][0]["quantity"]["time_s"] for i in (0, -1))
    page = db.execute("""SELECT run,rev,result,intent FROM jobs
        WHERE status='completed' AND op='solve' AND json_extract(intent,'$.study')=?
        AND json_extract(result,'$.foam.cell_hash') IS NOT NULL
        AND (? IS NULL OR rowid < (SELECT rowid FROM jobs WHERE run=?))
        ORDER BY rowid DESC LIMIT 17""", (intent["study"], cmd.before_run, cmd.before_run)).fetchall()
    targets = []
    for row in page[:16]:
        candidate, submitted = decode(row["result"]), decode(row["intent"])
        source = candidate.get("source")
        if not source or source.get("project") != cmd.project or source.get("run") != row["run"] or basis(candidate, submitted) != scope:
            continue
        quantity = source["quantity"]
        matched_window = None
        if window:
            try:
                candidate_times, _ = fields.series_axis(candidate, "time")
                indices = [next((i for i, time in enumerate(candidate_times) if math.isclose(
                    time, endpoint, rel_tol=0., abs_tol=16*math.ulp(endpoint))), None) for endpoint in times]
                if None in indices:
                    continue
                matched_window = window.model_copy(update=dict(first=indices[0], last=indices[1]))
                cell_results.temporal_cell_frames(candidate, matched_window)
            except Error:
                continue
            samples = [(None, None)]
        elif quantity["study"] == "time":
            frames = {sample["frame"] for sample in candidate["foam"].get("cell_frames", ())}
            frames.add(quantity["frame"])
            samples = [(frame, cell_results.selected_cell_frame(candidate, frame)[0]["quantity"]["time_s"])
                       for frame in sorted(frames)]
        else:
            samples = [(None, None)]
        target = dict(source={key: source[key] for key in ("run", "revision", "artifact")},
                      frames=[dict(frame=frame, time_s=time_s) for frame, time_s in samples])
        if matched_window:
            target["window"] = matched_window.model_dump()
        if submitted.get("sweep") and "index" in submitted["sweep"]:
            target["case"] = submitted["sweep"]
        targets.append(target)
    return dict(targets=targets, before_run=page[15]["run"] if len(page) > 16 else None)


def wall_analysis_sources(db, cmd):
    from .wall_results import selected_wall

    spec = cmd.spec
    result, _, intent = verified_run(db, spec.source, cmd.project)
    wall, _ = selected_wall(spec, result)
    topology, component = intent.get("topology"), intent.get("component")
    require(topology and component, "wall-source-unavailable")
    page = db.execute("""SELECT run,rev,result,intent FROM jobs
        WHERE status='completed' AND op='solve' AND json_extract(intent,'$.study')=?
        AND json_extract(intent,'$.topology')=? AND json_extract(intent,'$.component')=?
        AND json_extract(result,'$.foam.wall.status')='available'
        AND (? IS NULL OR rowid < (SELECT rowid FROM jobs WHERE run=?))
        ORDER BY rowid DESC LIMIT 17""",
                      (intent["study"], topology, component, cmd.before_run, cmd.before_run)).fetchall()
    targets = []
    target_selection = spec.model_copy(update={"frame": None})
    for row in page[:16]:
        candidate, submitted = decode(row["result"]), decode(row["intent"])
        source = candidate.get("source", {})
        if (source.get("project"), source.get("run"), source.get("revision")) != (cmd.project, row["run"], row["rev"]):
            continue
        quantity = source["quantity"]
        if quantity["study"] != result["source"]["quantity"]["study"]:
            continue
        try:
            other_wall, _ = selected_wall(target_selection, candidate)
        except Error:
            continue
        if other_wall["measure_unit"] != wall["measure_unit"]:
            continue
        frames = [dict(frame=None, time_s=quantity.get("time_s"))]
        if not spec.history and quantity["study"] == "time":
            frames = [dict(frame=frame, time_s=time) for frame, time in sorted(
                (item["frame"], item["time_s"]) for item in other_wall.get("frames", ()))]
            if not frames or frames[-1]["frame"] != quantity["frame"]:
                frames.append(dict(frame=None, time_s=quantity["time_s"]))
        target = dict(source={key: source[key] for key in ("run", "revision", "artifact")}, frames=frames)
        if submitted.get("sweep") and "index" in submitted["sweep"]:
            target["case"] = submitted["sweep"]
        targets.append(target)
    return dict(targets=targets, before_run=page[15]["run"] if len(page) > 16 else None)


def particle_inputs(db, spec, result, blob, intent):
    _, state = load(db, spec.source.revision)
    require(not intent.get("sweep") and intent["input_hash"] == digest(state), "particle-trace-source")
    model = domain.model_at(state)
    ph = model.component.child("physics.spf") if model.components() else None
    require(ph and ph.enabled and model.component.get("sdim") == "3D", "particle-trace-source")
    boundaries = {node.kind for node in ph.children if node.enabled and node.meta.get("assignment")
                  and node.selection.entities}
    release = fields.release_settings(spec.release)
    stokes = None
    if spec.stokes is not None:
        require(not release.get("inertia"), "stokes-motion-conflict")
        release["inertia"], stokes = fields.stokes_motion(result.get("foam", {}), spec.stokes)
        release["step"] = min(release["step"], release["inertia"]["relaxation_s"]/2)
        fields.particle_budget(release)
    require("spf.outlet" in boundaries, "particle-trace-outlet")
    require(release.get("mode") != "inlet" or "spf.inlet" in boundaries, "particle-trace-inlet")

    source = result["source"]
    study = source["quantity"]["study"]
    require(study in ("stationary", "time") and source["quantity"]["configuration"] == "undeformed",
            "particle-trace-source")
    outputs = result["series"] if study == "time" and "series" in result else [result]
    if study == "time":
        times, _ = fields.series_axis(result, "time")
        last_pulse = release.get("delay", 0) + (release.get("pulses", 1)-1)*release.get("period", 0)
        require(last_pulse < times[-1]-times[0], "particle-release-time")
    velocities = []
    for output in outputs:
        velocity = next((field for field in output["fields"] if field["name"] == "velocity"), None)
        require(velocity and velocity.get("dimension") == 3 and velocity["components"] == fields.XYZ
                and velocity["association"] == "point" and velocity["unit"] == "m/s"
                and velocity["mesh"] == source["mesh_hash"] and not fields.is_fluid_field(velocity),
                "particle-trace-source")
        velocities.append(dict(frame=velocity["frame"], hash=velocity["hash"],
                               **({"time_s": output["source"]["quantity"]["time_s"]} if study == "time" else {})))
    return result, blob, model, release, velocities, stokes


def inputs(db, spec, project):
    if isinstance(spec, (DetectorAnalysis, PhotochemicalAnalysis)):
        from .optical import chemical_profiles, detector_profile

        row = jobs.get(db, spec.source.run)
        require(row["status"] == "completed" and row["op"] == "solve" and jobs.valid(row),
                "analysis-source-unavailable")
        result = decode(row["result"])
        require(result.get("optical") and decode(row["intent"])["project"] == project
                and result["artifact"] == spec.source.artifact and row["rev"] == spec.source.revision,
                "analysis-source-changed")
        if isinstance(spec, DetectorAnalysis):
            detector_profile(spec, result["optical"])
        else:
            chemical_profiles(spec, result["optical"])
        return (result, row["artifact"]), None
    primary = verified_run(db, spec.source, project)
    if isinstance(spec, DifferenceAnalysis):
        reference = verified_run(db, spec.reference, project)
        require(spec.source.run != spec.reference.run and spec.source.name == spec.reference.name
                and spec.source.derived == spec.reference.derived and
                comparison_basis(db, primary[0], primary[2], spec.source, identical_mesh=True) ==
                comparison_basis(db, reference[0], reference[2], spec.reference, identical_mesh=True),
                "analysis-comparison-basis")
        return primary[:2], reference[:2]
    if isinstance(spec, ParticleAnalysis):
        return particle_inputs(db, spec, *primary), None
    if isinstance(spec, FoamDomainFlowAnalysis):
        from .foam_flow import domain_selection
        domain_selection(spec, primary[0])
        return primary[:2], None
    if isinstance(spec, FoamFlowAnalysis):
        from .foam_flow import selection
        selection(spec, primary[0])
        return primary[:2], None
    if isinstance(spec, ThermalReactionAnalysis):
        thermal.reaction_scope(spec, primary[0])
        return primary[:2], None
    if isinstance(spec, PdeDiffusionAnalysis):
        return pde_results.history(spec, primary[0]), None
    if isinstance(spec, SupportReactionAnalysis):
        return traction.reaction_history(spec, primary[0]), None
    if isinstance(spec, AcousticPowerAnalysis):
        return acoustic_power.spectrum(spec, primary[0]), None
    if isinstance(spec, SectionPortAnalysis):
        return meridian.port_history(spec, primary[0]), None
    if isinstance(spec, WallAnalysis):
        from .wall_results import selected_wall
        selected_wall(spec, primary[0])
        return primary[:2], None
    if isinstance(spec, CellAnalysis):
        require("cell_hash" in primary[0].get("foam", {}), "native-cell-data-unavailable")
        if spec.window:
            require(spec.frame is None and len(spec.expressions) == 1 and spec.expressions[0] in cell_results.WINDOW_FIELDS,
                    "native-cell-window-field")
            cell_results.temporal_cell_frames(primary[0], spec.window)
        else:
            cell_results.selected_cell_frame(primary[0], spec.frame)
        require(all(expr.strip() for expr in spec.expressions), "analysis-empty-expression")
        if spec.view:
            require(spec.view.index < len(spec.expressions) and (spec.view.through_cell is None or
                    spec.view.through_cell < primary[0]["foam"]["cells"]), "invalid-cell-selection")
        if spec.distribution:
            require(spec.distribution.index < len(spec.expressions), "invalid-cell-selection")
        return primary[:2], None
    source, record = descriptor(primary[0], spec.source)
    if isinstance(spec, CartesianGridAnalysis):
        from .cartesian_grid import axes_for
        axes_for(spec, source, record)
        require(not primary[0].get("motion"), "analysis-grid-source")
        return primary[:2], None
    if isinstance(spec, TemporalFieldAnalysis):
        from .temporal_field import window_records
        window_records(spec, primary[0], source, record)
        return primary[:2], None
    if isinstance(spec, StreamlineAnalysis):
        streamlines.validate(spec, source, record)
        return primary[:2], None
    if isinstance(spec, DistributionAnalysis):
        require(record["association"] == "point" and record["unit"] == spec.unit, "field-mismatch")
        return primary[:2], None
    if isinstance(spec, IntegralAnalysis):
        require(len(set(spec.entities)) == len(spec.entities) and (spec.level == "domain" or spec.entities),
                "integration-selection")
        if spec.selection:
            _, state = load(db, spec.source.revision)
            require(any(entry["checksum"] == spec.selection.checksum and entry["label"] == spec.selection.label
                        and entry["level"] == spec.level and sorted(entry["numbers"]) == sorted(spec.entities)
                        for entry in archived_selections(state, primary[2])), "integration-named-selection")
        if spec.magnetic_force:
            require(spec.level == "domain" and spec.revolved and spec.entities and spec.source.field == "flux_density"
                    and not any((spec.expression, spec.moment_origin_m, spec.history_axis, spec.reduction, spec.plot_scale)),
                    "magnetic-force-source")
        require(spec.expression is None or (spec.expression.strip() and spec.moment_origin_m is None),
                "integration-expression")
        if spec.expressions:
            texts = {text.strip() for text in spec.expressions}
            require(len(texts) == len(spec.expressions) and "" not in texts and spec.expression is None
                    and not any((spec.magnetic_force, spec.reduction == "outward", spec.moment_origin_m, spec.stress_domain)),
                    "integration-expression", reason="Use distinct expressions with a shared integration selection.")
        require((spec.history_axis is None) == (spec.reduction is None), "analysis-series-axis")
        require(not spec.plot_scale or (spec.history_axis and
                (not spec.plot_scale.frequency or spec.history_axis == "frequency")), "analysis-series-axis")
        if spec.history_axis:
            require(spec.moment_origin_m is None, "integration-source")
            if spec.reduction == "outward":
                require(spec.level == "boundary" and spec.history_axis == "frequency" and not spec.expression
                        and spec.source.field in ("active_intensity", "reactive_intensity"), "integration-source")
            fields.series_axis(primary[0], spec.history_axis)
        return primary[:2], None
    if spec.probe_index or spec.probe_view:
        require(spec.probes_m and spec.probe_index and spec.probe_index <= len(spec.probes_m)
                and (not spec.probe_view or spec.history_axis == "time"), "analysis-series-location")
    if spec.probes_m:
        require(spec.history_axis is not None, "analysis-series-location")
        require(len({tuple(point) for point in [spec.start_m, *spec.probes_m]}) == len(spec.probes_m)+1,
                "duplicate-probe")
    if spec.exterior_tag:
        frame = fields.frame_result(primary[0], spec.source.frame)
        observer = next((item for item in frame.get("exterior", ()) if item["tag"] == spec.exterior_tag), None)
        expected = "scattered_phasor" if observer and observer.get("scattered") else "acoustic_phasor"
        require(observer and spec.source.field == expected and spec.source.derived
                and spec.source.name == "Magnitude" and spec.source.frame is not None
                and not spec.reference and not spec.history_axis and not primary[0].get("sweep"),
                "exterior-source-required")
    require(not spec.comparison_view or spec.reference is not None, "analysis-comparison-basis")
    require(not spec.plot_scale or not spec.plot_scale.frequency or spec.history_axis == "frequency",
            "analysis-series-axis")
    if spec.curve:
        require(not (spec.history_axis or spec.end_m or spec.via_m or spec.arc or spec.exterior_tag),
                "analysis-curve")
        fields.parametric_points(spec.start_m, spec.curve, spec.count)
    if spec.via_m:
        require(spec.end_m is not None and not spec.arc and not spec.history_axis and not spec.exterior_tag,
                "analysis-polyline")
        fields.polyline_points(spec.start_m, spec.via_m, spec.end_m, spec.count)
    if spec.arc:
        require(not spec.history_axis and spec.end_m is None and spec.count >= 3 and
                0 < spec.arc.stop_deg - spec.arc.start_deg <= 360, "analysis-arc")
    if spec.arc and spec.arc.tangential:
        require(not spec.exterior_tag and record["name"] == "velocity"
                and record["association"] == "point" and record["unit"] == "m/s"
                and record["components"] == fields.XYZ, "analysis-tangential-source")
    if spec.directivity:
        require(spec.exterior_tag and spec.arc, "exterior-source-required")
        frequencies, _ = fields.series_axis(primary[0], "frequency")
        require(frequencies[0] > 0, "analysis-series-axis")
    if spec.phasor or spec.phasor_axis or spec.phasor_view:
        require(spec.phasor and spec.history_axis == "frequency" and
                spec.phasor_axis in fields.phasor_components(spec.source.field),
                "analysis-phasor-source")
    if spec.overlay_frames:
        profile_overlay_frames(spec, primary[0], source, record)
    if spec.history_axis:
        require(spec.end_m is None and spec.reference is None, "analysis-series-location")
        fields.series_axis(primary[0], spec.history_axis)
        return primary[:2], None
    require(spec.via_m or spec.start_m != spec.end_m, "coincident-profile-endpoints")
    if spec.exterior_tag:
        _, state = load(db, spec.source.revision)
        return (*primary[:2], (domain.model_at(state), observer)), None
    if spec.reference is None:
        return primary[:2], None
    if spec.source.field in DROPS:
        require(spec.end_m or spec.arc or spec.curve, "analysis-drop-path")
    reference = verified_run(db, spec.reference, project)
    require(spec.source.name == spec.reference.name and spec.source.derived == spec.reference.derived
            and comparison_basis(db, primary[0], primary[2], spec.source) ==
            comparison_basis(db, reference[0], reference[2], spec.reference), "analysis-comparison-basis")
    return primary[:2], reference[:2]


def profile_overlay_frames(spec, result, source, record):
    from .temporal_field import matching_frames

    require(not (spec.reference or spec.history_axis or spec.exterior_tag or spec.arc and spec.arc.tangential)
            and (spec.end_m or spec.arc or spec.curve), "analysis-profile-overlay-path")
    times, _ = fields.series_axis(result, "time")
    indices = spec.overlay_frames
    require(indices == sorted(set(indices)) and indices[-1] < len(times), "analysis-profile-overlay-times")
    return matching_frames(result, source, record, times, indices, "analysis-profile-overlay-source")


def drop_profile(profile, field):
    """Remove an arbitrary additive datum separately in each solution."""
    initial = profile["samples"][0]["value"]
    require(initial is not None, "analysis-drop-start")
    for sample in profile["samples"]:
        if sample["value"] is not None:
            difference = initial - sample["value"]
            require(math.isfinite(difference), "field-mismatch")
            sample["value"] = difference
    profile["drop"] = dict(label=DROPS[field], initial=initial)
    profile["method"] += ". Drop from the first sample of this profile."
    profile.pop("line_statistics", None)
    if stats := fields.line_statistics(profile["samples"], field):
        profile["line_statistics"] = stats


def difference(spec, project, primary, reference):
    def column(address, archive):
        cmd = NodalStatistics(version=1, project=project, op="nodal-statistics",
                              **address.model_dump(exclude={"name", "derived"}))
        return fields.projection(cmd, *archive, address)

    topo, a, source = column(spec.source, primary)
    other, b, against = column(spec.reference, reference)
    xyz = topo.nodes * topo.scale
    require(np.array_equal(xyz, other.nodes * other.scale), "mesh-mismatch")
    with np.errstate(over="ignore", invalid="ignore"):
        values = b - a
    require(np.isfinite(values).all(), "field-mismatch")

    def extreme(node):
        return dict(node=int(node), xyz_m=xyz[node].tolist(), a=float(a[node]), b=float(b[node]),
                    value=float(values[node]))

    report = dict(kind="field-difference", source=source, reference=against,
                  difference_hash=digest(values.astype("<f8").tobytes()), count=len(values),
                  minimum=extreme(values.argmin()), maximum=extreme(values.argmax()),
                  method="B − A at identical archived nodes. Extrema are nodal and use the first node on ties.")
    return topo, values, report


def evaluate(spec, project, primary, reference):
    if isinstance(spec, DifferenceAnalysis):
        return difference(spec, project, primary, reference)[2]
    if isinstance(spec, TemporalFieldAnalysis):
        from .temporal_field import evaluate as temporal_field
        return temporal_field(spec, *primary)[2]
    if isinstance(spec, CartesianGridAnalysis):
        from .cartesian_grid import evaluate as cartesian_grid
        return cartesian_grid(spec, project, *primary)
    if isinstance(spec, StreamlineAnalysis):
        return streamlines.evaluate(spec, project, *primary)
    if isinstance(spec, ParticleAnalysis):
        result, blob, model, release, velocities, stokes = primary
        with fields.solution_archive(blob, result["source"]) as solution:
            require(not solution.moving and solution.sdim == 3, "particle-trace-source")
            if stokes is not None:
                medium = solution.meta.get("foam", {})
                require(solution.meta.get("backend") == "openfoam" and not medium.get("tank")
                        and medium.get("rho") == stokes["fluid_density_kg_m3"]
                        and medium.get("nu") == stokes["kinematic_viscosity_m2_s"], "stokes-fluid-source")
            data = fields.trace(solution, model, release, stokes=stokes)
        method = "One-way particle tracking through the archived velocity field."
        if stokes is not None:
            drag_name = "Schiller–Naumann" if stokes.get("drag_model") == "schiller-naumann" else "Stokes"
            method += f" Spherical {drag_name} drag and buoyancy use the archived fluid density and molecular viscosity."
        foam = result.get("foam", {})
        if foam:
            method += " Uses the archived velocity reconstructed from the original OpenFOAM cells."
        closure = foam.get("closure")
        if closure not in (None, "laminar") or model.component.child("physics.spf").get("turbulence_model") == "k_epsilon":
            method += " RANS uses the mean velocity field without turbulent dispersion."
        return dict(kind="particle-trace", source=result["source"], tracking=data, method=method,
                    velocity_frames=velocities, convergence=result.get("convergence"),
                    stokes_supported=bool(foam.get("rho") and foam.get("nu") and not foam.get("tank")))
    if isinstance(spec, ThermalReactionAnalysis):
        return thermal.reaction_history(spec, *primary)
    if isinstance(spec, (AcousticPowerAnalysis, SectionPortAnalysis, PdeDiffusionAnalysis, SupportReactionAnalysis)):
        return primary
    if isinstance(spec, FoamDomainFlowAnalysis):
        from .foam_flow import evaluate_domains
        return evaluate_domains(spec, *primary)
    if isinstance(spec, FoamFlowAnalysis):
        from .foam_flow import evaluate as evaluate_foam_flow
        return evaluate_foam_flow(spec, *primary)
    if isinstance(spec, WallAnalysis):
        from .wall_results import evaluate_wall
        return evaluate_wall(spec, *primary)
    if isinstance(spec, DistributionAnalysis):
        return fields.distribution(spec, project, *primary)
    if isinstance(spec, IntegralAnalysis):
        report = fields.integrate(spec, project, *primary)
        if spec.selection:
            report["named_selection"] = spec.selection.model_dump()
        return report
    if isinstance(spec, DetectorAnalysis):
        from .optical import detector_signal
        return detector_signal(spec, *primary)
    if isinstance(spec, PhotochemicalAnalysis):
        from .optical import photochemical_amount
        return photochemical_amount(spec, *primary)
    if isinstance(spec, CellAnalysis):
        return dict(kind="cells", cells=cell_results.evaluate(*primary, spec.expressions, spec.view,
                                                              spec.distribution, frame=spec.frame, window=spec.window))
    if spec.directivity:
        return fields.directivity_map(spec, *primary)
    if spec.history_axis:
        return fields.point_history(spec, *primary)

    def sample(address, archive):
        query = SpatialSamples(version=1, project=project, op="spatial-samples", **address.model_dump(),
                               start_m=spec.start_m, end_m=spec.end_m, count=spec.count)
        curve = fields.spatial_samples(query, *archive[:2], arc=spec.arc, via=spec.via_m,
                                       curve=spec.curve, exterior=archive[2] if spec.exterior_tag else None,
                                       fixed=bool(spec.overlay_frames))
        if trial := archive[0].get("sweep"):
            curve["case"] = {key: trial[key] for key in ("index", "parameters", "si")}
        return curve

    if spec.overlay_frames:
        source, record = descriptor(primary[0], spec.source)
        entries = profile_overlay_frames(spec, primary[0], source, record)
        curves = [sample(spec.source.model_copy(update=dict(frame=frame, checksum=field["hash"])), primary)
                  for frame, _, field in entries]
        return dict(kind="profile-overlay", source=curves[0]["source"], curves=curves,
                    method="Each curve samples the same path in the original elements at a saved time. "
                           "Gaps mark positions outside the field.")
    profile = sample(spec.source, primary)
    report = dict(kind="profile", primary=profile)
    if reference is None:
        return report
    against = sample(spec.reference, reference)
    method = "B − A at shared locations. Relative change is 100 × (B − A) / |A| where A is nonzero."
    if spec.source.field in DROPS:
        for curve in (profile, against):
            drop_profile(curve, spec.source.field)
        unit = profile["source"]["quantity"]["unit"]
        method = (f"{DROPS[spec.source.field]} from each start value "
                  f"(A {profile['drop']['initial']:.8g} {unit}, B {against['drop']['initial']:.8g} {unit}). "
                  "Positive values indicate a decrease along the path. " + method)
    rows = []
    for a, b in zip(profile["samples"], against["samples"], strict=True):
        require(a["xyz_m"] == b["xyz_m"] and a["distance_m"] == b["distance_m"], "analysis-coordinates")
        a_value, b_value = a["value"], b["value"]
        delta = None if a_value is None or b_value is None else b_value - a_value
        if delta is not None and not math.isfinite(delta):
            delta = None
        relative = None if delta is None or a_value == 0 else 100 * (delta / abs(a_value))
        if relative is not None and not math.isfinite(relative):
            relative = None
        rows.append(dict(distance_m=a["distance_m"], xyz_m=a["xyz_m"], a=a_value, b=b_value,
                         difference=delta, relative_percent=relative))
    if shared := fields.sampled_path_coverage(rows, "difference"):
        report["difference_sampled_coverage"] = shared
    if stats := fields.line_statistics(rows, spec.source.field, "difference"):
        report["difference_statistics"] = stats
        baseline = profile.get("line_statistics", {}).get("rms")
        if baseline and math.isfinite(relative_l2 := (stats["rms"] / baseline) * 100):
            report["relative_l2_percent"] = relative_l2
    return dict(report, reference=against, comparison=rows,
                coverage=sum(row["a"] is not None and row["b"] is not None for row in rows),
                comparison_method=method)


def save(db, cmd):
    row = db.execute("SELECT * FROM analyses WHERE id=?", (cmd.analysis,)).fetchone()
    version = row["version"] if row else 0
    require(version == cmd.previous and (row is None or row["active"]), "stale-analysis", current=version)
    if not isinstance(cmd, SaveAnalysis):
        db.execute("UPDATE analyses SET version=?,active=0,modified=? WHERE id=?",
                   (version+1, time.time(), cmd.analysis))
        event(db, "analysis-removed", "owner", analysis=cmd.analysis, version=version+1)
        return dict(analysis=cmd.analysis, version=version+1)
    title = cmd.title.strip()
    require(title, "analysis-title-required")
    if row is None:
        require(db.execute("SELECT COUNT(*) FROM analyses WHERE active=1").fetchone()[0] < 128, "analysis-limit")
    primary, _ = inputs(db, cmd.spec, cmd.project)
    if isinstance(cmd.spec, PhotochemicalAnalysis) and cmd.spec.boundaries:
        from .optical import archived_trace, chemical_faces
        chemical_faces(archived_trace(primary[1]), cmd.spec.boundaries)
    spec = cmd.spec.model_dump(exclude_none=True)
    saved = dict(analysis=cmd.analysis, version=version+1, title=title, spec=spec, modified=time.time())
    db.execute("""INSERT INTO analyses VALUES(?,?,1,?,?,?) ON CONFLICT(id) DO UPDATE SET
        version=excluded.version,title=excluded.title,spec=excluded.spec,modified=excluded.modified""",
        (cmd.analysis, saved["version"], title, encode(spec), saved["modified"]))
    event(db, "analysis-saved", "owner", analysis=cmd.analysis, version=saved["version"], run=cmd.spec.source.run)
    return saved
