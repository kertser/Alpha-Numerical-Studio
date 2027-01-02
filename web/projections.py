"""Bounded, read-only display operations on verified finite-element and block meshes."""
import numpy as np
from studio.core.results import TET10_SUBCELLS as SUB
from studio.engineering.contracts import require

HEX8_SUBCELLS = ((0, 1, 2, 6), (0, 1, 5, 6), (0, 3, 2, 6),
                 (0, 3, 7, 6), (0, 4, 5, 6), (0, 4, 7, 6))


def cut(topo, values, normal, fraction, *, cell_values=None, keep=None, level=None, vectors=None, domain=None):
    grid = topo.bulk_grid()
    order = topo.order
    kinds = set(grid.celltypes)
    require((order == 1 and kinds in ({10}, {12})) or (order == 2 and kinds == {24}), "unsupported-mesh")
    hexes = kinds == {12}
    xyz = topo.nodes * topo.scale
    cells = grid.cell_connectivity.reshape(-1, 8 if hexes else 4 if order == 1 else 10)
    scope = np.asarray(grid.cell_data["dom"]) == domain if domain is not None else None
    if scope is not None:
        require(scope.any() and cell_values is None and keep is None, "invalid-projection")
        nodes = np.unique(cells[scope])
    normal = np.array(normal, dtype=float)
    length = np.linalg.norm(normal)
    require(np.isfinite(length) and length > 1e-12 and 0 < fraction < 1, "invalid-plane")
    normal /= length
    d = xyz @ normal
    span_values = d[nodes] if scope is not None else d
    span = [float(span_values.min()), float(span_values.max())]
    offset = span[0] + fraction * (span[1] - span[0])
    if level is not None:
        selected = values[nodes] if scope is not None else values
        require(cell_values is None and keep is None and np.isfinite(level) and
                selected.min() < level < selected.max(), "invalid-isosurface")
        # Linear scalar within each display subcell. The original nodal field
        # remains intact for measurements. Equality belongs to the low side.
        d = np.asarray(values, dtype=float).copy()
        offset = float(level)
    d -= offset
    if vectors is not None:
        # A plane through an existing node can miss it by a few ulps. Nearly
        # zero cut edges then leave cracks in the streamline adjacency graph.
        # Snap signed distances only, retaining each distinct native node ID.
        roundoff = 16 * np.finfo(float).eps * (np.abs(xyz) @ np.abs(normal) + max(map(abs, span)))
        d[np.abs(d) <= roundoff] = 0.
    require(np.isfinite(d).all(), "invalid-projection")
    data = np.column_stack((xyz, values))
    if vectors is not None:
        require(level is None and cell_values is None and vectors.shape == xyz.shape
                and np.isfinite(vectors).all(), "invalid-projection")
        data = np.column_stack((data, vectors))
    # Split each element independently. No welding across interfaces or holes.
    hit = (d[cells].min(1) <= 0) & (d[cells].max(1) > 0)
    if scope is not None:
        hit &= scope
    if keep is not None and cell_values is None:
        hit &= keep
    incident = np.flatnonzero(hit)
    cells = cells[hit]
    domains = np.asarray(grid.cell_data["dom"])[hit]
    pieces, ids, parents, count = [], [], [], 0
    coincident = set()
    for sub in (HEX8_SUBCELLS if hexes else [[0,1,2,3]] if order == 1 else SUB):
        tet = cells[:, sub]
        positive = d[tet] > 0
        ordered = np.take_along_axis(tet, positive.argsort(axis=1), axis=1)
        for n in (1, 2, 3):
            rows = positive.sum(1) == n
            if not rows.any():
                continue
            if level is not None and n == 1:
                # A local minimum may lie exactly on a shared face. Count it
                # once by topology, never by coordinates across disjoint parts.
                on_face = rows & (d[ordered[:, :3]] == 0).all(axis=1)
                for i in np.flatnonzero(on_face):
                    face = tuple(sorted(ordered[i, :3]))
                    if face in coincident:
                        rows[i] = False
                    coincident.add(face)
            a, b, c, e = ordered[rows].T
            def cross(i, j):
                require(np.isfinite(d[i] - d[j]).all(), "invalid-projection")
                t = d[i] / (d[i] - d[j])
                interpolated = data[i] + (data[j] - data[i]) * t[:, None]
                if vectors is None:
                    return interpolated
                # Join adjacent display triangles by the native edge or vertex
                # that was intersected. Never weld coincident walls by position.
                u, v = np.where(d[j] == 0, j, i), np.where(d[i] == 0, i, j)
                return np.column_stack((interpolated, np.minimum(u, v), np.maximum(u, v)))
            if n == 2:
                p, q, r, s = cross(a,c), cross(a,e), cross(b,e), cross(b,c)
                facets = [(p,q,r), (p,r,s)]
            else:
                if n == 1:
                    a, e = e, a
                facets = [(cross(a,b), cross(a,c), cross(a,e))]
            for corners in facets:
                count += len(a)
                require(count <= 80000, "scene-limit")
                pieces.append(np.stack(corners, axis=1))
                ids.append(domains[rows])
                if cell_values is not None:
                    parents.append(incident[rows])
    require(pieces, "empty-section")
    facets = np.concatenate(pieces)
    u, v, w = facets[:, :, :3].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(v-u, w-u), axis=1) * .5
    good = area > 0
    require(good.any(), "empty-section")
    if cell_values is not None:
        parent = np.concatenate(parents)
        section_cells = np.unique(parent[good])
        if keep is not None:
            good &= keep[parent]
            require(good.any(), "empty-section")
    facets, area = facets[good], area[good]
    temp = facets[:, :, 3]
    if level is not None:
        temp.fill(level)
    if cell_values is not None:
        native = parent[good]
        temp = np.repeat(cell_values[native, None], 3, axis=1)
    stats = dict(area=float(area.sum()), mean=float(np.average(temp.mean(1), weights=area)),
                 span_m=span, offset=float(offset), normal=normal.tolist(), minimum=float(temp.min()), maximum=float(temp.max()))
    if level is not None:
        stats = dict(area=float(area.sum()), level=float(level), minimum=float(level), maximum=float(level))
    if cell_values is not None:
        stats["nativeElements"] = len(np.unique(native))
        stats["sectionCells"] = section_cells
    if vectors is not None:
        points = facets.reshape(-1, 9)
        _, index, inverse = np.unique(points[:, -2:], axis=0, return_index=True, return_inverse=True)
        return (points[index, :3], inverse.reshape(-1, 3), np.concatenate(ids)[good],
                points[index, 3], stats, points[index, 4:7])
    return (facets[:, :, :3].reshape(-1, 3), np.arange(len(facets)*3).reshape(-1,3),
            np.concatenate(ids)[good], temp.ravel(), stats)


