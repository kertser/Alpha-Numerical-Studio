"""Foundation 13 planar flow. Keep OpenFOAM cell fields and the display reconstruction distinct."""
import math
from pathlib import Path
import subprocess

import numpy as np

from studio.core import project
from studio.core.backends.openfoam import blocks, case
from studio.core.backends.openfoam.convert import _read_field
from studio.core.backends.openfoam.install import discover_openfoam
from studio.core.backends.openfoam.polymesh import PolyMesh
from studio.core.results import Solution
from studio.core.solver_manager import SolverError, SolverManager
from . import evidence, fields
from .contracts import Error, digest, require


def default_installation():
    return next((inst for inst in discover_openfoam()
                 if inst.kind == "linux" and inst.version == "13"), None)


def installation():
    manager = SolverManager()
    selected = manager.configuration()["active"].get("openfoam")
    try:
        inst = manager.resolve("openfoam", profile=selected) if selected else default_installation()
    except SolverError as exc:
        raise Error("unavailable") from exc
    require(inst and inst.kind == "linux" and inst.version == "13", "openfoam-13-required")
    return inst, dict(solver="openfoam", profile=selected or "Foundation 13", processes=1,
                      openmp_threads=1, binary=digest(Path(inst.bashrc).read_bytes()))


def profile():
    return installation()[1]


def binding():
    inst, record = installation()
    inst = inst.snapshot()
    script = inst.source_command() + '; printf "%s\\n" "$WM_PROJECT_VERSION"; command -v blockMesh; command -v foamRun'
    try:
        output = subprocess.run(inst.shell_argv(script), env=inst.env(), capture_output=True, text=True,
                                stdin=subprocess.DEVNULL, timeout=12, check=True)
        version, mesh, solver = output.stdout.strip().splitlines()[-3:]
        require(version == "13" and all(Path(p).resolve().is_relative_to(Path(inst.root).resolve())
                                        for p in (mesh, solver)), "openfoam-13-required")
        record.update(binary=digest(Path(solver).read_bytes()), blockMesh=digest(Path(mesh).read_bytes()),
                      environment=record["binary"], version=version)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise Error("unavailable") from exc
    return inst, record


def issues(model):
    study = model.studies()[0]
    ph = model.component.child("physics.spf")
    if not ph or model.component.get("sdim") != "2D" or not study.child("study.stationary"):
        yield "Use a stationary planar flow study."
        return
    if ph.get("turbulence_model") != "laminar":
        yield "Select laminar flow before choosing OpenFOAM."
    if next((n for n in model.component.child("mesh").children if n.get("scope") in ("domain","boundary")), None):
        yield "Remove local Gmsh sizes before using a uniform OpenFOAM block mesh."
    reason = case.check_model(model, study)
    if reason:
        yield reason


def prepare(model, state):
    # The independently generated mesh uses the study size. Only mutate the private worker copy.
    import gmsh
    from .cad_worker import entity
    study = model.studies()[0]
    scope = state["science"]
    require(scope["kernel"] == gmsh.__version__, "kernel-changed")
    mesh = model.component.child("mesh")
    mesh.props["sequence"] = "user"
    size = mesh.child("mesh.size") or model.create("mesh.size", mesh, index=0)
    options = study.meta.get("foam_options", {})
    ras = options.get("turbulence")
    if ras:
        model.component.child("physics.spf").props.update(
            turbulence_model=ras["closure"], turb_intensity=str(ras["intensity"]),
            turb_length="" if ras["length_m"] is None else str(ras["length_m"])+"[m]")
    grid = options.get("distribution")
    if grid:
        edges = scope["entities"]["boundary"]
        require(len(edges) == 4, "rectangular-distribution-required")
        for axis, n, ratio in ((0, grid["nx"], 1), (1, grid["ny"], grid["expansion_y"])):
            aligned = [edge for edge in edges if edge["bounds"][axis+3] > edge["bounds"][axis]]
            require(len(aligned) == 2, "rectangular-distribution-required")
            node = model.create("mesh.distribution", mesh, n=n, ratio=str(ratio), symmetric=ratio != 1)
            node.selection.entities = [aligned[0]["number"]]
        size.enabled = False
    else:
        size.props.update(mode="custom", scope="entire", hmax=str(study.meta["block_size_m"])+"[m]", hnarrow="0")

    def verify_geometry(geo):
        groups = {level: [entity(geo, state["ids"], level, i) for i in geo.numbers[level]]
                  for level in scope["entities"]}
        require(digest(groups) == scope["inventory"], "stale-topology")

    layout = blocks.analyse(model, verify_geometry=verify_geometry)
    count = sum(math.prod(layout.counts[a][index] for a, index in enumerate((i,j,k)))
                for i,j,k,_ in layout.block_list())
    require(1 <= count <= 100000, "block-mesh-limit")
    plan = case.plan_case(model, study, study.child("study.stationary"), layout)
    require(plan.physics == "spf" and plan.nproc == 1 and not plan.transient, "invalid-openfoam-case")
    return count


