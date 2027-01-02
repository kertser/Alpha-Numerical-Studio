"""One-sided complex power from the native Helmholtz pressure field."""

from collections import defaultdict

import numpy as np

from . import quadrature
from .contracts import require


MAX_FACE_SAMPLES = 250_000
MAX_VOLUME_SAMPLES = 150_000


def prepare(sol, deck, sources=()):
    from .fields import material_constant

    if sol.sdim not in (2, 3):
        return
    damping = {domain: material_constant(deck, "Sound Damping", positive=False, domain=domain) or 0.
               for domain in sol.topo.bulk}
    if len(sol.topo.bulk) == 1 and not any(damping.values()) and not sources:
        return
    sides = quadrature.boundary_sides(sol.topo)
    if not sides or {domain for domain, _, _ in sides} != set(sol.topo.bulk):
        return
    nfaces = sum(len(cells) for triangles, _ in sides.values() for cells in triangles.values())
    if nfaces * len(sol.frames) > MAX_FACE_SAMPLES:
        return
    densities = {domain: material_constant(deck, "Density", domain=domain) for domain in sol.topo.bulk}
    if any(density is None for density in densities.values()):
        return
    loss = {}
    damped = [domain for domain, value in damping.items() if value > 0]
    ncells = sum(len(cells) for domain in damped for _, cells in sol.topo.bulk[domain])
    if ncells * len(sol.frames) <= MAX_VOLUME_SAMPLES:
        for domain in damped:
            speed = material_constant(deck, "Sound Speed", domain=domain)
            if speed is None:
                loss.clear()
                break
            loss[domain] = damping[domain]/(2*densities[domain]*speed)
    injection = prepare_injection(sol, sources)
    return [
        (domain, boundary, neighbor, densities[domain],
         [(kind, np.asarray(cells)) for kind, cells in triangles.items()],
         [(kind, np.asarray(list(cells.values()))) for kind, cells in tetrahedra.items()])
        for (domain, boundary, neighbor), (triangles, tetrahedra) in sorted(sides.items())
    ], loss, bool(damped), injection


def prepare_injection(sol, sources):
    if not sources:
        return []
    domains = [(domain, item) for item in sources for domain in item["domains"]]
    if sum(len(cells) for domain, _ in domains for _, cells in sol.topo.bulk[domain]) > MAX_VOLUME_SAMPLES:
        return
    xyz = sol.topo.nodes * sol.scale
    revolved = sol.sdim == 2 and bool(sol.meta.get("axi"))
    weighted = []
    for domain, source in domains:
        integrated = quadrature.nodal_weights(xyz, sol.topo.bulk[domain], revolved)
        if integrated is None:
            return
        weights, measure = integrated
        if not np.isfinite(measure) or measure <= 0:
            return
        ids = np.flatnonzero(weights)
        weighted.append((domain, source, ids, weights[ids], measure))
    return weighted


def source_work(values, injection, suffix, measure_key):
    rows = []
    total = 0j
    for domain, source, ids, weights, measure in injection:
        strength = complex(source["source_real_per_s"], source["source_imag_per_s"])
        work = complex(.5 * np.dot(weights, values[ids]) * strength.conjugate())
        rows.append({key: val for key, val in source.items() if key != "domains"}
                    | {"domain": domain, measure_key: measure,
                       f"active_{suffix}": work.real, f"reactive_{suffix}": work.imag})
        total += work
    if np.isfinite(total):
        return rows, total


def power_absorption(xyz, bulk, pressure, coefficients, revolved):
    deposited = 0.
    try:
        for domain, coefficient in coefficients.items():
            for kind, cells in bulk[domain]:
                for ids, measure, shape in quadrature.weighted_basis(xyz, [(kind, cells)], revolved):
                    nodal = pressure[ids]
                    if kind == 4:
                        # Exact unit-simplex mass moments for a linear phasor squared.
                        intensity = (np.sum(np.abs(nodal)**2, axis=1) + np.abs(nodal.sum(axis=1))**2)/20
                        deposited += coefficient*float(measure[:, 0] @ intensity)
                    else:
                        deposited += coefficient*float(np.sum(measure*np.abs(nodal @ shape.T)**2))
    except ValueError:
        return
    if np.isfinite(deposited):
        return deposited


