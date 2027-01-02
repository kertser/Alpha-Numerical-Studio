"""Verify the normal contact evidence of a closed or open planar mortar pair."""

import numpy as np

from .contracts import digest, require
from .quadrature import nodal_weights


def report(sol, model, pair):
    require(sol.sdim == 2 and not sol.meta.get("axi") and len(sol.frames) == 1,
            "structural-contact-evidence")
    arrays = sol.arrays(0)
    names = {"gap": "distance", "pressure": "normalload", "weight": "weight", "active": "active"}
    native = {name: arrays.get("displacement contact "+field) for name, field in names.items()}
    count = len(sol.topo.nodes)
    require(all(value is not None and value.shape == (count,) and np.isfinite(value).all()
                for value in native.values()), "structural-contact-evidence")
    source = sol._node_mask("boundary", pair["source"])
    destination = sol._node_mask("boundary", pair["destination"])
    require(source is not None and source.any() and destination is not None and destination.any()
            and not np.any(source & destination), "structural-contact-evidence")
    weights = native["weight"]
    selected = weights > 0
    require((weights >= 0).all() and np.array_equal(selected, source), "structural-contact-evidence")
    groups = [group for face in pair["source"] for group in sol.topo.bnd[face]]
    expected = nodal_weights(sol.topo.nodes*sol.scale, groups, False)
    require(expected is not None and np.isclose(weights.sum(), expected[1], rtol=1e-6, atol=0),
            "structural-contact-evidence")
    gap, pressure, active = (native[name][selected] for name in ("gap", "pressure", "active"))
    require(np.all(np.isin(active, [-1., 0., 1.])), "structural-contact-evidence")
    tolerance = 1e-8*np.ptp(sol.topo.nodes*sol.scale, axis=0).max()
    force = float(weights[selected] @ pressure)
    require(gap.min() >= -tolerance and force >= -1e-8, "structural-contact-evidence")
    residual = arrays.get("displacement contact load")
    require(residual is not None and residual.shape == (count, 3) and np.isfinite(residual).all(),
            "structural-contact-evidence")
    # Elmer reports the normal component in each side's local frame.
    signed = [float(np.sum(residual[mask, 0])) for mask in (source, destination)]
    require(np.allclose(np.abs(signed), force, rtol=1e-5, atol=1e-8), "structural-contact-balance")
    feature = model.by_tag(pair["pair"])
    return dict(**pair, label=feature.label if feature else pair["pair"],
                status="engaged" if force > 1e-8 else "touching" if gap.min() <= tolerance else "open",
                minimum_gap_m=float(gap.min()), maximum_gap_m=float(gap.max()),
                length_m=float(weights.sum()), compressive_force_N_per_m=max(0., force),
                mean_pressure_Pa=max(0., force)/weights.sum(), active_nodes=int(np.count_nonzero(active == 1)),
                nodes=int(np.count_nonzero(selected)),
                inputs={**{name: digest(value.astype("<f8").tobytes()) for name, value in native.items()},
                        "contact_load": digest(residual.astype("<f8").tobytes())})
