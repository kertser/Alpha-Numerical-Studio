"""CAD authoring and opt-in scientific preparation. Registry projections and transactions on private native models."""
from __future__ import annotations

import math
import re
import unicodedata

from studio.core import builder, deps, editing, geometry, units
from studio.core.model import Node, node_type, space_dim
from studio.core.physics import flow_title

from . import domain
from .contracts import CadEvaluation, CadLibrary, CadSnapshot, Error, decode, digest, encode, require
from .storage import load, save

# Positive admission independent of future additions to the native registry.
FEATURES = {"geom."+k for k in (
    "line shellCylinder block sphere cylinder cone torus ellipsoid rectangle circle ellipse polygon paramcurve tosolid "
    "workplane extrude revolve union difference intersection partition move copy rotate mirror scale array "
    "fillet2d chamfer2d fillet3d chamfer3d import boxsel ballsel cylsel setsel").split()}
CONTAINERS = ("geometry", "geom.workplane")
CONFIGURABLE = FEATURES | {"geometry", "geom.finalize", "pair.identity"}
CORNERS = ("geom.fillet2d", "geom.chamfer2d")
BOOLEANS = ("geom.union", "geom.difference", "geom.intersection")


def blank():
    return dict(domain.initial(builder.new_model(None, study=None)), capability="cad-v1", selections={}, supports={})


def children(parent):
    return [k for k in parent.type.child_kinds(parent) if k in FEATURES] if parent.kind in CONTAINERS else []


def visible(model, n):
    if n.kind == "geom.finalize":
        props = {"action": n.type.prop("action")}
        if n.get("action") == "none" and model.component_of(n).get("sdim") == "3D":
            props["max_contact_gap"] = n.type.prop("max_contact_gap")
        return props
    if n.kind == "pair.identity":
        component = model.component_of(n)
        heat = component and component.child("physics.ht")
        currents = component and component.child("physics.ec")
        if component and component.child("physics.solid") and not heat and not currents:
            axes = "xy" if component.get("sdim") == "2D" else "xyz"
            keys = ("tangential_contact", "sliding_friction", *("slide_"+axis for axis in axes))
            return {key: n.type.prop(key) for key in keys}
        keys = (["rth"] if heat or not currents else []) + (["electrical_resistance"] if currents or not heat else [])
        coupling = component and component.child("multiphysics")
        if heat and currents and coupling and coupling.child("mp.jh"):
            keys.append("source_heat_fraction")
        return {key: n.type.prop(key) for key in keys}
    if n.kind not in CONFIGURABLE:
        return {}
    sd = 2 if n.parent.kind == "geom.workplane" else space_dim(model.component_of(n))
    ctx = editing.property_context(model, n, sd, False)
    return {p.key: p for p in n.type.props if p.key != "repair_tol"
            and not p.readonly and (not p.visible or p.visible(ctx))
            and (not p.enabled_if or p.enabled_if(ctx))}


def settings(model, n, fields, ids, choices=False):
    for key, val in fields.items():
        p = n.type.prop(key)
        require(p and (not choices or p.kind == "choice"), "unknown-field", field=key)
        if p.kind == "objects":
            require(isinstance(val, list) and len(set(val)) == len(val), "objects", field=key)
            val = [domain.resolve(model, ids, ref).tag for ref in val]
        elif p.kind == "choice":
            require(val in dict(p.choices), "invalid-choice", field=key)
        else:
            expected = {"int": int, "bool": bool}.get(p.kind, str)
            require(type(val) is expected, "field-type", field=key)
        n.props[key] = val
    require(fields.keys() <= visible(model, n).keys(), "unsupported-field")


def available(n):
    if n.kind == "geom.setsel":
        return geometry.selection_names_before(n)
    return geometry.object_names_before(n.parent, n)


def context(model, ids, cmd):
    node = domain.resolve(model, ids, cmd.node)
    kinds = children(node)
    n = node
    if cmd.kind:
        require(cmd.kind in kinds, "unsupported-kind")
        n = Node(cmd.kind)
        n.parent = node
    settings(model, n, cmd.choices, ids, True)
    return n, kinds


