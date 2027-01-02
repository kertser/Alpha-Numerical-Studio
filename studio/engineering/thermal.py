"""Thermal field recovery and heat flow from sealed Elmer solutions."""

from collections import defaultdict
import math
import re

import numpy as np

from .contracts import digest, require
from .flow_gradients import fluid_domain
from .gradients import on_simplices


QUANTITIES = {
    "temperature_gradient": ("ht.gradT", "K/m", ["x", "y", "z"]),
    "advective_rate": ("ht.advT", "K/s", []),
    "local_temperature_rate": ("ht.dTdt", "K/s", []),
    "material_temperature_rate": ("ht.DtT", "K/s", []),
    "heat_advection": ("ht.Qadv", "W/m^3", []),
    "dynamic_viscosity": ("spf.mu", "Pa*s", []),
}


TEMPORAL = {"local_temperature_rate": "∂T/∂t", "material_temperature_rate": "∂T/∂t + u · ∇T"}
FLUID_QUANTITIES = frozenset(("temperature_gradient", "advective_rate", "heat_advection", "material_temperature_rate"))
VISCOSITY_LAYOUT = "Material law · μ(T)"


def temperature_property_table(deck, keyword):
    """Read the bounded literal Elmer table for one homogeneous material."""
    lines = deck.splitlines()
    materials = [i for i, line in enumerate(lines) if re.fullmatch(r"Material [0-9]+", line.strip(), re.I)]
    entries = [i for i, line in enumerate(lines) if re.match(rf"\s*{re.escape(keyword)}\b", line, re.I)]
    if len(materials) != 1 or len(entries) != 1:
        return
    start, i = materials[0], entries[0]
    if (i <= start or "End" in lines[start:i] or lines[i:i+2] !=
            [f"  {keyword} = Variable Temperature", "    Real"]):
        return
    knots = []
    for line in lines[i+2:]:
        if line == "    End":
            if len(knots) >= 2:
                return np.asarray(knots).T
            return
        if not re.fullmatch(r"      [0-9.eE+-]+ [0-9.eE+-]+", line):
            return
        try:
            x, y = map(float, line.split())
        except ValueError:
            return
        if not (0 < x < np.inf and 0 < y < np.inf) or (knots and x <= knots[-1][0]):
            return
        knots.append((x, y))


def conductivity_law(block, material_constant):
    """Read scalar, tensor or tabulated heat conductivity from one Elmer material."""
    key = "Heat Conductivity"
    if block is None or len(re.findall(rf"(?im)^[ \t]*{key}\b", block)) != 1:
        return
    if (value := material_constant(block, key)) is not None:
        return "constant", value
    if (table := temperature_property_table(block, key)) is not None:
        return "temperature_table", table
    tensor = re.search(r"(?im)^[ \t]*Heat Conductivity\(([23]),\1\) = Real ([0-9.eE+ \t-]+)\r?$", block)
    if tensor is None:
        return
    dimension = int(tensor[1])
    numbers = tensor[2].split()
    if len(numbers) != dimension**2:
        return
    try:
        matrix = np.array(list(map(float, numbers))).reshape(dimension, dimension)
    except ValueError:
        return
    scale = np.max(np.abs(matrix))
    if not 0 < scale < np.inf:
        return
    normalized = matrix/scale
    if np.allclose(normalized, normalized.T, rtol=0, atol=32*np.finfo(float).eps):
        symmetric = (normalized+normalized.T)/2
        if (np.linalg.eigvalsh(symmetric) > 0).all():
            return "tensor", symmetric*scale


MAX_BALANCE_DOMAINS = 16
MAX_TRANSIENT_DIFFUSION_FACES = 250_000


def prepare_diffusive_boundaries(sol, coefficients, frames=1):
    from . import quadrature

    if (sol.sdim not in (2, 3) or sol.moving or not 1 <= len(coefficients) <= MAX_BALANCE_DOMAINS
            or any(law is None for law in coefficients.values())):
        return
    sides = quadrature.boundary_sides(sol.topo)
    if not sides or {domain for domain, _, _ in sides} != set(coefficients):
        return
    count = sum(len(rows) for boundaries, _ in sides.values() for rows in boundaries.values())
    if frames > 1 and count*frames > MAX_TRANSIENT_DIFFUSION_FACES:
        return
    return [
        (domain, boundary, neighbor,
         [(kind, np.asarray(rows)) for kind, rows in boundary_cells.items()],
         [(kind, np.asarray(list(rows.values()))) for kind, rows in incident_cells.items()])
        for (domain, boundary, neighbor), (boundary_cells, incident_cells) in sorted(sides.items())
    ]


