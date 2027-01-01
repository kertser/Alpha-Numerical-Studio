"""Scalar diffusive rates from fixed-mesh Elmer ModelPDE results."""

import math

from . import thermal
from .contracts import require


def prepare(sol, model, intent):
    inputs = intent["inputs"]
    equations = [node for node in model.component.child("physics.pde").children
                 if node.kind == "pde.cfeq" and node.enabled and node.tag in inputs]
    coefficients = {}
    for equation in equations:
        for domain_id in equation.selection.resolve(sol.topo.bulk):
            coefficients[domain_id] = inputs[equation.tag]["c"]["si"]
    if set(coefficients) != set(sol.topo.bulk):
        return None
    laws = {domain_id: ("constant", coefficient) for domain_id, coefficient in coefficients.items()}
    if sides := thermal.prepare_diffusive_boundaries(sol, laws, len(sol.frames)):
        return laws, sides


def frame_balance(sol, record, values, prepared):
    laws, sides = prepared
    report = thermal.diffusive_balance(sol, values, laws, sides, planar_units=("m^2/s", "diffusive_rate"),
                                       spatial_units=("m^3/s", "diffusive_rate"))
    if report:
        for domain in report["domains"]:
            domain.pop("conductivity_law")
            domain["diffusivity_m2_s"] = laws[domain["domain"]][1]
        report["field_sha256"] = record["hash"]
        return report


def history(spec, result):
    from .fields import series_axis, time_statistics

    times, axis_unit = series_axis(result, "time")
    require(len(times) > 1, "pde-diffusion-history-unavailable")
    origin = result["source"]
    unit = None
    diffusivity = None
    revolved = None
    samples = []
    for frame, (instant, output) in enumerate(zip(times, result["series"], strict=True)):
        source = output["source"]
        require(all(source[key] == origin[key] for key in ("project", "revision", "run", "artifact", "mesh_hash")),
                "analysis-source-changed")
        report = output.get("pde_diffusion")
        require(report, "pde-diffusion-history-unavailable")
        record = next((row for row in output["fields"] if row["name"] == "u"), None)
        require(record and record["hash"] == report["field_sha256"] == source["field_hash"]
                and record["frame"] == frame and record["mesh"] == source["mesh_hash"], "field-mismatch")
        domain = next((row for row in report["domains"] if row["domain"] == spec.domain), None)
        require(domain, "pde-diffusion-selection")
        value = domain["net_outward_diffusive_rate"]
        if spec.boundary is not None:
            side = next((row for row in report["boundaries"]
                         if row["domain"] == spec.domain and row["boundary"] == spec.boundary), None)
            require(side, "pde-diffusion-selection")
            value = side["outward_diffusive_rate"]
        if frame == 0:
            unit, diffusivity, revolved = report["unit"], domain["diffusivity_m2_s"], bool(report.get("revolved"))
        require(report["unit"] == unit and unit in ("m^2/s", "m^3/s") and
                bool(report.get("revolved")) == revolved and domain["diffusivity_m2_s"] == diffusivity
                and math.isfinite(value), "field-mismatch")
        samples.append(dict(frame=frame, coordinate=instant, value=value, issue=None, source=source))
    meta = dict(domain=spec.domain, boundary=spec.boundary, unit=unit, diffusivity_m2_s=diffusivity,
                revolved=revolved, label="Outward diffusive rate" if spec.boundary is not None else "Net outward diffusion")
    return dict(kind="series", axis="time", axis_unit=axis_unit, source=origin, samples=samples,
                pde_diffusion=meta, time_statistics=time_statistics(samples),
                method="Integrates the one-sided flux −D grad u from each archived output. Positive rates point outward.")
