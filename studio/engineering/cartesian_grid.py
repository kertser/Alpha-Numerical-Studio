"""Regular plane and volume samples of a sealed finite-element solution."""

import math

import numpy as np

from . import fields
from .contracts import PlotAddress, digest, require


def axes_for(spec, source, record):
    counts = np.asarray(spec.counts)
    low = np.asarray(spec.minimum_m)
    high = np.asarray(spec.maximum_m)
    span = high - low
    require(np.count_nonzero(counts > 1) >= 2 and math.prod(spec.counts) <= 16384
            and np.all(np.where(counts > 1, span > 0, span == 0)), "analysis-grid-range")
    axes = [np.linspace(a, b, n) for a, b, n in zip(low, high, counts, strict=True)]
    require(all(np.all(np.diff(axis) > 0) for axis in axes), "analysis-grid-range")
    require(record["dimension"] == spec.dimension and record["association"] == "point"
            and record["coordinates"] == "Cartesian"
            and source["quantity"]["configuration"] == "undeformed", "analysis-grid-source")
    if record["dimension"] == 2:
        require(counts[2] == 1 and low[2] == 0, "analysis-grid-plane")
    return axes


def evaluate(spec, project, result, blob):
    query = PlotAddress(version=1, project=project, **spec.source.model_dump())
    with fields.verified_array(query, result, blob) as (sol, record, values, anchor):
        require(not sol.moving, "analysis-grid-source")
        axes = axes_for(spec, anchor, record)
        points = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
        column = fields.selected_column(record, values, sol.topo.nodes, spec.source)
        sampled, mask = fields.interpolate(sol, record, column, points)
        observed = sampled[mask]
        data = dict(axes_m=[axis.tolist() for axis in axes],
                    values=[float(value) if valid else None for value, valid in zip(sampled, mask, strict=True)])
        source = fields.evaluated_source(anchor, record, spec.source.name, column, spec.source.derived)
    return dict(kind="cartesian-grid", source=source, **data, sample_hash=digest(data),
                inside=len(observed), minimum=float(observed.min()) if len(observed) else None,
                maximum=float(observed.max()) if len(observed) else None,
                method="Interpolation on original finite elements. Samples outside the field are empty.")