def library(model, ids, cmd):
    n, kinds = context(model, ids, cmd)
    fields = []
    for k, p in visible(model, n).items():
        value = n.get(k)
        options = p.choices
        if k == "level" and n.kind in geometry.GEOMETRIC_SELECTIONS:
            allowed = geometry.levels_for(space_dim(model.component_of(n)))
            options = [(id, label) for id, label in options if id in allowed]
        if p.kind == "objects":
            value = [ids[t] for t in value]
            options = [(ids[t], model.by_tag(t).label+" · "+t) for t in available(n)]
        fields.append(dict(key=k, label=p.label, editor=p.kind, section=p.section, unit=p.unit,
                           dimension=units.fmt_dim(units.unit_dims(p.unit)) if p.kind == "expr" else "",
                           choices=[dict(id=key, label=label) for key, label in options], value=value,
                           help=p.tip if k != "file" else "STEP, IGES or BREP"))
    return CadLibrary(node=cmd.node, revision=cmd.base, fields=fields,
                      kinds=[dict(kind=k, title=node_type(k).title) for k in kinds]).model_dump()


# Real, unary, constant-time functions accepted for model-time evaluation.
UNARY = ("sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
         "exp", "log", "log10", "sqrt", "abs", "floor", "ceil")
_CALL = re.compile(r"\b(?:" + "|".join(UNARY) + r")\s*\(")


def expression_symbols():
    return ([dict(name=k+"()", descr=f"Function · {k}(x)") for k in UNARY] +
            [dict(name=k, descr="Physical or mathematical constant", si=v,
                  unit=units.fmt_dim(units.expr_dims(k)[0]))
             for k, v in units.CONSTANTS.items() if not isinstance(v, complex)])


def bounded(text):
    # Same bounded arithmetic as P2, plus selected unary functions for sampled curves.
    require(isinstance(text, str) and len(text) <= 160, "expression-limit")
    domain.bounded(_CALL.sub("(", text))


def expression(text, values, dims, field, expected=None):
    bounded(text)
    val = float(units.evaluate(text, values))
    require(math.isfinite(val) and abs(val) <= 1e9, "range", field=field)
    dim, plain, warnings = units.expr_dims(text, dims)
    require(dim is not None and not warnings and (expected is None or plain or dim == units.unit_dims(expected)),
            "dimension", field=field, expected=expected, warnings=warnings)
    return val


def parameters(model):
    rows = model.parameter_rows()
    require(len({k for k, _ in rows}) == len(rows), "duplicate-name")
    for k, e in rows:
        require(k not in units.CONSTANTS and k not in units.MATH_FUNCS and "__" not in k, "reserved-name", name=k)
        bounded(e)
    values, errors = units.evaluate_parameters(rows)
    require(not errors, "parameters", issues=errors)
    dims = units.parameter_dims(rows)
    for k, e in rows:
        expression(e, values, dims, k)
    return values, dims


def evaluate_draft(model, ids, cmd):
    """Evaluate a draft on the private revision copy without publishing it or building geometry."""
    n, _ = context(model, ids, cmd)
    issues, quantities = {}, {}
    if cmd.rows is not None:
        require(n.kind == "params" and not cmd.expressions, "unsupported-kind")
        n.props["table"] = [r.model_dump() for r in cmd.rows]
        rows = model.parameter_rows()
        require(len(set(k for k, _ in rows)) == len(rows), "duplicate-name")
        for k, text in rows:
            try:
                bounded(text)
                require(k not in units.CONSTANTS and k not in units.MATH_FUNCS and "__" not in k, "reserved-name")
            except Error as exc:
                issues[k] = exc.code
        if not issues:
            values, errors = units.evaluate_parameters(rows)
            issues.update(errors)
            if not errors:
                dims = units.parameter_dims(rows)
                for k, text in rows:
                    try:
                        value = expression(text, values, dims, k)
                        quantities[k] = dict(value=value, unit=units.fmt_dim(dims[k][0]))
                    except Error as exc:
                        issues[k] = exc.code
    else:
        values, dims = parameters(model)
        props = visible(model, n)
        geom = model.component_of(n)
        require(geom, "unsupported-kind")
        builder = geometry.GeometryBuilder(model, geom.child("geometry"))
        for key, text in cmd.expressions.items():
            prop = props.get(key)
            require(prop and prop.kind == "expr", "unknown-field", field=key)
            try:
                if n.kind == "pair.identity" and key == "electrical_resistance":
                    from . import science

                    if science.contact_resistance_table(model, text):
                        continue
                evaluated = expression(text, values, dims, key, prop.unit)
                n.props[key] = text
                if prop.unit == "LEN":
                    value, unit = builder.L(n, key), builder.unit
                    if key == "max_contact_gap":
                        require(value >= 0, "nonnegative-clearance", field=key)
                elif prop.unit == "deg":
                    value, unit = builder.A(n, key), "rad"
                elif n.kind == "pair.identity":
                    check_pair_property(key, evaluated)
                    value = evaluated
                    unit = {"electrical_resistance": "Ω·m²", "rth": "m²·K/W"}.get(key, prop.unit)
                else:
                    value, unit = builder.N(n, key), units.fmt_dim(units.unit_dims(prop.unit))
                quantities[key] = dict(value=value, unit=unit)
            except Error as exc:
                issues[key] = exc.code
            except (ValueError, ArithmeticError, TypeError, SyntaxError, RecursionError) as exc:
                issues[key] = str(exc)[:160]
    return CadEvaluation(revision=cmd.base, quantities=quantities, issues=issues).model_dump()