def isolines(xyz, temp, tri, count):
    """Line segments stay within the individual rendered triangles."""
    vertices, samples = [], []
    index = tri[np.arange(len(tri))[:,None], temp[tri].argsort(axis=1)]
    for level in np.linspace(temp.min(), temp.max(), count+2)[1:-1]:
        mask = (temp[index[:,0]] < level) & (level <= temp[index[:,2]])
        a, b, c = index[mask].T
        def cross(i,j):
            return xyz[i]+(xyz[j]-xyz[i])*((level-temp[i])/(temp[j]-temp[i]))[:,None]
        low = temp[b] < level
        vertices.append(np.stack((cross(a,c),cross(np.where(low,b,a), np.where(low,c,b))),axis=1).reshape(-1,3))
        samples.append(np.full(2*len(a),level))
        require(len(xyz)+sum(map(len,samples)) <= 250000, "scene-limit")
    return np.concatenate(vertices), np.concatenate(samples)


def scalar_sections(topo, values, sections, domain):
    """Build all sections on one nodal field, retaining each plane's own measure."""
    def planes():
        for normal, position in sections:
            *geometry, stats = cut(topo, values, normal, position, domain=domain)
            yield (*geometry, dict(stats, position=position))
    return combine_surfaces(planes())


def isosurfaces(topo, values, normal, position, levels, domain):
    """Extract distinct levels from the same verified nodal projection."""
    return combine_surfaces(cut(topo, values, normal, position, level=level, domain=domain) for level in levels)


