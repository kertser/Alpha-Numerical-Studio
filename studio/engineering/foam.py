"""Supervised Foundation flow with separate native and display fields."""
import gzip
import io
import math
from pathlib import Path
import re
import zipfile

import numpy as np

from studio.core import project
from studio.core.backends.openfoam import blocks, case, dicts, vof, walls
from studio.core.backends.openfoam.convert import _read_field
from studio.core.backends.openfoam.dialect import RANS_MODELS
from studio.core.backends.openfoam.install import discover_openfoam, WORKBENCH_FOUNDATION
from studio.core.backends.openfoam.polymesh import PolyMesh
from studio.core.results import Solution, Topology
from studio.core.solver_manager import SolverError, SolverManager
from studio.core.solver_runtime import foam_health
from studio.core.study_runner import StudyCancelled
from . import cad, cell_results, evidence, fields
from .contracts import Error, digest, encode, require


BOUNDARY_FLOW_HISTORY = "work/std1/sol_0_0/boundary-flow.json"
WALL_FRAME = "wall-frame-{frame:04d}.npz"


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


def free_surface(study):
    return (study.meta.get("foam_options", {}).get("free_surface") if study and study.get("backend") == "openfoam" else None)


def uses_tetrahedral_mesh(model, study):
    return (model.component.get("sdim") == "3D" and not free_surface(study)
            and not (study and study.meta.get("foam_options", {}).get("distribution")))


def binding(version, processes=1, *, tetrahedral=False, tank=False):
    inst, label = installation(version)
    inst = inst.snapshot()
    require(not tank or version == "14", "free-surface-foundation")
    health = foam_health(inst, solver_module=f"lib{vof.MODULE}Solver.so" if tank else None)
    require(health["status"] == "ok", "openfoam-runtime-unavailable", detail=health.get("error"))
    try:
        paths = health["executables"]
        if tetrahedral:
            require(health.get("check_mesh"), "openfoam-check-mesh-unavailable",
                    detail=f"Foundation {inst.version} checkMesh is required for a CAD volume mesh.")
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
                          **({"checkMesh": digest(Path(health["check_mesh"]).read_bytes())}
                             if health.get("check_mesh") else {}),
                          **({"foamPostProcess": digest(Path(health["post_process"]).read_bytes())}
                             if health.get("post_process") else {}),
                          **parallel)
    except OSError as exc:
        raise Error("openfoam-runtime-unavailable") from exc


def turbulence_settings(physics, study=None):
    """Read authored physics and retain historical Study-only configurations."""
    if "foam_turbulence" in physics.meta:
        return physics.meta["foam_turbulence"]
    return study.meta.get("foam_options", {}).get("turbulence") if study else None


def requires_foundation14(dimension, ras):
    return bool(ras and (dimension == "3D" or ras["closure"] in (
        "rng_k_epsilon", "realizable_k_epsilon", "spalart_allmaras")))


def default_version(dimension, ras):
    if requires_foundation14(dimension, ras):
        return "14"
    try:
        return installation()[0].version
    except Error:
        return "13"


