"""Supervised Foundation flow with separate native and display fields."""
import io
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

from studio.core import geometry, meshing, project
from studio.core.backends.openfoam import blocks, case
from studio.core.backends.openfoam.convert import _read_field
from studio.core.backends.openfoam.dialect import RANS_MODELS
from studio.core.backends.openfoam.install import discover_openfoam, WORKBENCH_FOUNDATION
from studio.core.backends.openfoam.polymesh import PolyMesh
from studio.core.results import Solution, Topology
from studio.core.solver_manager import SolverError, SolverManager
from studio.core.solver_runtime import foam_health
from . import evidence, fields
from .contracts import Error, decode, digest, encode, require
from .storage import transaction


def installations(manager, config):
    roots = [p["path"] for p in config["profiles"].values() if p["solver"] == "openfoam"]
    candidates = [inst for inst in discover_openfoam() if inst.workbench_module]
    for root in roots:
        try:
            inst = manager.resolve("openfoam", path=root)
        except SolverError:
            continue
        if inst.workbench_module and not any(p.root == inst.root for p in candidates):
            candidates.append(inst)
    return candidates


def installation(version=None):
    manager = SolverManager()
    config = manager.configuration()
    selected = config["active"].get("openfoam")
    if version is not None:
        inst = next((p for p in installations(manager, config) if p.version == version), None)
        require(inst, "openfoam-version-unavailable", version=version)
        return inst, f"Foundation {version}"
    try:
        if selected:
            inst = manager.resolve("openfoam", path=config["profiles"][selected]["path"])
        else:
            candidates = installations(manager, config)
            inst = next((p for v in WORKBENCH_FOUNDATION for p in candidates if p.version == v), None)
    except SolverError as exc:
        raise Error("openfoam-unavailable") from exc
    require(inst and inst.workbench_module, "openfoam-foundation-required")
    return inst, selected or f"Foundation {inst.version}"


def choices():
    manager = SolverManager()
    return sorted({p.version for p in installations(manager, manager.configuration())})


def study_version(study):
    # All projects saved before this option executed exclusively on 13.
    return study.meta.get("foam_options", {}).get("version") or "13"


def study_processes(study):
    return study.meta.get("foam_options", {}).get("processes") or 1


def binding(version, processes=1, *, tetrahedral=False):
    inst, label = installation(version)
    inst = inst.snapshot()
    health = foam_health(inst)
    require(health["status"] == "ok", "openfoam-runtime-unavailable", detail=health.get("error"))
    try:
        paths = health["executables"]
        if tetrahedral:
            require(version == "14" and health.get("check_mesh"), "openfoam-check-mesh-unavailable",
                    detail="Foundation 14 checkMesh is required for a CAD volume mesh.")
        parallel = {}
        if processes > 1:
            launchers = health.get("parallel", {})
            require(all(launchers.get(key) for key in ("mpi", "decompose", "reconstruct")),
                    "openfoam-mpi-unavailable",
                    detail="Check mpirun, decomposePar and reconstructPar in the selected Foundation environment.")
            parallel = {key: digest(Path(value).read_bytes()) for key, value in launchers.items()}
        return inst, dict(solver="openfoam", profile=label, processes=processes, openmp_threads=1,
                          version=inst.version, binary=digest(Path(paths["solver"]).read_bytes()),
                          blockMesh=digest(Path(paths["mesh"]).read_bytes()),
                          module=digest(Path(paths["module"]).read_bytes()),
                          environment=digest(Path(inst.bashrc).read_bytes()),
                          **({"checkMesh": digest(Path(health["check_mesh"]).read_bytes())} if tetrahedral else {}),
                          **parallel)
    except OSError as exc:
        raise Error("openfoam-runtime-unavailable") from exc


