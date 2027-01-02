"""Boundary integrals on the original Elmer velocity triangles."""

import math

import numpy as np

from .flow_gradients import fluid_domain


SPECIES_FIELDS = {"concentration": "c", "concentration_c2": "c2"}


def line_weights(points, revolved):
    """Exact integrals of each linear basis against ds or 2πr ds."""
    tangent = points[:, 1, :2]-points[:, 0, :2]
    length = np.hypot(tangent[:, 0], tangent[:, 1])
    if revolved:
        radius = points[:, :, 0]
        return (math.pi/3)*length[:, None]*(2*radius + radius[:, ::-1])
    return np.repeat((length*.5)[:, None], 2, axis=1)


def transported(speed, weights, scalar, flux, tolerance):
    """Integrate u·n times a scalar exactly, including the radial weight.

    The endpoint interpolant of u*c exceeds its quadratic by
    s(1-s) Δu Δc. Its weighted average correction is Δu Δc / 6
    for any linear weight on [0,1].
    """
    correction = (speed[:, 1]-speed[:, 0])*(scalar[:, 1]-scalar[:, 0])/6
    rate = float((weights*(speed*scalar-correction[:, None])).sum())
    two_way = bool(speed.min() < -tolerance and speed.max() > tolerance)
    mixed = None if two_way or abs(flux) <= tolerance*weights.sum() else rate/flux
    return rate, mixed, two_way


def boundary_weights(sol):
    """Orient each exterior edge from its unique incident triangle."""
    if sol.sdim != 2 or sol.moving:
        return
    region = fluid_domain(sol)
    if region is None and len(sol.topo.bulk) != 1:
        return
    bulk = sol.topo.bulk[region] if region is not None else next(iter(sol.topo.bulk.values()))
    if not all(kind == 2 for kind, _ in bulk) or sum(len(block) for _, block in bulk) > 150000:
        return
    xyz = sol.topo.nodes * sol.scale
    revolved = bool(sol.meta.get("axi"))
    if revolved and np.any(xyz[:, 0] < 0):
        return
    exterior = {}
    for number, blocks in sol.topo.bnd.items():
        if number <= 0 or not all(kind == 1 for kind, _ in blocks):
            return
        for _, cells in blocks:
            for a, b in cells:
                key = (min(a, b), max(a, b))
                if key in exterior:
                    return
                exterior[key] = []
    for _, triangles in bulk:
        for a, b, c in triangles:
            for i, j, k in ((a,b,c), (b,c,a), (c,a,b)):
                adjacent = exterior.get((min(i, j), max(i, j)))
                if adjacent is not None:
                    adjacent.append(k)
    if not exterior or any(len(nodes) > 1 for nodes in exterior.values()):
        return
    boundaries = []
    for number, blocks in sorted(sol.topo.bnd.items()):
        cells = np.vstack([block for _, block in blocks])
        neighbors = [exterior[min(a,b), max(a,b)] for a,b in cells]
        if not any(neighbors):
            if region is None:
                return
            continue
        if not all(neighbors):
            return
        opposite = [nodes[0] for nodes in neighbors]
        points = xyz[cells, :2]
        tangent = points[:, 1]-points[:, 0]
        normal = np.column_stack((tangent[:, 1], -tangent[:, 0]))
        inner = xyz[opposite, :2]-points[:, 0]
        orientation = np.sign((normal*inner).sum(axis=1))
        if not orientation.all():
            return
        normal *= (-orientation/np.linalg.norm(normal, axis=1))[:, None]
        weights = line_weights(points, revolved)
        measure = float(weights.sum())
        if measure == 0:
            continue  # the symmetry axis has zero revolved area
        boundaries.append((int(number), cells, normal, weights, measure))
    if boundaries:
        return revolved, boundaries