def issues(model, scope):
    study = model.studies()[0]
    ph = model.component.child("physics.spf")
    steps = [n.kind for n in study.children if n.enabled and n.kind != "study.solvers"]
    dimension = model.component.get("sdim")
    if not ph or dimension not in ("2D", "3D") or steps not in (["study.stationary"], ["study.time"]):
        yield "Use a single stationary or time-dependent flow step."
        return
    ras = turbulence_settings(ph, study)
    if any(n.kind == "spf.wall" and n.enabled and n.get("cond") == "rough" for n in ph.children):
        if not ras:
            yield "Select a RANS closure for sand-grain wall roughness."
        elif ras["closure"] == "spalart_allmaras":
            yield "Use a smooth no-slip wall for Spalart–Allmaras."
    if tank := free_surface(study):
        if steps != ["study.time"] or study_version(study) != "14" or ras:
            yield "Select time-dependent laminar flow on Foundation 14 for a free surface."
        from studio.core.sif import cartesian_face
        domains, boundaries = (scope["entities"][key] for key in ("domain", "boundary"))
        dimensions = 2 if dimension == "2D" else 3
        top = None
        if (len(domains) != 1 or len(boundaries) != 2*dimensions
                or any(cartesian_face(e["bounds"], dimensions) is None for e in boundaries)):
            yield "Use one axis-aligned rectangular tank for the free-surface study."
        else:
            bounds = domains[0]["bounds"]
            height = bounds[4]-bounds[1]
            top = next((face["number"] for face in boundaries if
                        all(abs(face["bounds"][i]-bounds[4]) <= height*1e-8 for i in (1, 4))), None)
            if warning := vof.fill_diagnostic(np.asarray(bounds[:3]), np.asarray(bounds[3:]), dimensions,
                                              tank.get("liquid_width"), tank.get("liquid_height"),
                                              tank.get("initial_drop")):
                yield warning
        other = [n for n in ph.children if n.enabled and n.meta.get("assignment") and n.selection.level == "boundary"
                 and (n.kind != "spf.wall" or n.get("cond", "noslip") != "noslip")]
        if other and (len(other) != 1 or top is None or other[0].kind != "spf.outlet"
                      or other[0].get("normal", False) or list(other[0].selection.entities) != [top]):
            face = "edge" if dimensions == 2 else "face"
            yield f"Use no-slip walls and at most one Outlet with the Pressure condition on the top {face}."
        if study.meta.get("particle") or study.meta.get("sweep", {}).get("axes"):
            yield "Remove particle tracing and parameter sweeps before solving the free-surface tank."
    if requires_foundation14(dimension, ras) and study_version(study) != "14":
        yield "Select OpenFOAM Foundation 14 for this turbulence model and dimension."
    if (dimension == "3D" and ras and ras["closure"] != "spalart_allmaras"
            and ras.get("length_m") is None and ras.get("length_rule") != "hydraulic"):
        yield "Enter the turbulence length in Single-Phase Flow."
    grid = study.meta.get("foam_options", {}).get("distribution")
    if dimension == "3D" and grid:
        from studio.core.sif import cartesian_face

        domains, faces, edges = (scope["entities"][level] for level in ("domain", "boundary", "edge"))
        if (len(domains) != 1 or len(faces) != 6 or len(edges) != 12
                or any(cartesian_face(face["bounds"]) is None for face in faces)
                or any(node.kind == "geom.import" and node.enabled for node in model.component.child("geometry").walk())):
            yield "Use a single axis-aligned CAD block for prescribed 3D cell counts and grading."
    if (dimension == "2D" or tank or grid) and any(
            n.enabled and (n.kind in ("mesh.distribution", "mesh.bl") or n.get("scope") in ("domain", "boundary"))
            for n in model.component.child("mesh").children):
        yield "Remove local Gmsh sizing, boundary layers or distributions before using the OpenFOAM block mesh."
    reason = case.check_model(model, study)
    if reason:
        yield reason


def prepare(root, model, state, fds):
    # The independently generated mesh uses the study size. Only mutate the private worker copy.
    import gmsh
    from .cad_worker import entity
    study = model.studies()[0]
    study.meta["foam_inspect_mesh"] = True
    study.meta["foam_wall_diagnostics"] = True
    scope = state["science"]
    require(scope["kernel"] == gmsh.__version__, "kernel-changed")
    mesh = model.component.child("mesh")
    options = study.meta.get("foam_options", {})
    study.props["np"] = study_processes(study)
    ras = turbulence_settings(model.component.child("physics.spf"), study)
    if ras:
        model.component.child("physics.spf").props.update(
            turbulence_model=ras["closure"], turb_intensity=str(ras.get("intensity", .05)),
            sa_ratio=str(ras.get("modified_viscosity_ratio") or 3.),
            turb_length_rule=ras.get("length_rule", "legacy"),
            turb_length="" if ras.get("length_m") is None else str(ras["length_m"])+"[m]")
    grid = options.get("distribution")
    spacing = study.meta.get("block_size_m")
    is_tetrahedral = uses_tetrahedral_mesh(model, study)
    if not is_tetrahedral or spacing:
        mesh.props["sequence"] = "user" if grid or spacing else "physics"
    size = next((node for node in mesh.children
                 if node.kind == "mesh.size" and node.get("scope", "entire") == "entire"), None)
    if size and not is_tetrahedral:
        size.enabled = False
    if grid:
        spatial = model.component.get("sdim") == "3D"
        curves = scope["entities"]["edge" if spatial else "boundary"]
        require(len(curves) == (12 if spatial else 4), "rectangular-distribution-required")
        counts = [(grid["nx"], 1.), (grid["ny"], grid["expansion_y"])]
        if spatial:
            counts.append((grid["nz"], grid.get("expansion_z") or 1.))
        for axis, (n, ratio) in enumerate(counts):
            aligned = [curve for curve in curves if curve["bounds"][axis+3] > curve["bounds"][axis]]
            require(len(aligned) == (4 if spatial else 2), "rectangular-distribution-required")
            node = model.create("mesh.distribution", mesh, n=n, ratio=str(ratio), symmetric=ratio != 1)
            node.selection.entities = [aligned[0]["number"]]
    elif spacing:
        size = size or model.create("mesh.size", mesh, index=0)
        size.enabled = True
        size.props.update(mode="custom", scope="entire", hmax=f"{spacing}[m]", hnarrow="0")

    if is_tetrahedral:
        mesh.props.update(order="1", mesher="gmsh")
        candidate = cad.tetrahedral_mesh(root, state, model, fds)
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