def combine_surfaces(surfaces):
    vertices, triangles, domains, scalars, sections = [], [], [], [], []
    point_count = 0
    for xyz, tri, owners, temp, stats in surfaces:
        require(point_count + len(xyz) <= 250000, "scene-limit")
        vertices.append(xyz)
        triangles.append(tri + point_count)
        domains.append(owners)
        scalars.append(temp)
        sections.append(dict(stats, triangles=len(tri)))
        point_count += len(xyz)
    return (*map(np.concatenate, (vertices, triangles, domains, scalars)), sections)


QUALITY_EDGES = np.r_[-1., np.linspace(0., 1., 11)]


QUALITY_MODES = ("quality", "scaledJacobian", "edgeRatio", "aspectRatio", "angleSkew")
RATIO_EDGES = np.array([1.2, 1.5, 2., 2.5, 3., 4., 5., 6., 8., 10.])


def corner_metric(mode, xyz, planar):
    """Only native corner nodes, independent of rendering tessellation and midsides."""
    a, b, c = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    width = xyz.shape[1]
    with np.errstate(invalid="ignore", divide="ignore"):
        if mode == "angleSkew" or (planar and mode == "scaledJacobian"):
            require(planar, "unsupported-mesh")
            u, v = np.roll(xyz, -1, axis=1)-xyz, np.roll(xyz, 1, axis=1)-xyz
            u /= np.linalg.norm(u, axis=2, keepdims=True)
            v /= np.linalg.norm(v, axis=2, keepdims=True)
            cross = u[:, :, 0]*v[:, :, 1]-u[:, :, 1]*v[:, :, 0]
            if mode == "scaledJacobian":
                return np.clip(cross.min(axis=1)*(2/np.sqrt(3) if width == 3 else 1.), -1, 1)
            angle = np.arctan2(abs(cross), np.sum(u*v, axis=2))
            ideal = np.pi/3 if width == 3 else np.pi/2
            skew = np.maximum((angle-ideal)/(np.pi-ideal), (ideal-angle)/ideal).max(axis=1)
            # At a reflex quad corner the unsigned angle does not describe the interior.
            if width == 4:
                skew[cross.min(axis=1)*cross.max(axis=1) < 0] = np.nan
            return np.clip(skew, 0, 1)
        require(not planar or width == 3, "unsupported-mesh")
        ab, ac = b-a, c-a
        normal = np.cross(ab, ac)
        if planar:
            twice_area = np.linalg.norm(normal, axis=1)
            longest = np.maximum.reduce([np.linalg.norm(edge, axis=1) for edge in (ab, ac, c-b)])
            return np.sqrt(3)/2*longest**2/twice_area
        d = xyz[:, 3]
        ad, bc, bd, cd = d-a, c-b, d-b, d-c
        volume6 = np.sum(normal*ad, axis=1)
        edges = [np.linalg.norm(x, axis=1) for x in (ab, ac, ad, bc, bd, cd)]
        if mode == "scaledJacobian":
            x, y, z, p, q, r = edges
            denom = np.maximum.reduce((x*y*z, x*p*q, y*p*r, z*q*r))
            return np.clip(np.sqrt(2)*volume6/denom, -1, 1)
        twice_area = np.maximum.reduce([np.linalg.norm(face, axis=1) for face in
                                         (normal, np.cross(ab, ad), np.cross(ac, ad), np.cross(bc, bd))])
        return np.sqrt(2/3)*np.maximum.reduce(edges)*twice_area/abs(volume6)


def corner_classes(mode, xyz, planar, sizes, shortest):
    if mode == "edgeRatio":
        q = np.divide(sizes, shortest, out=np.full(len(sizes), np.nan), where=shortest > 0)
    else:
        q = corner_metric(mode, xyz, planar)
    q = np.where(np.isfinite(q) & (shortest > 0), q, np.nan)
    if mode == "scaledJacobian":
        indices = np.minimum(10, np.searchsorted(QUALITY_EDGES, q, side="right")-1)
    elif mode == "angleSkew":
        indices = 10-np.searchsorted(np.arange(1, 11)/10, q, side="right")
    else:
        q = np.maximum(1., q)
        indices = 10-np.searchsorted(RATIO_EDGES, q, side="right")
    return q, np.where(np.isfinite(q), indices, 11)


