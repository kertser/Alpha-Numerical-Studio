"""Read-only projection of the P2 tutorial and sealed attempts for the workbench."""
from __future__ import annotations

import io
import struct
from typing import Literal

import numpy as np

from studio.core import geometry
from studio.core.results import Topology
from studio.engineering import domain, evidence
from studio.engineering.fields import (ELECTRODE_CURRENTS, FLUID_FIELDS, PLANAR_FLUX, fixed_snapshot, planar_flux,
                                       velocity_background, volume_plot_supported)
from studio.engineering.contracts import Error, Hash, Id, Scope, digest, encode, require
from studio.engineering.service import Service
from studio.engineering.storage import load


from .projections import QUALITY_MODES, cut, isolines, isosurfaces, metrics, scalar_sections, planar_blocks
from .volume import sample_volume
from pydantic import Field
from studio.engineering.contracts import (AnalysisField, DifferenceAnalysis, TemporalFieldAnalysis, TemporalWindow, Record, Deformation, Key, NodalStatistics,
                                          Point3, isosurface_levels, section_planes)


class Cut(Record):
    level: float | None = None
    additionalLevels: list[float] | None = Field(default=None, min_length=1, max_length=2)
    normal: list[float] = Field(min_length=3, max_length=3)
    position: float = Field(gt=0, lt=1)
    additional: list[float] | None = Field(default=None, min_length=1, max_length=2)
    additionalNormals: list[Point3 | None] | None = Field(default=None, min_length=1, max_length=2)
    contours: int = Field(default=0, ge=0, le=12)
    outline: bool = False


class Evaluation(Record):
    field: Key
    checksum: Hash
    name: str = Field(min_length=1, max_length=64)
    derived: bool


class OpticalSurface(Record):
    quantity: Literal["incident", "absorbed", "escaped", "detector"]
    band: int | None = Field(default=None, ge=0)
    history: int | None = Field(default=None, ge=0)
    detector: int | None = Field(default=None, ge=0, lt=64)


class Scene(Scope):
    optical: OpticalSurface | None = None
    frame: int | None = Field(default=None, ge=0, lt=64)
    evaluation: Evaluation | None = None
    difference: AnalysisField | None = None
    temporal: TemporalWindow | None = None
    deformation: Deformation | None = None
    mirrored: bool = False
    planar_velocity: bool = False
    planar_flux: bool = False
    version: Literal[1]
    op: Literal["scene"]
    build: Hash | None = None
    sweep_review: Id | None = None
    run: Id | None = None
    artifact: Hash | None = None
    worst: int | None = None
    cut: Cut | None = None
    volume: Literal[32, 48, 64] | None = None
    metric: Literal["quality", "scaledJacobian", "angleSkew", "aspectRatio", "edgeRatio", "size", "domain", "boundary"] | None = None
    qualityBins: list[int] | None = Field(default=None, min_length=2, max_length=2)


def solution(blob, source):
    """Only called on an internally published, verified P2 solver archive."""
    from studio.engineering.fields import ARRAY_NAMES, solution_archive
    with solution_archive(blob, source) as sol:
        quantity = source["quantity"]
        field = quantity["field"]
        admitted = {"flux_density": "T", "deflection": "m", "phil": "V", "u": "1", "concentration": "mol/m^3", "T": "K", "pressure": "Pa", "potential": "V", "terminal_potential": "V", "displacement_norm": "m", "beam_displacement_norm": "m", "shell_displacement_norm": "m"}
        selection = "all domains"
        if field == "phil" and "phil" in sol.meta.get("var_domains", {}):
            domains = sol.meta["var_domains"]["phil"]
            require(len(domains) == 1 and set(domains) < set(sol.topo.bulk), "field-mismatch")
            selection = "domain "+str(domains[0])
        require(field in admitted and
                quantity == dict(evidence.FIELD, field=field, unit=admitted[field], selection=selection), "field-mismatch")
        if field == "flux_density":
            require(sol.meta["physics"] in (["mf"], ["mf", "cir"]) and sol.sdim == 2, "field-mismatch")
            values = sol.evaluate("mf.normB", 0)
        elif field == "deflection":
            require(sol.meta["physics"] == ["plate"] and sol.sdim == 2, "field-mismatch")
            values = sol.evaluate("plate.w", 0)
        elif field == "T":
            values = sol.evaluate("T", 0)
            require(sol.describe("T")[1] == "K", "field-mismatch")
        else:
            import pyvista as pv
            grid = pv.read(sol.frames[0].file)
            name = field.removesuffix("_norm") if field in (
                "displacement_norm", "beam_displacement_norm", "shell_displacement_norm") else field
            values = np.asarray(grid.point_data[ARRAY_NAMES.get(name, name)])
            if name != field:
                values = np.linalg.norm(values, axis=1)
        require(values.dtype == np.float64 and values.shape == (len(sol.topo.nodes),)
                and np.isfinite(values).all() and digest(values.astype("<f8").tobytes()) == source["field_hash"],
                "field-mismatch")
        return sol.topo, values


