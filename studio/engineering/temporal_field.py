"""Time-weighted nodal statistics over a contiguous, sealed solution window."""

import numpy as np

from . import fields
from .contracts import digest, require


def window_records(spec, result, anchor, descriptor):
    times, _ = fields.series_axis(result, "time")
    first, last = spec.window.first, spec.window.last
    require(first < last < len(times), "temporal-field-window")
    return matching_frames(result, anchor, descriptor, times, range(first, last + 1), "temporal-field-source")


def matching_frames(result, anchor, descriptor, times, indices, error):
    """Resolve the same spatial field at selected saved times on one fixed mesh."""
    require(fields.fixed_snapshot(anchor) and descriptor["coordinates"] == "Cartesian"
            and descriptor["association"] == "point" and fields.selection(descriptor) == "all domains",
            error)
    basis = ("unit", "association", "components", "layout", "coordinates", "regions", "component", "dimension", "mesh")
    identity = ("project", "revision", "run", "artifact", "mesh_hash")
    entries = []
    for index in indices:
        frame = fields.frame_result(result, index)
        source = frame["source"]
        require(fields.fixed_snapshot(source) and all(source[key] == anchor[key] for key in identity), error, frame=index)
        record = next((item for item in frame["fields"] if item["name"] == descriptor["name"]), None)
        require(record and all(record.get(key) == descriptor.get(key) for key in basis), error, frame=index)
        entries.append((index, times[index], record))
    return entries


def statistics(samples, duration, statistic):
    """Merge exact per-interval moments of a piecewise linear curve."""
    previous_time, origin = next(samples)
    previous = np.zeros_like(origin)
    mean = np.zeros_like(origin)
    deviation = np.zeros_like(origin)
    elapsed = 0.
    for time, values in samples:
        values = values - origin
        interval = time - previous_time
        weight = interval / (elapsed + interval)
        midpoint = previous/2 + values/2
        if statistic == "fluctuation":
            spread = values/np.sqrt(12.) - previous/np.sqrt(12.)
            between = np.sqrt(weight*(1 - weight))
            deviation = np.hypot(np.hypot(np.sqrt(1 - weight)*deviation, np.sqrt(weight)*spread),
                                 between*midpoint - between*mean)
        mean = (1 - weight)*mean + weight*midpoint
        elapsed += interval
        previous_time, previous = time, values
    require(np.isclose(elapsed, duration, rtol=1e-12, atol=0), "temporal-field-window")
    values = deviation if statistic == "fluctuation" else origin + mean
    require(np.isfinite(values).all(), "field-mismatch")
    return values


def evaluate(spec, result, blob):
    from .analyses import descriptor

    anchor, field = descriptor(result, spec.source)
    entries = window_records(spec, result, anchor, field)
    with fields.solution_archive(blob, anchor) as solution:
        require(not solution.moving and solution.sdim in (2, 3), "temporal-field-source")
        meridional = bool(solution.meta.get("axi"))
        topo = solution.topo

        def samples():
            for frame, time, record in entries:
                actual, data = fields.field_record(solution, record["name"], record["component"], frame=frame, with_array=True)
                require(actual == record, "field-mismatch")
                yield time, fields.selected_column(record, data, topo.nodes, spec.source)

        first_time, last_time = entries[0][1], entries[-1][1]
        duration = last_time - first_time
        values = statistics(samples(), duration, spec.window.statistic)
    xyz = topo.nodes * topo.scale

    def extreme(node):
        return dict(node=int(node), xyz_m=xyz[node].tolist(), value=float(values[node]))

    window = spec.window.model_dump()
    evaluation = spec.source.model_dump(include={"field", "name", "derived", "checksum"})
    source = dict(anchor, evaluation=evaluation, field_hash=digest(values.astype("<f8").tobytes()),
                  quantity=dict(anchor["quantity"], field="nodal", unit=field["unit"]),
                  temporal=window, temporal_interval_s=[first_time, last_time])
    method = ("Time-weighted mean" if spec.window.statistic == "mean" else "RMS deviation about the time-weighted mean")
    method += " at each archived node. Linear interpolation between consecutive saved frames."
    if meridional:
        method += " The map uses the original meridional mesh."
    report = dict(kind="temporal-field", source=source, window=window, duration_s=duration, count=len(values),
                  frames=[dict(frame=frame, time_s=time, field_sha256=record["hash"]) for frame, time, record in entries],
                  minimum=extreme(values.argmin()), maximum=extreme(values.argmax()), method=method)
    return topo, values, report
