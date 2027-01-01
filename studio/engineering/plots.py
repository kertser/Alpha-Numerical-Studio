"""Append-only display revisions, independent of numerical model revisions."""
import math

import numpy as np

from . import fields, jobs
from .contracts import (NodalStatistics, PlotAddress, PlotAnnotation, PlotHistory, decode, digest, encode, require,
                        isosurface_levels, section_planes)
from .storage import event


def validate(display):
    require(not (display.volume and (display.plane or display.deformation or display.divisions or
                                     display.contourLevels or display.flow)),
            "volume-unavailable")
    if levels := display.contourLevels:
        require(not display.divisions and
                (not display.plane or (display.plane.level is None and not display.plane.contours)),
                "invalid-contour-levels")
        try:
            numeric = [float(level) for level in levels]
        except OverflowError:
            require(False, "invalid-contour-levels")
        require(len(set(numeric)) == len(levels) and all(map(math.isfinite, numeric)), "invalid-contour-levels")
    require(not (display.plane and display.deformation), "invalid-deformation")
    require(not (display.plane and (display.divisions or (display.flow and display.plane.level is not None))), "invalid-plane")
    require(not (display.deformation and display.flow), "invalid-deformation")
    require(not (display.annotation and (display.plane or display.volume or display.deformation)), "invalid-plot-annotation")
    if display.title is not None:
        require(display.title.strip() and display.title.isprintable(), "invalid-plot-title")
    if display.volume and (crop := display.volume.crop):
        require(all(crop[axis] < crop[axis+1] for axis in (0, 2, 4)), "invalid-volume-crop")
    if camera := display.camera:
        view = np.subtract(camera.target, camera.position)
        up = np.asarray(camera.up)
        require(np.linalg.norm(view) > 0 and np.linalg.norm(up) > 0 and
                np.linalg.norm(np.cross(view, up)) > 1e-10 * np.linalg.norm(view) * np.linalg.norm(up),
                "invalid-plot-camera")
    try:
        if display.plane:
            if display.plane.additional is not None or display.plane.additionalNormals is not None:
                require(display.plane.level is None and display.flow is None, "invalid-plane")
                section_planes(display.plane.normal, display.plane.position, display.plane.additional,
                               display.plane.additionalNormals)
            if display.plane.level is not None or display.plane.additionalLevels:
                require(not display.plane.contours, "invalid-isosurface")
                isosurface_levels(display.plane.level, display.plane.additionalLevels)
            length = math.sqrt(sum(float(x) ** 2 for x in display.plane.normal))
            require(math.isfinite(length) and length > 1e-12, "invalid-plane")
        limits = display.limits
        if isinstance(limits, list):
            low, high = limits
            require(float(low) < float(high) and math.isfinite(float(high) - float(low)), "invalid-range")
            if display.palette == "Blue–red":
                require(display.center is not None and low < display.center < high, "invalid-center")
        if display.center is not None:
            require(math.isfinite(display.center), "invalid-center")
    except OverflowError:
        require(False, "invalid-range")


def verified_plot(db, cmd):
    row = jobs.get(db, cmd.run)
    require(row["status"] == "completed" and row["op"] == "solve" and jobs.valid(row), "unavailable")
    blob = row["artifact"]
    require(row["rev"] == cmd.revision and digest(blob) == cmd.artifact, "artifact-mismatch")
    result = jobs.display_result(row)
    topo, values, source = fields.projection(cmd, result, blob, cmd)
    return blob, result, topo, values, source


def verified_annotation(annotation, topo, values, source):
    require(fields.fixed_snapshot(source) and source["quantity"]["selection"] == "all domains", "invalid-plot-annotation")
    index = int(values.argmin() if annotation.end == "minimum" else values.argmax())
    require(annotation.node == index and (annotation.label is None or annotation.label.strip() and annotation.label.isprintable()),
            "invalid-plot-annotation")
    return dict(annotation.model_dump(exclude_none=True), value=float(values[index]),
                xyz_m=(topo.nodes[index] * topo.scale).tolist())