def conduction_balance(sol, temperature, coefficients):
    if sol.kind == "study.stationary" and (sides := prepare_diffusive_boundaries(sol, coefficients)):
        return diffusive_balance(sol, temperature, coefficients, sides)


def diffusive_balance(sol, field, coefficients, sides, *, planar_units=("W/m", "W_per_m"), spatial_units=("W", "W")):
    """Integrate one-sided diffusive flux using the owning simplex."""
    from . import quadrature

    xyz = sol.topo.nodes[:, :sol.sdim]*sol.scale
    section = sol.sdim == 2
    revolved = section and bool(sol.meta.get("axi"))
    if revolved and np.any(xyz[:, 0] < 0):
        return
    planar = section and not revolved
    unit, scale = planar_units if planar else spatial_units
    measure = "length_m" if planar else "area_m2"
    method = quadrature.exterior_edges if section else quadrature.exterior_faces
    totals = defaultdict(float)
    interface = defaultdict(float)
    boundaries = []
    for domain, boundary, neighbor, faces, owners in sides:
        size = outward = 0.
        law, conductivity = coefficients[domain]
        if law == "tensor" and conductivity.shape != (sol.sdim, sol.sdim):
            return

        def accumulate(ids, weights, shape, points, normals, gradient):
            nonlocal size, outward
            if revolved:
                normals = (2*np.pi*points[..., :1])*normals
            size += float(np.sum(np.linalg.norm(normals, axis=-1)*weights))
            if law == "tensor":
                flux = gradient @ conductivity
            elif law == "temperature_table":
                knots, values = conductivity
                local = field[ids]
                at = local[:, :1] + (local-local[:, :1]) @ shape.T
                margin = 32*np.spacing(knots[-1])
                if not ((at >= knots[0]-margin) & (at <= knots[-1]+margin)).all():
                    outward = np.nan
                    return
                flux = np.interp(at, knots, values)[..., None]*gradient
            else:
                flux = conductivity*gradient
            outward -= float(np.einsum("q,cqd,cqd->", weights, flux, normals))

        if not method(xyz, owners, faces, accumulate, gradient_of=field):
            return
        if revolved and size == 0 and outward == 0:
            continue
        if not np.isfinite([outward, size]).all() or size <= 0:
            return
        boundaries.append({"domain": domain, "boundary": boundary, "neighbor": neighbor or None,
                           measure: size, f"outward_{scale}": outward})
        totals[domain] += outward
        if neighbor:
            interface[(boundary, min(domain, neighbor), max(domain, neighbor))] += outward
    exterior = sum(side[f"outward_{scale}"] for side in boundaries if side["neighbor"] is None)
    if boundaries and np.isfinite([exterior, *totals.values(), *interface.values()]).all():
        report = {"unit": unit, f"exterior_outward_{scale}": exterior,
                  f"max_interface_imbalance_{scale}": max(map(abs, interface.values()), default=None),
                  "domains": [{"domain": domain, f"net_outward_{scale}": net, "conductivity_law": coefficients[domain][0]}
                              for domain, net in sorted(totals.items())],
                  "boundaries": boundaries}
        if revolved:
            report["revolved"] = True
        return report


