"""Arc-length curves through a single sealed Cartesian velocity snapshot."""
import numpy as np

from studio.core import particles

from . import fields
from .contracts import Error, NodalStatistics, digest, require


def validate(spec, source, record):
    require(fields.fixed_snapshot(source) and record["name"] == "velocity"
            and record["association"] == "point" and record["unit"] == "m/s"
            and record["coordinates"] == "Cartesian" and record["dimension"] == 3
            and record["components"] == fields.XYZ and len(record["regions"]) == 1 and not fields.is_fluid_field(record)
            and fields.selection(record) == "all domains"
            and spec.source.name == "Magnitude" and spec.source.derived,
            "streamline-source")
    require(spec.end_m is None or spec.end_m != spec.start_m, "streamline-seed-line")


def evaluate(spec, project, result, blob):
    query = NodalStatistics(version=1, project=project, op="nodal-statistics",
                            **spec.source.model_dump(exclude={"name", "derived"}))
    with fields.verified_array(query, result, blob) as (solution, record, velocity, source):
        validate(spec, source, record)
        require(not solution.moving and not solution.meta.get("axi")
                and fields.volume_mesh_supported(solution.topo), "streamline-source")
        field = particles.MeshField.from_solution(solution, frozen_frame=spec.source.frame or 0)
        require(np.array_equal(field.frame(0), velocity), "field-mismatch")
        maximum = spec.maximum_length_m
        require(field.length * 1e-6 <= maximum <= 10 * field.length,
                "streamline-length", minimum_m=field.length * 1e-6, maximum_m=10 * field.length)
        try:
            if spec.end_m is None:
                seed = particles.make_release(field, point=spec.start_m, count=1)
            else:
                seed = particles.make_release(field, mode="line", point=spec.start_m, end=spec.end_m, count=spec.count)
        except ValueError as exc:
            raise Error("streamline-seed") from exc
        require(len(seed.positions) == (1 if spec.end_m is None else spec.count), "streamline-seed")
        step = min(maximum, field.length) / 64
        settings = particles.TrackingSettings(max_time=maximum, max_step=step,
                                              min_step=step * 1e-7, atol=step * 1e-5, max_steps=1024)
        directions = {"forward": (1,), "backward": (-1,), "both": (-1, 1)}[spec.direction]
        result_arms = [particles.trace(field, seed, settings, arc_direction=sign).trajectories for sign in directions]
        lines = [line(index, arms, directions) for index, arms in enumerate(zip(*result_arms, strict=True), 1)]
        name, magnitude, derived = next(fields.nodal_columns(record, velocity, solution.topo.nodes * solution.scale))
        velocity_source = fields.evaluated_source(source, record, name, magnitude, derived)
    method = ("Signed arc length from each seed along the archived velocity direction. "
              "Adaptive RK3(2) uses the native finite-element spatial interpolation and stops at the exterior, "
              "stagnation, the length limit or an integration failure. ")
    if result.get("foam"):
        method += "Uses the archived nodal reconstruction of the OpenFOAM cell velocities. "
    method += "Transient results use the selected saved instant. Arc length carries no time information."
    return dict(kind="streamlines", source=velocity_source, method=method, lines=lines, streamline_hash=digest(lines))


def line(index, arms, directions):
    samples, stops = [], []
    for arm, direction in zip(arms, directions, strict=True):
        points = [dict(distance_m=float(direction * length) if length else 0., xyz_m=xyz.tolist(), speed_m_s=float(speed))
                  for length, xyz, speed in zip(arm.path_length, arm.position, np.linalg.norm(arm.velocity, axis=1), strict=True)]
        samples.extend(reversed(points) if direction == -1 else points[1:] if samples else points)
        stops.append(dict(direction="forward" if direction == 1 else "backward",
                          status={"max_time": "length_limit", "open_boundary": "exterior"}.get(arm.status, arm.status),
                          boundary=arm.boundary))
    return dict(seed=index, samples=samples, stops=stops)
