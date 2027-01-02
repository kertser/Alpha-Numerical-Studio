"""Electric field recovery and one-sided balances from archived potential."""

from collections import defaultdict
import re

import numpy as np

from . import quadrature
from .gradients import on_simplices
from .thermal import temperature_property_table


QUANTITIES = {
    "electric_field": ("E", "V/m", ["x", "y", "z"]),
    "electric_displacement": ("D", "C/m^2", ["x", "y", "z"]),
    "electric_energy": ("w_e", "J/m^3", []),
    "conduction_current": ("J", "A/m^2", ["x", "y", "z"]),
    "ohmic_loss": ("Q_J", "W/m^3", []),
}
LAYOUT = "Recovered from potential · local Jacobian weighting"
MAX_BALANCE_DOMAINS = 16


def layout(sol, name):
    if name in ("conduction_current", "ohmic_loss") and isinstance(getattr(sol, "electric_coefficient", None), np.ndarray):
        return LAYOUT+" · σ(T)"
    return LAYOUT


def coefficient(deck, physics, material_constant, *, domain=None):
    if "ec" in physics:
        value = material_constant(deck, "Electric Conductivity", domain=domain)
        if domain is None and value is None and set(physics) == {"ec", "ht"}:
            return temperature_property_table(deck, "Electric Conductivity")
        return value
    if "es" in physics:
        relative = material_constant(deck, "Relative Permittivity", domain=domain)
        values = re.findall(r"(?im)^[ \t]*Permittivity of Vacuum[ \t]*=[ \t]*Real[ \t]+([0-9.eE+-]+)[ \t]*\r?$", deck)
        if relative and len(values) == 1:
            try:
                absolute = float(values[0])*relative
            except ValueError:
                return
            if np.isfinite(absolute) and absolute > 0:
                return absolute


def recover(sol, frame=0):
    physics = set(sol.meta.get("physics", ()))
    if (physics not in ({"ec"}, {"ec", "ht"}, {"es"})
            or not (sol.kind == "study.stationary" or sol.kind == "study.time" and physics == {"ec", "ht"})
            or sol.sdim not in (2, 3) or sol.moving or len(sol.topo.bulk) != 1
            or sol.meta.get("var_domains") or sol.meta.get("backend") == "openfoam"):
        return {}
    arrays = sol.arrays(frame)
    keys = [name for name in arrays if name == "potential" or name.startswith("potential constraintmode")]
    if len(keys) != 1 or keys[0] not in ("potential", "potential constraintmode1"):
        return {}
    v = arrays[keys[0]]
    if v.shape != (len(sol.topo.nodes),) or not np.isfinite(v).all():
        return {}
    gradient = on_simplices(sol, v[:, None])
    if gradient is None:
        return {}
    field = np.zeros((len(v), 3))
    field[:, :sol.sdim] = -gradient[:, 0, :]
    data = {"electric_field": field}
    factor = getattr(sol, "electric_coefficient", None)
    if isinstance(factor, np.ndarray):
        temperature = arrays.get("temperature")
        xs, ys = factor
        tolerance = 1e-8*(xs[-1]-xs[0])
        if (temperature is None or temperature.shape != v.shape or not np.isfinite(temperature).all()
                or temperature.min() < xs[0]-tolerance or temperature.max() > xs[-1]+tolerance):
            return data
        factor = np.interp(temperature, xs, ys)[:, None]
    if factor is not None:
        with np.errstate(over="ignore", invalid="ignore"):
            flux = factor*field
            product = (flux*field).sum(axis=1)
        if np.isfinite(product).all() and np.isfinite(flux).all():
            if "es" in physics:
                data.update(electric_displacement=flux, electric_energy=.5*product)
            else:
                data.update(conduction_current=flux, ohmic_loss=product)
    return data


def boundary_flux(xyz, flux, triangles, tetrahedra):
    faces = [(kind, np.asarray(rows)) for kind, rows in triangles.items()]
    bulk = [(kind, np.asarray(list(rows.values()))) for kind, rows in tetrahedra.items()]
    total = 0.

    def accumulate(ids, weights, shape, at, normals):
        nonlocal total
        total += np.einsum("q,qn,cnd,cqd->", weights, shape, flux[ids], normals)

    if quadrature.exterior_faces(xyz, bulk, faces, accumulate) and np.isfinite(total):
        return float(total)


def section_flux(xyz, potential, coefficient, edges, triangles, revolved):
    faces = [(kind, np.asarray(rows)) for kind, rows in edges.items()]
    bulk = [(kind, np.asarray(list(rows.values()))) for kind, rows in triangles.items()]
    total = 0.

    def accumulate(_ids, weights, _shape, at, normals, gradient):
        nonlocal total
        if revolved:
            normals = (2*np.pi*at[..., :1])*normals
        total -= coefficient*np.einsum("q,cqd,cqd->", weights, gradient, normals)

    if quadrature.exterior_edges(xyz, bulk, faces, accumulate, gradient_of=potential) and np.isfinite(total):
        return float(total)


