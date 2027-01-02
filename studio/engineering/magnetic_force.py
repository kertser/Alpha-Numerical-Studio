"""Axial Maxwell-stress equilibrium of an enclosed stationary axisymmetric body."""
import re
from pathlib import Path

import numpy as np

from .contracts import digest, require
from .meridian import edge_integral


def supports(sol):
    return (sol.kind == "study.stationary" and sol.sdim == 2 and not sol.moving and sol.meta.get("axi")
            and sol.meta.get("physics") == ["mf"] and len(sol.frames) == 1
            and "magnetic flux density e" in sol.meta.get("side_fields", ()))


def air_material(deck, domains, constant, body_definition):
    matches = re.findall(r"(?im)^[ \t]*Permeability of Vacuum[ \t]*=[ \t]*Real[ \t]+([0-9.eE+-]+)[ \t]*$", deck)
    if len(matches) != 1:
        return set(), None
    try:
        mu0 = float(matches[0])
    except ValueError:
        return set(), None
    if not np.isfinite(mu0) or mu0 <= 0:
        return set(), None
    air = set()
    for domain in domains:
        body = body_definition(deck, domain)
        if (body and not re.search(r"(?im)^[ \t]*Body Force\b", body)
                and constant(deck, "Relative Permeability", domain=domain) == 1
                and constant(deck, "Electric Conductivity", positive=False, domain=domain) == 0):
            air.add(domain)
    return air, mu0


def exterior(sol, selected, xyz):
    """Collect the conforming interface edges, including their quadratic midpoints."""
    bulk = sol.topo.bulk
    require(all(kind == 9 for blocks in bulk.values() for kind, _ in blocks), "magnetic-force-scope")
    boundary = {}
    for domain in sorted(selected):
        for _, cells in bulk[domain]:
            for cell in cells:
                for i in range(3):
                    j = (i+1) % 3
                    a, b = sorted((cell[i], cell[j]))
                    edge = (a, b, cell[3+i])
                    shells = boundary.setdefault((a, b), [])
                    shells.append(edge)
    require(all(len(edges) <= 2 and edges[0] == edges[-1] for edges in boundary.values()), "magnetic-force-scope")
    axis_tolerance = 32*np.spacing(np.max(xyz[:, 0]))
    boundary = {key: [edges[0], []] for key, edges in boundary.items()
                if len(edges) == 1 and np.max(abs(xyz[list(edges[0]), 0])) > axis_tolerance}
    for domain, blocks in bulk.items():
        if domain in selected:
            continue
        for _, cells in blocks:
            for cell in cells:
                for i in range(3):
                    a, b = sorted((cell[i], cell[(i+1) % 3]))
                    hit = boundary.get((a, b))
                    if hit:
                        require(cell[3+i] == hit[0][2], "magnetic-force-scope")
                        hit[1].append(domain)
    groups = {}
    for edge, air in boundary.values():
        require(len(air) == 1 and air[0] in sol.magnetic_air, "magnetic-force-scope")
        groups.setdefault(air[0], []).append(edge)
    require(groups, "magnetic-force-scope")
    return groups


def axial_force(sol, domains, source):
    require(supports(sol) and getattr(sol, "magnetic_air", ()), "magnetic-force-source")
    selected = set(domains)
    require(selected and selected <= set(sol.topo.bulk) - sol.magnetic_air, "magnetic-force-scope")
    xyz = sol.topo.nodes * sol.scale
    require(np.isfinite(xyz).all() and np.all(xyz[:, 0] >= 0), "magnetic-force-scope")
    groups = exterior(sol, selected, xyz)
    sides = sol.sides(0).get("magnetic flux density", {})
    side_archive = Path(sol.frames[0].file).with_name(Path(sol.frames[0].file).name.replace("case_t", "sides_t", 1))
    require(set(groups) <= sides.keys() and side_archive.is_file(), "magnetic-force-source")
    bulk = [block for domain in sorted(selected) for block in sol.topo.bulk[domain]]
    force = area = 0.
    checksums = {}

    def traction(_, normal, field):
        normal_flux = np.einsum("cqi,cqi->cq", field[..., :2], normal)
        axial = (normal_flux*field[..., 1] - .5*np.sum(field**2, axis=2)*normal[..., 1])/sol.magnetic_mu0
        return np.stack((axial, np.linalg.norm(normal, axis=-1)), axis=-1)

    for air, edges in sorted(groups.items()):
        cells = np.asarray(edges)
        indices, data = sides[air]
        require(data.shape == (len(indices), 3) and np.isfinite(data).all()
                and np.max(np.abs(data[:, 2])) <= 1e-10*np.max(np.abs(data))
                and np.isin(cells, indices).all(), "magnetic-force-source")
        values = np.zeros_like(xyz)
        values[indices] = data
        result = edge_integral(xyz, bulk, [(8, cells)], values, True, traction)
        require(result is not None, "magnetic-force-scope")
        force += result[0]
        area += result[1]
        checksums[str(air)] = digest(cells.astype("<i8").tobytes()+values[cells].astype("<f8").tobytes())
    require(np.isfinite([force, area]).all() and area > 0, "magnetic-force-scope")
    return dict(kind="magnetic-force", source=source, domains=sorted(selected), air_domains=sorted(groups),
                axial_force_N=float(force), surface_m2=float(area), side_archive_hash=digest(side_archive.read_bytes()),
                sample_hash=digest(checksums),
                method="Maxwell stress from archived air-side magnetic flux density, integrated on the closed revolved exterior. "
                       "The axial force is positive along +Y. The estimate depends on the air-side mesh resolution.")