def exists(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='plot_versions'").fetchone() is not None


def saved_definition(db, project, plot, version):
    require(exists(db), "plot-unavailable")
    row = db.execute("SELECT address, display FROM plot_versions WHERE plot=? AND version=?", (plot, version)).fetchone()
    require(row is not None, "plot-unavailable")
    address = decode(row["address"])
    require(digest(address) == plot and address["project"] == project, "plot-unavailable")
    return address, decode(row["display"])


def plot_summary(plot, version, address, display):
    plane = display.get("plane") or {}
    representation = ("Volume rendering" if display.get("volume") else
                      "Isosurfaces" if plane.get("additionalLevels") else
                      "Isosurface" if plane.get("level") is not None else
                      ("Sections" if plane.get("additionalNormals") else "Parallel sections") if plane.get("additional") else
                      "Section" if plane else "Deformed surface" if display.get("deformation") else "Surface")
    return dict(plot=plot, version=version, title=display.get("title"), run=address["run"],
                revision=address["revision"], field=address["field"], name=address["name"], representation=representation)


def project_plots(db, cmd):
    if cmd.entry is not None:
        plot, version = cmd.entry.plot, cmd.entry.version
        address, display = saved_definition(db, cmd.project, plot, version)
        _, _, topo, values, source = verified_plot(db, PlotAddress(**address))
        reply = dict(plot=plot, version=version, source=source, display=display)
        if annotation := display.get("annotation"):
            reply["annotation"] = verified_annotation(PlotAnnotation.model_validate(annotation), topo, values, source)
        return reply
    if not exists(db):
        return dict(plots=[])
    page_size = 24
    rows = db.execute("""SELECT rowid, plot, version, address, display FROM plot_versions
        WHERE rowid < ? ORDER BY rowid DESC LIMIT ?""", (cmd.before or 2**53, page_size + 1)).fetchall()
    entries = []
    for row in rows[:page_size]:
        address, display = decode(row["address"]), decode(row["display"])
        entries.append(plot_summary(row["plot"], row["version"], address, display))
    return dict(plots=entries, before=rows[page_size-1]["rowid"] if len(rows) > page_size else None)


def execute(db, cmd):
    address = cmd.model_dump(include=set(PlotAddress.model_fields), exclude_none=True)
    plot = digest(address)
    db.execute("""CREATE TABLE IF NOT EXISTS plot_versions(
        plot TEXT, version INTEGER, address TEXT, display TEXT, PRIMARY KEY(plot, version))""")
    if isinstance(cmd, PlotHistory):
        rows = db.execute("""SELECT version, display FROM plot_versions
            WHERE plot=? AND version<? ORDER BY version DESC LIMIT 32""", (plot, cmd.before or 2**53))
        return dict(plot=plot, revisions=[dict(version=v, display=decode(body)) for v, body in rows])

    validate(cmd.display)
    current = db.execute("SELECT MAX(version) FROM plot_versions WHERE plot=?", (plot,)).fetchone()[0] or 0
    require(current == cmd.previous, "stale-plot", current=current)
    blob, result, topo, values, source = verified_plot(db, cmd)
    if cmd.display.annotation:
        verified_annotation(cmd.display.annotation, topo, values, source)
    frame = fields.frame_result(result, cmd.frame)
    record = next(item for item in frame["fields"] if item["name"] == cmd.field)
    fluid = record["regions"][0] if fields.is_fluid_field(record) else None
    if cmd.display.volume:
        require(fields.volume_plot_supported(topo, source, fluid), "volume-unavailable")
        if crop := cmd.display.volume.crop:
            xyz = topo.nodes
            if fluid is not None:
                nodes = np.unique(np.concatenate([cells.ravel() for _, cells in topo.bulk[fluid]]))
                xyz = xyz[nodes]
            xyz = xyz * topo.scale
            require(np.all(np.maximum(xyz.min(axis=0), crop[::2]) < np.minimum(xyz.max(axis=0), crop[1::2])),
                    "invalid-volume-crop")
    if cmd.display.plane and cmd.display.plane.additional:
        require(topo.sdim == 3 and fields.fixed_snapshot(source) and
                (fluid is not None or source["quantity"]["selection"] == "all domains"), "invalid-plane")
    if cmd.display.plane and cmd.display.plane.level is not None:
        additional = cmd.display.plane.additionalLevels
        levels = isosurface_levels(cmd.display.plane.level, additional)
        scoped = (values[np.unique(np.concatenate([cells.ravel() for _, cells in topo.bulk[fluid]]))]
                  if fluid is not None else values)
        require(topo.sdim == 3 and (fluid is not None or source["quantity"]["selection"] == "all domains") and
                (not additional or fields.fixed_snapshot(source)) and
                scoped.min() < min(levels) <= max(levels) < scoped.max(), "invalid-isosurface")
    if cmd.display.divisions or cmd.display.flow or cmd.display.contourLevels:
        section = cmd.display.plane
        dimension = record["dimension"]
        require((dimension == 2 and not section) or
                (dimension == 3 and section and section.level is None and not cmd.display.divisions),
                "invalid-projection")
        if flow := cmd.display.flow:
            vector = (fields.planar_velocity(frame, record["component"], dimension, fluid_domain=fluid)
                      if fields.velocity_background(cmd.field, dimension) else
                      fields.planar_flux(frame, record["component"], cmd.field, dimension))
            require(vector and flow.checksum == vector["hash"]
                    and fields.fixed_snapshot(source)
                    and (fluid is not None or source["quantity"]["selection"] == "all domains"), "field-mismatch")
            query = NodalStatistics(**cmd.model_dump(include=set(NodalStatistics.model_fields)
                                                    - {"op", "field", "checksum"}),
                                    op="nodal-statistics", field=vector["name"], checksum=flow.checksum)
            require(fields.vector_overlay(query, result, blob, topo.nodes * topo.scale) is not None,
                    "invalid-projection")
    if deformation := cmd.display.deformation:
        frame = fields.frame_result(result, cmd.frame)
        vector = fields.shape_field(frame)
        require(vector and source["quantity"]["selection"] == "all domains", "deformation-unavailable")
        query = NodalStatistics(**cmd.model_dump(include=set(NodalStatistics.model_fields)
                                                - {"op", "field", "checksum"}),
                                op="nodal-statistics", field=vector["name"], checksum=vector["hash"])
        fields.deformed_surface(query, result, blob, topo.nodes * topo.scale,
                                deformation.scale, deformation.phase_deg)
    version = current + 1
    display = cmd.display.model_dump(exclude_none=True)
    db.execute("INSERT INTO plot_versions VALUES(?,?,?,?)", (plot, version, encode(address), encode(display)))
    event(db, "plot-saved", "owner", plot=plot, version=version, run=cmd.run)
    return dict(plot=plot, version=version, display=display)