def validate_enclosure(mesh, surfaces):
    """Require one closed cavity wall with any radiating bodies enclosed by it."""
    import pyvista as pv

    from . import quadrature

    xyz = mesh.nodes*mesh.scale
    bulk = [group for groups in mesh.bulk.values() for group in groups]
    boundaries = {face for node in surfaces for face in node.selection.entities}
    require(boundaries and all(len(mesh.geometry.adj_up["boundary"][face]) == 1 for face in boundaries),
            "radiation-exterior-faces")
    tagged = [group for face in sorted(boundaries) for group in mesh.bnd[face]]
    require(all(kind == 2 for kind, _ in tagged) and all(kind == 4 for kind, _ in bulk),
            "radiation-linear-mesh")
    triangles = np.concatenate([cells for _, cells in tagged])
    # Dense view factors scale with the square of the face count.
    require(4 <= len(triangles) <= 2400, "radiation-view-factor-budget", faces=len(triangles))
    edges = defaultdict(list)
    for i, (a, b, c) in enumerate(triangles):
        for edge in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(edge))].append(i)
    require(all(len(owners) == 2 for owners in edges.values()), "radiation-open-enclosure")
    neighbors = defaultdict(set)
    for left, right in edges.values():
        neighbors[left].add(right)
        neighbors[right].add(left)
    unseen = set(range(len(triangles)))
    origin = xyz[np.unique(triangles)].mean(axis=0)
    shells = []
    while unseen:
        pending = {unseen.pop()}
        members = []
        while pending:
            face = pending.pop()
            members.append(face)
            cohort = neighbors[face] & unseen
            unseen.difference_update(cohort)
            pending.update(cohort)
        faces = triangles[members]
        volume = 0.

        def signed_volume(_ids, weights, _shape, positions, normals):
            nonlocal volume
            volume += float(np.einsum("q,cqd,cqd->", weights, positions-origin, normals)/3)

        require(quadrature.exterior_faces(xyz, bulk, [(2, faces)], signed_volume)
                and np.isfinite(volume) and volume != 0, "radiation-open-enclosure")
        shells.append((faces, volume))
    outer = [faces for faces, volume in shells if volume < 0]
    require(len(outer) == 1, "radiation-open-enclosure")
    if len(shells) > 1:
        cavity = pv.PolyData(xyz, np.column_stack([np.full(len(outer[0]), 3), outer[0]]).ravel()).clean()
        enclosed = np.unique(np.concatenate([faces.ravel() for faces, volume in shells if volume > 0]))
        from vtkmodules.vtkFiltersModeling import vtkSelectEnclosedPoints

        check = vtkSelectEnclosedPoints()
        check.SetInputData(pv.PolyData(xyz[enclosed]))
        check.SetSurfaceData(cavity)
        check.SetTolerance(1e-7)
        check.CheckSurfaceOn()
        check.Update()
        inside = pv.wrap(check.GetOutput()).point_data.get("SelectedPoints")
        require(inside is not None and inside.all(), "radiation-open-enclosure")


def enclosure_summary(sol, surfaces, inputs, frame=0):
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    temperature = sol.evaluate("T", frame)
    rows = []
    for node in surfaces:
        ids = sorted(node.selection.resolve(sol.topo.bnd))
        groups = [group for face in ids for group in sol.topo.bnd[face]]
        total, area = quadrature.integrate(xyz, groups, temperature, False)
        require(area > 0 and np.isfinite(total), "evidence-mismatch")
        rows.append(dict(label=node.label, boundaries=ids, emissivity=inputs[node.tag]["eps"]["si"],
                         area_m2=area, mean_temperature_K=total/area))
    return rows


def bulk_heat_weights(sol):
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    domains = []
    for domain, elements in sorted(sol.topo.bulk.items()):
        integral = quadrature.nodal_weights(xyz, elements, revolved)
        require(integral is not None and np.isfinite(integral[1]) and integral[1] > 0, "field-mismatch")
        weights, _ = integral
        nodes = np.flatnonzero(weights)
        domains.append((domain, nodes, weights[nodes]))
    return domains


def bulk_joule_heat(sol, domains, frame):
    heat = sol.arrays(frame).get("joule heating")
    require(heat is not None and heat.shape == (len(sol.topo.nodes),) and np.isfinite(heat).all(), "field-mismatch")
    rows = [dict(domain=domain, power=float(weights @ heat[nodes])) for domain, nodes, weights in domains]
    _, power_unit, _ = reaction_measure(sol)
    return dict(domains=rows, generated=math.fsum(row["power"] for row in rows),
                unit=power_unit, checksum=digest(heat.astype("<f8").tobytes()))