PAIR_PROPERTIES = {"rth": "invalid-thermal-resistance", "electrical_resistance": "invalid-electrical-resistance",
                   "source_heat_fraction": "invalid-contact-heat-fraction",
                   "sliding_friction": "nonnegative-friction"}


def check_pair_property(key, value):
    if key in PAIR_PROPERTIES:
        require(value >= 0 and (key != "source_heat_fraction" or value <= 1), PAIR_PROPERTIES[key], field=key)


def validate(model, db):
    values, dims = parameters(model)
    require(len(list(model.root.walk())) <= 160 and len(model.components()) <= 8, "model-limit")
    for n in model.root.walk():
        if n.kind == "geom.finalize" and n.get("action") == "none" and n.get("max_contact_gap", "0") != "0":
            gap = expression(n.get("max_contact_gap"), values, dims, "max_contact_gap", "LEN")
            require(gap >= 0, "nonnegative-clearance", field="max_contact_gap")
        if n.kind == "pair.identity":
            from . import science

            for key in (*PAIR_PROPERTIES, *("slide_"+axis for axis in "xyz")):
                prop = n.type.prop(key)
                if key == "electrical_resistance" and science.contact_resistance_table(model, n.get(key, prop.default)):
                    continue
                value = expression(n.get(key, prop.default), values, dims, n.tag+"."+key, prop.unit)
                check_pair_property(key, value)
        if n.kind not in FEATURES:
            continue
        require(n.kind in children(n.parent), "unsupported-kind")
        for key, prop in visible(model, n).items():
            val = n.get(key)
            if prop.kind == "objects":
                require(val and all(model.by_tag(t) and model.by_tag(t).parent is n.parent for t in val),
                        "missing-input", feature=n.label, field=key)
                if n.enabled:
                    require(set(val) <= set(available(n)), "unavailable-input", feature=n.label, field=key)
                if n.kind in ("geom.extrude", "geom.revolve"):
                    require(len(val) == 1 and model.by_tag(val[0]).kind == "geom.workplane", "work-plane-required")
            elif prop.kind == "expr" and (val or prop.default != ""):
                expression(val, values, dims, n.tag+"."+key, prop.unit)
            elif key in ("xs", "ys"):
                for token in re.split(r"[,;\s]+", val.strip()):
                    expression(token, values, dims, key, "LEN")
            elif key == "points" or (key == "edges" and val):
                require(re.fullmatch(r"[1-9]\d{0,4}(?:[ ,]+[1-9]\d{0,4})*", val), "point-list")
            elif key == "face":
                require(0 < val <= 10000, "face-number")
            elif key == "file":
                require(re.fullmatch(r"[0-9a-f]{64}\.(step|stp|iges|igs|brep)", val)
                        and db.execute("SELECT 1 FROM assets WHERE name=?", (val,)).fetchone(), "missing-asset")
        if n.kind == "geom.paramcurve":
            s = n.get("par")
            require(re.fullmatch("[a-zA-Z][a-zA-Z0-9]{0,15}", s) and s not in values
                    and s not in units.CONSTANTS and 2 <= n.get("npts") <= 256, "curve-parameter")
            for k in ("smin", "smax"):
                expression(n.get(k), values, dims, k, "")
            for k in ("xexpr", "yexpr"):
                expression(n.get(k), {**values, s: 0.5}, {**dims, s: (units.unit_dims(""), True)}, k, "LEN")
        if n.kind == "geom.array":
            counts = [n.get(k) for k in ("nx", "ny", "nz")]
            require(min(counts) > 0 and math.prod(counts) <= 128, "array-limit")
        if n.kind in ("geom.difference", "geom.partition"):
            require(not set(n.get("input")) & set(n.get("tools")), "overlap")
        if n.kind in geometry.GEOMETRIC_SELECTIONS:
            require(n.get("level") in geometry.levels_for(space_dim(model.component_of(n))), "level")