def measure(model, intent, work, folder, count):
    path = Path(folder)
    sol = Solution(str(path))
    meta = sol.meta
    require(meta["backend"] == "openfoam" and meta["status"] == "converged" and meta["returncode"] == 0
            and meta["comp"] == model.component.tag and meta["foam"]["version"] == "13"
            and len(sol.frames) == 1 and sol.sdim == 2 and sol.kind == "study.stationary", "evidence-mismatch")
    report = meta["foam"]
    root = path/"foam"
    pm = PolyMesh(str(root))
    require(pm.n_cells == report["cells"] == count, "mesh-mismatch")
    last = max((d for d in root.iterdir() if d.is_dir() and d.name.isdigit()), key=lambda d:int(d.name))
    velocity = _read_field(str(last/"U"), 3, count)
    pressure = _read_field(str(last/"p"), 1, count)
    require(np.isfinite(velocity).all() and np.isfinite(pressure).all(), "invalid-foam-fields")
    turbulence = model.component.child("physics.spf").get("turbulence_model")
    extra = {}
    if turbulence != "laminar":
        names = {"k": "k_m2_s2", "nut": "nut_m2_s"}
        names.update({"epsilon": "epsilon_m2_s3"} if turbulence == "k_epsilon" else {"omega": "omega_per_s"})
        for field, key in names.items():
            values = _read_field(str(last/field), 1, count)
            require(np.isfinite(values).all() and np.all(values >= 0), "invalid-turbulence-field")
            extra[key] = values
        report.update(closure=turbulence, turbulence={k:[float(v.min()),float(v.max())] for k,v in extra.items()})
    np.savez_compressed(path/"cells.npz", **extra, centres_m=pm.cell_centres, velocity_m_s=velocity,
                        kinematic_pressure_m2_s2=pressure, pressure_Pa=pressure*report["rho"],
                        points_m=pm.points, hexahedra=pm.hexes)
    report.update(cell_hash=digest((path/"cells.npz").read_bytes()), time_directory=last.name,
                  max_speed_m_s=float(np.linalg.norm(velocity, axis=1).max()),
                  pressure_Pa=[float(fn(pressure)*report["rho"]) for fn in (np.min,np.max)])
    arrays = {k: fields.field_record(sol,k,intent["component"],with_array=True) for k in ("pressure","velocity")}
    source = {k:intent[k] for k in ("project","revision","study","run","attempt","input_hash")}
    source.update(mesh_hash=digest((path/"mesh.npz").read_bytes()),
                  quantity=dict(evidence.FIELD,field="pressure",unit="Pa"),
                  field_hash=arrays["pressure"][0]["hash"])
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    source["artifact"] = digest(blob)
    return dict(foam=report, source=source, values=None,
                mesh=dict(nodes=len(sol.topo.nodes), elements=count, family="quadrilateral", order=1),
                fields=[r for r,_ in arrays.values()], statistics={k:fields.summary(a,r) for k,(r,a) in arrays.items()},
                execution="completed", returncode=0, convergence=meta["status"], criteria=meta["convergence"],
                diagnostics=meta["diagnostics"], environment=meta["computational_environment"], elapsed=meta["elapsed"],
                verification="not evaluated", physical_validation="unknown"), blob
