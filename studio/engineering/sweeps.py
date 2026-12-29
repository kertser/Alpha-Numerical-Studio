"""Bounded case plans and assignment checks for supervised Elmer studies."""
from itertools import product
from math import prod

from . import domain, modeling
from .contracts import require


def supported(model):
    from . import science

    studies = model.studies()
    return bool(studies and model.components() and not science.foam_study(model)
                and studies[0].child("study.stationary"))


def cases(config):
    axes = config["axes"]
    if not axes:
        return []
    names = [axis["name"] for axis in axes]
    columns = [axis["values"] for axis in axes]
    require(len(set(names)) == len(names), "duplicate-sweep-parameter")
    if config["mode"] == "paired":
        require(len(set(map(len, columns))) == 1, "unpaired-sweep")
        return [dict(zip(names, row)) for row in zip(*columns)]
    require(prod(map(len, columns)) <= 32, "sweep-limit")
    return [dict(zip(names, row)) for row in product(*columns)]


def override(model, case):
    _, old_dims = modeling.parameters(model)
    require(set(case) <= old_dims.keys(), "unknown-sweep-parameter")
    for node in model.global_defs.children:
        if node.kind == "params" and node.enabled:
            node.props["table"] = [
                dict(row, expr=case[row["name"]]) if row.get("name") in case else row
                for row in node.props.get("table", [])
            ]
    values, new_dims = modeling.parameters(model)
    require(all(new_dims[name][0] == old_dims[name][0] for name in case), "sweep-parameter-units")
    return {key: values[key] for key in case}


def configure(state, model, change):
    require(supported(model), "stationary-elmer-required")
    study = model.studies()[0]
    require(state["ids"][study.tag] == change.study, "missing-study")
    config = change.model_dump(include={"mode", "axes"})
    for trial in cases(config):
        override(domain.model_at({"model": model.to_dict()}), trial)
    if config["axes"]:
        study.meta["sweep"] = config
    else:
        study.meta.pop("sweep", None)
    return study


def prepare(state, intent):
    from . import cad_worker, native, science

    model = domain.model_at(state)
    expressions = intent["sweep"]["parameters"]
    values = override(model, expressions)
    geom = science.supported(model)
    modeling.validate(model, None)  # CAD imports are excluded by supported().
    state["model"] = model.to_dict()
    scene, _ = cad_worker.evaluate(
        state, dict(project=intent["project"], base=intent["revision"], target=state["ids"][geom.tag]),
    )
    science.prepare(state, model, scene)
    problems = science.issues(state, model)
    require(not problems, "sweep-assignment-review", diagnostics=problems)
    state["model"] = model.to_dict()
    return model, native.inputs(model, state), values