def balance(sol, frame, pressure, prepared):
    sides, loss, damped, injection = prepared
    xyz = sol.topo.nodes * sol.scale
    meridian = sol.sdim == 2
    revolved = meridian and bool(sol.meta.get("axi"))
    if revolved and np.any(xyz[:, 0] < 0):
        return
    planar = meridian and not revolved
    measure_key, power_suffix = ("length_m", "W_per_m") if planar else ("area_m2", "W")
    integrate_sides = quadrature.exterior_edges if meridian else quadrature.exterior_faces
    omega = 2*np.pi*sol.frames[frame].value
    if not np.isfinite(omega) or omega <= 0:
        return
    values = pressure[:, 0] + 1j*pressure[:, 1]
    shared = defaultdict(complex)
    exterior = 0j
    rows = []
    for domain, boundary, neighbor, density, faces, owners in sides:
        area = 0.
        outward = 0j

        def integrate(ids, weights, shape, at, normals, gradient):
            nonlocal area, outward
            if revolved:
                normals = normals*(2*np.pi*at[..., :1])
            area += float(np.sum(np.linalg.norm(normals, axis=-1)*weights))
            face_pressure = values[ids] @ shape.T
            normal_velocity = 1j*np.einsum("cqd,cqd->cq", gradient, normals)/(omega*density)
            outward += complex(.5*np.einsum("q,cq,cq->", weights, face_pressure, normal_velocity.conj()))

        if not integrate_sides(xyz[:, :sol.sdim], owners, faces, integrate, gradient_of=values):
            return
        if revolved and area == 0 and outward == 0:
            # An edge on the axis has no physical surface of revolution.
            continue
        if area <= 0 or not np.isfinite([area, outward]).all():
            return
        rows.append({"domain": domain, "boundary": boundary, "neighbor": neighbor or None, "density_kg_m3": density,
                     measure_key: area, f"active_{power_suffix}": outward.real, f"reactive_{power_suffix}": outward.imag})
        if neighbor:
            shared[(boundary, min(domain, neighbor), max(domain, neighbor))] += outward
        else:
            exterior += outward
    residual = max(map(abs, shared.values()), default=None)
    if rows and np.isfinite(exterior) and (residual is None or np.isfinite(residual)):
        report = {"unit": "W/m" if planar else "W", f"exterior_active_{power_suffix}": exterior.real,
                  f"max_interface_imbalance_{power_suffix}": residual, "boundaries": rows}
        if revolved:
            report["revolved"] = True
        deposited = power_absorption(xyz, sol.topo.bulk, values, loss, revolved) if loss else None
        if deposited is not None:
            report[f"absorbed_{power_suffix}"] = deposited
        supplied = None
        if injection:
            work = source_work(values, injection, power_suffix, "area_m2" if planar else "volume_m3")
            if work is not None:
                report["sources"], supplied = work
                report[f"supplied_active_{power_suffix}"] = supplied.real
                report[f"supplied_reactive_{power_suffix}"] = supplied.imag
        if ((deposited is not None or not damped) and (injection == [] or supplied is not None)
                and (deposited is not None or supplied is not None)):
            residual = exterior.real + (deposited or 0.) - (supplied.real if supplied is not None else 0.)
            if np.isfinite(residual):
                report[f"active_balance_residual_{power_suffix}"] = residual
        return report


def spectrum(spec, result):
    """Read a frequency series of power from the sealed pressure frames."""
    from .fields import series_axis

    absorption = spec.quantity == "absorption"
    injection = spec.quantity.removeprefix("source-") if spec.quantity.startswith("source-") else None
    if absorption or injection:
        require(spec.boundary is None and (not absorption or spec.domain is None), "acoustic-power-selection")
    else:
        require(spec.domain is not None and spec.boundary is not None, "acoustic-power-selection")
    frequencies, axis_unit = series_axis(result, "frequency")
    source = result["source"]
    identity = ("project", "revision", "run", "artifact", "mesh_hash")
    samples = []
    unit = None
    for frame, (frequency, output) in enumerate(zip(frequencies, result["series"], strict=True)):
        origin = output["source"]
        require(all(origin[key] == source[key] for key in identity), "analysis-source-changed")
        report = output.get("acoustic_power")
        require(report is not None, "acoustic-power-unavailable")
        current_unit = report.get("unit", "W")
        require(current_unit in ("W", "W/m") and (unit is None or unit == current_unit), "field-mismatch")
        unit = current_unit
        suffix = "W_per_m" if unit == "W/m" else "W"
        pressure = next((record for record in output["fields"] if record["name"] == "acoustic_phasor"), None)
        require(pressure and report.get("pressure") == {key: pressure[key] for key in ("name", "hash", "mesh")}
                and pressure["frame"] == frame and pressure["mesh"] == origin["mesh_hash"], "field-mismatch")
        if absorption:
            power = report.get(f"absorbed_{suffix}")
        elif injection and spec.domain is not None:
            work = [row for row in report.get("sources", ()) if row["domain"] == spec.domain]
            require(len(work) == 1, "acoustic-power-selection")
            power = work[0].get(f"{injection}_{suffix}")
        elif injection:
            power = report.get(f"supplied_{injection}_{suffix}")
        else:
            sides = [side for side in report["boundaries"] if side["domain"] == spec.domain and side["boundary"] == spec.boundary]
            require(len(sides) == 1, "acoustic-power-selection")
            power = sides[0].get(f"{spec.quantity}_{suffix}")
        require(power is not None and np.isfinite(power), "acoustic-power-unavailable")
        samples.append(dict(frame=frame, coordinate=frequency, value=power, issue=None, source=origin,
                            pressure_hash=pressure["hash"]))
    label = {"active": "Active acoustic power", "reactive": "Reactive acoustic power",
             "absorption": "Absorbed acoustic power", "source-active": "Active source work",
             "source-reactive": "Reactive source work"}
    if absorption:
        method = "Volume absorption from the sealed Helmholtz pressure and material damping."
    elif injection:
        method = "Volume integral of half the pressure times conjugate volume injection from the sealed output."
    else:
        method = "Flux through the selected boundary evaluated from the listed fluid domain. Positive power points outward."
    return dict(kind="series", axis="frequency", axis_unit=axis_unit, source=source, samples=samples, method=method,
                acoustic_power=dict(label=label[spec.quantity], unit=unit, domain=spec.domain, boundary=spec.boundary))
