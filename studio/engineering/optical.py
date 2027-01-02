"""Supervised native Ray Optics. Keep spectral conversion in the legacy adapter."""
import io
import json
import zipfile
import math
from pathlib import Path
import sys

import numpy as np

from studio.core.optics import EvaluationGrid, Material, OpticalResult
from studio.core import optical_native, project, ray_optics
from studio.core.study_runner import StudyCancelled
from . import optical_search
from .contracts import Error, OpticalParameters, OpticalSearch, digest, require


def trace_data(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        entries = [item for item in archive.infolist()
                   if item.filename.startswith("work/") and item.filename.endswith("/result.npz")]
        require(len(entries) == 1 and entries[0].file_size <= 64 << 20, "invalid-optical-archive")
        return archive.read(entries[0])


def archived_trace(blob, *, load_mesh=True):
    optical = OpticalResult.load(io.BytesIO(trace_data(blob)), load_mesh=load_mesh)
    optical.validate_physical()
    return optical


def path_ranking(blob, band, page):
    from studio.core.optics import PATH_TYPES

    trace = archived_trace(blob, load_mesh=False)
    require(band is None or 0 <= band < len(trace.wavelengths_nm), "missing-optical-band")
    codes, powers, counts = trace.path_codes, trace.path_power, trace.path_rays
    if codes is None:
        return dict(available=False)
    require(codes.ndim == 2 and 1 < codes.shape[1] <= 257 and 0 <= len(codes) <= 10001
            and codes.dtype.kind in "iu" and powers.shape == (*trace.balances.shape[:2], len(codes))
            and counts.shape == (len(codes), len(trace.wavelengths_nm)) and counts.dtype.kind in "iu"
            and np.all(powers >= 0) and np.all(counts >= 0), "invalid-optical-paths")
    depth = codes.shape[1] - 1
    events = codes[:, -1]
    require(np.all((-1 <= events) & (events <= depth + 1)) and np.count_nonzero(events < 0) <= 1,
            "invalid-optical-paths")
    recorded = codes[:, :-1][np.arange(depth) < events[:, None]]
    require(np.all(recorded >= 0) and np.all(recorded % 16 < len(PATH_TYPES)), "invalid-optical-paths")
    emitted = trace.balances[..., 0]
    terminal = powers.sum(axis=-1)
    terminal_bound = trace.balances[..., 1] + trace.balances[..., 3]
    require(np.all(terminal - terminal_bound <= emitted*1e-8), "invalid-optical-paths")
    batches = powers.sum(axis=1) if band is None else powers[:, band]
    total = terminal.sum(axis=1) if band is None else terminal[:, band]
    launch = float((emitted.sum(axis=1) if band is None else emitted[:, band]).mean())
    count = int(np.count_nonzero(batches.mean(axis=0) > 0))
    size = 32
    page = min(page, max(0, (count-1)//size))
    rows = trace.paths(size, band, offset=page*size, positive=True)
    if len(total) < 2:
        for row in rows:
            row["standard_error_W"] = None
    return dict(available=True, band=band, depth=depth, count=count, page=page, page_size=size,
                rows=rows, emitted_W=launch, terminal_W=float(total.mean()),
                terminal_se_W=float(total.std(ddof=1)/np.sqrt(len(total))) if len(total) > 1 else None)


def domain_absorption(scores, balance, domains, volumes):
    """Group the extensive tallies within each native batch before estimating uncertainty."""
    require(scores.ndim == 3 and scores.shape[:2] == balance.shape and scores.shape[-1:] == domains.shape
            and domains.shape == volumes.shape and np.isfinite(volumes).all() and np.all(volumes > 0)
            and np.all(scores >= 0), "invalid-optical-archive")
    labels, indices = np.unique(domains, return_inverse=True)
    volume = np.bincount(indices, weights=volumes)
    grouped = np.array([[np.bincount(indices, weights=band, minlength=len(labels)) for band in batch]
                        for batch in scores])
    require(np.allclose(grouped.sum(axis=-1), balance, rtol=1e-8, atol=0), "invalid-optical-archive")
    combined = grouped.sum(axis=1)
    band_mean = grouped.mean(axis=0)
    mean = combined.mean(axis=0)
    if len(scores) > 1:
        band_se = grouped.std(axis=0, ddof=1) / math.sqrt(len(scores))
        se = combined.std(axis=0, ddof=1) / math.sqrt(len(scores))
    else:
        band_se = se = None
    return {int(domain): dict(volume_m3=float(volume[i]), mean_W=float(mean[i]), band_W=band_mean[:, i].tolist(),
                              se_W=float(se[i]) if se is not None else None,
                              band_se_W=band_se[:, i].tolist() if band_se is not None else None)
            for i, domain in enumerate(labels)}


def medium_spectra(blob):
    """Read coefficients and volume tallies on the exact archived mesh and wavelengths."""
    try:
        data = trace_data(blob)
        result = OpticalResult.load(io.BytesIO(data), load_mesh=False)
        result.validate_physical()
        # The archived cell mapping and vertices suffice for volumes. No
        # adjacency, point locator or reconstructed VTK mesh is needed.
        with np.load(io.BytesIO(data), allow_pickle=False) as saved:
            domains, points, tetrahedra = saved["domains"], saved["points"], saved["tetrahedra"]
        require(tetrahedra.ndim == 2 and tetrahedra.shape == (len(domains), 4)
                and points.ndim == 2 and points.shape[1] == 3 and np.all(tetrahedra >= 0)
                and np.all(tetrahedra < len(points)), "invalid-optical-archive")
        vertices = points[tetrahedra]
        volumes = np.abs(np.linalg.det(vertices[:, 1:] - vertices[:, :1])) / 6
        power = domain_absorption(result.scores[..., 1], result.balances[..., 2], domains, volumes)
        records = result.metadata["case"]["materials"]
        metadata = result.metadata["case"].get("metadata", {})
        losses = metadata.get("domain_loss", {})
        scattering_sources = metadata.get("domain_scattering_sources", {})
        require(records and set(map(int, records)) == set(power), "invalid-optical-archive")
        media = []
        for domain in sorted(map(int, records)):
            material = Material(**records[str(domain)])
            entry = dict(domain=domain, label=material.name, provenance=material.provenance,
                         coefficients=material.coefficients(result.wavelengths_nm)[:, :4].tolist(),
                         loss=losses.get(str(domain)), absorbed=power[domain])
            if str(domain) in scattering_sources:
                entry["scattering_source"] = scattering_sources[str(domain)]
            media.append(entry)
        return dict(media=media, emitted_band_W=result.balances[..., 0].mean(axis=0).tolist(),
                    batches=len(result.scores), result_identity=result.identity())
    except (IndexError, KeyError, TypeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        raise Error("invalid-optical-archive", reason=str(exc)) from exc


def volume_errors(batches, shape):
    """Integrate extensive voxel contributions within each batch before computing SE."""
    require(len(batches) > 1 and batches.shape[1:] == (math.prod(shape),), "invalid-optical-grid")
    spatial = batches.reshape(len(batches), *shape)

    def error(sample):
        se = sample.std(axis=0, ddof=1) / math.sqrt(len(sample))
        require(np.isfinite(se).all(), "invalid-optical-grid")
        return se.tolist()

    return dict(total=error(batches.sum(axis=1)),
                slices=[error(spatial.sum(axis=tuple(i for i in (1, 2, 3) if i != axis)))
                        for axis in (1, 2, 3)])


def optical_volume(blob, quantity, band, duration_s=None):
    """Full voxel averages in original C order, with z varying fastest."""
    try:
        result = archived_trace(blob, load_mesh=False)
        grid = EvaluationGrid(**result.metadata["case"]["evaluation_grid"])
        grid.validate()
        require(math.prod(grid.shape) <= 65536 and max(grid.shape) <= 128, "invalid-optical-grid")
        require(band is None or 0 <= band < len(result.wavelengths_nm), "missing-optical-band")
        extra = {}
        if duration_s is None:
            mean, se = result.grid_values(quantity, band)
        else:
            from studio.core.dose import DoseRequest, analyse

            kind = "fluence" if quantity == "fluence_rate" else "absorbed_volume"
            try:
                exposure = analyse(result, DoseRequest("volume", kind, duration_s, "voxels"),
                                   memory_limit_mib=128)
                mean, se = exposure.values(band)
                stats = exposure.statistics(band)
            except ValueError as exc:
                raise Error("exposure-input", reason=str(exc)) from exc
            extra = dict(duration_s=duration_s, distribution={k: stats[k] for k in (
                "mean", "mean_optical_se", "median", "bin_edges", "frequency", "histogram_cdf")})
        require(mean.size == math.prod(grid.shape) and np.isfinite(mean).all() and np.isfinite(se).all(),
                "invalid-optical-grid")
        errors = None
        if quantity == "absorbed_power_density":
            if duration_s is None:
                raw = result.grid_scores[..., 1]
                samples = raw.sum(axis=1) if band is None else raw[:, band]
            else:
                samples = exposure.samples(band) * grid.volume
            errors = volume_errors(samples, grid.shape)
        return dict(origin_m=grid.origin, spacing_m=grid.spacing, shape=grid.shape, integral_se=errors,
                    mean=mean.ravel().tolist(), standard_error=se.ravel().tolist(),
                    quantity=quantity, band=band, **extra)
    except (KeyError, TypeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        raise Error("invalid-optical-archive") from exc


def detector_spectrum(blob, index):
    """Use only an archived detector, preserving its direction and spectral response."""
    try:
        result = archived_trace(blob)
        detectors = result.metadata["case"]["metadata"]["detectors"]
        require(0 <= index < len(detectors), "missing-detector")
        item = detectors[index]
        data = result.detector(item["boundaries"], item["response"], measurement=item["measurement"],
                               axis=item["axis"], spectrum=True)
        exterior = item.get("exterior")
        if exterior is None:
            mesh = result.mesh
            faces = np.flatnonzero(np.isin(mesh.face_labels, item["boundaries"]))
            exterior = bool(np.isin(faces, mesh.face_ids[mesh.neighbours < 0]).all())
        return dict(data, detector=index, boundaries=item["boundaries"], measurement=item["measurement"],
                    axis=item["axis"], exterior=exterior, wavelengths_nm=result.wavelengths_nm.tolist())
    except (KeyError, TypeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        raise Error("invalid-optical-archive") from exc


def detector_profile(spec, optical):
    from studio.core.spectral_response import HC, ResponseProfile

    require(spec.detector < len(optical["detectors"]), "missing-detector")
    require(optical["detectors"][spec.detector].get("measurement") != "net transmitted along axis",
            "detector-input", reason="Select a one-way measurement for detector calibration.")
    try:
        if not spec.profile_source.strip():
            raise ValueError("Identify the calibration and operating conditions.")
        edges = optical.get("edges_nm")
        if edges and not spec.use_band_centres:
            raise ValueError("Accept evaluation at band centres for this integrated spectrum.")
        rows = []
        for i, line in enumerate(spec.spectrum.splitlines(), 1):
            if not line.strip():
                continue
            try:
                wavelength, value = map(float, line.replace(",", " ").split())
            except ValueError as exc:
                raise ValueError(f"Row {i} needs wavelength in nm and response.") from exc
            if not math.isfinite(wavelength) or not math.isfinite(value):
                raise ValueError(f"Use finite numbers in row {i}.")
            if spec.response != "responsivity" and not 0 <= value <= 1:
                raise ValueError(f"Enter a fraction from 0 to 1 in row {i}.")
            rows.append((wavelength, value))
        units = "A/W" if spec.response == "responsivity" else "1"
        identity = digest([spec.response, rows, spec.profile_source])
        profile = ResponseProfile(spec.response, "absolute_coefficient", units, tuple(rows),
                                  source=spec.profile_source, profile_id=identity[:32])
        wavelengths = np.asarray(optical["wavelengths_nm"])
        factors = profile.evaluate(wavelengths, band_extents_nm=edges)
        if spec.response == "quantum_efficiency":
            factors = factors * (1.602176634e-19 * wavelengths * 1e-9 / HC)
        if not np.isfinite(factors).all():
            raise ValueError("Check response magnitudes.")
        return factors, profile.digest()
    except ValueError as exc:
        raise Error("detector-input", reason=str(exc)) from exc


def detector_signal(spec, result, blob):
    optical = result["optical"]
    factors, profile_hash = detector_profile(spec, optical)
    try:
        trace = archived_trace(blob)
        if len(trace.scores) < 4:
            raise Error("detector-input", reason="Quantitative calibration requires at least four independent batches.")
        trace.require_resolved()
        item = trace.metadata["case"]["metadata"]["detectors"][spec.detector]
        require(trace.wavelengths_nm.tolist() == optical["wavelengths_nm"] and
                trace.metadata["case"]["metadata"].get("spectral_edges_nm") == optical.get("edges_nm"),
                "analysis-source-changed")
        options = dict(measurement=item["measurement"], axis=item["axis"])
        # The user table replaces any original weighting. Start with raw crossings.
        bands = trace.detector(item["boundaries"], spectrum=True, **options)
        with np.errstate(over="raise", invalid="raise"):
            signal = trace.detector(item["boundaries"], response=factors, **options)
            contributions = factors * bands["band_W"]
        require(np.isfinite([signal["power"], signal["standard_error"], *contributions]).all(),
                "invalid-detector-signal")
        return dict(kind="detector", source=spec.source.model_dump(), detector=spec.detector,
                    label=item["label"], measurement=signal["measurement"], profile_hash=profile_hash,
                    wavelengths_nm=optical["wavelengths_nm"], edges_nm=optical.get("edges_nm"),
                    raw_W=bands["band_W"], factors=factors.tolist(), contributions=contributions.tolist(),
                    unit="W" if spec.response == "transmission" else "A", total=signal["power"],
                    standard_error=signal["standard_error"],
                    method=("Linear interpolation at " + ("band centres" if optical.get("edges_nm") else "line wavelengths")
                            + ". Calibration replaces prior detector weighting on the same crossings. "
                            "Sum within each batch before estimating optical standard error. Calibration uncertainty excluded."))
    except FloatingPointError as exc:
        raise Error("detector-input", reason="Response is too large to evaluate.") from exc
    except (IndexError, KeyError, TypeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        raise Error("invalid-optical-archive", reason=str(exc)) from exc


def profile():
    source = Path(optical_native.__file__).with_name("optical_kernel.cpp")
    packaged = getattr(sys, "frozen", False)
    binary = optical_native.library_path() if packaged else source
    return dict(solver="optical", profile="Native CPU optical transport",
                binary=digest(binary.read_bytes()), processes=1,
                compiler=None if packaged else digest(optical_native.compiler_path().read_bytes()))


def absorption_samples(loss, wavelengths):
    # Interpolate the supplied quantity, then convert kappa at the actual
    # wavelength. Interpolating already converted coefficients changes the law.
    from studio.core.optics import Material
    key = "kappa" if loss["quantity"] == "kappa" else "absorption"
    try:
        material = Material(**{key: loss["samples_nm"]})
        return material.coefficients(wavelengths)[:, 1]
    except ValueError as exc:
        raise Error("invalid-optical-loss", reason=str(exc)) from exc


def configure(step, settings: OpticalParameters):
    wavelengths = [line.wavelength_nm for line in settings.lines]
    require(wavelengths == sorted(set(wavelengths)), "increasing-wavelengths-required")
    require(math.prod(settings.grid) <= 65536 and settings.packets >= settings.batches
            and settings.packets % settings.batches == 0, "invalid-optical-budget")
    if settings.exposure:
        exposure = settings.exposure
        require((exposure.scoring == "detectors") == (exposure.quantity in ("incident", "absorbed_surface")),
                "invalid-exposure-quantity")
    interval = settings.interval
    if interval:
        from studio.core.optical_spectrum import automatic_edges, window_weights
        lo, hi, width = interval.minimum_nm, interval.maximum_nm, interval.width_nm
        require(wavelengths[0] <= lo < hi <= wavelengths[-1], "optical-window-coverage")
        require((hi-lo)/width <= 16, "optical-band-limit")
        edges = automatic_edges(lo, hi, width)
        centres = edges[:-1] + np.diff(edges)/2
        require(len(centres) <= 16 and np.all(np.diff(centres) > 0), "optical-band-limit")
        try:
            weights, _, _ = window_weights([[r.wavelength_nm, r.weight] for r in settings.lines],
                                            interval.interpretation, centres, edges)
        except ValueError as exc:
            raise Error("invalid-optical-spectrum", reason=str(exc)) from exc
        require(weights.sum() > 0, "empty-optical-window")
        step.props.update(spectral_mode="range", range_min_nm=str(lo), range_max_nm=str(hi), band_max_nm=str(width))
    else:
        require(all(r.weight > 0 for r in settings.lines), "empty-optical-line")
        step.props["spectral_mode"] = "legacy"
    if settings.loss:
        loss = settings.loss
        require(loss.citation.strip() and not any(line.absorption_per_m for line in settings.lines),
                "conflicting-optical-loss")
        targets = [lo, *centres, hi] if interval else wavelengths
        absorption_samples(loss.model_dump(), targets)
    step.meta["optical"] = settings.model_dump(exclude={"study", "op"})
    step.props.update(wavelengths=" ".join(map(str, wavelengths)), packets=settings.packets,
                      batches=settings.batches, seed=settings.seed, threads=settings.threads, path_depth=settings.path_depth,
                      mesh_size=settings.mesh_size, mesh="preset", grid="fit", grid_by="counts",
                      memory_mode="manual", memory_limit_mb=512, grid_counts=" ".join(map(str, settings.grid)))


def set_table(node, table):
    # The public command carries data only. No caller controls a worker path.
    from studio.core.optics import parse_ray_text
    text = table.text
    require(len(text.encode()) <= 131072, "ray-table-limit")
    try:
        _, _, _, wavelength = parse_ray_text(text, strict=True)
    except ValueError as exc:
        raise Error("invalid-ray-table", reason=str(exc)) from exc
    node.meta.update(rays=table.model_dump(), ray_digest=digest(text.encode()),
                     wavelengths=None if wavelength is None else sorted(set(wavelength.tolist())))
    node.props.update(unit={"m":"1", "mm":"0.001", "cm":"0.01", "um":"1e-6"}[table.length_unit])


def set_source_spectrum(node, spectrum):
    from studio.core.optical_spectrum import samples

    if spectrum is None:
        node.meta.pop("source_spectrum", None)
        return
    require(spectrum.citation.strip(), "source-spectrum-citation")
    require(spectrum.interpretation == "lines" or len(spectrum.samples_nm) > 1, "source-spectrum-density")
    try:
        samples(spectrum.samples_nm)
    except ValueError as exc:
        raise Error("invalid-optical-spectrum", reason=str(exc)) from exc
    node.meta["source_spectrum"] = spectrum.model_dump()


def set_coating(node, coating):
    node.meta.pop("coating", None)
    node.props.update(film=False, layers=[], scatter="none")
    for law in ("brdf", "btdf"):
        for key in ("A", "B", "g"):
            name = f"{law}_{key}"
            node.props[name] = node.type.prop(name).default
    if coating is None:
        return
    node.meta["coating"] = coating.model_dump()
    node.props.update(film=bool(coating.layers),
                      layers=[dict(n=str(r.n), k=str(r.k), thickness=str(r.thickness_nm))
                              for r in coating.layers])
    laws = [law for law in ("brdf", "btdf") if getattr(coating, law)]
    if laws:
        node.props["scatter"] = "both" if len(laws) == 2 else laws[0]
    for law in laws:
        for key, value in getattr(coating, law).model_dump().items():
            node.props[f"{law}_{key}"] = str(value)


def check_coating(node, total):
    # Constant laws have the same integrated scatter budget in every band.
    from studio.core.optics import Surface
    data = node.meta["coating"]
    try:
        Surface(specular=total, brdf=data["brdf"], btdf=data["btdf"]).coefficients([550.])
    except ValueError as exc:
        raise Error("invalid-optical-scatter", reason=str(exc)) from exc


def set_phase(node, phase):
    from studio.core.optics import Material
    if phase is None:
        node.meta.pop("volume_phase", None)
        node.props.update(phase="auto", phase_table="")
        return
    require((phase.law == "tabulated") == (phase.table is not None), "invalid-phase-table")
    try:
        Material(phase=phase.law, phase_table=phase.table).phase_distribution()
    except ValueError as exc:
        raise Error("invalid-phase-table", reason=str(exc)) from exc
    node.meta["volume_phase"] = phase.model_dump()
    node.props.update(phase=phase.law, phase_table=json.dumps(phase.table) if phase.table else "")


def medium_loss_record(loss):
    require(loss.citation.strip(), "invalid-optical-loss")
    table = loss.model_dump()
    absorption_samples(table, [row[0] for row in loss.samples_nm])
    return table


def medium_scattering_record(table):
    from studio.core.optics import spectral

    require(table.citation.strip(), "invalid-optical-scattering")
    try:
        spectral(table.samples_nm, [row[0] for row in table.samples_nm], "Scattering coefficient")
    except ValueError as exc:
        raise Error("invalid-optical-scattering", reason=str(exc)) from exc
    return table.model_dump()


def set_medium_loss(node, loss):
    if loss is None:
        node.meta.pop("medium_loss", None)
    else:
        node.meta["medium_loss"] = medium_loss_record(loss)


def set_medium_scattering(node, table):
    if table is None:
        node.meta.pop("medium_scattering", None)
    else:
        node.meta["medium_scattering"] = medium_scattering_record(table)


def set_index(node, name, card=None):
    from studio.core.optical_library import OPTICAL_LIBRARY
    saved = node.meta.get("dispersion")
    if card is not None:
        from .personal import validate
        validate([card])
        table = json.dumps(card.index_nm, separators=(",", ":"))
        node.props.update(n=table, provenance=card.citation)
        node.meta["dispersion"] = dict(name=card.name, provenance=card.citation,
                                       wavelength=[card.index_nm[0][0], card.index_nm[-1][0]],
                                       digest=digest(table), index_card=card.model_dump(exclude_none=True))
    elif name is None:
        node.meta.pop("dispersion", None)
        node.props["provenance"] = ""
    elif not saved or saved.get("index_card") or saved["name"] != name:
        require(name in OPTICAL_LIBRARY, "unsupported-library")
        record = OPTICAL_LIBRARY[name]
        node.props.update(n=record["n"], provenance=record["provenance"])
        node.meta["dispersion"] = dict(name=name, provenance=record["provenance"],
                                       wavelength=record["range_nm"], digest=digest(record["n"]))


def issues(model, study, scope, ids):
    from .science import connected_domains, detector_boundary_allowed

    comp = model.component
    ph = comp.child("physics.optics")
    if len(list(connected_domains(scope))) != 1 or any(len(face["up"]) > 2 for face in scope["entities"]["boundary"]):
        yield "Use one connected optical region with conforming interfaces."
    step = study and study.child("study.raytrace")
    if not step:
        yield "Create a Ray Tracing study."
    boundaries = {item["number"]: item["up"] for item in scope["entities"]["boundary"]}
    exterior = {key for key, owners in boundaries.items() if len(owners) == 1}
    detectors = [n for n in ph.children if n.kind == "optics.detector" and n.enabled and n.meta.get("assignment")]
    domains = {item["number"] for item in scope["entities"]["domain"]}
    background = ph.child("optics.medium")
    assigned = set()
    media = []
    for medium in ph.children:
        if medium.kind != "optics.medium" or not medium.enabled or not medium.meta.get("assignment"):
            continue
        selection = set(medium.selection.entities)
        if not selection or not selection <= domains:
            yield f"Select the optical domains for {medium.label}."
        if assigned.intersection(selection):
            yield "Assign at most one optical medium override to each domain."
        assigned.update(selection)
        media.append(medium)
    if domains - assigned:
        if not background.meta.get("configured"):
            yield "Set the background optical medium for the remaining domains."
        else:
            media.append(background)
    if step:
        from studio.core.optical_spectrum import source_band_weights
        from studio.core.optics import spectral
        values = ray_optics._Values(model)
        wavelengths, _, edges = ray_optics.study_spectrum(values, step)
        coverage = wavelengths if edges is None else [edges[0], *wavelengths, edges[-1]]
        for medium in media:
            if data := medium.meta.get("dispersion"):
                require(data["digest"] == digest(medium.get("n")), "optical-index-mismatch")
                try:
                    spectral(values.spectral(medium.get("n"), data["name"]), wavelengths, data["name"])
                except ValueError as exc:
                    yield f"{medium.label} · {exc}"
            if loss := medium.meta.get("medium_loss"):
                try:
                    absorption_samples(loss, coverage)
                except Error as exc:
                    yield f"{medium.label} · {exc.details.get('reason', str(exc))}"
            if scattering := medium.meta.get("medium_scattering"):
                try:
                    spectral(scattering["samples_nm"], coverage, "Scattering coefficient")
                except ValueError as exc:
                    yield f"{medium.label} · {exc}"
        settings = step.meta["optical"]
        active = [node for node in ph.children if node.enabled and node.meta.get("configured")
                  and node.kind in ("optics.surfsrc", "optics.regsrc", "optics.raysrc")]
        covers_study = False
        for source in active:
            if not (spectrum := source.meta.get("source_spectrum")):
                covers_study = True
                continue
            try:
                weights, _, _ = source_band_weights(spectrum, wavelengths, edges)
                covers_study |= bool(weights.any())
            except ValueError as exc:
                covers_study = True  # the per-source error already explains why the study is blocked
                yield f"{source.label} · {exc}"
        if active and not covers_study:
            yield "No source emits power within the selected study interval."
        if settings.get("search"):
            try:
                optical_search.validate_search(model, ids, OpticalSearch.model_validate(settings["search"]))
            except Error:
                yield "Check the optimization bounds, start values and detector under Ray Tracing."
        exposure = settings.get("exposure")
        if exposure and exposure["scoring"] == "detectors":
            count = sum(set(n.selection.entities) <= exterior for n in detectors)
            if not 1 <= count <= 16:
                yield "Assign 1 to 16 detectors to exterior faces for surface exposure."
    files = [n for n in ph.children if n.kind == "optics.raysrc"]
    if len({n.meta["rays"]["exterior"] for n in files}) > 1:
        yield "Choose the same exterior medium for all ray tables."
    if not any(n.meta["rays"]["exterior"] == "ambient" for n in files) and any(
            n.kind == "optics.detector" and n.get("measurement") == "entered" for n in ph.children):
        yield "Use an ambient exterior ray table to measure entering power."
    if step and files:
        from studio.core.optics import nearest_ray_bands
        settings = step.meta["optical"]
        if settings.get("interval"):
            yield "Use discrete wavelengths for measured rays. Automatic bands require surface or region sources."
        bands = [r["wavelength_nm"] for r in settings["lines"]]
        if len(bands) > 1 and any(n.meta["wavelengths"] is None for n in files):
            yield "Use one spectral line or supply a wavelength for every ray."
        for n in files:
            if np.any(nearest_ray_bands(n.meta["wavelengths"] or [], bands) < 0):
                yield f"Match every wavelength of {n.label} to a study line within 0.5 nm."
    if not files and not any((n.kind == "optics.surfsrc" and n.meta.get("assignment")) or
               (n.kind == "optics.regsrc" and n.meta.get("configured")) for n in ph.children):
        yield "Add an interior region source or assign a surface source to an exterior face."
    finished = set()
    for node in ph.children:
        if node.kind == "optics.finish" and node.meta.get("assignment"):
            if finished.intersection(node.selection.entities):
                yield "Assign only one optical finish to each face."
            finished.update(node.selection.entities)
        if node in detectors:
            mode = node.get("measurement")
            if any(not detector_boundary_allowed(mode, len(boundaries.get(face, ()))) for face in node.selection.entities):
                yield f"{node.label} · review faces for the selected measurement."
        elif node.kind == "optics.surfsrc" and node.meta.get("assignment") and (domain := node.meta.get("emitting_domain")):
            if any(domain not in boundaries.get(face, ()) for face in node.selection.entities):
                yield f"{node.label} · select a domain adjacent to every emitting face."
        elif (node.kind in ("optics.surfsrc", "optics.finish") and node.meta.get("assignment")
              and not set(node.selection.entities) <= exterior):
            yield "Use exterior faces for optical sources and finishes."


def bind(model, inputs, work, ids):
    from .science import DETECTOR_AXIS, DETECTOR_DIRECTIONS

    step = ray_optics.raytrace_step(model.studies()[0])
    search = step.meta["optical"].get("search")
    varying = optical_search.bind_search(model, ids, search) if search else set()
    lines = step.meta["optical"]["lines"]
    interval = step.meta["optical"].get("interval")
    ph = model.component.child("physics.optics")
    for node in ph.children:
        if node.kind == "optics.raysrc":
            data = node.meta["rays"]["text"].encode()
            require(digest(data) == node.meta["ray_digest"], "ray-table-mismatch")
            ph.props["exterior"] = node.meta["rays"]["exterior"]
            path = work/("rays-"+str(ph.children.index(node))+".csv")
            with path.open("xb") as output:
                output.write(data)
            node.props["file"] = str(path)
        if node.kind == "optics.medium":
            node.props.update(src="user", kappa="")
            # Domain overrides use their own attenuation.
            if not node.meta.get("assignment"):
                loss = step.meta["optical"].get("loss")
                node.props["absorption"] = "0"
                if loss:
                    key = "kappa" if loss["quantity"] == "kappa" else "absorption"
                    node.props[key] = json.dumps(loss["samples_nm"])
                else:
                    node.props["absorption"] = (json.dumps([[r["wavelength_nm"], r["absorption_per_m"]]
                                                for r in lines]) if len(lines)>1 else str(lines[0]["absorption_per_m"]))
        if node.kind in ("optics.surfsrc", "optics.regsrc") and not node.meta.get("source_spectrum"):
            if interval:
                node.props.update(spectrum_mode=interval["interpretation"], power_reference=interval["reference"])
            node.props.update(spectrum=json.dumps([[r["wavelength_nm"], r["weight"]]
                              for r in lines]) if len(lines)>1 else "1")
        if node.kind == "optics.regsrc":
            from .science import REGION_VECTORS
            facts = inputs[node.tag]
            for vector in REGION_VECTORS:
                if vector+"_x" in facts:
                    node.props[vector] = " ".join(format(facts[vector+"_"+axis]["si"], ".17g") for axis in "xyz")
            node.props["power"] = format(facts["power"]["si"], ".17g")
            continue
        if node.kind == "optics.detector" and node.get("measurement") in DETECTOR_DIRECTIONS:
            node.props["axis"] = " ".join(format(inputs[node.tag][key]["si"], ".17g") for key in DETECTOR_AXIS)
            continue
        for key, fact in inputs.get(node.tag, {}).items():
            if str(node.get(key)).strip() not in varying:
                node.props[key] = format(fact["si"], ".17g")
        if node.kind == "optics.medium":
            if loss := node.meta.get("medium_loss"):
                node.props["absorption"] = "0"
                key = "kappa" if loss["quantity"] == "kappa" else "absorption"
                node.props[key] = json.dumps(loss["samples_nm"])
            if scattering := node.meta.get("medium_scattering"):
                node.props["scattering"] = json.dumps(scattering["samples_nm"])


def exposures(model, result, folder, cancel):
    from studio.core.dose import DoseRequest, analyse
    study = model.studies()[0]
    settings = ray_optics.raytrace_step(study).meta["optical"].get("exposure")
    if not settings:
        return []
    scoring = settings["scoring"]
    surface = scoring == "detectors"
    targets = ([detector for detector in result.metadata["case"]["metadata"]["detectors"] if detector.get("exterior", True)]
               if surface else [dict(label="Optical tetrahedra" if scoring == "cells" else "Measurement voxels", boundaries=[])])
    reports = []
    for i, target in enumerate(targets):
        request = DoseRequest("surface" if surface else "volume", settings["quantity"], settings["duration_s"],
                              "cells" if surface else scoring, tuple(map(int, target["boundaries"])))
        try:
            field = analyse(result, request, sources=dict(optical_study=study.tag, label=target["label"]),
                            cancel=cancel, memory_limit_mib=128)
        except InterruptedError as exc:
            raise StudyCancelled() from exc
        stats = field.statistics()
        name = f"exposure-{i+1}.npz"
        field.save(Path(folder)/name)
        if cancel.is_set():
            raise StudyCancelled()
        reports.append(dict(label=target["label"], duration_s=request.duration_s, file=name,
                            weighting=field.metadata["weighting"], identity=field.identity(),
                            **{k: stats[k] for k in ("unit", "quantity", "mean", "mean_optical_se",
                                                    "minimum", "maximum", "percentiles", "bin_edges", "frequency")}))
    return reports


def measure(model, intent, work, folder, cancel, ids):
    meta = json.loads((Path(folder)/"meta.json").read_text())
    if meta.get("cancelled"):
        raise StudyCancelled()
    require(meta["state"] == "production", "incomplete-optical-trace")
    result = ray_optics.load_result(model, str(work), model.studies()[0])
    result.validate_physical()
    balance = result.energy_balance()
    require(result.diagnostics()["transport_resolved"] and balance["emitted_W"] > 0 and
            abs(balance["closure_W"]) < 1e-9*balance["emitted_W"], "optical-balance")
    detectors = []
    for item in result.metadata["case"]["metadata"]["detectors"]:
        reading = result.detector(item["boundaries"], item["response"],
                                  measurement=item["measurement"], axis=item["axis"])
        detectors.append(dict(label=item["label"], **reading))
    mean, error = result.grid_values("fluence_rate")
    require(np.isfinite(mean).all() and np.isfinite(error).all(), "invalid-fluence")
    exposure = exposures(model, result, folder, cancel)
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    mesh = result.mesh
    optical = dict(exposure=exposure, balance=balance, detectors=detectors, wavelengths_nm=list(map(float, result.wavelengths_nm)),
                   edges_nm=result.metadata["case"]["metadata"].get("spectral_edges_nm"),
                   batches=result.metadata["completed_batches"],
                   emitted_W=result.balances[:, :, 0].mean(axis=0).tolist(),
                   fluence_W_m2=dict(minimum=float(mean.min()), maximum=float(mean.max()),
                                     max_standard_error=float(error.max())),
                   kernel=digest(optical_native.library_path().read_bytes()),
                   mesh_hash=digest(mesh.points.tobytes()+mesh.tetrahedra.tobytes()))
    optical["emitters"] = [dict(label=item["name"], domain=item["medium"], boundaries=item["boundaries"])
                           for item in result.metadata["case"].get("sources", [])
                           if item.get("kind") == "surface" and item.get("medium") is not None]
    records = result.metadata["case"]["metadata"]["sources"]
    require(np.allclose(np.sum([row["power_W"] for row in records], axis=0), optical["emitted_W"],
                        rtol=1e-10, atol=0), "optical-source-balance")
    optical["sources"] = [dict({key: value for key, value in row.items() if key != "tag"}, source=ids[row["tag"]])
                          for row in records]
    settings = ray_optics.raytrace_step(model.studies()[0]).meta["optical"]
    if settings.get("search"):
        tags = [d["tag"] for d in result.metadata["case"]["metadata"]["detectors"]]
        optical["search"] = optical_search.measurement(folder, settings["search"], detectors, tags, ids)
        optical["search"]["units"] = model.studies()[0].child("study.opticopt").meta["design_units"]
    loss = settings.get("loss")
    if loss:
        optical["loss"] = dict(quantity=loss["quantity"], citation=loss["citation"],
                               absorption_per_m=absorption_samples(loss, result.wavelengths_nm).tolist())
    return dict(artifact=digest(blob), optical=optical,
                mesh=dict(nodes=len(mesh.points), elements=len(mesh.tetrahedra), order=1)), blob


def chemical_profiles(spec, optical):
    """The two physical factors have different meanings and independent bounds."""
    from studio.core.spectral_response import ResponseProfile

    try:
        if not spec.physical_spectrum:
            raise ValueError("Confirm the radiation has no prior spectral weighting.")
        if not spec.species.strip() or not spec.reaction.strip() or not spec.conditions.strip() or not spec.profile_source.strip():
            raise ValueError("Identify the absorber, reaction, conditions and data source.")
        edges = optical.get("edges_nm")
        if edges and not spec.use_band_centres:
            raise ValueError("Accept evaluation at band centres for this integrated spectrum.")
        rows = []
        for i, line in enumerate(spec.spectrum.splitlines(), 1):
            if not line.strip():
                continue
            try:
                w, quantum, fraction = map(float, line.replace(",", " ").split())
            except ValueError as exc:
                raise ValueError(f"Row {i} needs wavelength, quantum yield and absorption share.") from exc
            rows.append((w, quantum, fraction))
        profiles = []
        for column, (name, quantity, units) in enumerate((
                ("Quantum yield", "quantum_yield", "mol/mol absorbed photons"),
                ("Absorption share", "absorption_share", "1")), 1):
            samples = tuple((r[0], r[column]) for r in rows)
            if not np.isfinite(samples).all():
                raise ValueError("Spectral samples must be finite.")
            # These are saved inline, so the same calibration must reopen with the same identity.
            identity = digest([quantity, samples, spec.species, spec.reaction, spec.profile_source, spec.conditions])
            profile = ResponseProfile(name, quantity, units, samples, profile_id=identity[:32],
                                      applicability=spec.species, source=spec.profile_source, conditions=spec.conditions,
                                      description=spec.reaction)
            profile.evaluate(np.asarray(optical["wavelengths_nm"]), band_extents_nm=edges)
            profiles.append(profile)
        return profiles
    except ValueError as exc:
        raise Error("photochemical-input", reason=str(exc)) from exc


def chemical_faces(trace, boundaries):
    mesh = trace.mesh
    exterior = np.unique(mesh.face_ids[mesh.neighbours < 0])
    faces = np.flatnonzero(np.isin(mesh.face_labels, boundaries))
    if (len(set(boundaries)) != len(boundaries) or not np.isin(faces, exterior).all()
            or set(mesh.face_labels[faces]) != set(boundaries)):
        raise Error("photochemical-input", reason="Select distinct exterior boundary IDs from this optical archive.")
    return faces


def chemical_surface(trace, field, response, mean, error, boundaries):
    mesh = trace.mesh
    ids = field.observations["index"]
    areas = field.observations["weight"]
    labels = field.observations["entity"]
    batches = response.batches.sum(axis=1)
    rows = []
    for label in boundaries:
        keep = labels == label
        area = float(areas[keep].sum())
        amounts = batches[:, keep] @ areas[keep]
        rows.append(dict(boundary=label, area_m2=area, mean_mol_m2=float(amounts.mean()/area),
                         total_mol=float(amounts.mean()), se_mol=float(amounts.std(ddof=1)/math.sqrt(len(amounts)))))
    # The integration always uses every selected native triangle. Only the
    # interactive preview and per-triangle export have a separate size cap.
    preview = None
    if len(ids) <= 24000:
        points, inverse = np.unique(mesh.faces[ids], return_inverse=True)
        faces = np.column_stack((np.arange(1, len(ids)+1), inverse.reshape(-1, 3)))
        preview = dict(mesh=dict(points=mesh.points[points].tolist(), faces=faces.tolist()),
                       mean=mean.tolist(), standard_error=error.tolist(), area_m2=areas.tolist(),
                       boundaries=labels.tolist(), indices=ids.tolist())
    return dict(area_m2=float(areas.sum()), duration_s=field.metadata["request"]["duration_s"],
                count=len(ids), rows=rows, preview=preview)


def photochemical_amount(spec, result, blob):
    from studio.core.dose import DoseRequest, analyse
    from studio.core.photochemistry import evaluate_photochemistry

    try:
        trace = archived_trace(blob, load_mesh=bool(spec.boundaries))
        if spec.boundaries:
            chemical_faces(trace, spec.boundaries)
            request = DoseRequest("surface", "absorbed_surface", spec.duration_s, entities=tuple(spec.boundaries))
        else:
            request = DoseRequest("volume", "absorbed_volume", spec.duration_s, "voxels")
        field = analyse(trace, request, sources=spec.source.model_dump(), memory_limit_mib=128)
        response = evaluate_photochemistry(field, *chemical_profiles(spec, result["optical"]),
                                           reaction=spec.reaction, species=spec.species,
                                           physical_spectrum_confirmed=spec.physical_spectrum,
                                           use_band_centres=spec.use_band_centres, memory_limit_mib=128)
        meta = response.metadata
        stats = response.statistics()
        mean, se = response.values()
        require(np.isfinite(mean).all() and np.isfinite(se).all(), "invalid-optical-grid")
        if spec.boundaries:
            spatial = dict(surface=chemical_surface(trace, field, response, mean, se, spec.boundaries),
                           mean_mol_m2=stats["mean"])
        else:
            grid = EvaluationGrid(**field.metadata["evaluation_grid"])
            grid.validate()
            count = math.prod(grid.shape)
            require(count <= 65536 and max(grid.shape) <= 128
                    and np.array_equal(field.observations["index"], np.arange(count)), "invalid-optical-grid")
            volume = dict(origin_m=grid.origin, spacing_m=grid.spacing, shape=grid.shape,
                          mean=mean.tolist(), standard_error=se.tolist(), quantity="photochemical_amount_density",
                          band=None, duration_s=spec.duration_s, yield_hash=meta["yield_profile_sha256"],
                          share_hash=meta["share_profile_sha256"],
                          integral_se=volume_errors(response.batches.sum(axis=1) * grid.volume, grid.shape))
            spatial = dict(volume=volume, mean_mol_m3=stats["mean"])
        # Preserve correlations across wavelengths and space by integrating each batch first.
        quantities = response.batches @ field.observations["weight"]
        totals = quantities.sum(axis=1)
        if not np.isfinite(totals).all():
            raise ValueError("Integrated amount exceeds the numerical range.")
        return dict(kind="photochemistry", **spatial, source=spec.source.model_dump(), method=meta["algorithm"],
                    assumption=meta["assumptions"], uncertainty=meta["uncertainty"], evaluation=meta["evaluation"],
                    total_mol=float(totals.mean()),
                    se_mol=float(totals.std(ddof=1) / np.sqrt(len(totals))),
                    yield_hash=meta["yield_profile_sha256"], share_hash=meta["share_profile_sha256"],
                    wavelengths_nm=meta["wavelengths_nm"], yields=meta["yield_values"],
                    shares=meta["species_absorption_shares"], band_mol=quantities.mean(axis=0).tolist())
    except ValueError as exc:
        raise Error("photochemical-input", reason=str(exc)) from exc
