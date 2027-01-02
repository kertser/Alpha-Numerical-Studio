"""Initialize an Elmer heat step from a sealed stationary temperature field."""
from __future__ import annotations

import numpy as np

from studio.core import builder

from . import fields, jobs, science
from .contracts import decode, digest, require
from .storage import transaction


def supported(model):
    model = science.solve_model(model)
    comp = model.component
    heat = comp.child("physics.ht")
    if not heat or not heat.enabled or heat.child("ht.fluid") or model.studies()[0].meta.get("sweep", {}).get("axes"):
        return False
    physics = {node.kind for node in builder.physics_nodes(model)}
    if physics == {"physics.ht"}:
        return True
    mp = comp.child("multiphysics")
    joule = mp and mp.enabled and mp.child("mp.jh")
    return bool(physics == {"physics.ht", "physics.ec"} and joule and joule.enabled and comp.child("physics.ec").enabled)


def geometry_key(state, model, scope):
    if not scope.get("assembly"):
        return digest([scope["inventory"], science.mesh_geometry_prefix(state, model, scope),
                       scope["kernel"], model.component.get("sdim")])


def choices(db, mesh_hash, geometry=None):
    if not mesh_hash:
        return []
    return [dict(run=row["run"], revision=row["revision"], interpolated=bool(row["interpolated"])) for row in db.execute(
        """SELECT run, rev AS revision, json_extract(result,'$.source.mesh_hash') != ? AS interpolated FROM jobs
        WHERE op='solve' AND status='completed' AND json_valid(result)
          AND json_extract(result,'$.convergence')='converged'
          AND (json_extract(result,'$.source.mesh_hash')=? OR json_extract(intent,'$.temperature_geometry')=?)
          AND json_extract(result,'$.source.quantity.study')='stationary'
          AND json_extract(result,'$.source.quantity.unit')='K'
          AND json_extract(result,'$.source.quantity.association')='point'
          AND json_extract(result,'$.source.quantity.field')='T'
          AND json_extract(result,'$.source.quantity.selection')='all domains'
          AND json_extract(result,'$.source.quantity.configuration')='undeformed'
        ORDER BY interpolated, rowid DESC""", (mesh_hash, mesh_hash, geometry))]


def reference(db, run, mesh_hash, geometry=None):
    return _reference(db, jobs.get(db, run), mesh_hash, geometry)


def _reference(db, row, mesh_hash, geometry):
    match = next((choice for choice in choices(db, mesh_hash, geometry) if choice["run"] == row["run"]), None)
    require(match and jobs.valid(row),
            "initial-temperature-source")
    src = decode(row["result"])["source"]
    reference = {name: src[name] for name in ("run", "revision", "artifact", "mesh_hash", "field_hash")}
    if match["interpolated"]:
        reference["target_mesh_hash"] = mesh_hash
    return reference


def prepare(root, expected, mesh, destination, geometry=None):
    with transaction(root, False) as db:
        row = jobs.get(db, expected["run"])
        target = expected.get("target_mesh_hash")
        require(_reference(db, row, target or expected["mesh_hash"], geometry) == expected, "initial-temperature-source")
        source, blob = decode(row["result"])["source"], row["artifact"]
        component = decode(row["intent"])["component"] if target else None
    transfer = {}
    with fields.solution_archive(blob, source) as solution:
        values = np.asarray(solution.evaluate("T", 0), dtype="<f8")
        require(values.shape == (len(solution.topo.nodes),) and np.isfinite(values).all() and (values > 0).all()
                and digest(values.tobytes()) == expected["field_hash"], "initial-temperature-source")
        if target:
            require(solution.sdim == mesh.sdim and solution.scale == mesh.scale, "initial-temperature-source")
            record = fields.field_record(solution, "temperature", component)
            values, covered = fields.interpolate(solution, record, values, mesh.nodes*mesh.scale)
            require(covered.all(), "initial-temperature-coverage",
                    uncovered=int(len(covered)-covered.sum()), nodes=len(covered))
            values = np.asarray(values, dtype="<f8")
            require(values.shape == (len(mesh.nodes),) and (values > 0).all(), "initial-temperature-source")
            transfer = dict(mapped_field_hash=digest(values.tobytes()), mapped_nodes=len(values))
        else:
            require(np.array_equal(solution.topo.nodes, mesh.nodes), "initial-temperature-source")
    # Elmer ASCII restart with a single temperature variable in native node
    # order. Zero source time starts a new study, with no inherited time history.
    count = len(values)
    with destination.open("x", encoding="ascii") as output:
        output.write(f" ASCII 3\n Degrees of freedom:\ntemperature : {count} {count} 1 : heat equation\n"
                     f" Total DOFs: 1\n Number Of Nodes: {count}\nTime: 1 1 0.0\n"
                     f"temperature\nPerm: {count} {count}\n")
        for i in range(1, count + 1):
            output.write(f"{i} {i}\n")
        np.savetxt(output, values, fmt="%.17g")
    return str(destination), transfer
