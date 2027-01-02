"""Physical radiant exposure from a sealed trajectory set and a sealed spectral ray trace."""
import io

import numpy as np

from .optical import archived_trace
from studio.core.dose import DoseRequest, DoseResult, analyse, analyse_optical_frames, validate_band_power, validate_power
from studio.core.particles import TraceResult, Trajectory
from studio.core.study_runner import StudyCancelled
from . import jobs
from .contracts import Error, decode, digest, require
from .storage import transaction


def candidates(db):
    rows = db.execute("""SELECT run, rev,
        COALESCE(json_extract(result,'$.sweep.geometry.inventory'), json_extract(intent,'$.topology')) AS topology,
        CASE WHEN json_type(result,'$.trajectory') = 'object' THEN 'flow' ELSE 'optical' END AS kind,
        json_extract(result,'$.optical.wavelengths_nm') AS wavelengths_nm,
        json_extract(result,'$.optical.edges_nm') AS band_edges_nm,
        json_extract(result,'$.optical.mesh_hash') AS mesh_hash,
        json_extract(result,'$.optical.batches') AS batches,
        CASE WHEN json_array_length(result,'$.optical.sources') = 1
            THEN json_extract(result,'$.optical.sources[0].label') END AS source_label
        FROM jobs WHERE status='completed' AND op='solve'
        AND (json_type(result,'$.trajectory') = 'object' OR json_type(result,'$.optical') = 'object')
        ORDER BY rowid DESC""")
    return [dict(row, wavelengths_nm=decode(row["wavelengths_nm"] or "[]"), band_edges_nm=decode(row["band_edges_nm"] or "null"))
            if row["kind"] == "optical" else {k: row[k] for k in ("run", "rev", "topology", "kind")} for row in rows]


def source(db, run, kind):
    row = jobs.get(db, run)
    require(row["op"] == "solve" and row["status"] == "completed" and jobs.valid(row), "unavailable-dose-source")
    result, intent = decode(row["result"]), decode(row["intent"])
    name = "trajectory" if kind == "flow" else "optical"
    require(name in result, "invalid-dose-source", source=kind)
    source = result.get("source", result)
    topology = result.get("sweep", {}).get("geometry", {}).get("inventory", intent["topology"])
    identity = dict(run=run, revision=row["rev"], study=intent["study"], attempt=row["attempt"],
                    artifact=source["artifact"], topology=topology)
    if kind == "flow":
        identity["trajectories"] = digest(result[name])
    return identity, result, row["artifact"]


def reserve(db, cmd):
    flow, _, _ = source(db, cmd.flow, "flow")
    optical, result, _ = source(db, cmd.optical, "optical")
    require(flow["topology"] == optical["topology"], "dose-geometry-mismatch")
    require(sum(map(bool, (cmd.power_schedule, cmd.band_power_schedules, cmd.optical_frames))) <= 1,
            "invalid-power-schedule")
    spec = dict(op="dose", study=optical["study"], profile=None, topology=optical["topology"],
                policy="Particle radiant exposure in a stationary optical field",
                dose=dict(flow=flow, optical=optical))
    if cmd.power_schedule:
        try:
            validate_power([(p.time_s, p.fraction) for p in cmd.power_schedule])
        except ValueError as exc:
            raise Error("invalid-power-schedule") from exc
        spec.update(power_schedule=[p.model_dump() for p in cmd.power_schedule],
                    policy="Particle radiant exposure with a common piecewise-linear source power")
    if cmd.band_power_schedules:
        tables = [table.model_dump() for table in sorted(cmd.band_power_schedules, key=lambda item: item.band)]
        try:
            validate_band_power(band_tables(tables), len(result["optical"]["wavelengths_nm"]))
        except ValueError as exc:
            raise Error("invalid-power-schedule") from exc
        spec.update(band_power_schedules=tables, policy="Particle radiant exposure with independent spectral band power")
    if cmd.optical_frames:
        frames = []
        for entry in cmd.optical_frames:
            require(not frames or frames[-1]["time_s"] < entry.time_s, "optical-frame-times")
            identity, archive, _ = source(db, entry.optical, "optical")
            require(identity["topology"] == flow["topology"], "dose-geometry-mismatch")
            reference, other = result["optical"], archive["optical"]
            require(all(reference.get(key) == other.get(key) for key in ("wavelengths_nm", "edges_nm"))
                    and all(reference.get(key) is None or other.get(key) is None or reference[key] == other[key]
                            for key in ("mesh_hash", "batches")), "optical-frame-basis")
            frames.append(dict(time_s=entry.time_s, source=identity))
        spec["dose"]["optical_frames"] = frames
        spec["policy"] = "Particle radiant exposure between archived optical states"
    return spec


def band_tables(tables):
    return tuple((item["band"], tuple((p["time_s"], p["fraction"]) for p in item["points"])) for item in tables)


