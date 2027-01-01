"""Initialize transient conduction from a sealed stationary temperature field."""
from __future__ import annotations

import numpy as np

from studio.core import builder

from . import fields, jobs
from .contracts import decode, digest, require
from .storage import transaction


def supported(model):
    physics = builder.physics_nodes(model)
    return bool(len(physics) == 1 and physics[0].kind == "physics.ht"
                and not physics[0].child("ht.fluid")
                and not model.studies()[0].meta.get("sweep", {}).get("axes"))


def choices(db, mesh_hash):
    if not mesh_hash:
        return []
    return [dict(row) for row in db.execute(
        """SELECT run, rev AS revision FROM jobs
        WHERE op='solve' AND status='completed' AND json_valid(result)
          AND json_extract(result,'$.convergence')='converged'
          AND json_extract(result,'$.source.mesh_hash')=?
          AND json_extract(result,'$.source.quantity.study')='stationary'
          AND json_extract(result,'$.source.quantity.unit')='K'
          AND json_extract(result,'$.source.quantity.association')='point'
          AND json_extract(result,'$.source.quantity.field')='T'
          AND json_extract(result,'$.source.quantity.selection')='all domains'
          AND json_extract(result,'$.source.quantity.configuration')='undeformed'
        ORDER BY rowid DESC""", (mesh_hash,))]


def reference(db, run, mesh_hash):
    return _reference(db, jobs.get(db, run), mesh_hash)


def _reference(db, row, mesh_hash):
    require(any(choice["run"] == row["run"] for choice in choices(db, mesh_hash)) and jobs.valid(row),
            "initial-temperature-source")
    src = decode(row["result"])["source"]
    return {name: src[name] for name in ("run", "revision", "artifact", "mesh_hash", "field_hash")}


def prepare(root, expected, mesh, destination):
    with transaction(root, False) as db:
        row = jobs.get(db, expected["run"])
        require(_reference(db, row, expected["mesh_hash"]) == expected, "initial-temperature-source")
        source, blob = decode(row["result"])["source"], row["artifact"]
    with fields.solution_archive(blob, source) as solution:
        values = np.asarray(solution.evaluate("T", 0), dtype="<f8")
        require(values.shape == (len(mesh.nodes),) and np.isfinite(values).all() and (values > 0).all()
                and digest(values.tobytes()) == expected["field_hash"]
                and np.array_equal(solution.topo.nodes, mesh.nodes), "initial-temperature-source")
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
    return str(destination)