def surface(topo):
    planar = topo.sdim == 2
    grid = topo.bulk_grid() if planar else topo.boundary_grid()
    if planar:
        from studio.core.mesh_motion import QUAD9_TRIANGLES

        patterns = {5: [[0, 1, 2]], 9: [[0, 1, 2], [0, 2, 3]],
                    22: [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]], 28: QUAD9_TRIANGLES}
        cells, regions = [], []
        require(topo.scale > 0, "unsupported-mesh")
        for kind, indices, connectivity in planar_blocks(grid, topo.order):
            pattern = patterns[kind]
            cells.append(connectivity[:, pattern].reshape(-1, 3))
            regions.append(np.repeat(grid.cell_data["dom"][indices], len(pattern)))
        return topo.nodes * topo.scale, np.concatenate(cells), np.concatenate(regions)
    if topo.order == 1:
        kinds = set(grid.celltypes)
        require(kinds in ({5}, {9}) and topo.scale > 0, "unsupported-mesh")
        ids = np.asarray(grid.cell_data["bnd"])
        if kinds == {9}:
            quad = grid.cell_connectivity.reshape(-1, 4)
            cells = quad[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
            return topo.nodes * topo.scale, cells, np.repeat(ids, 2)
        return topo.nodes * topo.scale, grid.cell_connectivity.reshape(-1, 3), ids
    require(topo.order == 2 and set(grid.celltypes) == {22} and topo.scale > 0, "unsupported-mesh")
    # Retain the three midside nodes and the source boundary on every child.
    tri = grid.cell_connectivity.reshape(-1, 6)
    cells = tri[:, [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]].reshape(-1, 3)
    return topo.nodes * topo.scale, cells, np.repeat(grid.cell_data["bnd"], 4)


def planar_mesh_lines(topo):
    """Keep the native edges of a mixed planar mesh, including quadratic midsides."""
    ordered_vertices = {5: [0, 1, 2], 9: [0, 1, 2, 3], 22: [0, 3, 1, 4, 2, 5], 28: [0, 4, 1, 5, 2, 6, 3, 7]}
    segments = []
    for kind, _, connectivity in planar_blocks(topo.bulk_grid(), topo.order):
        ring = connectivity[:, ordered_vertices[kind]]
        segments.append(np.stack((ring, np.roll(ring, -1, axis=1)), axis=2).reshape(-1, 2))
    return np.unique(np.sort(np.concatenate(segments), axis=1), axis=0)


def cad(model, stamp):
    geo = geometry.build_geometry(model, display=True)
    require(domain.topology(geo) == stamp and set(geo.display["boundary"]) == set(geo.numbers["boundary"]),
            "stale-topology")
    xyz, cells, faces = [], [], []
    offset = 0
    for number, (points, triangles) in geo.display["boundary"].items():
        xyz.append(points)
        cells.append(triangles + offset)
        faces.append(np.full(len(triangles), number))
        offset += len(points)
    return tuple(np.concatenate(blocks) for blocks in [xyz, cells, faces])


def outline(xyz, tri, face):
    # CAD patches have independent point IDs. Find free edges *within* each patch.
    edges = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    edges.sort(axis=1)
    if not len(edges):
        return edges
    # Sort integer columns directly. Keep singletons within each patch,
    # then emit each seam once even when both adjacent patches contributed.
    patch = np.tile(face, 3)
    order = np.lexsort((patch, edges[:, 1], edges[:, 0]))
    edges, patch = edges[order], patch[order]
    shared = (patch[1:] == patch[:-1]) & (edges[1:] == edges[:-1]).all(axis=1)
    rim = edges[~(np.r_[shared, False] | np.r_[False, shared])]
    if not len(rim):
        return rim
    return rim[np.r_[True, (rim[1:] != rim[:-1]).any(axis=1)]]


def optical_surface(blob, report, spec, info):
    """One constant W/m² value per native triangle, preserving its tally association."""
    from studio.engineering.optical import archived_trace
    trace = archived_trace(blob)
    mesh = trace.mesh
    require(digest(mesh.points.tobytes()+mesh.tetrahedra.tobytes()) == report["mesh_hash"], "stale-topology")
    require(spec.band is None or spec.band < len(trace.wavelengths_nm), "missing-optical-band")
    detector = None
    require((spec.quantity == "detector") == (spec.detector is not None), "missing-detector")
    if spec.detector is not None:
        detectors = trace.metadata["case"]["metadata"]["detectors"]
        require(spec.history is None and spec.detector < len(detectors), "missing-detector")
        detector = detectors[spec.detector]
        try:
            faces, powers, response = trace.detector_faces(detector["boundaries"], detector["response"],
                                                         detector["measurement"], detector["axis"])
        except (KeyError, ValueError) as exc:
            raise Error("invalid-optical-surface") from exc
        scores = powers * response[None, :, None]
    else:
        faces = np.unique(mesh.face_ids[mesh.neighbours < 0])
        column = ("incident", "absorbed", "escaped").index(spec.quantity)
        scores = trace.surfaces[..., column][..., faces]
    area = mesh.face_areas[faces]
    require(0 < len(area) <= 250000//3 and np.all(area > 0), "invalid-optical-surface")
    batches = scores.sum(axis=1) if spec.band is None else scores[:, spec.band]
    total = batches.sum(axis=1)
    require(len(total) > 1 and np.isfinite(batches).all(), "invalid-optical-surface")
    display_band = int(trace.metadata.get("display_ray_band", 0))
    require(0 <= display_band < len(trace.wavelengths_nm), "missing-optical-band")
    history = np.empty((0, 4))
    event_columns = False
    if spec.history is not None:
        require(spec.band in (None, display_band) and spec.history < len(trace.histories), "missing-optical-history")
        try:
            history, events = trace.ray_samples(spec.history)
        except (TypeError, IndexError, ValueError) as exc:
            raise Error("invalid-optical-history") from exc
        require(1 < len(history) <= 16384 and history.shape[1] == 4 and np.isfinite(history).all(),
                "missing-optical-history")
        if events is not None:
            history = np.concatenate((history, events), axis=1)
            event_columns = True
    info.update(optical=spec.model_dump(), opticalTotal=dict(
        area=float(area.sum()), power=float(total.mean()), error=float(total.std(ddof=1)/np.sqrt(len(total))),
        histories=len(trace.histories) if detector is None else 0, rayBand=display_band, samples=len(history)))
    if detector is not None:
        info["opticalTotal"]["detector"] = dict(label=detector["label"], measurement=detector["measurement"],
                                                  axis=detector["axis"])
    if event_columns:
        info["opticalTotal"]["rayEventSchema"] = 1
    xyz = mesh.points[mesh.faces[faces]].reshape(-1, 3)
    tri = np.arange(len(xyz)).reshape(-1, 3)
    face_density = batches.mean(axis=0)/area
    if detector is not None:
        info["opticalTotal"]["detector"]["maxAbs"] = float(np.abs(face_density).max())
    density = np.repeat(face_density, 3)
    return xyz, tri, mesh.face_labels[faces], density, history


def render_data(service: Service, request: Scene) -> bytes:
    require(request.project == service.project, "forbidden")
    if request.volume is not None:
        require(request.run and request.artifact and not (request.build or request.optical or request.cut or
                request.metric or request.mirrored or request.deformation or request.sweep_review)
                and request.worst is None, "volume-unavailable")
    multiple = request.cut and (request.cut.additional is not None or request.cut.additionalNormals is not None)
    if multiple:
        require(request.cut.level is None and not request.metric, "invalid-plane")
        planes = section_planes(request.cut.normal, request.cut.position, request.cut.additional,
                                request.cut.additionalNormals)
    levels = None
    if request.cut and request.cut.additionalLevels is not None:
        require(not (multiple or request.metric or request.cut.contours), "invalid-isosurface")
        levels = isosurface_levels(request.cut.level, request.cut.additionalLevels)
    if request.difference:
        require(request.evaluation and not (request.optical or request.deformation or request.mirrored or
                request.planar_flux or request.planar_velocity or request.sweep_review), "invalid-projection")
    if request.temporal:
        require(request.evaluation and request.run and request.artifact and request.frame is not None and
                not (request.difference or request.optical or request.deformation or request.mirrored or
                     request.planar_flux or request.planar_velocity or request.sweep_review or request.build or
                     request.worst is not None or request.metric), "invalid-projection")
    if request.mirrored:
        require(request.run and request.artifact and not request.build and not request.optical and
                request.worst is None and not request.metric and not request.deformation and not request.cut,
                "invalid-projection")
    if request.optical:
        require(request.run and request.artifact and not request.build and not request.sweep_review and
                request.worst is None and request.frame is None and not request.evaluation and
                not request.metric and not request.cut and not request.deformation, "invalid-optical-projection")
    if request.evaluation:
        require(request.run and request.artifact and not request.build and not request.metric
                and request.worst is None, "invalid-projection")
    if request.frame is not None:
        require(request.run and not request.build, "unexpected-frame")
    if request.qualityBins is not None:
        low, high = request.qualityBins
        require(request.metric in QUALITY_MODES and 0 <= low <= high <= 12, "invalid-quality-range")

    require(not (request.cut and request.deformation), "invalid-deformation")
    projected = request.cut or request.metric or request.deformation
    section_vector = None
    require(not projected or (request.run and not request.build and request.worst is None
                               and not (request.metric and request.cut and request.metric not in QUALITY_MODES)), "invalid-projection")
    with service.tx(False) as db:
        _, state = load(db, request.revision)
        if request.sweep_review:
            from studio.engineering.sweeps import review
            require(request.build and not request.run and not request.artifact and not projected
                    and request.worst is None, "invalid-projection")
            case, packet = review(db, request.sweep_review)
            build = case["build"]
            require(build["revision"] == request.revision and build["build"] == request.build, "stale-case-geometry")
            return packet
        if request.build:
            require(not request.run and not request.artifact, "malformed")
            return service.cad.lookup(request.build, request.revision, binary=True)
    scope = state.get("science")
    job = None
    if request.run:
        address = dict(version=1, project=request.project, run=request.run)
        job = service.execute(dict(address, op="run"))
        require(job["revision"] == request.revision and job["intent"]["input_hash"] == digest(state),
                "stale-topology")
        if job["intent"].get("sweep"):
            require(scope and job["intent"]["topology"] == scope["inventory"], "stale-topology")
            require(job["status"] == "completed", "unavailable")
            scope = job["result"]["sweep"]["geometry"]
            require(scope["inventory"] == digest(scope["entities"]), "stale-topology")
    if scope:
        require(request.run and request.artifact, "missing-run")
        planar = "edge" not in scope["entities"]
        edges = scope["entities"]["domain" if planar else "boundary"]
        info = dict(project=request.project, revision=request.revision, topology=scope["inventory"],
                    component=scope["source"]["component"], build=scope["source"]["build"],
                    domains=len(scope["entities"]["domain"]), boundaries=len(edges), terminals=[])
        if planar:
            info.update(surface="domain", boundaries=len(scope["entities"]["boundary"]))
        owners = {str(i["number"]): i["owners"][0] if len(i["owners"]) == 1 else None for i in edges}
        signatures = {str(i["number"]): digest(i["signature"]) for i in edges}
    else:
        require(not state.get("capability") and request.worst is None, "unsupported-capability")
        model = domain.model_at(state)
        geo, _ = domain.geometry_at(domain.inputs(model)["wbb"]["si"])
        info = domain.faces(model, state["ids"], request.project, request.revision)
        owners = {str(i): state["ids"].get(geo.signature("boundary", i)[7]) for i in geo.numbers["boundary"]}
        signatures = {str(i): digest(geo.signature("boundary", i)) for i in geo.numbers["boundary"]}
    require(not projected or scope, "unsupported-projection")
    temp = source = lines = mesh_section = deformation_field = None
    history = None
    volume_arrays = ()
    if request.optical:
        require(scope and job["status"] == "completed" and job["result"].get("optical") and
                job["intent"]["topology"] == info["topology"] and
                job["result"]["artifact"] == request.artifact, "invalid-optical-projection")
        blob = service.artifact(dict(address, artifact=request.artifact))
        xyz, tri, face, temp, history = optical_surface(blob, job["result"]["optical"], request.optical, info)
        # Mesh edges connect only vertices within a triangle.
        lines = np.concatenate((tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]))
    elif job:
        require(job["intent"].get("sweep") or job["intent"]["topology"] == info["topology"], "stale-topology")
        blob = None if request.difference or request.temporal else service.artifact(dict(address, artifact=request.artifact))
        if job["intent"]["op"] == "solve":
            from studio.engineering.fields import frame_result, shape_field
            frame = frame_result(job["result"], request.frame)
            source = frame["source"]
            if not (request.difference or request.temporal) and source["quantity"].get("configuration") != "moving":
                deformation_field = shape_field(frame)
                if deformation_field:
                    info["deformationField"] = deformation_field["name"]
            require(source["artifact"] == request.artifact and source["run"] == request.run
                    and source["attempt"] == job["attempt"], "artifact-mismatch")
            if request.difference:
                from studio.engineering import analyses

                spec = DifferenceAnalysis(kind="field-difference", reference=request.difference,
                    source=AnalysisField(run=request.run, revision=request.revision, artifact=request.artifact,
                                         mesh=source["mesh_hash"], frame=request.frame, **request.evaluation.model_dump()))
                with service.tx(False) as db:
                    primary, reference = analyses.inputs(db, spec, request.project)
                topo, temp, report = analyses.difference(spec, request.project, primary, reference)
                source = dict(report["source"], field_hash=report["difference_hash"],
                              difference=request.difference.model_dump(exclude_none=True))
            elif request.temporal:
                from studio.engineering import analyses, temporal_field

                spec = TemporalFieldAnalysis(kind="temporal-field", window=request.temporal,
                    source=AnalysisField(run=request.run, revision=request.revision, artifact=request.artifact,
                                         mesh=source["mesh_hash"], frame=request.frame, **request.evaluation.model_dump()))
                with service.tx(False) as db:
                    primary, _ = analyses.inputs(db, spec, request.project)
                topo, temp, report = temporal_field.evaluate(spec, *primary)
                source = report["source"]
            elif request.evaluation or request.frame is not None:
                from studio.engineering.fields import projection
                selected = request.evaluation
                if not selected:
                    record = frame["fields"][0]
                    vector = record["name"] in ("mode_shape", "beam_mode", "shell_mode", "beam_displacement_phasor",
                                                "shell_displacement_phasor", "beam_displacement", "shell_displacement", "az_phasor",
                                                "acoustic_phasor", "displacement_phasor", "displacement")
                    selected = Evaluation(field=record["name"], checksum=record["hash"],
                                          name="Magnitude" if vector else record["name"], derived=vector)
                cmd = NodalStatistics(**address, frame=request.frame, op="nodal-statistics", revision=request.revision,
                                      artifact=request.artifact, mesh=source["mesh_hash"],
                                      field=selected.field, checksum=selected.checksum)
                topo, temp, evaluated = projection(cmd, job["result"], blob, selected)
                if request.evaluation:
                    source = evaluated
                else:
                    require(evaluated["field_hash"] == source["field_hash"], "field-mismatch")
                    info["plotEvaluation"] = selected.model_dump()
            else:
                topo, temp = solution(blob, source)
                # Link a default stationary scalar only to its own sealed field.
                field = source["quantity"]["field"]
                primary = "temperature" if field == "T" else field
                for record in frame.get("fields", ()):
                    if (not record["components"] and record["name"] == primary
                            and record["unit"] == source["quantity"]["unit"]
                            and record["hash"] == source["field_hash"] and record["mesh"] == source["mesh_hash"]):
                        info["plotEvaluation"] = dict(field=record["name"], checksum=record["hash"],
                                                      name=record["name"], derived=False)
                        break
        else:
            require(not request.evaluation and not request.difference and request.frame is None, "missing-solution")
            topo = Topology(io.BytesIO(blob))
            if job["result"].get("asset", {}).get("frame"):
                info["meshFrame"] = job["result"]["asset"]["frame"]
            if job["intent"].get("foam_mesh_only"):
                require(request.metric != "quality", "unsupported-mesh")
                info["nativeMesh"] = "OpenFOAM"
        info["elementOrder"] = topo.order
        shell = scope and topo.sdim == 2 and domain.model_at(state).component.get("sdim") == "2Dsurf"
        if shell:
            require(not (request.cut or request.metric or request.mirrored or request.volume), "invalid-shell-projection")
            shell_kind = geometry.shell_surface_kind(domain.model_at(state).component.child("geometry"))
            info["curvedShell" if shell_kind == "geom.shellCylinder" else "flatShell"] = True
        if topo.sdim == 1:
            info["elementFamily"] = "line2"
        if topo.sdim == 2:
            types = {t for blocks in topo.bulk.values() for t, _ in blocks}
            if types == {3}:
                info["elementFamily"] = "quad4"
            elif shell and types == {2}:
                info["elementFamily"] = "tri3"
            elif types == {10}:
                info["elementFamily"] = "quad9"
            elif types in ({2, 3}, {9, 10}):
                info["elementFamily"] = "triQuad4" if topo.order == 1 else "triQuad9"
        elif topo.order == 1 and {t for blocks in topo.bulk.values() for t, _ in blocks} == {5}:
            info["elementFamily"] = "hex8"
        vector = None
        fluid_domain = None
        if source and topo.sdim == 3:
            selection = source["quantity"]["selection"]
            fluid_domain = (int(selection.split()[1]) if selection.startswith("domain ") and
                            request.evaluation and request.evaluation.field in FLUID_FIELDS else None)
            if volume_plot_supported(topo, source, fluid_domain):
                info["volumeAvailable"] = True
            if request.volume is None and not multiple and fixed_snapshot(source) and (selection == "all domains" or fluid_domain is not None):
                name = request.evaluation.field if request.evaluation else source["quantity"]["field"]
                if request.planar_velocity and velocity_background(name, 3):
                    from studio.engineering.fields import planar_velocity
                    vector = planar_velocity(frame, info["component"], 3, fluid_domain=fluid_domain)
                elif request.planar_flux and request.evaluation:
                    vector = planar_flux(frame, info["component"], name, 3)
                if vector:
                    key = "sectionVelocity" if vector["name"] == "velocity" else "sectionFlux"
                    info[key] = dict(checksum=vector["hash"], axis=int(np.argmin(np.ptp(topo.nodes, axis=0))))
            info["volumeRange"] = [float(temp.min()), float(temp.max())]
        if request.volume is not None:
            require(info.get("volumeAvailable"), "volume-unavailable")
            info["volumeGrid"], *volume_arrays = sample_volume(topo, temp, request.volume, fluid_domain)
        if multiple:
            require(source and topo.sdim == 3 and fixed_snapshot(source), "invalid-plane")
        if levels:
            require(source and topo.sdim == 3 and fixed_snapshot(source), "invalid-isosurface")
        if request.cut and not source:
            require(request.cut.level is None and not request.cut.contours and not request.cut.outline and topo.sdim == 3,
                    "invalid-mesh-section")
            mesh_section = request.cut
        if request.worst is None:
            if topo.sdim == 1:
                require(not (request.cut or request.metric or request.mirrored) and topo.order == 1
                        and (not source or source["quantity"]["selection"] == "all domains"), "invalid-beam-projection")
                grid = topo.bulk_grid()
                require(set(grid.celltypes) == {3}, "unsupported-mesh")
                xyz = topo.nodes * topo.scale
                lines = grid.cell_connectivity.reshape(-1, 2)
                tri, face = np.empty((0, 3), dtype=int), np.empty(0, dtype=int)
            else:
                xyz, tri, face = surface(topo)
            region = None
            if request.deformation:
                from studio.engineering.fields import deformed_surface

                require(deformation_field and source["quantity"]["selection"] == "all domains",
                        "deformation-unavailable")
                settings = request.deformation
                cmd = NodalStatistics(**address, frame=request.frame, op="nodal-statistics",
                                      revision=request.revision, artifact=request.artifact,
                                      mesh=source["mesh_hash"], field=deformation_field["name"],
                                      checksum=deformation_field["hash"])
                original = xyz
                xyz, factor = deformed_surface(cmd, job["result"], blob, xyz,
                                               settings.scale, settings.phase_deg)
                info["deformation"] = settings.model_dump()
                info["deformationFactor"] = factor
                if settings.outline and factor:
                    wire = lines if topo.sdim == 1 else outline(original, tri, face)
                    ids, inverse = np.unique(wire.ravel(), return_inverse=True)
                    context = inverse.reshape(-1, 2) + len(xyz)
                    info["referenceLines"] = len(context)
                    if shell:
                        lines = np.vstack((planar_mesh_lines(topo), context))
                        info["nativeShellEdges"] = True
                    else:
                        lines = np.vstack((wire, context))
                    xyz = np.vstack((xyz, original[ids]))
                    temp = np.concatenate((temp, np.full(len(ids), temp.min())))
            if source and source["quantity"]["selection"] != "all domains":
                selection = source["quantity"]["selection"]
                require(selection in {"domain "+str(i) for i in topo.bulk}, "field-mismatch")
                region = int(selection.split()[1])
                if topo.sdim == 2:
                    keep = face == region
                else:
                    field = request.evaluation.field if request.evaluation else source["quantity"]["field"]
                    require(scope and field in (*FLUID_FIELDS, *ELECTRODE_CURRENTS, "phil", "phis"),
                            "field-mismatch")
                    faces = [b["number"] for b in scope["entities"]["boundary"] if region in b["up"]]
                    keep = np.isin(face, faces)
                    face = np.full(len(face), region)
                    entity = next(d for d in scope["entities"]["domain"] if d["number"] == region)
                    owners = {str(region): entity["owners"][0] if len(entity["owners"]) == 1 else None}
                    signatures = {str(region): digest(entity["signature"])}
                    info["surface"] = "domain"
                    if field in FLUID_FIELDS:
                        info["fluidDomain"] = region
                    else:
                        info["domain3D"] = region
                    values = temp[np.unique(np.concatenate([cells.ravel() for _, cells in topo.bulk[region]]))]
                    info["volumeRange"] = [float(values.min()), float(values.max())]
                require(keep.any(), "field-mismatch")
                if request.cut:
                    tri, face = tri[keep], face[keep]
                else:
                    nodes, inverse = np.unique(tri[keep].ravel(), return_inverse=True)
                    xyz, tri, face, temp = xyz[nodes], inverse.reshape(-1, 3), face[keep], temp[nodes]
            if request.cut and mesh_section is None:
                require(topo.sdim == 3, "volume-required")
                require(source, "missing-solution")
                c = request.cut
                require(c.level is None or not c.contours, "invalid-isosurface")
                skeleton = outline(xyz, tri, face) if c.outline else None
                vectors = None
                if vector and c.level is None:
                    from studio.engineering.fields import vector_overlay
                    query = NodalStatistics(**address, op="nodal-statistics", revision=request.revision,
                                            artifact=request.artifact, mesh=source["mesh_hash"],
                                            field=vector["name"], checksum=vector["hash"], frame=request.frame)
                    vectors = vector_overlay(query, job["result"], blob, topo.nodes * topo.scale)
                if multiple:
                    xyz, tri, face, temp, info["sections"] = scalar_sections(topo, temp, planes, region)
                    info["section"] = {key: value for key, value in info["sections"][0].items()
                                       if key not in ("triangles", "position")}
                elif levels:
                    xyz, tri, face, temp, info["isosurfaces"] = isosurfaces(topo, temp, c.normal, c.position, levels, region)
                    info["section"] = {key: value for key, value in info["isosurfaces"][0].items() if key != "triangles"}
                else:
                    xyz, tri, face, temp, info["section"], *overlay = cut(
                        topo, temp, c.normal, c.position, level=c.level, vectors=vectors, domain=region)
                    if overlay:
                        section_vector = overlay[0]
                        info["fluxHash" if "sectionFlux" in info else "velocityHash"] = vector["hash"]
                info["cut"] = c.model_dump(exclude_none=True)
                owners = {str(int(i)): None for i in np.unique(face)}
                signatures = {k: digest([source["mesh_hash"], k, info["cut"]]) for k in owners}
                lines = np.empty((0,2), dtype=int)
                if c.contours:
                    extra, samples = isolines(xyz, temp, tri, c.contours)
                    lines = np.arange(len(xyz), len(xyz)+len(extra)).reshape(-1,2)
                    xyz, temp = np.vstack((xyz, extra)), np.concatenate((temp, samples))
                if skeleton is not None:
                    ids, inverse = np.unique(skeleton.ravel(), return_inverse=True)
                    lines = np.vstack((lines, inverse.reshape(-1,2)+len(xyz)))
                    xyz = np.vstack((xyz,topo.nodes[ids]*topo.scale))
                    # Unused points on the wire actor never enter the scalar surface.
                    temp = np.concatenate((temp,np.full(len(ids),temp.min())))

            elif request.metric or (scope and not source and topo.sdim > 1 and not shell and info.get("elementFamily") != "hex8"):
                require(not source, "mesh-only")
                require(info.get("elementFamily") != "hex8", "unsupported-mesh")
                field, info["metrics"] = metrics(topo, tri, face, request.metric, request.qualityBins, mesh_section)
                if request.qualityBins is not None or mesh_section:
                    xyz, face, field = field
                    if request.qualityBins is not None:
                        info["qualityBins"] = request.qualityBins
                    if mesh_section:
                        info["cut"] = mesh_section.model_dump(exclude_none=True)
                    tri = np.arange(len(xyz)).reshape(-1, 3)
                    owners = {str(int(i)): None for i in np.unique(face)}
                    signatures = {k: digest([request.artifact, k, request.metric, request.qualityBins, info.get("cut")]) for k in owners}
                    info["terminals"] = []
                if field is not None:
                    info["metric"] = request.metric
                    xyz = xyz[tri.ravel()]
                    tri = np.arange(len(xyz)).reshape(-1,3)
                    temp = np.repeat(field,3)
                    lines = np.empty((0,2), dtype=int)
        else:
            require(topo.sdim > 1 and scope and not source and 0 <= request.worst < len(job["result"]["worst"]), "invalid-cell")
            cell = job["result"]["worst"][request.worst]
            # Local corner hull for inspection only. No CAD picking or BC assignment.
            if info.get("elementFamily") == "hex8":
                from studio.core.elmer_mesh import FACES

                ring = np.asarray(FACES[808][4])
                xyz = topo.nodes[cell["nodes"]] * topo.scale
                tri = ring[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
            else:
                quad = topo.sdim == 2 and len(cell["nodes"]) in (4, 9)
                xyz = topo.nodes[cell["nodes"][:3 if topo.sdim == 2 and not quad else 4]] * topo.scale
                tri = np.array([[0, 1, 2], [0, 2, 3]]) if quad else np.array([[0, 1, 2]]) if topo.sdim == 2 else np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
            face = np.arange(1, len(tri)+1)
            owners = {str(i): None for i in range(1, len(tri)+1)}
            signatures = {str(i): digest([cell, i]) for i in range(1, len(tri)+1)}
    else:
        require(request.artifact is None, "malformed")
        xyz, tri, face = cad(model, info["topology"])
    require(len(xyz) <= 250000 and len(tri) <= 250000 and np.isfinite(xyz).all()
            and (0 <= tri.min() <= tri.max() < len(xyz) if len(tri)
                 else info.get("elementFamily") == "line2" and len(lines) > 0
                      and 0 <= lines.min() <= lines.max() < len(xyz))
            and set(map(str, face)) <= signatures.keys()
            and all(t["ref"]["number"] in face for t in info["terminals"]), "invalid-scene")
    if lines is None and (info.get("curvedShell") or info.get("flatShell")) and request.worst is None:
        lines = planar_mesh_lines(topo)
        info["nativeShellEdges"] = True
    if lines is None:
        native_edges = (info.get("elementFamily") in ("triQuad4", "triQuad9") and request.worst is None
                        and (not source or source["quantity"]["selection"] == "all domains"))
        if native_edges:
            lines = planar_mesh_lines(topo)
            info["nativePlanarEdges"] = True
        elif (info.get("elementFamily") == "hex8" and not request.cut and not request.metric
              and request.worst is None and (not source or source["quantity"]["selection"] == "all domains")):
            ring = topo.boundary_grid().cell_connectivity.reshape(-1, 4)
            pairs = np.stack((ring, np.roll(ring, -1, axis=1)), axis=2).reshape(-1, 2)
            lines = np.unique(np.sort(pairs, axis=1), axis=0)
            info["nativeHexEdges"] = True
        else:
            lines = outline(xyz, tri, face)
    # Reflect only scalars invariant across the axis. A radial velocity
    # component cannot be copied onto the opposite half of the section.
    evaluation = request.evaluation
    even = (evaluation.field in {"electric_energy", "ohmic_loss", "local_temperature_rate", "material_temperature_rate",
                               "advective_rate", "heat_advection", "temperature", "concentration", "pressure",
                               "total_pressure", "dynamic_pressure", "vorticity_theta", "rotation_q",
                               "velocity_divergence", "strain_rate"}
            or evaluation.field in ("stress", "small_strain", "green_strain") and evaluation.name != "Radial–axial shear"
            or evaluation.field in ("velocity", "displacement", *PLANAR_FLUX) and evaluation.name in ("Magnitude", "y")) if evaluation else (
        source and source["quantity"]["field"] in {"T", "flux_density", "phil", "u", "pressure", "concentration",
                                                   "potential", "terminal_potential", "displacement_norm"})
    if (source and scope and info.get("surface") == "domain" and even and not (request.difference or request.temporal)
            and fixed_snapshot(source)
            and domain.model_at(state).component.get("sdim") == "2Daxi"):
        require(xyz[:, 0].min() >= -32*np.spacing(np.abs(xyz).max()), "negative-radius")
        info["meridian"] = True
        size = 32 * len(xyz) + 16 * len(tri) + 8 * len(lines)
        info["mirrorAvailable"] = max(len(xyz), len(tri)) <= 125000 and size <= 8 << 20
    if request.mirrored:
        require(info.get("mirrorAvailable"), "invalid-projection")
        info["mirrored"] = True
        count = len(xyz)
        xyz = np.vstack((xyz, xyz * [-1., 1., 1.]))
        tri = np.vstack((tri, tri[:, ::-1] + count))
        lines = np.vstack((lines, lines + count))
        face = np.tile(face, 2)
        temp = np.tile(temp, 2)
    velocity = None
    if section_vector is not None:
        if 56*len(xyz) + 16*len(tri) + 8*len(lines) <= 16 << 20:
            velocity = np.pad(section_vector, ((0, len(xyz)-len(section_vector)), (0, 0)))
        else:
            del info["fluxHash" if "sectionFlux" in info else "velocityHash"]
    flux = request.planar_flux and evaluation and evaluation.field in PLANAR_FLUX
    if ((flux or request.planar_velocity and source and velocity_background(
            evaluation.field if evaluation else source["quantity"]["field"], 2))
            and source and info.get("surface") == "domain"
            and fixed_snapshot(source)
            and not request.mirrored and not projected and source["quantity"]["selection"] == "all domains"):
        from studio.engineering.fields import planar_velocity, vector_overlay
        vector = (planar_flux(frame, info["component"], evaluation.field) if flux
                  else planar_velocity(frame, info["component"]))
        # Preserve the scalar view if the optional vector array cannot fit.
        if vector and 48*len(xyz) + 16*len(tri) + 8*len(lines) <= 16 << 20:
            query = NodalStatistics(**address, op="nodal-statistics", revision=request.revision,
                                    artifact=request.artifact, mesh=source["mesh_hash"],
                                    field=vector["name"], checksum=vector["hash"], frame=request.frame)
            velocity = vector_overlay(query, job["result"], blob, xyz)
            if velocity is not None:
                info["fluxHash" if flux else "velocityHash"] = vector["hash"]
    arrays = [xyz.astype("<f8")]
    if temp is not None:
        arrays.append(temp.astype("<f8"))
    if velocity is not None:
        arrays.append(velocity.astype("<f8"))
    if history is not None:
        arrays.append(history.astype("<f8"))
    arrays.extend(a.astype("<i4") for a in [tri, face, lines])
    arrays.extend(volume_arrays)
    payload = b"".join(a.tobytes() for a in arrays)
    require(len(payload) <= 16 << 20, "scene-limit")
    manifest = dict(**info, version=1, run=request.run, artifact=request.artifact, source=source,
                    points=len(xyz), triangles=len(face), lines=len(lines), owners=owners, signatures=signatures,
                    world="m", representation=(("Detector triangles" if request.optical.detector is not None else
                                               "Exterior optical triangles") if request.optical else
                                                  ("Native quality section" if request.metric else "Mesh section") if mesh_section else
                                                  (("Linearized hex8 isosurface" if info.get("elementFamily") == "hex8" else
                                                    "tet4 isosurface" if info.get("elementOrder") == 1 else "Linearized tet10 isosurface")
                                                   + ("s" if levels else ""))
                                                  if request.cut and request.cut.level is not None else
                                                  "Scalar volume grid" if request.volume is not None else
                                                  ("Sections" if request.cut.additionalNormals else "Parallel sections") if multiple else
                                                  ("Linearized hex8 cut" if info.get("elementFamily") == "hex8" else
                                                   "tet4 cut" if info.get("elementOrder") == 1 else "Linearized tet10 cut") if request.cut else
                                                  "Cell data" if request.metric else "Cell corner hull" if request.worst is not None else
                                                  "Native two-node beam elements" if info.get("elementFamily") == "line2" else
                                                  "Curved shell · quadrilateral mesh" if info.get("curvedShell") else
                                                  ("Planar shell · triangular mesh" if info.get("elementFamily") == "tri3"
                                                   else "Planar shell · quadrilateral mesh") if info.get("flatShell") else
                                                  "quad9 × 8" if info.get("elementFamily") == "quad9" else
                                                  "quad4 × 2" if info.get("elementFamily") == "quad4" else
                                                  "Hex8 · quadrilateral boundary" if info.get("elementFamily") == "hex8" else
                                                  "Triangle 3 and Quadrilateral 4" if info.get("elementFamily") == "triQuad4" else
                                                  "Triangle 6 and Quadrilateral 9" if info.get("elementFamily") == "triQuad9" else
                                                  "tri3" if info.get("elementOrder") == 1 else "tri6 × 4" if request.run else "CAD tessellation"),
                    hash=digest(payload))
    header = encode(manifest).encode()
    require(len(header) <= 32768, "scene-limit")
    return struct.pack("<I", len(header)) + header + payload
