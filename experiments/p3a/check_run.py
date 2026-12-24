"""Replay a completed browser workflow against native mesh and P2 evidence."""
import io
import json
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np

from studio.core.results import Topology
from studio.engineering.contracts import Error, digest, require
from studio.engineering.service import Service
from web.scene import Scene, render_data


def verify(project, observed):
    """Check the actual wire bytes, independently of JavaScript and rasterization."""
    source = observed["source"]
    ref = dict(project=source["project"], run=source["run"], version=1)
    revision = source["revision"]
    with Service(project) as owner:
        run = owner.execute(dict(ref, op="run"))
        require(run["result"] == observed, "evidence-mismatch")
        request = Scene(**ref, op="scene", revision=revision, artifact=source["artifact"])
        packet = render_data(owner, request)
        for change, code in [({"artifact": "0"*64}, "artifact-mismatch"),
                             ({"revision": revision-1}, "stale-topology")]:
            try:
                render_data(owner, request.model_copy(update=change))
            except Error as exc:
                require(exc.code == code, "wrong-rejection")
            else:
                raise AssertionError("Mismatched source accepted")
        raw = owner.artifact(dict(ref, artifact=source["artifact"]))

    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        native = archive.read("work/std1/sol_0_0/mesh.npz")
    require(digest(native) == source["mesh_hash"], "mesh-mismatch")
    topo = Topology(io.BytesIO(native))
    header, = struct.unpack_from("<I", packet)
    m = json.loads(packet[4:4+header])
    data = packet[4+header:]
    require(m["source"] == source and digest(data) == m["hash"], "packet-mismatch")
    n, triangles = m["points"], m["triangles"]
    xyz = np.frombuffer(data, "<f8", 3*n).reshape(n, 3)
    field = data[24*n:32*n]
    require(np.array_equal(xyz, topo.nodes) and digest(field) == source["field_hash"], "array-mismatch")
    temp = np.frombuffer(field, "<f8")
    values = observed["values"]
    require(temp.min() == values["minimum"] and temp.max() == values["maximum"], "range-mismatch")
    grid = topo.boundary_grid()
    native_cells = grid.cell_connectivity.reshape(-1, 6)
    require(triangles == len(native_cells)*4, "missing-triangles")
    child = np.frombuffer(data, "<i4", 3*triangles, 32*n).reshape(-1, 12)
    ids = np.frombuffer(data, "<i4", triangles, 32*n+12*triangles)
    # Each corner occurs once and each midside node occurs three times per face.
    expected = np.column_stack([native_cells, native_cells[:, 3:], native_cells[:, 3:]])
    require(np.array_equal(np.sort(child), np.sort(expected)), "lost-midside-node")
    require(np.array_equal(ids, np.repeat(grid.cell_data["bnd"], 4)), "boundary-mismatch")

    baseline = Path(__file__).parents[1] / "p2/evidence/hardening-sweep.json"
    control = json.loads(baseline.read_bytes())
    p2 = control["replayed"][0]
    require(observed["protocol"] == control["series"]["protocol"] and observed["conditions"] == p2["conditions"]
            and values["width_mm"] == p2["values"]["width_mm"] == 50, "reference-mismatch")
    return dict(source=source, payload_bytes=len(data), display_hash=m["hash"],
                identical_native_points=n, verified_field_bytes=len(field),
                native_tri6=len(child), child_triangles=triangles,
                distinct_boundary_ids=len(np.unique(ids)), retained_midside_nodes=True,
                negative_controls=["artifact-mismatch", "stale-topology"],
                p2_reference_run=p2["source"]["run"],
                signed_difference_K={k: v-p2["values"][k] for k, v in values.items() if k != "width_mm"})


if __name__ == "__main__":
    workflow = json.loads(Path(sys.argv[2]).read_bytes())
    require(workflow["completed"], "unfinished")
    print(json.dumps(verify(Path(sys.argv[1]), workflow["evidence"]), indent=2))