def construction_rows(model, nodes):
    """Keep legacy build identities when only non-construction values change.

    The original ordered rows are an identity input only. Every evaluation
    still uses the live model. Recompute the closure from both row sets on
    every check, including after a geometry or mesh edit introduces a name.
    """
    rows = model.parameter_rows()
    param = model.by_tag("param")
    baseline = param.meta.get("construction_rows") if param else None
    if baseline is None:
        return rows
    previous = dict(baseline)
    current = dict(rows)
    if len(previous) != len(baseline) or len(current) != len(rows):
        return rows
    # CAD includes lists, nested sketches and expressions with units.
    # Conservatively include identifiers in all properties, enabled or not.
    def names(value):
        return set(re.findall(r"[A-Za-z][A-Za-z0-9_]*", unicodedata.normalize("NFKC", str(value))))

    pending = set()
    for node in nodes:
        pending.update(names(node.props))
        pending.update(names(node.meta))
    used = set()
    while pending:
        name = pending.pop()
        if name in used:
            continue
        used.add(name)
        if name in current:
            pending.update(names(current[name]) - used)
    # Project the live dependency values onto the original row order.
    # Thus changing element size and later changing just a load still
    # reuses the mesh made at that new size.
    active = [(name, current[name] if name in used else expr)
              for name, expr in baseline if name not in used or name in current]
    active.extend((name, expr) for name, expr in rows if name in used and name not in previous)
    return active


def prefix(model, ids, parent, stop, *, mesh_geometry=False):
    """Identity of the ordered live inputs in one local or global coordinate frame."""
    seq = parent.children[:stop]
    if mesh_geometry:
        # These selections only read the final topology. Mesh assignments
        # store reviewed entity memberships separately.
        seq = [n for n in seq if n.kind not in geometry.MESH_NEUTRAL_SELECTIONS]
    geom = model.component_of(parent).child("geometry")
    rows = construction_rows(model, [geom, *(f for n in seq for f in n.walk())])
    inputs = []
    for node in seq:
        for feature in node.walk():
            props = feature.props
            if feature.kind == "geom.finalize" and props.get("max_contact_gap", "0") == "0":
                # Preserve the prepared geometry and mesh keys of existing assemblies.
                props = {key: value for key, value in props.items() if key != "max_contact_gap"}
            inputs.append([ids[feature.tag], feature.kind, feature.enabled, props])
    return digest([ids[parent.tag], geom.props, rows, inputs])


def bind(state, model, node, change, lookup):
    ids = state["ids"]
    ref = ids[node.tag]
    if node.kind in CORNERS:
        level, nums = "point", [int(v) for v in re.split("[ ,]+", node.get("points"))]
    elif node.kind in ("geom.fillet3d", "geom.chamfer3d") and node.get("edges"):
        level, nums = "edge", [int(v) for v in re.split("[ ,]+", node.get("edges"))]
    elif node.kind == "geom.workplane" and node.get("ptype") == "face":
        level, nums = "boundary", [node.get("face")]
    else:
        state["supports"].pop(ref, None)
        return
    scene = lookup(change.support)
    p = node.parent
    require(scene["prefix"] == prefix(model, ids, p, p.children.index(node)), "build-previous-feature")
    entities = [item for item in scene["entities"][level] if item["number"] in nums]
    require(len(entities) == len(nums), "missing-entity")
    if level == "edge":
        allowed = {ids[tag] for tag in node.get("input")}
        require(all(allowed.intersection(item["owners"]) for item in entities), "wrong-edge-input")
    require(all(sum(1 for x in scene["entities"][level] if x["signature"][:7] == item["signature"][:7]) == 1
                for item in entities), "ambiguous-selection")
    state["supports"][ref] = dict(source=source(scene), prefix=scene["prefix"], level=level, entities=entities)


def source(scene):
    return {k: scene[k] for k in ("project", "revision", "component", "build", "topology", "target")}


def copy_feature(model, node):
    duplicate = Node.from_dict(node.to_dict())
    duplicate.label = model.new_label(node.label+" copy", node.parent)
    node.parent.add(duplicate, node.parent.children.index(node)+1)
    tags = {}
    for item in duplicate.walk():
        tags[item.tag] = item.tag = model.new_tag(item.type.prefix)
    for item in duplicate.walk():
        for key in ("input", "tools"):
            if key in item.props:
                item.props[key] = [tags.get(t, t) for t in item.props[key]]
    return duplicate


def transferable(n):
    return n.parent is not None and n.parent.kind == "geometry" and n.kind in {
        "geom."+k for k in ("line shellCylinder block sphere cylinder cone torus ellipsoid rectangle circle ellipse polygon import").split()}