def contact_heat_capacity(deck, domains, count, laws):
    from .fields import material_constant

    capacity = np.zeros(count)
    variable = []
    for domain, nodes, weights in domains:
        density = material_constant(deck, "Density", domain=domain)
        if density is None:
            return None
        specific_heat = material_constant(deck, "Heat Capacity", domain=domain)
        if specific_heat is None:
            if domain not in laws:
                return None
            variable.append((domain, nodes, weights, density, np.asarray(laws[domain])))
        else:
            capacity[nodes] += density*specific_heat*weights
    require(np.isfinite(capacity).all() and (capacity.sum() > 0 or variable), "field-mismatch")
    return capacity, variable


def _specific_enthalpy(temperatures, law):
    knots, capacity = law.T
    widths = np.diff(knots)
    slope = np.diff(capacity)/widths
    at_knots = np.r_[0., np.cumsum(widths*(capacity[:-1]+capacity[1:])/2)]
    interval = np.clip(np.searchsorted(knots, temperatures, side="right")-1, 0, len(widths)-1)
    offset = np.clip(temperatures, knots[0], knots[-1])-knots[interval]
    return at_knots[interval]+offset*(capacity[interval]+.5*slope[interval]*offset)


def contact_heat_storage(sol, capacities, reference, temperature, derivative):
    """Stored nodal enthalpy and the native mass operator applied to the BDF temperature derivative."""
    from . import quadrature

    constant, variable = capacities
    stored = float(constant @ (temperature-reference))
    rate = float(constant @ derivative) if derivative is not None else None
    if variable:
        xyz = sol.topo.nodes*sol.scale
        revolved = bool(sol.meta.get("axi"))
        for domain, nodes, weights, density, law in variable:
            stored += density*float(weights @ (_specific_enthalpy(temperature[nodes], law)-
                                               _specific_enthalpy(reference[nodes], law)))
            if rate is not None:
                capacity = np.interp(temperature, *law.T)
                mass = quadrature.nodal_weights(xyz, sol.topo.bulk[domain], revolved,
                                                test_field=capacity, native_mass=True)
                require(mass is not None and np.isfinite(mass[1]), "contact-heat-capacity")
                rate += density*float(mass[0] @ derivative)
    require(np.isfinite(stored) and (rate is None or np.isfinite(rate)), "contact-heat-capacity")
    return stored, rate



def prescribed_heat_value(law, time):
    if law.get("variable") == "t":
        return float(np.interp(time, *np.asarray(law["samples"]).T))
    return law["si"]


def contact_volume_sources(model, inputs, domains):
    interface = model.component.child("physics.ht")
    measure = {domain: float(weights.sum()) for domain, _, weights in domains}
    amounts = {}
    domain_ids = list(measure)
    for node in interface.children:
        if not node.enabled or not node.meta.get("assignment") or node.kind != "ht.source":
            continue
        law = inputs.get(node.tag, {}).get("Q0", {})
        if "si" not in law and law.get("variable") != "t":
            return None
        for domain in node.selection.resolve(domain_ids):
            amounts[domain] = measure[domain], law
    return list(amounts.values())


def contact_boundary_conditions(model, inputs, sol, prescribed_nodes):
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    conditions, ambient_radiation = [], []
    for node in model.component.child("physics.ht").children:
        if not node.enabled or not node.meta.get("assignment"):
            continue
        if node.kind == "ht.enclosure":
            return None
        radiating = node.kind == "ht.radiation"
        if radiating:
            if sol.meta.get("contact_ambient_radiation") != "newton":
                return None
            keys = ("eps", "Tamb")
        elif node.kind == "ht.heatflux":
            keys = ("h", "Text") if node.get("type") == "convective" else ("q0",)
        else:
            continue
        laws = [inputs.get(node.tag, {}).get(key, {}) for key in keys]
        if any("si" not in law and law.get("variable") != "t" for law in laws):
            return None
        faces = [sol.topo.bnd.get(face) for face in node.selection.entities]
        if any(not face for face in faces):
            return None
        groups = [group for face in faces for group in face]
        if radiating:
            if not quadrature.simplex_groups(groups):
                return None
            ambient_radiation.append((groups, laws))
            continue
        integrated = quadrature.nodal_weights(xyz, groups, revolved)
        if integrated is None:
            return None
        weights, area = integrated
        shared = np.zeros_like(weights)
        shared_area = 0.
        if prescribed_nodes is not None and any(prescribed_nodes[cells].any() for _, cells in groups):
            shared, shared_area = quadrature.nodal_weights(xyz, groups, revolved, test_field=prescribed_nodes)
        if not np.isfinite([area, shared_area]).all() or not (np.isfinite(weights).all() and np.isfinite(shared).all()):
            return None
        nodes = np.flatnonzero((weights != 0.) | (shared != 0.))
        conditions.append((nodes, weights[nodes], shared[nodes], area, shared_area, laws))
    return conditions, ambient_radiation


