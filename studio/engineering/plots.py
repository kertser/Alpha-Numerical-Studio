"""Append-only display revisions, independent of numerical model revisions."""
import math

import numpy as np

from . import fields, jobs
from .contracts import NodalStatistics, PlotAddress, PlotHistory, decode, digest, encode, require
from .storage import event


def validate(display):
    require(not (display.plane and display.deformation), "invalid-deformation")
    require(not (display.plane and (display.divisions or (display.flow and display.plane.level is not None))), "invalid-plane")
    require(not (display.deformation and display.flow), "invalid-deformation")
    try:
        if display.plane:
            if display.plane.level is not None:
                require(not display.plane.contours and math.isfinite(display.plane.level), "invalid-isosurface")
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
    row = jobs.get(db, cmd.run)
    require(row["status"] == "completed" and row["op"] == "solve" and jobs.valid(row), "unavailable")
    require(row["rev"] == cmd.revision and digest(row["artifact"]) == cmd.artifact, "artifact-mismatch")
    result = jobs.display_result(row)
    topo, values, source = fields.projection(cmd, result, row["artifact"], cmd)
    frame = fields.frame_result(result, cmd.frame)
    record = next(item for item in frame["fields"] if item["name"] == cmd.field)
    fluid = record["regions"][0] if fields.is_fluid_field(record) else None
    if cmd.display.plane and cmd.display.plane.level is not None:
        scoped = (values[np.unique(np.concatenate([cells.ravel() for _, cells in topo.bulk[fluid]]))]
                  if fluid is not None else values)
        require(topo.sdim == 3 and (fluid is not None or source["quantity"]["selection"] == "all domains") and
                scoped.min() < cmd.display.plane.level < scoped.max(), "invalid-isosurface")
    if cmd.display.divisions or cmd.display.flow:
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
            require(fields.vector_overlay(query, result, row["artifact"], topo.nodes * topo.scale) is not None,
                    "invalid-projection")
    if deformation := cmd.display.deformation:
        frame = fields.frame_result(result, cmd.frame)
        vector = fields.shape_field(frame)
        require(vector and source["quantity"]["selection"] == "all domains", "deformation-unavailable")
        query = NodalStatistics(**cmd.model_dump(include=set(NodalStatistics.model_fields)
                                                - {"op", "field", "checksum"}),
                                op="nodal-statistics", field=vector["name"], checksum=vector["hash"])
        fields.deformed_surface(query, result, row["artifact"], topo.nodes * topo.scale,
                                deformation.scale, deformation.phase_deg)
    version = current + 1
    display = cmd.display.model_dump(exclude_none=True)
    db.execute("INSERT INTO plot_versions VALUES(?,?,?,?)", (plot, version, encode(address), encode(display)))
    event(db, "plot-saved", "owner", plot=plot, version=version, run=cmd.run)
    return dict(plot=plot, version=version, display=display)