def transfer(model, state, n, change):
    ids = state["ids"]
    target = domain.resolve(model, ids, change.destination)
    require(transferable(n), "independent-feature")
    require(target.kind == "geometry" and target is not n.parent
            and space_dim(model.component_of(n)) == space_dim(model.component_of(target))
            and n.parent.get("unit") == target.get("unit") and n.kind in children(target), "incompatible-geometry")
    # Both frames are global Cartesian. Only global parameters are admitted.
    require(not n.children and all(d.kind == "params" for d in deps.uses(model, n))
            and not n.selection and ids[n.tag] not in state["supports"], "independent-feature")
    if change.mode == "move":
        consumers = [k.label for k in model.root.walk() if n in deps.uses(model, k)]
        require(not consumers, "referenced-feature", consumers=consumers)
        require(not any(ids[n.tag] in item["owners"] for group in state["selections"].values()
                        for item in group["entities"]), "named-reference")
        n.parent.remove(n)
    else:
        n = Node.from_dict(n.to_dict())
        n.tag = model.new_tag(n.type.prefix)
        n.label = model.new_label(n.label+" copy", target)
    return target.add(n, -1)


def delete_features(state, model, requested):
    """Validate the complete selection before detaching any definitions."""
    ids = state["ids"]
    selected = set(requested)
    require(len(selected) >= 2, "selection-limit")
    nodes = [domain.resolve(model, ids, ref) for ref in sorted(selected)]
    require(all(n.kind in FEATURES for n in nodes), "protected-node")
    component = model.component_of(nodes[0])
    require(all(model.component_of(n) is component for n in nodes), "incompatible-geometry")
    # Work planes contain real definitions. A Boolean only references its inputs.
    roots = [n for n in nodes if ids[n.parent.tag] not in selected]
    require(all(ids[k.tag] in selected for n in roots for k in n.walk()), "select-nested-features")
    survivors = [n for n in model.root.walk() if ids[n.tag] not in selected]
    consumers = [n.label for n in survivors
                 if any(ids[d.tag] in selected for d in deps.uses(model, n))]
    require(not consumers, "referenced-feature", consumers=consumers)
    for n in survivors:
        if ids[n.tag] in state["supports"]:
            earlier = n.parent.children[:n.parent.children.index(n)]
            require(not any(ids[x.tag] in selected for f in earlier for x in f.walk()),
                    "rebind-required", node=ids[n.tag])
    for n in roots:
        n.parent.remove(n)
    return component.child("geometry")