def _contact_radiative_flux(sol, boundaries, prescribed_nodes, temperature, time):
    from studio.core.sif import SIGMA_SB
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    outward = shared = 0.
    for groups, laws in boundaries:
        emissivity, ambient = (prescribed_heat_value(law, time) for law in laws)
        for ids, measure, basis in quadrature.weighted_basis(xyz, groups, revolved, native_boundary=True):
            nodal = temperature[ids]
            coefficient = 4*(nodal**3 @ basis.T)
            source = 3*(nodal**4 @ basis.T)+ambient**4
            flux = emissivity*SIGMA_SB*(coefficient*(nodal @ basis.T)-source)
            weighted = measure*flux
            outward += float(weighted.sum())
            if prescribed_nodes is not None:
                shared += float(np.sum(weighted*(prescribed_nodes[ids] @ basis.T)))
    require(np.isfinite([outward, shared]).all(), "contact-radiation-balance")
    return outward, shared


def contact_surface_heat(sol, boundary_conditions, prescribed_nodes, temperature, time):
    inward = convective = shared_outward = 0.
    conditions, ambient_radiation = boundary_conditions
    for nodes, weights, shared, area, shared_area, laws in conditions:
        if len(laws) == 1:
            flux = prescribed_heat_value(laws[0], time)
            inward += area*flux
            shared_outward -= shared_area*flux
        else:
            h, ambient = (prescribed_heat_value(law, time) for law in laws)
            difference = temperature[nodes]-ambient
            convective += h*float(weights @ difference)
            shared_outward += h*float(shared @ difference)
    radiation, shared_radiation = (_contact_radiative_flux(sol, ambient_radiation, prescribed_nodes, temperature, time)
                                   if ambient_radiation else (0., 0.))
    return inward, convective, radiation, shared_outward+shared_radiation


def archived_bdf_rate(values, seconds, order, substeps):
    """Evaluate the native constant-step BDF stencil when its complete history is saved."""
    if substeps != 1 or len(values) <= order:
        return None
    if order == 1:
        return (values[-1]-values[-2])/seconds
    if order == 2:
        return (1.5*(values[-1]-values[-2]) - .5*(values[-2]-values[-3]))/seconds


def electrochemical_stack_heat(sol, surfaces):
    """Integrate the irreversible bulk and interface heat on the solved phases."""
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    arrays = sol.arrays(0)
    total = {}
    for phase, variable in (("electrode", "phis"), ("electrolyte", "phil")):
        domains = sol.meta["var_domains"][variable]
        mask = sol._node_mask("domain", domains)
        flux, gradient = (arrays.get(variable+" "+name) for name in ("flux", "grad"))
        require(mask is not None and mask.any() and flux is not None and gradient is not None
                and flux.shape == gradient.shape == xyz.shape, "field-mismatch")
        nodal = np.zeros(len(mask))
        nodal[mask] = -np.einsum("ij,ij->i", flux[mask], gradient[mask])
        groups = [group for domain in domains for group in sol.topo.bulk[domain]]
        result = quadrature.integrate(xyz, groups, nodal, revolved)
        require(result is not None and result[1] > 0 and np.isfinite(result[0]), "field-mismatch")
        total[phase] = result[0]
    activation = []
    for surface in surfaces:
        boundaries = sorted(surface.selection.resolve(sol.topo.bnd))
        mask = sol._node_mask("boundary", boundaries)
        require(mask is not None and mask.any(), "field-mismatch")
        prefix = f"cd.{surface.tag}."
        heat = np.zeros(len(mask))
        heat[mask] = sol.evaluate(prefix+"iloc", 0)[mask]*sol.evaluate(prefix+"eta", 0)[mask]
        groups = [group for boundary in boundaries for group in sol.topo.bnd[boundary]]
        result = quadrature.integrate(xyz, groups, heat, revolved)
        require(result is not None and result[1] > 0 and np.isfinite(result[0]), "field-mismatch")
        activation.append(result[0])
    total["activation"] = math.fsum(activation)
    return dict(**total, generated=math.fsum(total.values()), unit="W" if revolved or sol.sdim == 3 else "W/m")