def quality_classes(topo):
    """One class per native cell in the same domain order as Topology._grid."""
    values, classes = [], []
    for region, blocks in sorted(topo.bulk.items()):
        count = sum(len(connectivity) for _, connectivity in blocks)
        data = topo.quality.get(region)
        if data is None:
            values.append(np.full(count, np.nan))
            classes.append(np.full(count, 12))
            continue
        data = np.asarray(data, dtype=float)
        if data.shape != (count,):
            data = np.full(count, np.nan)
        category = np.minimum(10, np.searchsorted(QUALITY_EDGES, data, side="right") - 1)
        valid = np.isfinite(data) & (data >= -1) & (data <= 1)
        values.append(np.where(valid, data, np.nan))
        classes.append(np.where(valid, category, 11))
    return np.concatenate(values), np.concatenate(classes)


def quality_hulls(points, connectivity, planar):
    """Display the original cell corners, including enclosed cells."""
    width = connectivity.shape[1]
    facets = [[0, 1, 2]] if width == 3 else (
        [[0, 1, 2], [0, 2, 3]] if planar else
        [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
    return points[connectivity[:, facets]].reshape(-1, 3), len(facets)


PLANAR_WIDTHS = {5: 3, 9: 4, 22: 6, 28: 9}
PLANAR_CORNERS = {5: 3, 9: 4, 22: 3, 28: 4}
PLANAR_TESSELLATION = {5: 1, 9: 2, 22: 4, 28: 8}


def planar_blocks(grid, order):
    kinds = set(grid.celltypes)
    require(kinds and kinds <= ({5, 9} if order == 1 else {22, 28}), "unsupported-mesh")
    if len(kinds) == 1:
        kind = int(next(iter(kinds)))
        yield kind, np.arange(len(grid.celltypes)), grid.cell_connectivity.reshape(-1, PLANAR_WIDTHS[kind])
        return
    offsets = grid.cell_offsets if hasattr(grid, "cell_offsets") else grid.offset
    for kind in sorted(kinds):
        indices = np.flatnonzero(grid.celltypes == kind)
        nodes = offsets[indices, None] + np.arange(PLANAR_WIDTHS[kind])
        yield int(kind), indices, grid.cell_connectivity[nodes]


def metrics(topo, tri, face, mode, quality_bins=None, quality_section=None):
    """Constant per-cell color on native boundary facets. No vertex averaging."""
    grid = topo.bulk_grid()
    planar = topo.sdim == 2
    linear = topo.order == 1
    kinds = set(grid.celltypes)
    p = topo.nodes * topo.scale
    sample = np.arange(len(grid.celltypes))
    if planar:
        blocks = [(kind, indices, connectivity[:, :PLANAR_CORNERS[kind]])
                  for kind, indices, connectivity in planar_blocks(grid, topo.order)]
    else:
        kind, width = (10, 4) if linear else (24, 10)
        require(kinds == {kind}, "unsupported-mesh")
        cell = grid.cell_connectivity.reshape(-1, width)[:, :4]
        blocks = [(kind, sample, cell)]
    sizes, shortest = np.empty(len(sample)), np.empty(len(sample))
    corner_mode = mode in QUALITY_MODES and mode != "quality"
    q, classes = (np.empty(len(sample)), np.empty(len(sample), dtype=int)) if corner_mode else quality_classes(topo)
    for _, indices, connectivity in blocks:
        corners = connectivity.shape[1]
        edges = ([(0, 1), (1, 2), (2, 3), (3, 0)] if planar and corners == 4 else
                 [(i, j) for i in range(corners) for j in range(i)])
        lengths = [np.linalg.norm(p[connectivity[:, i]]-p[connectivity[:, j]], axis=1) for i, j in edges]
        longest_edge, shortest_edge = np.maximum.reduce(lengths), np.minimum.reduce(lengths)
        sizes[indices], shortest[indices] = longest_edge, shortest_edge
        if corner_mode:
            q[indices], classes[indices] = corner_classes(mode, p[connectivity], planar, longest_edge, shortest_edge)
    # Lower categories are worse for every metric. Break ties numerically on shared facets.
    rank = -q if mode in ("edgeRatio", "aspectRatio", "angleSkew") else q
    if mode in QUALITY_MODES:
        mode = "quality"
    section_data = None
    if quality_section is not None:
        keep = None
        if quality_bins is not None:
            first, last = quality_bins
            keep = (classes >= first) & (classes <= last)
        xyz, _, regions, values, section = cut(
            topo, np.zeros(len(p)), quality_section.normal, quality_section.position,
            cell_values=classes if mode == "quality" else np.zeros(len(cell)), keep=keep,
        )
        sample = section["sectionCells"]
        section_data = (xyz, regions, values.reshape(-1, 3)[:, 0] if mode == "quality" else None)
    valid = q[sample]
    valid = valid[np.isfinite(valid)]
    stats = dict(histogram=np.bincount(classes[sample], minlength=13).tolist(), smallest=float(sizes.min()),
                 largest=float(sizes.max()), minimumQuality=float(valid.min()) if valid.size else None,
                 maximumQuality=float(valid.max()) if valid.size else None, elements=len(q), nodes=len(p),
                 selectedElements=len(q))
    if mode == "quality":
        good = (shortest > 0) & np.isfinite(sizes)
        usable = sample[good[sample]]
        ratio = sizes[usable] / shortest[usable]
        ratio = ratio[np.isfinite(ratio)]
        stats.update(
            meanQuality=float(valid.mean()) if valid.size else None,
            qualityPercentiles=(np.percentile(valid, [1, 5, 50, 95, 99]).tolist()
                                if valid.size else None),
            zeroQuality=int(np.count_nonzero(valid == 0)),
            edgeRatio=(np.r_[ratio.min(), np.percentile(ratio, [50, 95]), ratio.max()].tolist()
                       if len(ratio) else None),
            unavailableEdgeRatio=len(sample)-len(ratio),
        )
    if section_data is not None:
        stats.update(selectedElements=section["nativeElements"], sectionElements=len(sample), sectionOffset=section["offset"])
        return section_data, stats
    if quality_bins is not None:
        first, last = quality_bins
        keep = (classes >= first) & (classes <= last)
        count = int(keep.sum())
        vertex_count = sum(int(keep[indices].sum())*(3 if connectivity.shape[1] == 3 else 6 if planar else 12)
                           for _, indices, connectivity in blocks)
        require(count > 0 and vertex_count <= 250000, "empty-or-oversize-quality-range")
        stats["selectedElements"] = count
        hulls = []
        for _, indices, connectivity in blocks:
            mask = keep[indices]
            points, sides = quality_hulls(p, connectivity[mask], planar)
            ids = indices[mask]
            hulls.append((points, np.repeat(np.asarray(grid.cell_data["dom"])[ids], sides), np.repeat(classes[ids], sides)))
        return tuple(np.concatenate(arrays) for arrays in zip(*hulls, strict=True)), stats
    if not mode:
        return None, stats
    if planar:
        require(mode != "boundary", "volume-required")
        values = {"quality": classes, "size": sizes, "domain": np.asarray(grid.cell_data["dom"])}[mode]
        displayed = np.concatenate([np.repeat(values[indices], PLANAR_TESSELLATION[kind]) for kind, indices, _ in blocks])
        require(len(tri) == len(displayed), "unsupported-mesh")
        return displayed, stats
    if mode == "boundary":
        return face.astype(float), stats
    boundary = topo.boundary_grid().cell_connectivity.reshape(-1, 3 if linear else 6)[:, :3]
    # Index only requested facets. At internal interfaces choose the incident
    # tetrahedron with worse quality. Keep each face's color discontinuous.
    wanted = {tuple(k): i for i,k in enumerate(np.sort(boundary,axis=1).tolist())}
    require(len(wanted) == len(boundary), "duplicate-boundary")
    owners = np.full(len(wanted), -1)
    for omit in range(4):
        for i,key in enumerate(np.sort(np.delete(cell,omit,axis=1),axis=1).tolist()):
            j = wanted.get(tuple(key))
            if j is not None and (owners[j] == -1 or (not np.isfinite(q[i]) or rank[i] < rank[owners[j]])):
                owners[j] = i
    require((owners >= 0).all(), "missing-owner")
    values = {"quality":classes, "size":sizes, "domain":np.asarray(grid.cell_data["dom"])}[mode]
    return np.repeat(values[owners], 1 if linear else 4), stats
