"""Area and volume statistics of the linear field on each display simplex."""
import math

import numpy as np

from studio.core.results import PERM_GMSH_TO_VTK, TET10_SUBCELLS, TRI6_SUBCELLS
from .contracts import require


def simplices(topo, domains):
    subdivisions = {9: TRI6_SUBCELLS, 11: TET10_SUBCELLS}
    groups = [block for domain in domains for block in topo.bulk[domain]]
    kinds = (2, 9) if topo.sdim == 2 else (4, 11)
    require(bool(groups) and all(kind in kinds for kind, _ in groups), "spatial-distribution-unavailable")
    count = sum(len(cells) * (len(subdivisions[kind]) if kind in subdivisions else 1) for kind, cells in groups)
    require(0 < count <= 400000, "spatial-distribution-limit")
    for kind, cells in groups:
        if kind in PERM_GMSH_TO_VTK:
            cells = cells[:, PERM_GMSH_TO_VTK[kind]]
        if kind in subdivisions:
            cells = cells[:, subdivisions[kind]].reshape(-1, topo.sdim+1)
        yield cells


def fraction(start, end, value):
    start, end = np.broadcast_arrays(start, end)
    with np.errstate(over="ignore"):
        num = value-start
        den = end-start
    normal = np.isfinite(den)
    result = np.empty_like(den)
    result[normal] = num[normal] / den[normal]
    if not normal.all():
        result[~normal] = (value/2-start[~normal]/2) / (end[~normal]/2-start[~normal]/2)
    return result


def below_level(sorted_values, level):
    """Return the fraction of each simplex strictly below level, including plateaus."""
    corners = sorted_values.shape[1]
    count = (sorted_values < level).sum(axis=1)
    portion = (count == corners).astype(float)
    one = sorted_values[count == 1]
    portion[count == 1] = fraction(one[:, :1], one[:, 1:], level).prod(axis=1)
    last = sorted_values[count == corners-1]
    portion[count == corners-1] = 1 - fraction(last[:, -1:], last[:, :-1], level).prod(axis=1)
    if corners == 4:
        a, b, c, d = sorted_values[count == 2].T
        p, q = fraction(a, c, level), fraction(a, d, level)
        r, s = fraction(b, c, level), fraction(b, d, level)
        # The two lower vertices and four crossings form a prism. The
        # three terms are the barycentric volumes of its tetrahedra.
        portion[count == 2] = p*q + (1-p)*r*q + (1-q)*r*s
    return portion


def below_revolved(sorted_values, radii, level):
    """Integrate radius on each clipped triangle, divided by the parent area."""
    count = (sorted_values < level).sum(axis=1)
    average = radii.mean(axis=1)
    portion = np.where(count >= 2, average, 0.)
    for corners_below, order, sign in ((1, (0, 1, 2), 1), (2, (2, 0, 1), -1)):
        selected = count == corners_below
        values = sorted_values[selected][:, order]
        radius = radii[selected][:, order]
        crossings = fraction(values[:, :1], values[:, 1:], level)
        edge_radii = (1-crossings)*radius[:, :1] + crossings*radius[:, 1:]
        portion[selected] += sign*crossings.prod(axis=1)*(radius[:, 0]+edge_radii.sum(axis=1))/3
    return portion