def mesh_check_summary(path):
    """Read global diagnostics from the native checker without inferring missing metrics."""
    if not path.is_file():
        return None
    log = path.read_bytes()
    body = log.decode(errors="replace")
    if not re.search(r"^End\.?\s*\Z", body, re.MULTILINE):
        return None
    number = r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    angle = re.search(r"^\s*Mesh non-orthogonality Max: " + number + r" average: " + number, body, re.MULTILINE)
    skew = re.search(r"^\s*(?:\*\*\*\s*)?Max skewness = " + number, body, re.MULTILINE)
    verdict = re.search(r"^(Mesh OK\.|Failed \d+ mesh checks?\.)$", body, re.MULTILINE)
    if not verdict:
        return None
    report = dict(method="OpenFOAM checkMesh", status="passed" if verdict[0] == "Mesh OK." else "issues",
                  log_hash=digest(log))
    if angle:
        maximum, mean = map(float, angle.groups())
        if 0 <= mean <= maximum <= 180:
            report["nonorthogonality"] = dict(maximum_deg=maximum, mean_deg=mean)
    if skew:
        maximum = float(skew[1])
        if math.isfinite(maximum) and maximum >= 0:
            report["maximum_skewness"] = maximum
    return report


def archive_wall_history(path, root, solution, mesh, conditions, report, final_faces, turbulent, cancel):
    frames = []
    native_fields = ("wallShearStress", "yPlus") if turbulent else ("wallShearStress",)
    for index, frame in enumerate(solution.frames):
        if cancel():
            raise StudyCancelled()
        output = root/case.time_name(frame.value)
        try:
            hashes = {field: digest((output/field).read_bytes()) for field in native_fields}
            if index == len(solution.frames)-1:
                require(output.name == report["time_directory"], "frame-mismatch")
                face_hash = report["face_hash"]
            else:
                _, faces = walls.inspect(mesh, conditions, output, solution.sdim, report["density_kg_m3"], turbulent)
                require(np.array_equal(faces["native_face"], final_faces["native_face"])
                        and np.array_equal(faces["boundary"], final_faces["boundary"]), "wall-source-mismatch")
                target = path/WALL_FRAME.format(frame=index)
                np.savez_compressed(target, **{key: faces[key] for key in ("traction_Pa", "y_plus") if key in faces})
                face_hash = digest(target.read_bytes())
        except (ValueError, OSError):
            continue
        frames.append(dict(frame=index, time_s=frame.value, time_directory=output.name,
                           face_hash=face_hash, stress_hash=hashes["wallShearStress"],
                           **({"y_plus_hash": hashes["yPlus"]} if turbulent else {})))
    return frames


def native_cell_fields(output, count, density, turbulence, *, final=False):
    velocity = _read_field(str(output/"U"), 3, count)
    pressure = _read_field(str(output/"p"), 1, count)
    static_pressure = pressure * density
    require(all(np.isfinite(values).all() for values in (velocity, pressure, static_pressure)), "invalid-foam-fields")
    data = dict(velocity_m_s=velocity, kinematic_pressure_m2_s2=pressure, pressure_Pa=static_pressure)
    if turbulence != "laminar":
        for field in (*RANS_MODELS[turbulence][1], "nut"):
            filename = output / field
            if not final and not filename.is_file():
                continue
            values = _read_field(str(filename), 1, count)
            require(np.isfinite(values).all() and np.all(values >= 0), "invalid-turbulence-field")
            data[cell_results.SCALARS[field][0]] = values
    return data