def reaction_values(sol, mask, frame):
    loads = sol.arrays(frame).get("temperature loads")
    require(loads is not None and loads.shape == (len(sol.topo.nodes),)
            and np.isfinite(loads).all(), "heat-reaction-missing")
    return loads[mask]


def contact_heat_at_prescribed_boundaries(sol, profiles, mask):
    """Recover the boundary load that flows directly into clamped temperature nodes."""
    from studio.core.contact_joule import spatial_flux_density
    from . import quadrature

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    heat = []
    for profile in profiles:
        fraction = profile["source_fraction"]
        spatial = profile.get("spatial")
        if not spatial:
            flux = np.interp(xyz[:, profile["tangent"]], profile["coordinates_m"], profile["flux_density_W_m2"])
        for index, (side, share) in enumerate((("source", fraction), ("destination", 1-fraction))):
            groups = [(kind, cells[mask[cells].any(axis=1)]) for boundary in profile[side]
                      for kind, cells in sol.topo.bnd[boundary] if mask[cells].any()]
            if not groups or not share:
                continue
            weighted = quadrature.nodal_weights(xyz, groups, revolved, test_field=mask, native_boundary=spatial)
            require(weighted is not None and np.isfinite(weighted[0]).all(), "contact-joule-balance")
            if spatial:
                active = weighted[0] != 0
                applied = spatial_flux_density(profile, xyz[active], index) @ weighted[0][active]
            else:
                applied = flux @ weighted[0]
            heat.append(share*float(applied))
    return math.fsum(heat)


def reaction_measure(sol):
    if sol.meta.get("axi"):
        return "outward_W", "W", 2*math.pi
    if sol.sdim == 2:
        return "outward_W_per_m", "W/m", 1.
    return "outward_W", "W", 1.


def reaction_scope(spec, result):
    frames = result.get("series", ())
    require(len(frames) > 1 and (not spec.plot_scale or not spec.plot_scale.frequency), "heat-reaction-history-unavailable")
    if spec.monitor:
        return heat_monitor_record(spec, result)["boundaries"]
    faces = frames[0].get("thermal_reaction", {}).get("boundaries")
    require(faces and all(frame.get("thermal_reaction", {}).get("boundaries") == faces for frame in frames),
            "heat-reaction-history-unavailable")
    return faces


