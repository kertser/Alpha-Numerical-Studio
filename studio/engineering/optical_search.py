"""Fixed-geometry detector objectives for the native optical study runner."""
from __future__ import annotations

import json
import math
from pathlib import Path

from studio.core import ray_optics, units
from .contracts import OpticalSearch, require


def design_options(model, ids):
    from . import definitions
    from .science import expressions, has_import, variant_of

    ph = model.component.child("physics.optics")
    detectors = [dict(id=ids[n.tag], label=n.label) for n in ph.children
                 if n.kind == "optics.detector" and n.meta.get("assignment")]
    empty = dict(detectors=detectors, parameters=[])
    if has_import(model):
        return dict(empty, issue="Optical optimization requires native CAD.")
    if not model.parameter_rows():
        return empty
    # The adapter freezes other fields to SI. Reject indirect or mixed uses so
    # evaluating a design cannot leave another dependent field at its old value.
    forbidden = ray_optics._geometry_parameters(model, model.studies()[0])
    for _, expr in model.parameter_rows():
        forbidden.update(units.free_symbols(expr))
    for fact in definitions.inspect(model)[1].values():
        forbidden.update(fact["dependencies"])
    controls = {}
    for n in model.component.walk():
        if n.kind not in ("optics.finish", "optics.surfsrc") or not n.meta.get("assignment"):
            continue
        if n.kind == "optics.finish" and variant_of(n) in ("mirror", "diffuse"):
            controls[n.tag, "R"] = ("Reflectance", "1", 1)
        if n.kind == "optics.surfsrc" and variant_of(n) != "exitance":
            controls[n.tag, "power"] = ("Power", "W", 1e12)
            if variant_of(n) in ("Lambertian", "isotropic"):
                controls[n.tag, "cone_deg"] = ("Half-angle", "°", 90)
    parameters = {}
    values = model.parameters()
    for n in model.component.walk():
        if not n.meta.get("configured"):
            continue
        for key, text in expressions(n).items():
            name = str(text).strip()
            control = controls.get((n.tag, key))
            if name not in values or control is None:
                forbidden.update(units.free_symbols(name))
                continue
            label, unit, limit = control
            if name in parameters and parameters[name]["unit"] != unit:
                forbidden.add(name)
            item = parameters.setdefault(name, dict(name=name, value=values[name], unit=unit,
                                                    maximum=limit, fields=[]))
            item["fields"].append(n.label + " · " + label)
    return dict(detectors=detectors, parameters=[v for k, v in parameters.items() if k not in forbidden])


def validate_search(model, ids, search):
    options = design_options(model, ids)
    eligible = {p["name"]: p for p in options["parameters"]}
    require(any(d["id"] == search.detector for d in options["detectors"]), "missing-detector")
    names = {p.name for p in search.bounds}
    require(len(names) == len(search.bounds) and names <= eligible.keys(), "optical-design-parameter")
    for bound in search.bounds:
        p = eligible[bound.name]
        require(bound.lower < bound.upper <= p["maximum"] and (bound.lower > 0 or p["unit"] == "1")
                and bound.lower <= p["value"] <= bound.upper, "optical-design-bounds", name=bound.name)
    step = ray_optics.raytrace_step(model.studies()[0])
    settings = step.meta["optical"]
    require(settings["batches"] >= 4 and settings["packets"] >= search.packets
            and search.evaluations > len(names), "optical-design-budget")
    return {name: eligible[name]["unit"] for name in sorted(names)}


def bind_search(model, ids, spec):
    search = OpticalSearch.model_validate(spec)
    design_units = validate_search(model, ids, search)
    detector = next(n for n in model.component.child("physics.optics").children if ids[n.tag] == search.detector)
    # Add the execution node only to the isolated worker snapshot.
    node = model.create("study.opticopt", model.studies()[0])
    node.meta["design_units"] = design_units
    node.props.update(params=[dict(name=b.name, lower=str(b.lower), upper=str(b.upper)) for b in search.bounds],
                      detector=detector.tag, goal=search.goal, target=str(search.target_W),
                      max_evals=search.evaluations, eval_packets=search.packets, xtol=str(search.tolerance))
    return {b.name for b in search.bounds}


def measurement(folder, spec, detectors, detector_tags, ids):
    report = json.loads((Path(folder) / "optimization.json").read_text())
    search = OpticalSearch.model_validate(spec)
    tags = [ids[tag] for tag in detector_tags]
    require(search.detector in tags, "missing-detector")
    observed = detectors[tags.index(search.detector)]
    best = report["optimum"]
    require(report["goal"] == search.goal and report["detector"] == observed["label"]
            and best["power_W"] == observed["power"] and best["standard_error_W"] == observed["standard_error"]
            and 1 <= report["evaluations"] == len(report["history"]) <= search.evaluations
            and report["parameters"] == [b.name for b in search.bounds], "optical-design-mismatch")
    for sample in [*report["history"], best]:
        require(all(b.lower <= sample["parameters"][b.name] <= b.upper for b in search.bounds)
                and math.isfinite(sample["power_W"]) and math.isfinite(sample["standard_error_W"]),
                "optical-design-mismatch")
    return dict(report, packets_per_line=search.packets, tolerance=search.tolerance)
