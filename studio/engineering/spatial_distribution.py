"""Area and volume statistics of the linear field on each display simplex."""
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


def report(topo, column, domains, bins, threshold):
    xyz = topo.nodes*topo.scale
    values, measures = [], []
    for cells in simplices(topo, domains):
        relative = xyz[cells[:, 1:]]-xyz[cells[:, :1]]
        if topo.sdim == 2:
            weight = np.linalg.norm(np.cross(relative[:, 0], relative[:, 1]), axis=1)/2
        else:
            weight = np.abs(np.linalg.det(relative))/6
        values.append(np.sort(column[cells], axis=1))
        measures.append(weight)
    samples = np.concatenate(values)
    weight = np.concatenate(measures)
    measure = float(weight.sum())
    require(np.isfinite(weight).all() and (weight > 0).all() and np.isfinite(samples).all()
            and np.isfinite(measure) and measure > 0, "spatial-distribution-unavailable")
    lo, hi = float(samples[:, 0].min()), float(samples[:, -1].max())
    corners = samples.shape[1]
    abs_scale = max(abs(lo), abs(hi)) or 1.
    normalized = samples/abs_scale
    normalized_weights = weight/measure

    def moment_two(points):
        # Uniform barycentric coordinates on the simplex have diagonal
        # second moment 2/(n*(n+1)) and off-diagonal moment 1/(n*(n+1)).
        return ((points.sum(axis=1)**2 + (points**2).sum(axis=1)) * normalized_weights).sum() / (corners*(corners+1))

    span = hi-lo
    if not span:
        mean, deviation = lo, 0.
    elif np.isfinite(span):
        shifted = (samples-lo)/span
        center = float(np.clip((shifted.mean(axis=1)*normalized_weights).sum(), 0., 1.))
        mean = float(np.clip(lo + center*span, lo, hi))
        deviation = float(np.sqrt(moment_two(shifted-center)) * span)
    else:
        center = float(np.clip((normalized.mean(axis=1)*normalized_weights).sum(), -1., 1.))
        mean = center*abs_scale
        deviation = float(min(1., np.sqrt(moment_two(normalized-center))) * abs_scale)
    rms = float(min(1., np.sqrt(moment_two(normalized))) * abs_scale)

    def below(level):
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

    spatial = dict(measure=measure, measure_unit="m^2" if topo.sdim == 2 else "m^3", domains=domains,
                   simplices=len(samples), intervals=histogram)
    data = dict(minimum=lo, maximum=hi, mean=mean, rms=rms, deviation=deviation, edges=edges,
                spatial=spatial, quantiles=[percentile(share) for share in (.05,.5,.95)])
    if threshold is not None:
        less = np.clip(below(threshold), 0., measure)
        equal = np.clip(weight[(samples[:, 0] == threshold) & (samples[:, -1] == threshold)].sum(), 0., measure-less)
        spatial.update(below=float(less), equal=float(equal), above=float(measure-less-equal))
        data["threshold"] = threshold
    return data