def reaction_history(spec, result, blob):
    from . import fields

    if spec.monitor:
        return boundary_monitor_history(spec, result, blob)
    faces = reaction_scope(spec, result)
    times, _ = fields.series_axis(result, "time")
    cumulative = spec.quantity == "energy"
    samples, increments = [], []
    anchor = result["source"]
    identity = ("project", "revision", "run", "artifact", "mesh_hash")
    with fields.solution_archive(blob, anchor) as sol:
        require(sol.kind == "study.time" and sol.sdim in (2, 3) and not sol.moving
                and "ht" in sol.meta.get("physics", ()) and len(sol.frames) == len(times)
                and set(faces) <= sol.topo.bnd.keys(), "heat-reaction-history-mismatch")
        mask = sol._node_mask("boundary", faces)
        require(mask.any(), "heat-reaction-history-mismatch")
        rate_key, rate_unit, scale = reaction_measure(sol)
        for i, (time, entry) in enumerate(zip(times, result["series"], strict=True)):
            source = entry["source"]
            require(sol.frames[i].value == time and source["quantity"]["configuration"] == "undeformed"
                    and all(source[name] == anchor[name] for name in identity), "heat-reaction-history-mismatch")
            loads = reaction_values(sol, mask, i)
            power = -scale*float(loads.sum())
            require(math.isfinite(power) and power == entry["thermal_reaction"].get(rate_key), "heat-reaction-history-mismatch")
            if cumulative and i:
                previous = samples[-1]["heat_reaction"][rate_key]
                increments.append((power/2 + previous/2)*(time - times[i-1]))
                require(math.isfinite(increments[-1]), "heat-reaction-history-mismatch")
            value = math.fsum(increments) if cumulative else power
            samples.append(dict(frame=i, coordinate=time, value=value, issue=None, source=source,
                                heat_reaction={rate_key: power, "checksum": digest(loads.astype("<f8").tobytes())}))
    method = "Sum of the signed Elmer temperature reactions on prescribed boundaries, counting shared nodes once. Positive heat leaves the model."
    if rate_unit == "W/m":
        method += " Planar section with unit out-of-plane depth."
    elif scale != 1:
        method += " Full revolution."
    if cumulative:
        method += " Integrates linearly between saved outputs starting at the first saved time."
    report = dict(kind="series", axis="time", axis_unit="s", source=anchor, samples=samples, method=method,
                  thermal_reaction=dict(label="Cumulative outward heat" if cumulative else "Outward heat rate",
                                        unit=rate_unit.replace("W", "J") if cumulative else rate_unit, boundaries=faces))
    if not cumulative and (statistics := fields.time_statistics(samples)):
        report["time_statistics"] = statistics
    return report


def heat_monitor_record(spec, result):
    stored = next((entry for entry in result.get("heat_monitors", []) if entry["tag"] == spec.monitor), None)
    require(stored is not None and (not spec.plot_scale or not spec.plot_scale.frequency), "heat-reaction-history-unavailable")
    return stored


def boundary_monitor_history(spec, result, blob):
    from . import domain_monitor, fields

    stored = heat_monitor_record(spec, result)
    times, _ = fields.series_axis(result, "time")
    anchor = result["source"]
    cumulative = spec.quantity == "energy"
    samples, increments = [], []
    with fields.solution_archive(blob, anchor, heat_monitor=stored["index"]) as sol:
        _, rate_unit, _ = reaction_measure(sol)
        require(sol.kind == "study.time" and sol.sdim in (2, 3) and not sol.moving
                and bool(stored.get("revolved")) == bool(sol.meta.get("axi"))
                and stored["unit"] == rate_unit, "heat-reaction-history-mismatch")
        history = domain_monitor.read_heat(sol.folder, stored)
        require(history == stored["samples"] and digest(history) == stored["checksum"], "monitor-mismatch")
    frame = 0
    for index, (time, rate) in enumerate(history):
        sample = dict(step=index+1, frame=-1, coordinate=time, value=rate, outward_rate=rate, issue=None)
        if frame < len(times) and math.isclose(time, times[frame], rel_tol=1e-9):
            sample.update(frame=frame, source=result["series"][frame]["source"])
            frame += 1
        if cumulative and index:
            previous_time, previous_rate = history[index-1]
            increments.append((previous_rate/2+rate/2)*(time-previous_time))
            require(math.isfinite(increments[-1]), "heat-reaction-history-mismatch")
        if cumulative:
            sample["value"] = math.fsum(increments)
        samples.append(sample)
    require(frame == len(times), "heat-reaction-history-mismatch")
    unit = stored["unit"].replace("W", "J") if cumulative else stored["unit"]
    description = "Native prescribed-temperature boundary reaction at every solver step. Positive heat leaves the model."
    if stored.get("revolved"):
        description += " Full revolution."
    if cumulative:
        description += " Integrated linearly from the first recorded step."
    report = dict(kind="series", axis="time", axis_unit="s", source=anchor, samples=samples, method=description,
                  thermal_reaction=dict(label=("Cumulative outward heat" if cumulative else "Outward heat rate") + " · " + stored["label"],
                                        unit=unit, boundaries=stored["boundaries"]),
                  heat_monitor=dict(checksum=stored["checksum"], rate_unit=stored["unit"]))
    if not cumulative and (statistics := fields.time_statistics(samples)):
        report["time_statistics"] = statistics
    return report


