"""Source metadata for actual native arrays. No projection between meshes."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .contracts import digest, require

XYZ = ["x", "y", "z"]
POINT = {"temperature": ("T", "K", []), "potential": ("V", "V", []),
         "velocity": ("spf.u_vec", "m/s", XYZ), "pressure": ("p", "Pa", []),
         "displacement": ("solid.u_vec", "m", XYZ),
         "stress": ("solid.sx", "Pa", ["xx", "yy", "zz", "xy", "yz", "xz"])}


def validate(record, array, count):
    alias, unit, components = POINT[record["name"]]
    shape = (count, len(components)) if components else (count,)
    require(record["association"] == "point" and record["unit"] == unit
            and record["components"] == components and record["alias"] == alias
            and array.shape == shape and array.dtype == np.float64 and np.isfinite(array).all()
            and digest(array.astype("<f8").tobytes()) == record["hash"], "field-mismatch")


def field_record(sol, name, component, frame=0):
    import pyvista as pv

    path = Path(sol.frames[frame].file)
    grid = pv.read(path)
    alias, unit, components = POINT[name]
    require(name in grid.point_data and sol.describe(alias)[1] == unit, "field-mismatch")
    array = np.asarray(grid.point_data[name])
    record = dict(version=1, name=name, alias=alias, association="point", unit=unit,
                  components=components, dtype="float64", hash=digest(array.astype("<f8").tobytes()),
                  component=component, regions=sorted(sol.topo.bulk), coordinates="Cartesian", frame=frame,
                  study=sol.kind, native=digest(path.read_bytes()), mesh=digest((path.parent.parent/"mesh.npz").read_bytes()))
    validate(record, array, len(sol.topo.nodes))
    return record