def boundary_labels(flow):
    names = {}
    for node in flow.children:
        if (node.enabled and node.kind in {"spf.inlet", "spf.outlet", "spf.open", "spf.symmetry", "spf.wall"}
                and node.selection and not node.selection.all and node.selection.level == "boundary"
                and isinstance(node.label, str) and node.label.strip()):
            for number in node.selection.entities:
                names.setdefault(number, set()).add(node.label)
    return {number: next(iter(labels)) for number, labels in names.items() if len(labels) == 1}


def balance(sol, velocity, pressure, *, species=None, temperature=None, basis=None, labels=None):
    geometry = basis if basis is not None else boundary_weights(sol)
    if not geometry:
        return
    revolved, boundaries = geometry
    rows = []
    tolerance = np.max(np.abs(velocity))*1e-9
    scalars = {"temperature": temperature} if temperature is not None else species or {}
    for number, cells, normal, weights, measure in boundaries:
        speed = np.einsum("ijk,ik->ij", velocity[cells, :2], normal)
        flux = float((weights*speed).sum())
        mean = float((weights*pressure[cells]).sum()/measure)
        if not np.isfinite([measure, flux, mean]).all():
            return
        row = dict(boundary=number, label=labels.get(number) if labels else None, pressure_Pa=mean, outward=flux,
                   measure=measure)
        for name, scalar in scalars.items():
            rate, mixed, two_way = transported(speed, weights, scalar[cells], flux, tolerance)
            if not math.isfinite(rate) or mixed is not None and not math.isfinite(mixed):
                return
            row["backflow"] = two_way
            if name == "temperature":
                row.update(mixed_K=mixed, temperature_flow=rate)
            elif name == "c" and len(scalars) == 1:
                row.update(advective=rate, mixed_mol_m3=mixed)
            else:
                row.setdefault("species", {})[name] = dict(advective=rate, mixed_mol_m3=mixed)
        rows.append(row)
    return dict(revolved=revolved, unit="m^3/s" if revolved else "m^2/s", boundaries=rows,
                net_outward=math.fsum(r["outward"] for r in rows), pressure_drop_Pa=None)


def port_inputs(records):
    """Select complete native section fields for one flow frame."""
    from .fields import FLUID_LAYOUT

    native = {record["name"]: record for record in records if record.get("dimension") == 2
              and record.get("association") == "point" and record.get("layout") in ("native", FLUID_LAYOUT)}
    velocity, pressure = native.get("velocity"), native.get("pressure")
    if (not velocity or not pressure or len(velocity["regions"]) != 1 or pressure["regions"] != velocity["regions"]
            or velocity["layout"] != pressure["layout"]):
        return
    selected = {"velocity": velocity, "pressure": pressure}
    fluid = set(velocity["regions"])
    temperature = native.get("temperature")
    if temperature and temperature["layout"] == "native" and fluid <= set(temperature["regions"]):
        selected["temperature"] = temperature
    else:
        selected.update((name, native[name]) for name in SPECIES_FIELDS if name in native
                        and native[name]["layout"] == "native" and native[name]["regions"] == velocity["regions"])
    return selected


def frame_balance(sol, basis, records, values, density, labels=None, *, heat_capacity=None):
    species = {key: values[name] for name, key in SPECIES_FIELDS.items() if name in records}
    report = balance(sol, values["velocity"], values["pressure"], basis=basis, labels=labels,
                     species=species, temperature=values.get("temperature"))
    if report:
        report["inputs"] = {f"{key}_sha256": record["hash"] for key, record in records.items()}
        report["inputs"]["mesh_sha256"] = records["velocity"]["mesh"]
        if density is not None:
            report["density_kg_m3"] = density
        if "temperature" in records and heat_capacity is not None:
            report["heat_capacity_J_kg_K"] = heat_capacity
        if (reference := sol.meta.get("pressure_reference_m")) is not None:
            report["pressure_reference_m"] = reference
    return report


def species_readings(boundary):
    if "advective" in boundary:
        return {"c": {key: boundary[key] for key in ("advective", "mixed_mol_m3")}}
    return boundary.get("species", {})