def issues(model):
    study = model.studies()[0]
    ph = model.component.child("physics.spf")
    steps = [n.kind for n in study.children if n.enabled and n.kind != "study.solvers"]
    dimension = model.component.get("sdim")
    if not ph or dimension not in ("2D", "3D") or steps not in (["study.stationary"], ["study.time"]):
        yield "Use a single stationary or time-dependent flow step."
        return
    if ph.get("turbulence_model") != "laminar":
        yield "Select laminar flow before choosing OpenFOAM."
    if dimension == "2D" and any(n.enabled and (n.kind == "mesh.distribution" or n.get("scope") in ("domain", "boundary"))
           for n in model.component.child("mesh").children):
        yield "Remove local Gmsh sizing or distributions before using the OpenFOAM block mesh."
    reason = case.check_model(model, study)
    if reason:
        yield reason


def prepare(root, model, state, fds):
    # The independently generated mesh uses the study size. Only mutate the private worker copy.
    import gmsh
    from .cad_worker import entity
    study = model.studies()[0]
    scope = state["science"]
    require(scope["kernel"] == gmsh.__version__, "kernel-changed")
    mesh = model.component.child("mesh")
    options = study.meta.get("foam_options", {})
    study.props["np"] = study_processes(study)
    ras = options.get("turbulence")
    if ras:
        model.component.child("physics.spf").props.update(
            turbulence_model=ras["closure"], turb_intensity=str(ras["intensity"]),
            turb_length="" if ras["length_m"] is None else str(ras["length_m"])+"[m]")
    grid = options.get("distribution")
    spacing = study.meta.get("block_size_m")
    is_tetrahedral = model.component.get("sdim") == "3D"
    if not is_tetrahedral or spacing:
        mesh.props["sequence"] = "user" if grid or spacing else "physics"
    size = mesh.child("mesh.size")
    if size and not is_tetrahedral:
        size.enabled = False
    if grid:
        edges = scope["entities"]["boundary"]
        require(len(edges) == 4, "rectangular-distribution-required")
        for axis, n, ratio in ((0, grid["nx"], 1), (1, grid["ny"], grid["expansion_y"])):
            aligned = [edge for edge in edges if edge["bounds"][axis+3] > edge["bounds"][axis]]
            require(len(aligned) == 2, "rectangular-distribution-required")
            node = model.create("mesh.distribution", mesh, n=n, ratio=str(ratio), symmetric=ratio != 1)
            node.selection.entities = [aligned[0]["number"]]
    elif spacing:
        size = size or model.create("mesh.size", mesh, index=0)
        size.enabled = True
        size.props.update(mode="custom", scope="entire", hmax=f"{spacing}[m]", hnarrow="0")

    if is_tetrahedral:
        mesh.props.update(order="1", mesher="gmsh")
        candidate = cad_mesh(root, state, model, fds)
        count = sum(len(conn) for rows in candidate.bulk.values() for _, conn in rows)
        require(study_processes(study) <= count <= 100000, "openfoam-tetra-mesh-limit")
        return count, candidate

    def verify_geometry(geo):
        groups = {level: [entity(geo, state["ids"], level, i) for i in geo.numbers[level]]
                  for level in scope["entities"]}
        require(digest(groups) == scope["inventory"], "stale-topology")

    layout = blocks.analyse(model, verify_geometry=verify_geometry)
    count = sum(math.prod(layout.counts[a][index] for a, index in enumerate((i,j,k)))
                for i,j,k,_ in layout.block_list())
    require(study_processes(study) <= count <= 100000, "block-mesh-limit")
    step = study.child("study.time") or study.child("study.stationary")
    plan = case.plan_case(model, study, step, layout)
    require(plan.physics == "spf" and plan.nproc == study_processes(study),
            "invalid-openfoam-case")
    return count, None