def trajectories(data):
    tracks = []
    for record in data.get("tracks", [data]):
        summary = record["summary"]
        positions = np.asarray(record["position_m"], dtype=float)
        lengths = np.r_[0., np.cumsum(np.linalg.norm(np.diff(positions, axis=0), axis=1))]
        tracks.append(Trajectory(summary["particle_id"], summary["release_time"], summary["statistical_weight"],
                                 np.asarray(record["time_s"], dtype=float), positions,
                                 np.asarray(record["velocity_m_s"], dtype=float), lengths, {},
                                 summary["termination_status"], summary["termination_boundary"], summary["diagnostic"]))
    return TraceResult(tracks, dict(release=dict(weight_interpretation="Saved release weights")))


def distribute(result, band):
    stats = result.statistics(band)
    values, errors = result.values(band)
    return dict(statistics={k: stats[k] for k in ("mean", "mean_optical_se", "minimum", "maximum", "percentiles",
                                                 "bin_edges", "frequency", "population_weight", "denominator_weight")},
                exposure_J_m2=[float(x) if np.isfinite(x) else None for x in values],
                standard_error_J_m2=[float(x) if np.isfinite(x) else None for x in errors])


def verified_source(root, identity, kind):
    with transaction(root, False) as db:
        checked, result, artifact = source(db, identity["run"], kind)
    require(identity == checked, "dose-source-changed")
    return result, artifact


def run(root, intent, folder, cancel, progress):
    identities = intent["dose"]
    flow_data = verified_source(root, identities["flow"], "flow")[0]["trajectory"]
    if cancel.is_set():
        raise StudyCancelled()
    track = trajectories(flow_data)
    frames = identities.get("optical_frames", ())
    try:
        if frames:
            def optical_states():
                for entry in (dict(source=identities["optical"]), *frames):
                    if cancel.is_set():
                        raise StudyCancelled()
                    yield archived_trace(verified_source(root, entry["source"], "optical")[1])

            times = (0., *(entry["time_s"] for entry in frames))
            dose = analyse_optical_frames(optical_states(), times, trajectories=track, sources=identities,
                                          cancel=cancel, progress=progress)
            mesh = dose.metadata["optical_mesh"]
        else:
            optical = archived_trace(verified_source(root, identities["optical"], "optical")[1])
            schedule = tuple((p["time_s"], p["fraction"]) for p in intent.get("power_schedule", ()))
            request = DoseRequest(power_schedule=schedule, band_power_schedules=band_tables(intent.get("band_power_schedules", ())))
            dose = analyse(optical, request, trajectories=track, sources=identities,
                           cancel=cancel, progress=progress, memory_limit_mib=128, record_history=True)
            mesh = dict(nodes=len(optical.mesh.points), elements=len(optical.mesh.tetrahedra))
    except InterruptedError as exc:
        raise StudyCancelled() from exc
    except ValueError as exc:
        raise Error("particle-exposure-failed", reason=str(exc)) from exc
    path = folder/"particle-exposure.npz"
    dose.save(path)
    blob = path.read_bytes()
    all_bands = distribute(dose, None)
    spectrum = [dict(wavelength_nm=float(wavelength), **distribute(dose, i))
                for i, wavelength in enumerate(dose.wavelengths_nm)]
    observations = {key: values.tolist() for key, values in dose.observations.items()}
    dose_report = dict(inputs=identities, power_schedule=intent.get("power_schedule"), unit="J/m^2", method=dose.metadata["algorithm"], history=True,
                       spectral_weighting=dose.metadata["spectral_weighting"], band_edges_nm=dose.metadata["band_edges_nm"],
                       all_bands=all_bands, spectrum=spectrum, observations=observations, residence=flow_data["rtd"])
    if intent.get("band_power_schedules"):
        dose_report["band_power_schedules"] = intent["band_power_schedules"]
    return dict(artifact=digest(blob), dose=dose_report, mesh=mesh), blob


def history(command, blob):
    try:
        result = DoseResult.load(io.BytesIO(blob))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise Error("exposure-history-unavailable") from exc
    series = result.history
    require(series and "particle_id" in result.observations, "exposure-history-unavailable")
    track = np.flatnonzero(result.observations["particle_id"] == command.particle)
    require(len(track) == 1, "missing-particle")
    i = track.item()
    first, end = series["offsets"][i:i+2]
    exposure = series["exposure_J_m2"][first:end]
    band = command.band
    require(band is None or band < exposure.shape[1], "missing-wavelength-band")
    total = exposure.sum(axis=1)
    selected = total if band is None else exposure[:, band]
    elapsed = series["elapsed_s"][first:end]
    covered = series["covered_s"][first:end]
    require(all(np.isfinite(a).all() and a[0] == 0 and np.all(np.diff(a) >= 0)
                for a in (elapsed, covered, total, selected)) and np.all(covered <= elapsed)
            and np.all(total >= selected), "exposure-history-unavailable")
    return dict(start_s=float(series["start_s"][i]) if "start_s" in series else None,
                elapsed_s=elapsed.tolist(), covered_s=covered.tolist(), samples_J_m2=selected.tolist(),
                all_bands_J_m2=total.tolist() if band is not None else None,
                coverage=result.observations["coverage"][i], particle=command.particle, band=band)