def apply(state, model, change, lookup):
    op, ids = change.op, state["ids"]
    if op in ("wizard", "guided-model", "add-ray-analysis", "prepare", "interface", "assign", "define", "remove-input", "configure-solver", "configure-coupling", "configure-trace", "configure-solid", "configure-flow", "flow-backend", "change-study", "configure-time", "configure-motion", "configure-dynamics", "configure-eigen", "configure-frequency", "configure-optics", "configure-sweep"):
        from . import science
        return science.apply(state, model, change, lookup)
    if op == "component":
        require(not state.get("science"), "single-3d-component-required")
        return builder.add_component(model, change.dimension).child("geometry")
    if op == "parameters":
        n = model.by_tag("param")
        # Keep one stable basis for both construction and sizing. A CAD-only
        # projection here would drop independent mesh parameters on edit.
        baseline = n.meta.get("construction_rows")
        if baseline is None and model.components():
            baseline = [list(row) for row in model.parameter_rows()]
        n.props["table"] = [r.model_dump() for r in change.rows]
        if baseline is not None and baseline != [list(row) for row in model.parameter_rows()]:
            n.meta["construction_rows"] = baseline
        else:
            n.meta.pop("construction_rows", None)
        return n
    if op in ("selection", "forget"):
        sets = state["selections"]
        if op == "forget":
            require(change.name in sets, "missing-selection")
            del sets[change.name]
        else:
            scene = lookup(change.build)
            require(scene["final"] and change.level in scene["entities"], "final-build-required")
            groups = (state.get("science") or {}).get("named", {})
            require(not groups.get(change.name, {}).get("feature"), "named-reference")
            items = [e for e in scene["entities"][change.level] if e["number"] in change.numbers]
            require(len(items) == len(change.numbers) and (change.name in sets or len(sets) < 24), "selection-limit")
            sets[change.name] = dict(source=source(scene), level=change.level, entities=items)
            require(len(encode(sets).encode()) <= 512 << 10, "selection-limit")
        from . import science
        science.selection_changed(state, model, change.name, scene if op == "selection" else None)
        return None
    if op == "insert":
        parent = domain.resolve(model, ids, change.parent)
        require(change.kind in children(parent), "unsupported-kind")
        node = model.create(change.kind, parent, index=-1 if parent.kind == "geometry" else None)
        settings(model, node, change.fields, ids)
        return node
    if op == "delete-features":
        return delete_features(state, model, change.nodes)
    n = domain.resolve(model, ids, change.node)
    if n.kind.startswith(("physics.", "mp.")) and op in ("enable", "disable"):
        from . import science

        require(science.physics_lifecycle(model, n) is not None, "resolve-physics-dependencies")
        n.enabled = op == "enable"
        return n
    if op == "clear-mesh" or (n.kind == "mesh.size" and op in ("enable", "disable")):
        from . import science
        science.current(state, model)
        if op == "clear-mesh":
            require(n.kind == "mesh", "protected-node")
            # A deterministic generation marker participates in the existing
            # compatibility digest. Historical attempts remain addressable.
            n.meta["generation"] = n.meta.get("generation", 0) + 1
        else:
            require(science.kind_of(n) == "local.size", "protected-node")
            n.enabled = op == "enable"
        return n
    if op == "delete" and n.kind == "component":
        require(not state.get("science"), "protected-node")
        # Only the scaffold installed by builder.add_component may disappear as a unit.
        geom = n.child("geometry")
        require([k.kind for k in n.children] == ["definitions", "geometry", "materials", "mesh"]
                and [k.kind for k in geom.children] == ["geom.finalize"]
                and all(not k.children for k in n.walk() if k is not n and k is not geom)
                and not any(k.selection or ids[k.tag] in state["supports"] for k in n.walk()),
                "component-not-empty")
        removed = {k.tag for k in n.walk()}
        require(not any(s["source"]["component"] == ids[n.tag] for s in state["selections"].values()),
                "named-reference")
        require(not any(dep.tag in removed for k in model.root.walk() if k.tag not in removed
                        for dep in deps.uses(model, k)), "referenced-component")
        model.root.remove(n)
        remaining = model.components()
        active = next((c for c in remaining if len(c.child("geometry").children) > 1),
                      remaining[0] if remaining else None)
        model.set_active(active)
        return active.child("geometry") if active else model.root
    if op == "rename":
        require(change.label.strip(), "empty-label")
        n.label = change.label
    elif op == "configure":
        require(n.kind in CONFIGURABLE, "unsupported-kind")
        settings(model, n, change.fields, ids)
        if n.kind == "pair.identity":
            from . import science
            science.current(state, model)
    else:
        require(n.kind in FEATURES, "protected-node")
        if op == "duplicate":
            require(not any(ids[k.tag] in state["supports"] for k in n.walk()), "rebind-required")
            return copy_feature(model, n)
        # Structural edits cannot silently detach a support from its ordered native inputs.
        def protected_prefixes():
            return {ids[f.tag]: prefix(model, ids, f.parent, f.parent.children.index(f))
                    for f in model.root.walk() if ids.get(f.tag) in state["supports"]}

        before = protected_prefixes()
        seq = n.parent.children
        if op == "transfer":
            n = transfer(model, state, n, change)
        elif op == "delete":
            removed = {k.tag for k in n.walk()}
            consumers = [k.label for k in model.root.walk() if k.tag not in removed
                         and any(dep.tag in removed for dep in deps.uses(model, k))]
            require(not consumers, "referenced-feature", consumers=consumers)
            parent, i = n.parent, seq.index(n)
            parent.remove(n)
            n = next((x for x in seq[i:]+seq[:i][::-1] if x.kind in FEATURES), parent)
        elif op == "reorder":
            anchor = domain.resolve(model, ids, change.anchor)
            require(anchor is not n and anchor.parent is n.parent and anchor.kind in FEATURES, "order")
            i, j = sorted((seq.index(n), seq.index(anchor)))
            require(all(f.kind in FEATURES for f in seq[i:j+1]), "protected-node")
            seq.remove(n)
            seq.insert(seq.index(anchor) + int(change.side == "after"), n)
        elif op in ("earlier", "later"):
            i = seq.index(n)
            j = i + (1 if op == "later" else -1)
            require(0 <= j < len(seq) and seq[j].kind in FEATURES, "order")
            seq[i], seq[j] = seq[j], seq[i]
        else:
            n.enabled = op == "enable"
        for ref, stamp in protected_prefixes().items():
            require(before.get(ref) == stamp, "rebind-required", node=ref)
        if op in ("earlier", "later", "reorder"):
            for i, f in enumerate(seq):
                if f.kind in FEATURES:
                    for dep in deps.uses(model, f):
                        require(dep.parent is not f.parent or seq.index(dep) < i,
                                "unavailable-input", feature=f.label, dependency=dep.label)
    return n