def cad_mesh(root, state, model, fds):
    from . import cad

    scope = state["science"]
    with transaction(root, False) as db:
        blobs = cad.assets(db, state)
    snapshot = dict(state, model=model.to_dict())
    with (tempfile.TemporaryDirectory() as temp, tempfile.TemporaryFile() as result,
          tempfile.TemporaryFile() as progress):
        for name, blob in blobs.items():
            (Path(temp)/name).write_bytes(blob)
        cmd = [sys.executable, "-m", "studio.engineering.cad_worker", temp,
               str(result.fileno()), str(progress.fileno())]
        try:
            completed = subprocess.run(cmd, input=encode([snapshot, {"op": "cfd-mesh"}]).encode(),
                                       pass_fds=(result.fileno(), progress.fileno(), *fds),
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       timeout=45, env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                                        "PYTHONDONTWRITEBYTECODE": "1", "XDG_CACHE_HOME": temp})
        except (OSError, subprocess.SubprocessError) as exc:
            raise Error("openfoam-cad-mesh-interrupted") from exc
        require(completed.returncode == 0, "openfoam-cad-mesh-interrupted")
        result.seek(0)
        raw = result.read((19 << 20) + 1)
    require(4 <= len(raw) <= 19 << 20, "openfoam-tetra-mesh-limit")
    size, = struct.unpack("<I", raw[:4])
    require(0 < size <= 1 << 16 and len(raw) >= 4 + size, "openfoam-mesh-metadata")
    record = decode(raw[4:4+size])
    if "error" in record:
        raise Error(record["error"], **record["details"])
    require(record == {"inventory": scope["inventory"], "kernel": scope["kernel"]}, "stale-topology")
    topo = Topology(io.BytesIO(raw[4+size:]))
    groups = scope["entities"]
    require(topo.sdim == 3 and topo.order == 1 and set(topo.bulk) == {1}
            and set(topo.bnd) == {item["number"] for item in groups["boundary"]}
            and topo.nodes.ndim == 2 and topo.nodes.shape[1] == 3 and 0 < len(topo.nodes) <= 100000
            and np.isfinite(topo.nodes).all() and math.isfinite(topo.scale) and 0 < topo.scale,
            "invalid-openfoam-mesh")
    for blocks, family, width in ((topo.bulk, 4, 4), (topo.bnd, 2, 3)):
        for entries in blocks.values():
            require(len(entries) == 1, "invalid-openfoam-mesh")
            kind, conn = entries[0]
            require(kind == family and conn.ndim == 2 and conn.shape[1] == width
                    and 0 < len(conn) <= 100000 and conn.dtype.kind in "iu"
                    and 0 <= conn.min() <= conn.max() < len(topo.nodes), "invalid-openfoam-mesh")
    cells = len(topo.bulk[1][0][1])
    q = topo.quality.get(1)
    require(q is not None and q.shape == (cells,) and np.isfinite(q).all()
            and 0 < q.min() <= q.max() <= 1 + 8*np.finfo(float).eps,
            "invalid-openfoam-mesh")
    topo.quality[1] = np.minimum(q, 1.)
    geo = geometry.GeometryResult(topo.sdim, topo.unit, topo.scale, tuple(groups["domain"][0]["bounds"]))
    geo.numbers = {key: [item["number"] for item in rows] for key, rows in groups.items()}
    for key, attr in (("up", "adj_up"), ("down", "adj_down"), ("measure", "measure"), ("bounds", "bbox_of")):
        setattr(geo, attr, {level: {item["number"]: item[key] for item in rows} for level, rows in groups.items()})
    geo.named = {name: (item["level"], item["numbers"]) for name, item in scope["named"].items()}
    mesh = meshing.MeshResult(topo.sdim, topo.unit, topo.scale, topo.nodes, topo.bulk, topo.bnd,
                              topo.quality, topo.point_nodes, geometry=geo, order=topo.order)
    mesh.stats.update(nodes=len(topo.nodes), elements=cells, order=1, types={"Tetrahedron": cells},
                      min_quality=float(q.min()), mesher="Gmsh")
    return mesh


