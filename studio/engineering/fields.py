"""Source metadata for actual native arrays. No projection between meshes."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .contracts import NativeField, digest, require

XYZ = ["x", "y", "z"]
POINT = {"temperature": ("T", "K", []), "potential": ("V", "V", []),
         "velocity": ("spf.u_vec", "m/s", XYZ), "pressure": ("p", "Pa", []),
         "displacement": ("solid.u_vec", "m", XYZ),
         "stress": ("solid.sx", "Pa", ["xx", "yy", "zz", "xy", "yz", "xz"])}


def validate(record, array, count):
    alias, unit, components = POINT[record["name"]]
    if record.get("layout") == "Elmer plane stress components":
        require(record["name"] == "stress" and record["dimension"] == 2, "field-mismatch")
        components = components[:4]
    shape = (count, len(components)) if components else (count,)
    require(record["association"] == "point" and record["unit"] == unit
            and record["components"] == components and record["alias"] == alias
            and array.shape == shape and array.dtype == np.float64 and np.isfinite(array).all()
            and digest(array.astype("<f8").tobytes()) == record["hash"], "field-mismatch")


def field_record(sol, name, component, frame=0, *, with_array=False):
    import pyvista as pv

    path = Path(sol.frames[frame].file)
    grid = pv.read(path)
    # Same coordinate-key convention as evidence.temperature. Array length alone
    # cannot establish point association after native reordering.
    span = np.ptp(sol.topo.nodes)
    require(span > 0 and np.isfinite(grid.points).all() and
            np.array_equal(np.round(grid.points / sol.scale / span * 1e9),
                           np.round(sol.topo.nodes / span * 1e9)), "field-mismatch")
    alias, unit, components = POINT[name]
    require(sol.describe(alias)[1] == unit, "field-mismatch")
    layout = "native"
    if name == "stress" and name not in grid.point_data:
        # ResultOutputSolve publishes separate arrays. Do not fabricate absent shear components.
        if sol.sdim == 2:
            components = components[:4]
            layout = "Elmer plane stress components"
        names = ["stress_"+component for component in components]
        require(all(key in grid.point_data for key in names), "field-mismatch")
        array = np.column_stack([grid.point_data[key] for key in names])
    else:
        require(name in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[name])
    record = dict(version=1, dimension=sol.sdim, layout=layout, name=name, alias=alias, association="point", unit=unit,
                  components=components, dtype="float64", hash=digest(array.astype("<f8").tobytes()),
                  component=component, regions=sorted(sol.topo.bulk), coordinates="Cartesian", frame=frame,
                  study=sol.kind, native=digest(path.read_bytes()), mesh=digest((path.parent.parent/"mesh.npz").read_bytes()))
    validate(record, array, len(sol.topo.nodes))
    validated = NativeField.model_validate(record).model_dump(exclude_none=True)
    return (validated, array) if with_array else validated


def summary(array, record):
    """Component extrema on complete native nodes. No display interpolation or cell averaging."""
    columns = record["components"] or [record["name"]]
    return {name: dict(minimum=float(values.min()), maximum=float(values.max()),
                       min_node=int(values.argmin()), max_node=int(values.argmax()))
            for name, values in zip(columns, array.reshape(len(array), -1).T, strict=True)}


def trace(sol, model, release):
    from studio.core import particles
    field = particles.MeshField.from_solution(sol)
    seed = particles.make_release(field, count=1, point=tuple(release[k] for k in "xyz"))
    outlets = tuple(i for bc in model.component.child("physics.spf").children
                    if bc.kind == "spf.outlet" for i in bc.selection.entities)
    settings = particles.TrackingSettings(max_time=release["duration"], max_step=release["step"],
                                          max_steps=4096, outlets=outlets)
    track, = particles.trace(field, seed, settings).trajectories
    return dict(version=1, association="particle", frame="Cartesian", release=release,
                method="passive RK3(2)", summary=track.summary(), time_s=track.time.tolist(),
                position_m=track.position.tolist())