def displayed_label(node):
    if node.kind == "mesh.ftet" and node.label.startswith("Free Tetrahedral"):
        comp = node.ancestor("component")
        if comp.get("sdim") == "1D":
            return "Linear beam mesh"
        if comp.get("sdim") == "2Dsurf":
            surface = geometry.shell_surface_kind(comp.child("geometry"))
            if surface in geometry.SHELL_TRIANGULAR_SURFACES:
                return "Free triangular shell mesh"
            if surface in geometry.SHELL_SURFACES:
                return "Mapped quadrilateral shell mesh"
            return "Shell mesh"
    if node.kind == "solid.lemm" and node.meta.get("default") and node.parent.get("nlgeom"):
        return "Finite Elastic Material"
    if node.kind == "geom.finalize" and node.get("action") == "none":
        return "Form Assembly"
    if node.kind in ("physics.ht", "ht.solid"):
        component = node.ancestor("component")
        flow = component.child("physics.spf") if component else None
        heat = node if node.kind == "physics.ht" else node.parent
        mp = component.child("multiphysics") if component else None
        coupling = mp.child("mp.nitf") if mp else None
        if flow or heat.child("ht.fluid"):
            if node.kind == "physics.ht" and node.label == "Heat Transfer in Solids":
                if coupling and coupling.meta.get("conjugate"):
                    return "Heat Transfer in Solids and Fluids"
                return "Heat Transfer in Fluids" if flow else "Heat Transfer"
            if node.kind == "ht.solid" and node.label == "Solid 1" and flow:
                if coupling and coupling.meta.get("conjugate"):
                    return "Heat transport in solids and fluid"
                return "Fluid heat transport"

    # Earlier unspecified materials were titled "Custom solid" even for
    # electrolytes or gases. Preserve names supplied by the material catalogue.
    if (node.kind == "material" and node.label == "Custom solid" and node.meta.get("assignment")
            and not node.meta.get("source", {}).get("library")):
        return "Custom material"
    return node.label


def snapshot(state, model):
    ids = state["ids"]
    values, dims = parameters(model)
    nodes = []
    for n in model.root.walk():
        comp = model.component_of(n)
        uses = [ids[k.tag] for k in deps.uses(model, n)]
        support = state["supports"].get(ids[n.tag])
        if support:
            # Project the same prefix as bind(), including disabled steps and sketch children.
            uses.extend(ids[x.tag] for earlier in n.parent.children[:n.parent.children.index(n)]
                        for x in earlier.walk())
        operands = {key: [ids[t] for t in n.props[key]] for key in ("input", "tools")
                    if n.kind in FEATURES and n.props.get(key)}
        construction = prefix(model, ids, n, len(n.children)) if n.kind == "geometry" else None
        label = displayed_label(n)
        if n.kind == "physics.spf" and label in ("Single-Phase Flow", "Laminar Flow", "Stokes Flow", "Turbulent Flow"):
            label = flow_title(n)
            if not n.meta.get("foam_turbulence") and len(model.studies()) == 1:
                if model.studies()[0].meta.get("foam_options", {}).get("turbulence"):
                    label = "Turbulent Flow"
        nodes.append(dict(operands=operands, construction=construction, transferable=transferable(n),
                          node=ids[n.tag], tag=n.tag, label=label, kind=n.kind, enabled=n.enabled,
                          parent=ids[n.parent.tag] if n.parent else None, uses=sorted(set(uses)),
                          component=ids[comp.tag] if comp else None, dimension=comp.get("sdim") if comp else None,
                          editable=n.kind in FEATURES, unit=n.get("unit"), support=support,
                          **({"pair_key": n.meta["pair_key"]} if n.kind == "pair.identity" and "pair_key" in n.meta else {})))
    return dict(capability="cad-v1", nodes=nodes, selections=state["selections"],
                parameters=[dict(name=k, expr=e, descr=row.get("descr", ""), si=values[k], unit=units.fmt_dim(dims[k][0]),
                                 symbols=sorted(units.free_symbols(e))) for (k, e), row in zip(model.parameter_rows(), model.by_tag("param").get("table", []))])


def history_position(db, rev):
    """Return the original edit and next redo position, including after reopening.

    Each undo links to its prior head. A redo follows that link, recovering
    both the edit and the rest of the redo chain. A new edit starts its own
    branch. Earlier revisions, including legacy compensations, stay readable.
    """
    row = db.execute("SELECT decision FROM revisions WHERE rev=?", (rev,)).fetchone()
    require(row, "missing-revision")
    decision = decode(row["decision"])
    if decision.get("op") == "model-history":
        return decision["restored"], decision["forward"]
    return rev, None