def advected_heat(report, boundary, reference):
    density = report.get("density_kg_m3")
    capacity = report.get("heat_capacity_J_kg_K")
    if density is None or capacity is None or "temperature_flow" not in boundary:
        return
    return density*capacity*(boundary["temperature_flow"]-reference*boundary["outward"])


def port_history(spec, result):
    """Return an engineering history on one boundary of a fixed Elmer section."""
    from . import fields
    from .contracts import require

    times, axis_unit = fields.series_axis(result, "time")
    source = result["source"]
    identity = ("project", "revision", "run", "artifact", "mesh_hash")
    samples = []
    axisymmetric = None
    labels = set()
    thermal = True
    heat_available = True
    available_species = set(SPECIES_FIELDS.values())
    quantity, _, species = spec.quantity.partition("-")
    reference = spec.reference_temperature_K if spec.reference_temperature_K is not None else 300.
    require(math.isfinite(reference), "invalid-values")
    key, label, method = {
        "flow": ("outward", "Outward flow", "Integrate the outward normal velocity over the selected boundary."),
        "pressure": ("pressure_Pa", "Mean pressure", "Average the pressure over the selected boundary."),
        "temperature": ("mixed_K", "Mixed temperature", "Weight the temperature by outward normal flow at the selected boundary."),
        "heat": ("temperature_flow", "Outward heat carried by flow",
                 f"Integrate outward normal velocity times temperature above {reference:g} K, scaled by the archived "
                 "fluid density and heat capacity."),
        "advective": ("advective", f"Outward advective rate · {species}",
                      "Integrate concentration times outward normal velocity over the selected boundary."),
        "mixed": ("mixed_mol_m3", f"Mixed concentration · {species}",
                  "Weight the concentration by outward normal flow at the selected boundary."),
    }[quantity]
    for index, (time, output) in enumerate(zip(times, result["series"], strict=True)):
        origin = output["source"]
        require(fields.fixed_snapshot(origin) and all(origin[k] == source[k] for k in identity),
                "analysis-source-changed")
        report = output.get("elmer_balance")
        require(report is not None, "section-port-unavailable", frame=index)
        revolved = report.get("revolved")
        require(isinstance(revolved, bool) and (axisymmetric is None or axisymmetric == revolved)
                and report["unit"] == ("m^3/s" if revolved else "m^2/s"), "field-mismatch")
        axisymmetric = revolved
        side = [row for row in report["boundaries"] if row["boundary"] == spec.boundary]
        require(len(side) == 1, "section-port-selection", frame=index)
        boundary, = side
        labels.add(boundary.get("label"))
        readings = species_readings(boundary)
        available_species.intersection_update(readings)
        has_temperature = "mixed_K" in boundary
        thermal = thermal and has_temperature
        heat = advected_heat(report, boundary, reference)
        heat_available = heat_available and heat is not None
        require(quantity != "temperature" or has_temperature, "section-port-unavailable", frame=index)
        require(not species or species in readings, "section-port-unavailable", frame=index)
        records = port_inputs(output["fields"])
        require(records and all(record["frame"] == index and record["mesh"] == origin["mesh_hash"]
                                for record in records.values()), "field-mismatch")
        inputs = {f"{k}_sha256": r["hash"] for k, r in records.items()}
        inputs["mesh_sha256"] = origin["mesh_hash"]
        require(report.get("inputs", inputs) == inputs, "field-mismatch")
        value = heat if quantity == "heat" else (readings[species] if species else boundary).get(key)
        require((value is None and quantity in ("temperature", "mixed")) or (value is not None and math.isfinite(value)),
                "section-port-unavailable", frame=index)
        issue = None if value is not None else "Two-way flow" if boundary.get("backflow") else "Negligible flow"
        samples.append(dict(frame=index, coordinate=time, value=value, issue=issue, source=origin, section_inputs=inputs))
        if quantity == "heat":
            samples[-1]["section_properties"] = {key: report[key] for key in ("density_kg_m3", "heat_capacity_J_kg_K")}
    unit = {
        "flow": "m^3/s" if axisymmetric else "m^2/s",
        "pressure": "Pa", "temperature": "K", "mixed": "mol/m^3", "heat": "W" if axisymmetric else "W/m",
        "advective": "mol/s" if axisymmetric else "mol/(m·s)",
    }[quantity]
    method += " Full revolution." if axisymmetric else " Planar section with unit out-of-plane depth."
    metadata = dict(label=label, unit=unit, boundary=spec.boundary,
                    boundary_label=next(iter(labels)) if len(labels) == 1 else None, thermal=thermal,
                    species=sorted(available_species), heat_available=heat_available)
    if quantity == "heat":
        metadata["reference_temperature_K"] = reference
    report = dict(kind="series", axis="time", axis_unit=axis_unit, source=source, samples=samples, method=method,
                  section_port=metadata)
    if quantity in ("flow", "advective", "heat") and (statistics := fields.time_statistics(samples)):
        report["time_statistics"] = statistics
    return report


