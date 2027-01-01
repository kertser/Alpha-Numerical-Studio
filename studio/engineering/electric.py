"""Electric field recovery and one-sided balances from archived potential."""

from collections import defaultdict
import re

import numpy as np

from . import quadrature
from .gradients import on_simplices


QUANTITIES = {
    "electric_field": ("E", "V/m", ["x", "y", "z"]),
    "electric_displacement": ("D", "C/m^2", ["x", "y", "z"]),
    "electric_energy": ("w_e", "J/m^3", []),
    "conduction_current": ("J", "A/m^2", ["x", "y", "z"]),
    "ohmic_loss": ("Q_J", "W/m^3", []),
}
LAYOUT = "Recovered from potential · local Jacobian weighting"
MAX_BALANCE_DOMAINS = 16
MAX_BALANCE_CELLS = 150_000
MAX_BALANCE_SIDES = 1024
TET_FACES = ((1, 2, 3), (0, 2, 3), (0, 1, 3), (0, 1, 2))


def conductivity_table(deck):
    """Accept only the literal single-material table emitted by the Elmer solver."""
    lines = deck.splitlines()
    materials = [i for i, line in enumerate(lines) if re.fullmatch(r"Material [0-9]+", line.strip(), re.I)]
    entries = [i for i, line in enumerate(lines) if re.match(r"\s*Electric Conductivity\b", line, re.I)]
    if len(materials) != 1 or len(entries) != 1:
        return
    start, i = materials[0], entries[0]
    if (i <= start or "End" in lines[start:i] or lines[i:i+2] !=
            ["  Electric Conductivity = Variable Temperature", "    Real"]):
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


def layout(sol, name):
    if name in ("conduction_current", "ohmic_loss") and isinstance(getattr(sol, "electric_coefficient", None), np.ndarray):
        return LAYOUT+" · σ(T)"
    return LAYOUT


def coefficient(deck, physics, material_constant, *, domain=None):
    if "ec" in physics:
        value = material_constant(deck, "Electric Conductivity", domain=domain)
        if domain is None and value is None and set(physics) == {"ec", "ht"}:
            return conductivity_table(deck)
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


def boundary_sides(topology):
    """Pair each tagged triangle with its adjacent bulk element on each side."""
    if sum(len(cells) for groups in topology.bulk.values() for _, cells in groups) > MAX_BALANCE_CELLS:
        return
    if len(topology.bnd) > MAX_BALANCE_SIDES:
        return
    faces = {}
    for boundary, groups in topology.bnd.items():
        for kind, cells in groups:
            if kind not in (2, 9):
                return
            for row in cells:
                key = tuple(sorted(row[:3]))
                if key in faces:
                    return
                faces[key] = (boundary, kind, row, [])
    for domain, groups in topology.bulk.items():
        for block, (kind, cells) in enumerate(groups):
            if kind not in (4, 11):
                return
            for index, tet in enumerate(cells):
                for corners in TET_FACES:
                    face = faces.get(tuple(sorted(tet[j] for j in corners)))
                    if face:
                        face[3].append((domain, kind, (block, index), tet))
    sides = {}
    for boundary, face_kind, face, owners in faces.values():
        if len(owners) not in (1, 2) or len(owners) == 2 and owners[0][0] == owners[1][0]:
            return
        for index, (domain, tet_kind, cell, tet) in enumerate(owners):
            neighbor = owners[1-index][0] if len(owners) == 2 else 0
            triangles, tetrahedra = sides.setdefault((domain, boundary, neighbor), (defaultdict(list), defaultdict(dict)))
            triangles[face_kind].append(face)
            tetrahedra[tet_kind][cell] = tet
    if len(sides) <= MAX_BALANCE_SIDES:
        return sides


def boundary_flux(xyz, flux, triangles, tetrahedra):
    faces = [(kind, np.asarray(rows)) for kind, rows in triangles.items()]
    bulk = [(kind, np.asarray(list(rows.values()))) for kind, rows in tetrahedra.items()]
    total = 0.

    def accumulate(ids, weights, shape, at, normals):
        nonlocal total
        total += np.einsum("q,qn,cnd,cqd->", weights, shape, flux[ids], normals)

    if quadrature.exterior_faces(xyz, bulk, faces, accumulate) and np.isfinite(total):
        return float(total)


def domain_balance(sol, potential, coefficients):
    """Recover flux independently on each material and integrate in SI units."""
    physics = set(sol.physics_kinds)
    if (sol.sdim != 3 or sol.moving or sol.kind != "study.stationary" or physics not in ({"ec"}, {"es"}, {"ec", "ht"})
            or sol.meta.get("var_domains") or sol.meta.get("backend") == "openfoam"
            or not 2 <= len(coefficients) <= MAX_BALANCE_DOMAINS
            or set(coefficients) != set(sol.topo.bulk) or not all(coefficients.values())):
        return
    sides = boundary_sides(sol.topo)
    if not sides or {domain for domain, _, _ in sides} != set(coefficients):
        return
    xyz = sol.topo.nodes*sol.scale
    current = "ec" in physics
    grid = sol.topo.bulk_grid()
    domains, boundaries = [], []
    sides_by_domain = defaultdict(list)
    for (domain, boundary, neighbor), (triangles, tetrahedra) in sorted(sides.items()):
        sides_by_domain[domain].append((boundary, neighbor, triangles, tetrahedra))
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
                                    for ids, measure, basis in quadrature.weighted_basis(xyz, groups, False))
        except ValueError:
            return
        integral = coefficient*squared_field*(1 if current else .5)
        if not np.isfinite(integral):
            return
        net = 0.
        for boundary, neighbor, triangles, tetrahedra in sides_by_domain[domain]:
            outward = boundary_flux(xyz, flux, triangles, tetrahedra)
            if outward is None:
                return
            boundaries.append(dict(domain=domain, boundary=boundary, neighbor=neighbor or None, outward=outward))
            net += outward
        domains.append(dict(domain=domain, integral=integral, net_outward=net))
    exterior = sum(side["outward"] for side in boundaries if side["neighbor"] is None)
    integral = sum(row["integral"] for row in domains)
    if np.isfinite([exterior, integral, *(row["net_outward"] for row in domains)]).all():
        return dict(unit="A" if current else "C", integral_unit="W" if current else "J",
                    exterior_outward=exterior, integral=integral, domains=domains, boundaries=boundaries)