def report(topo, column, domains, bins, threshold, *, revolved=False):
    xyz = topo.nodes*topo.scale
    values, measures, radial = [], [], []
    if revolved:
        require(topo.sdim == 2 and np.min(xyz[:, 0]) >= -32*np.spacing(np.abs(xyz).max()),
                "spatial-distribution-unavailable")
    for cells in simplices(topo, domains):
        relative = xyz[cells[:, 1:]]-xyz[cells[:, :1]]
        if topo.sdim == 2:
            weight = np.linalg.norm(np.cross(relative[:, 0], relative[:, 1]), axis=1)/2
        else:
            weight = np.abs(np.linalg.det(relative))/6
        sample = column[cells]
        if revolved:
            order = np.argsort(sample, axis=1)
            radial.append(np.maximum(0., np.take_along_axis(xyz[cells, 0], order, axis=1)))
            sample = np.take_along_axis(sample, order, axis=1)
        else:
            sample = np.sort(sample, axis=1)
        values.append(sample)
        measures.append(weight)
    samples = np.concatenate(values)
    weight = np.concatenate(measures)
    if revolved:
        radius = np.concatenate(radial)
        area_tau = weight*math.tau
        weight = area_tau*radius.mean(axis=1)
    measure = float(weight.sum())
    require(np.isfinite(weight).all() and (weight > 0).all() and np.isfinite(samples).all()
            and np.isfinite(measure) and measure > 0, "spatial-distribution-unavailable")
    lo, hi = float(samples[:, 0].min()), float(samples[:, -1].max())
    corners = samples.shape[1]
    abs_scale = max(abs(lo), abs(hi)) or 1.
    normalized = samples/abs_scale
    normalized_weights = weight/measure
    if revolved:
        normalized_area = area_tau/measure
        radius_sum = radius.sum(axis=1)

    def moment_one(points):
        if revolved:
            return ((radius_sum*points.sum(axis=1) + (radius*points).sum(axis=1))*normalized_area).sum()/12
        return (points.mean(axis=1)*normalized_weights).sum()

    def moment_two(points):
        total, squared = points.sum(axis=1), points**2
        uniform = total**2 + squared.sum(axis=1)
        if revolved:
            # On a triangle, E[lambda_i^3] = 6/60, E[lambda_i^2 lambda_j] = 2/60,
            # and E[lambda_1 lambda_2 lambda_3] = 1/60. The third factor is radius.
            weighted = radius_sum*uniform + 2*(total*(radius*points).sum(axis=1) + (radius*squared).sum(axis=1))
            return (weighted*normalized_area).sum()/60
        return (uniform*normalized_weights).sum()/(corners*(corners+1))

    span = hi-lo
    if not span:
        mean, deviation = lo, 0.
    elif np.isfinite(span):
        shifted = (samples-lo)/span
        center = float(np.clip(moment_one(shifted), 0., 1.))
        mean = float(np.clip(lo + center*span, lo, hi))
        deviation = float(np.sqrt(moment_two(shifted-center)) * span)
    else:
        center = float(np.clip(moment_one(normalized), -1., 1.))
        mean = center*abs_scale
        deviation = float(min(1., np.sqrt(moment_two(normalized-center))) * abs_scale)
    rms = float(min(1., np.sqrt(moment_two(normalized))) * abs_scale)

    def below(level):
        if revolved:
            return float((area_tau*below_revolved(samples, radius, level)).sum())
        return float((weight * below_level(samples, level)).sum())

    fractions = np.arange(1, bins, dtype=float)/bins
    inside = lo*(1-fractions) + hi*fractions
    edges = [lo, *np.unique(inside[(inside > lo) & (inside < hi)]).tolist(), hi]
    totals = np.clip(np.r_[0., [below(edge) for edge in edges[1:-1]], measure], 0, measure)
    histogram = np.diff(np.maximum.accumulate(totals)).tolist()

    def percentile(share):
        left, right = lo, hi
        mass_roundoff = 32*np.finfo(float).eps*measure
        for _ in range(36):
            trial = left/2 + right/2
            if trial == left or trial == right:
                break
            if below(trial) + mass_roundoff < share*measure:
                left = trial
            else:
                right = trial
        return right

    spatial = dict(measure=measure, measure_unit="m^3" if revolved or topo.sdim == 3 else "m^2", domains=domains,
                   simplices=len(samples), intervals=histogram, **({"revolved": True} if revolved else {}))
    data = dict(minimum=lo, maximum=hi, mean=mean, rms=rms, deviation=deviation, edges=edges,
                spatial=spatial, quantiles=[percentile(share) for share in (.05,.5,.95)])
    if threshold is not None:
        less = np.clip(below(threshold), 0., measure)
        equal = np.clip(weight[(samples[:, 0] == threshold) & (samples[:, -1] == threshold)].sum(), 0., measure-less)
        spatial.update(below=float(less), equal=float(equal), above=float(measure-less-equal))
        data["threshold"] = threshold
    return data