def tank_frames(sol, root, pm, intent, configuration, interval, cancel):
    spatial = sol.sdim == 3
    measure = np.ptp(pm.points[pm.cells, :sol.sdim], axis=1).prod(axis=1)
    measure_key = "liquid_volume_m3" if spatial else "liquid_area_m2"
    depth = float(np.ptp(pm.points[:, 2]))
    require(depth > 0., "invalid-cell-geometry")
    cell_edges = np.unique(pm.points[:, 0])
    # Keep the whole tank in the profile, including dry columns. For long
    # grids, form wider strips by grouping complete adjacent cell columns.
    edge_indices = np.linspace(0, len(cell_edges)-1, min(len(cell_edges), 257), dtype=int)
    edges = cell_edges[edge_indices]
    widths = np.diff(edges)
    columns = np.searchsorted(edges[1:-1], pm.cell_centres[:, 0], side="right")
    grid = dict(edges_m=edges.tolist())
    if spatial:
        grid["span_m"] = depth
    grid["checksum"] = digest(grid if spatial else grid["edges_m"])
    tank = vof.Tank(**configuration)
    source = {k: intent[k] for k in ("project", "revision", "study", "run", "attempt", "input_hash")}
    source["mesh_hash"] = digest((Path(sol.folder)/"mesh.npz").read_bytes())
    series, history, cell_frames = [], [], []
    vent_name = f"bnd{tank.vent_boundary}" if tank.vent_boundary is not None else None
    vent_faces = pm.patch_faces(vent_name) if vent_name else None
    vent_data = []
    if vent_name:
        require(len(vent_faces) > 0, "invalid-native-boundary-flow")
    retain_cells = (len(sol.frames)-1)*pm.n_cells*6*8 <= 64 << 20
    native = Path(sol.folder)/"phase-fractions"
    native.mkdir(exist_ok=True)

    def read(time):
        path = root/case.time_name(time)/vof.FRACTION
        values = _read_field(str(path), 1, pm.n_cells)
        require(np.isfinite(values).all() and values.min() >= -1e-7 and values.max() <= 1+1e-7,
                "invalid-phase-fraction")
        return path, values

    def integral(time, path, values):
        selected = measure*values
        total = float(selected.sum())
        require(total > 0 and math.isfinite(total), "invalid-phase-fraction")
        centroid = np.average(pm.cell_centres[:, :sol.sdim], axis=0, weights=selected)
        raw = path.read_bytes()
        entry = f"liquid-{len(history):04d}.foam.gz"
        (native/entry).write_bytes(gzip.compress(raw, mtime=0))
        depths = np.bincount(columns, weights=selected, minlength=len(widths))/(widths*(depth if spatial else 1.))
        return dict(time_s=time, **{measure_key: total}, centroid_m=centroid.tolist(),
                    column_depths_m=depths.tolist(),
                    native_sha256=digest(raw), native_entry=f"phase-fractions/{entry}")

    def flux(output, name):
        entry = next((value for patch, _, value in dicts.scalar_patches(output/name) if patch == vent_name), None)
        require(entry is not None and np.size(entry) in (1, len(vent_faces))
                and np.isfinite(entry).all(), "invalid-native-boundary-flow")
        return np.broadcast_to(entry, (len(vent_faces),)).copy()

    initial, fraction = read(0.)
    require(np.allclose(fraction, vof.initial_fraction(pm, tank), rtol=0., atol=1e-10), "phase-initialization-mismatch")
    history.append(integral(0., initial, fraction))
    for index, frame in enumerate(sol.frames):
        if cancel():
            raise StudyCancelled()
        require(math.isclose(frame.value, (index+1)*interval, rel_tol=1e-10), "frame-mismatch")
        path, fraction = read(frame.value)
        row = integral(frame.value, path, fraction)
        if vent_name:
            mixture, liquid = (flux(path.parent, name) for name in ("phi", "alphaPhi.liquid"))
            gas = mixture-liquid
            vent_data.append((mixture, liquid))
            suffix, divisor = ("m3_s", 1.) if spatial else ("m2_s", depth)
            row["vent_flux"] = {f"{phase}_{direction}_{suffix}": float(np.maximum(sign*values, 0).sum()/divisor)
                                for phase, values in (("liquid", liquid), ("gas", gas))
                                for direction, sign in (("out", 1), ("in", -1))}
        else:
            require(math.isclose(row[measure_key], history[0][measure_key], rel_tol=1e-3), "phase-volume-drift")
        history.append(row)
        final = index == len(sol.frames)-1
        output = path.parent
        if final or retain_cells or tank.initial_drop:
            pressure = _read_field(str(output/"p"), 1, pm.n_cells)
            velocity = _read_field(str(output/"U"), 3, pm.n_cells)
            require(np.isfinite(pressure).all() and np.isfinite(velocity).all(), "invalid-foam-fields")
            if tank.initial_drop:
                row["peak_cell_speed_m_s"] = float(np.linalg.norm(velocity, axis=1).max())
                liquid, gas = fraction >= .95, fraction <= .05
                if liquid.any() and gas.any():
                    liquid_pressure = np.average(pressure[liquid], weights=measure[liquid])
                    gas_pressure = np.average(pressure[gas], weights=measure[gas])
                    row["phase_pressure_difference_Pa"] = float(liquid_pressure-gas_pressure)
        if final or retain_cells:
            density = _read_field(str(output/"rho"), 1, pm.n_cells)
            expected_density = tank.gas_density + fraction*(tank.liquid_density-tank.gas_density)
            require(np.allclose(density, expected_density, rtol=1e-8, atol=1e-10), "invalid-foam-fields")
            cell_key = "spatial_hexahedra" if spatial else "hexahedra"
            geometry = dict(points_m=pm.points, centres_m=pm.cell_centres, **{cell_key: pm.cells}) if final else {}
            archive = Path(sol.folder)/("cells.npz" if final else cell_results.FRAME_NAME.format(frame=index))
            np.savez_compressed(archive, velocity_m_s=velocity, pressure_Pa=pressure,
                                liquid_fraction=fraction, density_kg_m3=density, **geometry)
            cell_frames.append(dict(frame=index, time_s=frame.value, time_directory=output.name,
                                    cell_hash=digest(archive.read_bytes())))
        arrays = {name: fields.field_record(sol, name, intent["component"], index, with_array=True)
                  for name in ("liquid_fraction", "velocity", "pressure")}
        record, display = arrays["liquid_fraction"]
        statistics = {name: fields.summary(values, entry) for name, (entry, values) in arrays.items()}
        extrema = statistics["liquid_fraction"]["liquid_fraction"]
        require(np.min(display) >= 0. and np.max(display) <= 1., "invalid-phase-fraction")
        quantity = dict(evidence.FIELD, field="liquid_fraction", unit="1", study="time", frame=index, time_s=frame.value)
        series.append(dict(source=dict(source, quantity=quantity, field_hash=record["hash"]), statistics=statistics,
                           fields=[entry for entry, _ in arrays.values()], values=None,
                           projections={"liquid_fraction": {"liquid_fraction": dict(hash=record["hash"], derived=False,
                               minimum=extrema["minimum"], maximum=extrema["maximum"])}}))
    last = cell_frames[-1]
    cells = dict(cell_hash=last["cell_hash"], cell_frames=cell_frames, time_directory=last["time_directory"])
    if not retain_cells:
        cells["cell_history_issue"] = "archive-budget"
    report = dict(**configuration, dimension=sol.sdim, samples=history, column_grid=grid, checksum=digest(history))
    if tank.initial_drop:
        radius = tank.initial_drop["radius_m"]
        report["initial_drop_volume_m3"] = 4*np.pi*radius**3/3
        if tank.gravity == 0 and not vent_name:
            report["capillary_reference_Pa"] = 2*tank.surface_tension/radius
    if vent_name:
        target = Path(sol.folder)/"vent-flux.npz"
        mixture, liquid = zip(*vent_data, strict=True)
        np.savez_compressed(target, faces=vent_faces, times_s=[frame.value for frame in sol.frames],
                            extrusion_depth_m=depth, mixture_m3_s=mixture, liquid_m3_s=liquid)
        report["vent_source"] = dict(entry=target.name, checksum=digest(target.read_bytes()))
    return series, report, cells