def edge_rule(quadratic, *, native_boundary=False):
    order = (3 if native_boundary else 5) if quadratic else 2
    t, w = np.polynomial.legendre.leggauss(order)
    t, w = (t+1)/2, w/2
    if quadratic:
        shape = np.column_stack(((1-t)*(1-2*t), t*(2*t-1), 4*t*(1-t)))
        deriv = np.column_stack((4*t-3, 4*t-1, 4-8*t))
    else:
        shape = np.column_stack((1-t, t))
        deriv = np.tile([-1., 1.], (len(t), 1))
    return w, shape, deriv


def edge_integral(xyz, bulk, edges, values, revolved, integrand):
    """Integrate a scalar or vector density on linear or quadratic exterior edges.

    For an isoparametric P2 edge the rotated tangent includes the line
    Jacobian. The optional revolution adds another quadratic factor, so
    the rule integrates the degree-five polynomial exactly.
    """
    if (not edges or not bulk or any(kind not in (2, 9) for kind, _ in bulk)
            or sum(len(cells) for _, cells in bulk) > 150000):
        return
    incident = {}
    for kind, cells in edges:
        if kind not in (1, 8):
            return
        for a, b in cells[:, :2]:
            pair = (min(a, b), max(a, b))
            if pair in incident:
                return
            incident[pair] = []
    for kind, cells in bulk:
        for tri in cells:
            for i in range(3):
                a, b = tri[i], tri[(i+1) % 3]
                adjacent = incident.get((min(a, b), max(a, b)))
                if adjacent is not None:
                    adjacent.append((tri[(i+2) % 3], tri[3+i] if kind == 9 else None))
    if not incident or any(len(group) != 1 for group in incident.values()):
        return
    total = 0.
    for kind, cells in edges:
        support = [incident[min(a, b), max(a, b)][0] for a, b in cells[:, :2]]
        if any(mid != (row[2] if kind == 8 else None) for (_, mid), row in zip(support, cells)):
            return
        w, shape, deriv = edge_rule(kind == 8)
        points = xyz[cells, :2]
        at = shape @ points
        tangent = deriv @ (points-points[:, :1])
        normal = tangent[:, :, ::-1]*[1., -1.]
        inside = xyz[[i for i, _ in support], None, :2] - at
        side = np.sign((normal*inside).sum(axis=2))
        if not side.all() or np.any(side != side[:, :1]):
            return
        normal *= -side[:, :, None]
        if revolved:
            if np.any(at[:, :, 0] < 0):
                return
            normal *= 2*math.pi*at[:, :, :1]
        density = integrand(at, normal, shape @ values[cells])
        total = total + np.einsum("cqi,q->i", density, w)
    return total if np.isfinite(total).all() else None


def outward_flux(xyz, bulk, edges, vectors, revolved):
    def flux(at, normal, data):
        return (normal*data).sum(axis=2, keepdims=True)
    result = edge_integral(xyz, bulk, edges, vectors[:, :2], revolved, flux)
    return float(result[0]) if result is not None else None
