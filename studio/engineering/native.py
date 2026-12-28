"""Scientific job inputs, native asset checks and evidence for prepared CAD."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np

from studio.core import geometry, meshing, project
from studio.core.results import Topology

from . import domain, evidence, fields, jobs, science, formulations
from .contracts import MeshTopology, decode, digest, require
from .storage import transaction


def inputs(model, state):
    scope = science.current(state, model)
    return dict(mesh_key=science.mesh_key(state, model), topology=scope["inventory"],
                component=scope["source"]["component"], inputs=science.evaluate(model),
                protocol=dict(version=science.VERSION, verification="independent controls only"))


def mesh_row(db, run, key):
    row = jobs.get(db, run)
    require(row["op"] == "mesh" and row["status"] == "completed" and jobs.valid(row), "invalid-mesh")
    require(decode(row["intent"]).get("mesh_key") == key, "stale-mesh")
    return row


def reservation(db, cmd, model, state):
    common = inputs(model, state)
    if cmd.op == "generate-mesh":
        require(cmd.component == common["component"], "wrong-component")
        return dict(**common, op="mesh", study=None, profile=None, policy="native Gmsh")
    issues = science.issues(state, model)
    require(not issues, "incomplete-model", diagnostics=issues)
    require(cmd.study == state["ids"][model.studies()[0].tag], "missing-study")
    row = mesh_row(db, cmd.mesh, common["mesh_key"])
    return dict(**common, op="solve", study=cmd.study, profile=jobs.binding()[1],
                policy="reuse pinned NPZ", mesh_run=cmd.mesh, mesh_artifact=digest(row["artifact"]))


def validate(mesh):
    require(mesh.sdim == 3 and mesh.order == 2 and np.isfinite(mesh.nodes).all()
            and mesh.nodes.shape == (len(mesh.nodes), 3) and 0 < len(mesh.nodes) <= 250000, "invalid-mesh")
    for groups, element, width, level in ((mesh.bulk, 11, 10, "domain"), (mesh.bnd, 9, 6, "boundary")):
        require(set(groups) == set(mesh.geometry.numbers[level]), "missing-group")
        for blocks in groups.values():
            require(len(blocks) == 1, "element-family")
            for typ, conn in blocks:
                require(typ == element and conn.ndim == 2 and conn.shape[1] == width and len(conn)
                        and np.issubdtype(conn.dtype, np.integer) and 0 <= conn.min() and conn.max() < len(mesh.nodes)
                        and (np.diff(np.sort(conn, axis=1), axis=1) > 0).all(), "invalid-connectivity")
    worst = []
    for region, blocks in mesh.bulk.items():
        quality = mesh.quality.get(region)
        cells = blocks[0][1]
        require(quality is not None and quality.shape == (len(cells),) and np.isfinite(quality).all()
                and quality.min() > 0, "invalid-quality")
        for i in np.argsort(quality)[:5]:
            worst.append(dict(region=region, cell=int(i), quality=float(quality[i]), nodes=cells[i].tolist()))
    return sorted(worst, key=lambda v: v["quality"])[:5]


def build(root, model, state, intent):
    import gmsh
    from .cad_worker import entity
    scope = state["science"]
    require(scope["kernel"] == gmsh.__version__, "kernel-changed")
    require(all(intent[k] == v for k, v in inputs(model, state).items()), "input-mismatch")
    if intent["op"] == "mesh":
        mesh = meshing.build_mesh(model)
    else:
        require(not science.issues(state, model), "incomplete-model")
        with transaction(root, False) as db:
            row = mesh_row(db, intent["mesh_run"], intent["mesh_key"])
            require(digest(row["artifact"]) == intent["mesh_artifact"], "artifact-mismatch")
            topo = Topology(io.BytesIO(row["artifact"]))
        geo = geometry.build_geometry(model, display=False)
        require(geo.scale == topo.scale and geo.unit == topo.unit, "mesh-units")
        mesh = meshing.MeshResult(topo.sdim, topo.unit, topo.scale, topo.nodes, topo.bulk, topo.bnd, topo.quality,
                                  topo.point_nodes, geometry=geo, order=topo.order)
        mesh.stats = decode(row["result"])["stats"]
    geo = mesh.geometry
    groups = {level: [entity(geo, state["ids"], level, i) for i in geo.numbers[level]]
              for level in scope["entities"]}
    require(digest(groups) == intent["topology"], "stale-topology")
    validate(mesh)
    require(digest(model.to_dict()) == digest(state["model"]), "input-mismatch")
    return mesh


def record(mesh, folder, intent):
    result, blob = evidence.mesh_record(mesh, folder)
    result["asset"] = MeshTopology(version=1, component=intent["component"], inventory=intent["topology"],
                                   native=digest(blob), frame="Cartesian", regions=sorted(mesh.bulk),
                                   unit=mesh.unit, family="tetrahedron", order=mesh.order,
                                   nodes=len(mesh.nodes), elements=mesh.stats["elements"]).model_dump(exclude_none=True)
    result.update(stats=mesh.stats, worst=validate(mesh), quality="Gmsh minSICN", index_base=0)
    return result, blob


def heat_values(sol, values):
    mean = sol.topo.affine_tet10_mean(values)
    method = "affine P2 tetrahedra" if mean is not None else "VTK integration"
    if mean is None:
        mean = sol._integrate_values(values, average=True)
    data = dict(minimum=float(values.min()), maximum=float(values.max()),
                nodal_mean=float(values.mean()), volume_mean=float(mean))
    require(np.isfinite(list(data.values())).all(), "invalid-values")
    return data, method


def measure(folder, model, mesh, intent, work):
    from studio.core import builder
    route = formulations.route(model)
    path = Path(folder)
    physics = [n.kind[8:] for n in builder.physics_nodes(model)]
    extra = {}
    timed = model.studies()[0].child("study.time")
    modal = model.studies()[0].child("study.eigen")
    harmonic = model.studies()[0].child("study.freq")
    dynamic = bool(timed and route == "solid")
    step = harmonic or modal or timed
    if route or timed:
        from studio.core.results import Solution
        sol = Solution(str(path))
        meta = sol.meta
        count = (len(harmonic.meta["hz"]) if harmonic else modal.get("neig") if modal
                 else timed.meta["outputs"] if timed else 1)
        require(meta["returncode"] == 0 and meta["status"] == "converged" and meta["convergence"]
                and meta["physics"] == ([route] if route else ["ht"]) and meta["params"] == model.parameters()
                and sol.kind == (step.kind if step else "study.stationary") and meta["comp"] == model.component.tag
                and meta["step_index"] == 0 and len(sol.frames) == count
                and np.array_equal(sol.topo.nodes, mesh.nodes), "evidence-mismatch")
        terminal = route == "es" and model.component.child("physics.es").child("es.terminal")
        names = ["temperature"] if timed else ("terminal_potential",) if terminal else formulations.ROUTES[route].fields
        if modal:
            from studio.core.results import mode_shape_problems
            buckling = modal.get("analysis") == "buckling"
            require(meta["analysis"] == modal.get("analysis") and len(meta.get("eigen", [])) == len(sol.frames)
                    and all(np.isfinite(v) and (v != 0 if buckling else v > 0) for v in meta["eigen"])
                    and Path(sol.frames[0].file).stat().st_size <= 64 << 20, "mode-mismatch")
            require(not mode_shape_problems(str(path), len(sol.frames)), "empty-mode")
        if harmonic:
            require(len(meta["freqs"]) == count and np.allclose(meta["freqs"], harmonic.meta["hz"], rtol=1e-12, atol=0)
                    and sum(Path(f.file).stat().st_size for f in sol.frames) <= 128 << 20, "frame-mismatch")
        if timed:
            times = [timed.meta["seconds"]*(i+1) for i in range(timed.meta["outputs"])]
            require(len(meta.get("times", [])) == len(times)
                    and np.allclose(meta["times"], times, rtol=1e-12, atol=0)
                    and sum(Path(f.file).stat().st_size for f in sol.frames) <= 128 << 20, "frame-mismatch")
    else:
        sol, values = evidence.temperature(folder, model, mesh, physics)
        meta = sol.meta
        names = ["temperature", "potential"] if "ec" in physics else ["temperature"]
        data, extra["volume_method"] = heat_values(sol, values)
    if timed and not dynamic:
        extra["series"] = []
        for i, frame in enumerate(sol.frames):
            record, values = fields.field_record(sol, "temperature", intent["component"], i, with_array=True)
            data, method = heat_values(sol, values)
            extra["series"].append(dict(fields=[record], values=data, volume_method=method,
                                        statistics={"temperature": fields.summary(values, record)}))
        extra["volume_method"] = method
        arrays = {"temperature": (record, values)}
    elif modal or harmonic or dynamic:
        name = "mode_shape" if modal else "displacement" if dynamic else "displacement_phasor"
        extra["series"] = []
        for i in range(len(sol.frames)):
            record, vector = fields.field_record(sol, name, intent["component"], i, with_array=True)
            magnitude = np.hypot.reduce(vector, axis=1)
            extra["series"].append(dict(fields=[record], values=None,
                                        field_hash=digest(magnitude.astype("<f8").tobytes()),
                                        statistics={name: fields.summary(vector, record)}))
            if i == (len(sol.frames)-1 if dynamic else 0):
                arrays = {name: (record, vector)}
                values = magnitude
        data = None
    else:
        arrays = {name: fields.field_record(sol, name, intent["component"], with_array=True) for name in names}
    descriptors = [record for record, _ in arrays.values()]
    extra["statistics"] = {k: fields.summary(v, r) for k, (r, v) in arrays.items()}
    quantity = evidence.FIELD
    if dynamic:
        quantity = dict(evidence.FIELD, field="displacement_norm", unit="m")
    elif harmonic:
        quantity = dict(evidence.FIELD, field="displacement_amplitude", unit="m")
    elif modal:
        quantity = dict(evidence.FIELD, field="mode_norm", unit="a.u.")
    elif route:
        primary = names[0] if route != "spf" else "pressure"
        record, array = arrays[primary]
        values = np.linalg.norm(array, axis=1) if primary == "displacement" else array
        quantity = dict(evidence.FIELD, field="displacement_norm" if primary == "displacement" else primary,
                        unit=record["unit"])
        data = None
        if terminal:
            matrix = sol.capacitance_matrix
            require(matrix is not None and matrix.shape == (1, 1) and np.isfinite(matrix).all()
                    and matrix[0, 0] > 0, "missing-capacitance")
            extra["capacitance_F"] = float(matrix[0, 0])
        if route == "spf" and (release := model.studies()[0].meta.get("particle")):
            extra["trajectory"] = fields.trace(sol, model, release)
    source = {k: intent[k] for k in ("project", "revision", "study", "run", "attempt", "input_hash")}
    source.update(mesh_hash=digest((path/"mesh.npz").read_bytes()), quantity=quantity,
                  field_hash=digest(values.astype("<f8").tobytes()))
    require(source["mesh_hash"] == intent["mesh_artifact"], "mesh-mismatch")
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    source["artifact"] = digest(blob)
    if modal or harmonic or dynamic:
        for i, entry in enumerate(extra["series"]):
            entry["source"] = dict(source, field_hash=entry.pop("field_hash"),
                                   quantity=dict(quantity, study=step.kind.split(".")[1], frame=i, **entry["fields"][0]["axes"]))
        source = extra["series"][-1 if dynamic else 0]["source"]
    elif timed:
        for i, entry in enumerate(extra["series"]):
            field = entry["fields"][0]
            entry["source"] = dict(source, field_hash=field["hash"],
                                   quantity=dict(quantity, study="time", frame=i, time_s=field["axes"]["time_s"]))
        source = extra["series"][-1]["source"]
    status, criteria = evidence.convergence(meta, (path/"solver.log").read_text(errors="replace"))
    return dict(**extra, source=source, values=data, mesh=evidence.mesh_metadata(mesh), fields=descriptors,
                execution="completed", returncode=meta["returncode"], convergence=status,
                criteria=criteria, diagnostics=meta["diagnostics"], environment=meta["computational_environment"],
                elapsed=meta["elapsed"], verification="not evaluated", physical_validation="unknown",
                deck=(path/"case.sif").read_text()), blob