def mesh_family(dimension, tetrahedral):
    return "tetrahedron" if tetrahedral else "hexahedron" if dimension == 3 else "quadrilateral"


def package_result(model, work, series, report, sol, count, *, trajectory=None, timed=False, tetrahedral=False):
    archive = work/"result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    artifact = digest(blob)
    for entry in series:
        entry["source"]["artifact"] = artifact
    meta = sol.meta
    return dict(**series[-1], **({"series": series} if timed else {}),
                **({"trajectory": trajectory} if trajectory else {}), foam=report,
                mesh=dict(nodes=len(sol.topo.nodes), elements=count,
                          family=mesh_family(sol.sdim, tetrahedral), order=1),
                execution="completed", returncode=0, convergence=meta["status"], criteria=meta["convergence"],
                diagnostics=meta["diagnostics"], environment=meta["computational_environment"], elapsed=meta["elapsed"],
                verification="not evaluated", physical_validation="unknown"), blob


def measure(model, intent, work, folder, count, cad_mesh=None, *, cancel=lambda: False):
    path = Path(folder)
    sol = Solution(str(path))
    meta = sol.meta
    step = model.studies()[0].child("study.time")
    frame_count = step.meta["outputs"] if step else 1
    dimension = 3 if model.component.get("sdim") == "3D" else 2
    require(meta["backend"] == "openfoam" and meta["returncode"] == 0
            and meta["comp"] == model.component.tag and meta["foam"]["family"] == "Foundation"
            and meta["foam"]["version"] == intent["profile"]["version"]
            and meta["computational_environment"]["processes"] == intent["profile"]["processes"]
            and len(sol.frames) == frame_count and sol.sdim == dimension
            and sol.kind == ("study.time" if step else "study.stationary"), "evidence-mismatch")
    require(meta["status"] == "converged", "openfoam-not-converged",
            diagnostics=meta["diagnostics"],
            resolved_turbulence=meta["foam"].get("resolved_turbulence", []))
    require(sum(Path(frame.file).stat().st_size for frame in sol.frames) <= 128 << 20, "frame-mismatch")
    report = meta["foam"]
    root = path/"foam"
    if cad_mesh is None:
        pm = PolyMesh(str(root))
        connectivity = {"spatial_hexahedra" if dimension == 3 else "hexahedra": pm.cells}
    else:
        from studio.core.backends.openfoam.tetra import cells_from_mesh
        pm = PolyMesh(str(root), face_width=3, cells=cells_from_mesh(cad_mesh)[1])
        connectivity = {"tetrahedra": pm.cells}
    require(pm.n_cells == report["cells"] == count, "mesh-mismatch")
    grid = model.studies()[0].meta.get("foam_options", {}).get("distribution")
    if grid:
        require(cad_mesh is None and count == grid["nx"]*grid["ny"]*(grid.get("nz") or 1), "mesh-mismatch")
        report["block_distribution"] = dict(grid)
    if tank := free_surface(model.studies()[0]):
        configuration = report.get("tank", {})
        require(step is not None and report["app"] == vof.MODULE and intent["profile"]["version"] == "14"
                and all(configuration.get(key) == value for key, value in tank.items()), "evidence-mismatch")
        series, report["tank"], cells = tank_frames(sol, root, pm, intent, configuration, step.meta["seconds"], cancel)
        report.update(cells)
        if diagnostics := mesh_check_summary(root/"log.checkMesh"):
            report["mesh_check"] = diagnostics
        return package_result(model, work, series, report, sol, count, timed=True)
    last = (root / case.time_name(sol.frames[-1].value) if step else
            max((d for d in root.iterdir() if d.is_dir() and d.name.isdigit()), key=lambda d:int(d.name)))
    turbulence = model.component.child("physics.spf").get("turbulence_model")
    cell_fields = native_cell_fields(last, count, report["rho"], turbulence, final=True)
    velocity = cell_fields["velocity_m_s"]
    pressure = cell_fields["kinematic_pressure_m2_s2"]
    if turbulence != "laminar":
        report.update(closure=turbulence, turbulence={key: [float(values.min()), float(values.max())]
                      for key, values in cell_fields.items() if key not in ("velocity_m_s", "kinematic_pressure_m2_s2", "pressure_Pa")})
    np.savez_compressed(path/"cells.npz", **cell_fields, centres_m=pm.cell_centres, points_m=pm.points, **connectivity)
    report.update(cell_hash=digest((path/"cells.npz").read_bytes()), time_directory=last.name,
                  max_speed_m_s=float(np.linalg.norm(velocity, axis=1).max()),
                  pressure_Pa=[float(fn(pressure)*report["rho"]) for fn in (np.min,np.max)])
    if diagnostics := mesh_check_summary(root/"log.checkMesh"):
        report["mesh_check"] = diagnostics
    conditions = report.pop("boundaries")
    wall_status = report.pop("wall_diagnostics", None)
    wall_history = report.pop("wall_history", None)
    if wall_status is not None:
        wall = dict(status=wall_status, time_directory=last.name)
        if wall_status == "computed":
            try:
                summary, faces = walls.inspect(pm, conditions, last, sol.sdim, report["rho"], turbulence != "laminar")
            except (ValueError, OSError):
                wall["status"] = "invalid-wall-data"
            else:
                face_archive = path/"wall-faces.npz"
                np.savez_compressed(face_archive, **faces)
                wall = dict(summary, utility_hash=intent["profile"]["foamPostProcess"],
                            face_hash=digest(face_archive.read_bytes()))
                if wall_history == "computed":
                    wall["frames"] = archive_wall_history(path, root, sol, pm, conditions, wall, faces,
                                                         turbulence != "laminar", cancel)
                elif wall_history:
                    wall["history_issue"] = wall_history
        report["wall"] = wall
    depth, patches = boundary_flow_patches(pm, conditions, sol.sdim)
    interfaces = domain_interfaces(pm)
    if (last/"phi").is_file():
        report["flow_balance"] = boundary_flow(patches, depth, last, pressure, sol.sdim, report["rho"],
                                             interfaces=interfaces, face_archive=path/"domain-flow-faces.npz")
    source = {k:intent[k] for k in ("project","revision","study","run","attempt","input_hash")}
    source["mesh_hash"] = digest((path/"mesh.npz").read_bytes())
    series, port_history = [], []
    retain_cell_frames = (len(sol.frames) - 1) * sum(values.nbytes for values in cell_fields.values()) <= 64 << 20
    if step:
        report["cell_frames"] = []
        if not retain_cell_frames:
            report["cell_history_issue"] = "archive-budget"
    for i, frame in enumerate(sol.frames):
        if cancel():
            raise StudyCancelled()
        arrays = {k: fields.field_record(sol, k, intent["component"], i, with_array=True)
                  for k in ("pressure", "velocity")}
        quantity = dict(evidence.FIELD, field="pressure", unit="Pa")
        frame_balance = None
        if step:
            require(math.isclose(frame.value, (i+1)*step.meta["seconds"], rel_tol=1e-10), "frame-mismatch")
            quantity.update(study="time", frame=i, time_s=frame.value)
            output = root / case.time_name(frame.value)
            frame_cell_fields = None
            if output == last or retain_cell_frames:
                cell_hash = report["cell_hash"]
                if output != last:
                    frame_cell_fields = native_cell_fields(output, count, report["rho"], turbulence)
                    frame_archive = path / cell_results.FRAME_NAME.format(frame=i)
                    np.savez_compressed(frame_archive, **frame_cell_fields)
                    cell_hash = digest(frame_archive.read_bytes())
                report["cell_frames"].append(dict(frame=i, time_s=frame.value, time_directory=output.name, cell_hash=cell_hash))
            if patches or interfaces:
                port = dict(frame=i, time_s=frame.value, time_directory=output.name, balance=None, hashes=None)
                if (output/"phi").is_file() and (output/"p").is_file():
                    if output == last:
                        port["balance"] = report.get("flow_balance")
                    else:
                        sample_pressure = frame_cell_fields["kinematic_pressure_m2_s2"] if frame_cell_fields is not None else (
                            _read_field(str(output/"p"), 1, count))
                        port["balance"] = boundary_flow(patches, depth, output, sample_pressure, sol.sdim, report["rho"],
                                                        interfaces=interfaces)
                    port["hashes"] = {field: digest((output/field).read_bytes()) for field in ("phi", "p")}
                    frame_balance = port["balance"]
                port_history.append(port)
        series.append(dict(source=dict(source, quantity=quantity, field_hash=arrays["pressure"][0]["hash"]),
                           fields=[r for r, _ in arrays.values()], values=None,
                           statistics={k:fields.summary(a, r) for k, (r, a) in arrays.items()},
                           **({"foam_balance": frame_balance} if frame_balance else {})))
    if port_history and report.get("flow_balance"):
        sealed = encode(port_history).encode("utf-8")
        (path/"boundary-flow.json").write_bytes(sealed)
        report["flow_history_hash"] = digest(sealed)
    release = model.studies()[0].meta.get("particle")
    trajectory = fields.trace(sol, model, release, cancel) if release else None
    return package_result(model, work, series, report, sol, count, trajectory=trajectory,
                          timed=step is not None, tetrahedral=cad_mesh is not None)