def contact_ohmic_power(sol, potential, contacts, owners):
    """Integrate the local resistive loss on the original contact traces."""
    from studio.core import contact_joule
    from .fields import interpolate_grid, interpolation_grid

    xyz = sol.topo.nodes*sol.scale
    revolved = bool(sol.meta.get("axi"))
    grids, losses = {}, {}
    variable_contacts = {row["pair"]: row for row in sol.meta.get("electrical_contacts", ())
                         if "resistance_law" in row}
    for contact in contacts:
        if native := variable_contacts.get(contact["pair"]):
            distribution = contact_joule.profile(sol.topo, potential, native, revolved=revolved,
                                                  temperature=sol.arrays(0)["temperature"])
            losses[contact["pair"]] = distribution.power
            continue
        sides = [contact["source"], contact["destination"]]
        faces = [[group for boundary in side for group in sol.topo.bnd[boundary]] for side in sides]
        if not all(quadrature.simplex_groups(groups) for groups in faces):
            continue
        if sum(len(cells) for _, cells in faces[0]) < sum(len(cells) for _, cells in faces[1]):
            faces.reverse()
            sides.reverse()
        target = owners.get(sides[1][0])
        if target is None:
            continue
        if target not in grids:
            grids[target] = interpolation_grid(sol, potential, [target])
        # The supported pairs occupy the same axial plane. Use the destination
        # coordinate to tolerate the original CAD coincidence tolerance.
        target_nodes = np.unique(np.concatenate([cells.ravel() for _, cells in faces[1]]))
        axis = int(np.argmin(np.ptp(xyz[target_nodes, :sol.sdim], axis=0)))
        location = float(xyz[target_nodes, axis].mean())
        integrated = 0.
        for nodes, weights, basis in quadrature.weighted_basis(xyz, faces[0], revolved):
            points = (basis @ xyz[nodes]).reshape(-1, 3)
            points[:, axis] = location
            other, covered = interpolate_grid(grids[target], points/sol.scale)
            if not covered.all():
                break
            difference = potential[nodes] @ basis.T - other.reshape(weights.shape)
            integrated += float(np.sum(weights*difference**2))
        else:
            loss = integrated/contact["resistance_ohm_m2"]
            if np.isfinite(loss):
                losses[contact["pair"]] = loss
    return losses


def domain_balance(sol, potential, coefficients, *, contacts=()):
    """Recover flux independently on each material and integrate in SI units."""
    physics = set(sol.physics_kinds)
    if (sol.sdim not in (2, 3) or sol.moving or sol.kind != "study.stationary" or physics not in ({"ec"}, {"es"}, {"ec", "ht"})
            or sol.meta.get("var_domains") or sol.meta.get("backend") == "openfoam"
            or not 2 <= len(coefficients) <= MAX_BALANCE_DOMAINS
            or set(coefficients) != set(sol.topo.bulk) or not all(coefficients.values())):
        return
    sides = quadrature.boundary_sides(sol.topo)
    if not sides or {domain for domain, _, _ in sides} != set(coefficients):
        return
    paired_neighbors = {}
    owners = {boundary: domain for domain, boundary, neighbor in sides if not neighbor}
    if pairs := sol.meta.get("pairs"):
        for pair in pairs:
            source, destination = pair["source"], pair["destination"]
            left = {owners.get(boundary) for boundary in source}
            right = {owners.get(boundary) for boundary in destination}
            if len(left) != 1 or len(right) != 1 or None in left or None in right or left == right:
                return
            paired_neighbors.update(dict.fromkeys(source, next(iter(right))))
            paired_neighbors.update(dict.fromkeys(destination, next(iter(left))))
    xyz = sol.topo.nodes*sol.scale
    section = sol.sdim == 2
    revolved = section and bool(sol.meta.get("axi"))
    if revolved and np.any(xyz[:, 0] < 0):
        return
    current = "ec" in physics
    grid = sol.topo.bulk_grid()
    domains, boundaries = [], []
    sides_by_domain = defaultdict(list)
    for (domain, boundary, neighbor), (boundary_cells, incident_cells) in sorted(sides.items()):
        sides_by_domain[domain].append((boundary, neighbor or paired_neighbors.get(boundary),
                                        boundary_cells, incident_cells))
    for domain, coefficient in sorted(coefficients.items()):
        gradient = on_simplices(sol, potential[:, None], domain=domain, grid=grid)
        if gradient is None:
            return
        field = -gradient[:, 0, :]
        with np.errstate(over="ignore", invalid="ignore"):
            flux = coefficient*field
        if not np.isfinite(flux).all():
            return
        groups = sol.topo.bulk[domain]
        try:
            with np.errstate(over="ignore", invalid="ignore"):
                squared_field = sum(float(np.sum(measure*np.sum((basis @ field[ids])**2, axis=-1)))
                                    for ids, measure, basis in quadrature.weighted_basis(xyz, groups, revolved))
        except ValueError:
            return
        integral = coefficient*squared_field*(1 if current else .5)
        if not np.isfinite(integral):
            return
        net = 0.
        for boundary, neighbor, boundary_cells, incident_cells in sides_by_domain[domain]:
            if section:
                outward = section_flux(xyz[:, :2], potential, coefficient, boundary_cells, incident_cells, revolved)
            else:
                outward = boundary_flux(xyz, flux, boundary_cells, incident_cells)
            if outward is None:
                return
            boundaries.append(dict(domain=domain, boundary=boundary, neighbor=neighbor or None, outward=outward))
            net += outward
        domains.append(dict(domain=domain, integral=integral, net_outward=net))
    exterior = sum(side["outward"] for side in boundaries if side["neighbor"] is None)
    integral = sum(row["integral"] for row in domains)
    if np.isfinite([exterior, integral, *(row["net_outward"] for row in domains)]).all():
        suffix = "/m" if section and not revolved else ""
        report = dict(unit=("A" if current else "C")+suffix, integral_unit=("W" if current else "J")+suffix,
                      exterior_outward=exterior, integral=integral, domains=domains, boundaries=boundaries)
        if revolved:
            report["revolved"] = True
        if current and contacts and (losses := contact_ohmic_power(sol, potential, contacts, owners)):
            report["contact_power"] = losses
        return report