def layout(sol, name):
    if name in TEMPORAL:
        scheme = "secant" if len(sol.frames) == 2 else "three outputs"
        return f"Temporal derivative · {TEMPORAL[name]} · {scheme}"
    if name == "dynamic_viscosity":
        return VISCOSITY_LAYOUT
    basis = "meridional" if sol.meta.get("axi") else "Cartesian"
    expression = {"temperature_gradient": "∇T", "advective_rate": "u · ∇T", "heat_advection": "ρ Cp u · ∇T"}
    return f"Temperature gradient · {basis} · {expression[name]}"


def local_rate(sol, frame):
    """Differentiate the local quadratic through three adjacent saved states."""
    n = len(sol.frames)
    if n < 2:
        return
    start = max(0, min(frame-1, n-3))
    indices = range(start, min(n, start+3))
    times = np.array([sol.frames[i].value for i in indices])
    if not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        return
    states = []
    for i in indices:
        t = sol.arrays(i).get("temperature")
        count = len(sol.topo.nodes)
        if t is None or t.shape not in ((count,), (count, 1)) or not np.isfinite(t).all():
            return
        states.append(t.reshape(count))
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        rate = (states[1] - states[0]) / (times[1] - times[0])
        if n >= 3:
            end = (states[2] - states[1]) / (times[2] - times[1])
            weight = ((times[frame-start]-times[0]) + (times[frame-start]-times[1])) / (times[2]-times[0])
            rate = rate + weight*(end - rate)
        if np.isfinite(rate).all():
            return rate


def recover(sol, frame=0):
    physics = set(sol.meta.get("physics", ()))
    if ("ht" not in physics or sol.kind not in ("study.stationary", "study.time") or sol.moving or sol.sdim not in (2, 3)
            or sol.meta.get("backend") == "openfoam"
            or "temperature" in sol.meta.get("var_domains", {})):
        return {}
    arrays = sol.arrays(frame)
    t = arrays.get("temperature")
    n = len(sol.topo.nodes)
    if t is None or t.shape not in ((n,), (n, 1)) or not np.isfinite(t).all():
        return {}
    result = {}
    if (law := getattr(sol, "viscosity_table", None)) is not None:
        xs, ys = law
        tolerance = 1e-8*(xs[-1]-xs[0])
        if xs[0]-tolerance <= t.min() and t.max() <= xs[-1]+tolerance:
            result["dynamic_viscosity"] = np.interp(t.reshape(n), xs, ys)
    local = local_rate(sol, frame) if sol.kind == "study.time" else None
    if local is not None:
        result["local_temperature_rate"] = local
    region = fluid_domain(sol)
    if region is None and len(sol.topo.bulk) != 1:
        return result
    g = on_simplices(sol, t.reshape(n, 1), domain=region)
    if g is None:
        return result
    grad = np.zeros((n, 3))
    grad[:, :sol.sdim] = g[:, 0, :]
    if sol.meta.get("axi"):
        if sol.sdim != 2 or sol.topo.nodes[:, 0].min() < 0:
            return {}
        # Smooth axisymmetric scalar. The radial derivative vanishes on the axis.
        grad[sol.topo.nodes[:, 0] == 0, 0] = 0
    result["temperature_gradient"] = grad
    if physics != {"spf", "ht"} or not getattr(sol, "computed_convection", False):
        return result
    u = arrays.get("velocity")
    if u is None or u.shape != grad.shape:
        return result
    fluid = sol._node_mask("domain", [region]) if region is not None else None
    if fluid is not None:
        u = np.where(fluid[:, None], u, 0.)
    if not np.isfinite(u).all() or (sol.sdim == 2 and np.any(u[:, 2] != 0)):
        return result
    with np.errstate(over="ignore", invalid="ignore"):
        rate = np.sum(u*grad, axis=1)
        if not np.isfinite(rate).all():
            return result
        result["advective_rate"] = rate
        if local is not None and np.isfinite(material := local + rate).all():
            if fluid is not None:
                material = np.where(fluid, material, 0.)
            result["material_temperature_rate"] = material
        rho, cp = getattr(sol, "flow_density", None), getattr(sol, "fluid_cp", None)
        if rho and cp:
            advection = rho*cp*rate
            if np.isfinite(advection).all():
                result["heat_advection"] = advection
    return result