def measure_mesh(intent, folder, cad_mesh=None):
    """Seal the original cells and completed checkMesh log before any solve."""
    from .cell_results import CELL_DATA

    path = Path(folder)
    root = path/"foam"
    log = root/"log.checkMesh"
    checks = mesh_check_summary(log)
    require(checks, "openfoam-check-mesh-unavailable")
    topology_path = path/"mesh.npz"
    topo = Topology(topology_path)
    if cad_mesh is None:
        mesh = PolyMesh(str(root))
        connectivity = {"spatial_hexahedra" if topo.sdim == 3 else "hexahedra": mesh.hexes}
    else:
        from studio.core.backends.openfoam.tetra import cells_from_mesh
        mesh = PolyMesh(str(root), face_width=3, cells=cells_from_mesh(cad_mesh)[1])
        connectivity = {"tetrahedra": mesh.cells}
    require(topo.sdim in ((3,) if cad_mesh is not None else (2, 3)) and topo.order == 1 and
            sum(len(cells) for group in topo.bulk.values() for _, cells in group) == mesh.n_cells,
            "mesh-mismatch")
    raw_log = log.read_bytes()
    require(digest(raw_log) == checks["log_hash"], "mesh-mismatch")
    native = io.BytesIO()
    np.savez_compressed(native, centres_m=mesh.cell_centres, points_m=mesh.points, **connectivity)
    cells = native.getvalue()
    archive = io.BytesIO(topology_path.read_bytes())
    with zipfile.ZipFile(archive, "a", compression=zipfile.ZIP_DEFLATED) as sealed:
        sealed.writestr(CELL_DATA, cells)
        sealed.writestr("log.checkMesh", raw_log)
    blob = archive.getvalue()
    artifact = digest(blob)
    source = {key: intent[key] for key in ("project", "revision", "run")}
    source["artifact"] = artifact
    return dict(artifact=artifact, execution="mesh-built", asset=dict(frame="Cartesian"),
                mesh=dict(nodes=len(topo.nodes), elements=mesh.n_cells, order=topo.order,
                          family=mesh_family(topo.sdim, cad_mesh is not None)),
                foam_mesh=dict(version=intent["profile"]["version"], source=source, cells=mesh.n_cells,
                               mesh_check=checks, cell_hash=digest(cells))), blob