def execute(service, db, cmd, head, state):
    model = domain.model_at(state)
    scope = dict(project=service.project, revision=head)
    if cmd.op == "model-history":
        cursor, forward = history_position(db, head)
        if cmd.direction == "undo":
            require(cursor > 1, "nothing-to-undo")
            target, _ = history_position(db, cursor-1)
            forward = head
        else:
            require(forward is not None, "nothing-to-redo")
            target, forward = history_position(db, forward)
        _, restored = load(db, target)
        require(restored.get("capability") == "cad-v1", "incompatible-revision")
        decision = dict(op=cmd.op, direction=cmd.direction, parent=head, restored=target, forward=forward)
        return dict(revision=save(db, restored, decision), restored=target)
    if cmd.op in ("snapshot", "revision"):
        if cmd.op == "revision":
            _, state = load(db, cmd.revision)
            model = domain.model_at(state)
            scope.update(revision=cmd.revision, historical=cmd.revision != head)
        else:
            cursor, forward = history_position(db, head)
            scope.update(lineage=service.lineage, can_undo=cursor > 1, can_redo=forward is not None)
        reply = dict(**scope, model_hash=digest(state), **snapshot(state, model))
        CadSnapshot.model_validate(reply)
        return reply
    if cmd.op == "display-value":
        from .science import display_value
        return display_value(cmd)
    if cmd.op == "science":
        from . import science
        if cmd.final_build:
            # This projection owns a decoded copy. Persist only with a validated edit.
            prior = science.inspect(state, model, db, head)
            if prior["ready"] or prior["diagnostics"] not in (["prepare-required"], ["stale-geometry"]):
                return prior
            science.prepare(state, model, service.cad.lookup(cmd.final_build, head))
            return dict(science.inspect(state, model, db, head), pending_build=cmd.final_build)
        return science.inspect(state, model, db, head)
    if cmd.op == "sample":
        from . import definitions
        require(state.get("science"), "prepare-required")
        return definitions.sample(model, state["ids"], cmd)
    if cmd.op == "cad-evaluate":
        try:
            return evaluate_draft(model, state["ids"], cmd)
        except (ValueError, ArithmeticError, TypeError, SyntaxError, RecursionError) as exc:
            raise Error("invalid-expression", reason=str(exc)[:160]) from exc
    if cmd.op == "library":
        return library(model, state["ids"], cmd)
    if cmd.op == "upload":
        return service.cad.upload(db, cmd)
    require(cmd.op in ("model-preview", "model-commit"), "unsupported-capability")
    change = cmd.change
    before = digest(state)
    plan = digest([scope, before, change.model_dump()])
    lookup = lambda stamp: service.cad.lookup(stamp, head)
    try:
        if cmd.final_build:
            from . import science
            require(change.op in ("assign", "interface", "define", "remove-input",
                                  "configure-solver", "configure-coupling", "configure-trace", "configure-solid", "configure-flow", "flow-backend", "change-study", "configure-time", "configure-motion", "configure-dynamics", "configure-eigen", "configure-frequency", "configure-optics"), "unsupported-change")
            science.prepare(state, model, lookup(cmd.final_build))
        node = apply(state, model, change, lookup)
        if model.studies() and model.studies()[0].child("study.time"):
            from .science import sync_times
            sync_times(model)
        if model.studies() and model.studies()[0].child("study.eigen"):
            from .science import sync_modes
            sync_modes(model)
        if model.studies() and model.studies()[0].child("study.freq"):
            from .science import sync_frequencies
            sync_frequencies(model)
        validate(model, db)
        if state.get("science"):
            from . import science
            facts = science.evaluate(model)
            for distribution in model.component.child("mesh").children:
                if distribution.kind == "mesh.distribution":
                    distribution.props["n"] = int(facts[distribution.tag]["n"]["si"])
        ids = state["ids"] = {n.tag: state["ids"].get(n.tag, digest([plan, n.tag])[:32]) for n in model.root.walk()}
        state["supports"] = {k: v for k, v in state["supports"].items() if k in ids.values()}
        if change.op in ("insert", "configure"):
            bind(state, model, node, change, lookup)
        state["model"] = model.to_dict()
    except (ValueError, ArithmeticError, TypeError, SyntaxError, RecursionError) as exc:
        raise Error("invalid-expression", reason=str(exc)[:160]) from exc
    require(before != digest(state), "no-change")
    plan = digest([plan, digest(state)])
    reply = dict(plan=plan, focus=ids[node.tag] if node else None, effects=["Review study inputs and mesh compatibility"] if state.get("science")
                 else ["Rebuild geometry to refresh references"])
    if cmd.op == "model-preview":
        return dict(**scope, **reply)
    require(plan == cmd.plan, "plan-conflict")
    return dict(revision=save(db, state, dict(op=change.op, plan=plan, parent=head)), **reply)