def measure(model, intent, work, folder, count, cad_mesh=None, *, cancel=lambda: False):
    path = Path(folder)
    sol = Solution(str(path))
    meta = sol.meta
    step = model.studies()[0].child("study.time")
    frame_count = step.meta["outputs"] if step else 1
    require(meta["backend"] == "openfoam" and meta["status"] == "converged" and meta["returncode"] == 0
            and meta["comp"] == model.component.tag and meta["foam"]["family"] == "Foundation"
            and meta["foam"]["version"] == intent["profile"]["version"]
            and meta["computational_environment"]["processes"] == intent["profile"]["processes"]
            and len(sol.frames) == frame_count and sol.sdim == (3 if cad_mesh is not None else 2)
            and sol.kind == ("study.time" if step else "study.stationary"), "evidence-mismatch")
    require(sum(Path(frame.file).stat().st_size for frame in sol.frames) <= 128 << 20, "frame-mismatch")
    report = meta["foam"]
    root = path/"foam"
    if cad_mesh is None:
        pm = PolyMesh(str(root))
        connectivity = {"hexahedra": pm.cells}
    else:
        from studio.core.backends.openfoam.tetra import cells_from_mesh
        pm = PolyMesh(str(root), face_width=3, cells=cells_from_mesh(cad_mesh)[1])
        connectivity = {"tetrahedra": pm.cells}
    require(pm.n_cells == report["cells"] == count, "mesh-mismatch")
    last = (root / case.time_name(sol.frames[-1].value) if step else
            max((d for d in root.iterdir() if d.is_dir() and d.name.isdigit()), key=lambda d:int(d.name)))
    velocity = _read_field(str(last/"U"), 3, count)
    pressure = _read_field(str(last/"p"), 1, count)
    require(np.isfinite(velocity).all() and np.isfinite(pressure).all(), "invalid-foam-fields")
    turbulence = model.component.child("physics.spf").get("turbulence_model")
    extra = {}
    if turbulence != "laminar":
        names = {"k": "k_m2_s2", "nut": "nut_m2_s"}
        dissipation = RANS_MODELS[turbulence][1]
        names[dissipation] = "epsilon_m2_s3" if dissipation == "epsilon" else "omega_per_s"
        for field, key in names.items():
            values = _read_field(str(last/field), 1, count)
            require(np.isfinite(values).all() and np.all(values >= 0), "invalid-turbulence-field")
            extra[key] = values
        report.update(closure=turbulence, turbulence={k:[float(v.min()),float(v.max())] for k,v in extra.items()})
    np.savez_compressed(path/"cells.npz", **extra, centres_m=pm.cell_centres, velocity_m_s=velocity,
                        kinematic_pressure_m2_s2=pressure, pressure_Pa=pressure*report["rho"],
                        points_m=pm.points, **connectivity)
    report.update(cell_hash=digest((path/"cells.npz").read_bytes()), time_directory=last.name,
                  max_speed_m_s=float(np.linalg.norm(velocity, axis=1).max()),
                  pressure_Pa=[float(fn(pressure)*report["rho"]) for fn in (np.min,np.max)])
    source = {k:intent[k] for k in ("project","revision","study","run","attempt","input_hash")}
    source["mesh_hash"] = digest((path/"mesh.npz").read_bytes())
    series = []
    for i, frame in enumerate(sol.frames):
        arrays = {k: fields.field_record(sol, k, intent["component"], i, with_array=True)
                  for k in ("pressure", "velocity")}
        quantity = dict(evidence.FIELD, field="pressure", unit="Pa")
        if step:
            require(math.isclose(frame.value, (i+1)*step.meta["seconds"], rel_tol=1e-10), "frame-mismatch")
            quantity.update(study="time", frame=i, time_s=frame.value)
        series.append(dict(source=dict(source, quantity=quantity, field_hash=arrays["pressure"][0]["hash"]),
                           fields=[r for r, _ in arrays.values()], values=None,
                           statistics={k:fields.summary(a, r) for k, (r, a) in arrays.items()}))
    release = model.studies()[0].meta.get("particle")
    trajectory = fields.trace(sol, model, release, cancel) if release else None
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    artifact = digest(blob)
    for entry in series:
        entry["source"]["artifact"] = artifact
    return dict(**series[-1], **({"series": series} if step else {}),
                **({"trajectory": trajectory} if trajectory else {}), foam=report,
                mesh=dict(nodes=len(sol.topo.nodes), elements=count,
                          family="tetrahedron" if cad_mesh is not None else "quadrilateral", order=1),
                execution="completed", returncode=0, convergence=meta["status"], criteria=meta["convergence"],
                diagnostics=meta["diagnostics"], environment=meta["computational_environment"], elapsed=meta["elapsed"],
                verification="not evaluated", physical_validation="unknown"), blob