def boundary_flow_patches(mesh, conditions, dimension):
    """Resolve the native faces, owners and area weights once for all saved frames."""
    # Foundation extrudes planar cases to run its 3D finite-volume solver.
    depth = float(np.ptp(mesh.points[:, 2])) if dimension == 2 else 1.
    patches = []
    for condition in conditions:
        if condition["kind"] not in ("inlet_normal", "inlet_field", "pressure", "pressure_normal"):
            continue
        name = f'bnd{condition["number"]}'
        faces = mesh.patch_faces(name)
        nodes = mesh.points[mesh.faces[faces]]
        nodes = nodes - nodes[:, :1]
        area = .5*np.linalg.norm(np.cross(nodes, np.roll(nodes, -1, axis=1)).sum(axis=1), axis=1)
        require(len(faces) and np.isfinite(area).all() and np.all(area > 0) and depth > 0,
                "invalid-native-boundary-flow", boundary=condition["number"])
        patches.append((condition, name, mesh.owner[faces], area))
    return depth, patches


def domain_interfaces(mesh):
    """Group native internal faces by adjacent domain and orient from the smaller domain ID."""
    if len(mesh.zones) < 2:
        return None
    labels = mesh.cell_zone()
    owner, neighbour = labels[mesh.owner[:mesh.n_internal]], labels[mesh.neighbour]
    crossed = np.flatnonzero(owner != neighbour)
    if not len(crossed):
        return None
    pairs = np.sort(np.column_stack((owner[crossed], neighbour[crossed])), axis=1)
    domains, groups = np.unique(pairs, axis=0, return_inverse=True)
    ordered = np.argsort(groups, kind="stable")
    batches = np.split(crossed[ordered], np.cumsum(np.bincount(groups))[:-1])
    return mesh.n_internal, {
        (int(a), int(b)): (faces, np.where(owner[faces] == a, 1, -1))
        for (a, b), faces in zip(domains, batches, strict=True)
    }


def boundary_flow(patches, depth, time, pressure, dimension, rho, *, interfaces=None, face_archive=None):
    """Native face flux and static pressure metrics for the open boundaries."""
    phi = {name:values for name, _, values in dicts.scalar_patches(time/"phi")}
    pp = {name:(kind, values) for name, kind, values in dicts.scalar_patches(time/"p")}
    rows = []
    for condition, name, owners, area in patches:
        flux = phi.get(name)
        require(flux is not None and np.size(flux) in (1, len(owners)),
                "missing-native-boundary-flow", boundary=condition["number"])
        flux = np.broadcast_to(flux, (len(owners),))
        kind, p = pp.get(name, (None, None))
        if p is None and kind == "zeroGradient":
            p = pressure[owners]
        require(p is not None and np.size(p) in (1, len(owners)),
                "missing-native-boundary-pressure", boundary=condition["number"])
        p = np.broadcast_to(p, (len(owners),))
        require(np.isfinite(flux).all() and np.isfinite(p).all(), "invalid-native-boundary-flow")
        rows.append(dict(boundary=condition["number"], label=condition["label"],
                         outward=float(flux.sum()/depth), pressure_Pa=float(np.average(p, weights=area)*rho)))
    entering = [row for row in rows if row["outward"] < 0]
    leaving = [row for row in rows if row["outward"] > 0]
    drop = None
    if entering and leaving:
        def mean(group):
            return np.average([row["pressure_Pa"] for row in group], weights=[abs(row["outward"]) for row in group])
        drop = float(mean(entering) - mean(leaving))
    report = dict(unit="m^2/s" if dimension == 2 else "m^3/s", boundaries=rows,
                  net_outward=float(sum(row["outward"] for row in rows)), pressure_drop_Pa=drop)
    if interfaces:
        report["interfaces"] = interface_flow(time/"phi", depth, interfaces, face_archive)
    return report


def interface_flow(source, depth, interfaces, archive):
    # The native internal surfaceScalarField uses one oriented value per internal face.
    count, groups = interfaces
    flux = _read_field(str(source), 1, count)
    require(np.isfinite(flux).all(), "invalid-native-interface-flow")
    transfers = []
    for (a, b), (faces, orientation) in groups.items():
        oriented = flux[faces] * orientation / depth
        transfers.append(dict(a=a, b=b, faces=len(faces), a_to_b=float(np.maximum(oriented, 0).sum()),
                              b_to_a=float(np.maximum(-oriented, 0).sum()), net_a_to_b=float(oriented.sum())))
    report = dict(rows=transfers, phi_sha256=digest(source.read_bytes()))
    if archive is not None:
        faces = np.concatenate([ids for ids, _ in groups.values()])
        orientation = np.concatenate([sign for _, sign in groups.values()])
        np.savez_compressed(archive, faces=faces, phi_m3_s=flux[faces], a_to_b_sign=orientation,
                            domain_pairs=list(groups), pair_offsets=np.cumsum([0, *(r["faces"] for r in transfers)]),
                            depth_m=depth)
        report["face_source"] = dict(entry=archive.name, checksum=digest(archive.read_bytes()))
    return report
