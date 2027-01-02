"""The allowed operations on the coupled tutorial. No client-supplied model patches."""
from __future__ import annotations

import math
import re
from functools import lru_cache

from studio.core import (
    editing,
    geometry,
    helpmap,
    quantity_units,
    tutorial_busbar,
    units,
)
from studio.core.model import Model, Node, is_axisymmetric, space_dim

from .contracts import Error, digest, require, uid

# Dimensions of user parameters come from the reference inputs, not the last edit.
PARAMETERS = {"wbb": "m", "Vtot": "V", "htc": "W/(m^2*K)"}
PROPERTIES = {"ec.pot": ("V0",), "ht.init": ("T0",), "ht.heatflux": ("h", "Text")}
WIDTHS = (50, 60, 70, 80, 90, 100)
CONTACTS = ("ec.pot", "ec.ground")


def model_at(state):
    return Model.from_dict(state["model"])


def reference():
    from .contracts import decode
    return Model.from_dict(decode(_reference()))


@lru_cache(maxsize=1)
def _reference():
    model = tutorial_busbar.build_model()
    geo = geometry.build_geometry(model, display=False)
    tutorial_busbar.setup_physics(model, geo, tutorial_busbar.bolt_contact_faces(geo))
    for node in model.root.walk():
        if node.selection and node.selection.entities:
            editing.sign_selection(node, geo)
    return model.to_json()


def initial(model):
    return {"model": model.to_dict(), "ids": {n.tag: uid() for n in model.root.walk()}}


def resolve(model, ids, ref):
    tag = next((k for k, v in ids.items() if v == ref), None)
    node = model.by_tag(tag) if tag else None
    require(node is not None, "missing-node", node=ref)
    return node


def context(model, node):
    return editing.property_context(model, node, space_dim(model.component), is_axisymmetric(model.component))


def field_status(model, node, prop):
    ctx = context(model, node)
    try:
        if prop.visible and not prop.visible(ctx):
            return False, "hidden"
        if prop.readonly or (prop.enabled_if and not prop.enabled_if(ctx)) or not node.is_active():
            return True, "disabled"
    except Exception:
        return False, "unknown-context"
    if prop.key not in PROPERTIES.get(node.kind, ()):
        return True, "unsupported"
    return True, None


def describe(model, ids, ref, agent=False):
    node = resolve(model, ids, ref)
    fields = []
    for p in node.type.props:
        visible, reason = field_status(model, node, p)
        fields.append(dict(field=p.key, label=p.label, section=p.section, editor=p.kind,
                           value=node.get(p.key, p.default), unit=p.unit, choices=p.choices,
                           display_units=quantity_units.CHOICES.get(p.unit, ()), visible=visible,
                           required=p.default != "", writable=reason is None, reason=reason,
                           help=helpmap.field_anchor(node.kind, p.key)))
    params = [dict(name=k, expression=v, unit=PARAMETERS.get(k), writable=k in PARAMETERS)
              for k, v in model.parameter_rows()] if node.kind == "params" else []
    actions = []
    if node.kind == "ec.pot" and node.enabled and not node.type.selection_locked:
        actions.append("terminal")
        if not agent:
            actions.append("duplicate")
    if not agent and node.kind == "ec.pot" and not node.enabled:
        actions.append("delete")
    if node.kind == "study" and not agent:
        actions += ["mesh", "solve"]
    return dict(node=ref, kind=node.kind, title=node.type.title, fields=fields, parameters=params,
                help=helpmap.help_page(node.kind), actions=actions, edit_mode="proposal" if agent else "manual",
                children=[ids[c.tag] for c in node.children],
                selection=node.selection.to_dict() if node.selection else None,
                selection_locked="terminal" not in actions)


def bounded(text):
    # Limit the grammar *before* calling the native evaluator (including unit exponents).
    require(isinstance(text, str) and len(text) <= 160, "expression-limit")
    require(text.strip(), "incomplete")
    require(re.fullmatch(r"[a-zA-Z0-9_.µ°+*/() ^\[\]-]+", text) and "**" not in text
            and "__" not in text and text.count("^") <= 2 and not re.search(r"\b(?:and|or|not|if|else|True|False)\b", text), "unsupported-expression")
    outside = re.sub(r"\[[A-Za-zµ°0-9*/() ^-]+\]", "", text)
    require("^" not in outside and "[" not in outside and "]" not in outside
            and not re.search(r"\^(?![1234][)*/ \]])", text)
            and not re.search(r"\b\w+\s*\(", outside), "unsupported-expression")


def inputs(model):
    rows = model.parameter_rows()
    expressions = [(model.by_tag("param"), k, e, PARAMETERS[k]) for k, e in rows if k in PARAMETERS]
    for n in model.component.walk():
        if n.enabled:
            expressions.extend((n, k, n.get(k), n.type.prop(k).unit) for k in PROPERTIES.get(n.kind, ()))
    try:
        for node, key, expr, expected in expressions:
            bounded(expr)
        values, errors = units.evaluate_parameters(rows)
        dims = units.parameter_dims(rows)
        facts = {}
        for node, key, expr, expected in expressions:
            if key in errors:
                issue = errors[key]
                raise Error("cycle" if "Circular" in issue else
                            "unknown-symbol" if "undefined" in issue else "invalid-expression",
                            field=key, message=issue)
            symbols = units.free_symbols(expr)
            require(symbols <= values.keys(), "unknown-symbol", field=key, symbols=sorted(symbols-values.keys()))
            val = float(units.evaluate(expr, values))
            require(math.isfinite(val), "nonfinite", field=key)
            dim, plain, warnings = units.expr_dims(expr, dims)
            require(dim is not None, "unknown-dimension", field=key)
            # A literal is SI, as in the Studio quantity editor. Parameters need explicit units
            # because other expressions depend on their dimensions.
            implicit = plain and node.kind != "params" and quantity_units._NUMBER.fullmatch(expr.strip())
            require(not warnings and (implicit or dim == units.unit_dims(expected)),
                    "dimension", field=key, expected=expected, actual=units.fmt_dim(dim), warnings=warnings)
            require(abs(val) <= 1e9, "outside-slice", field=key)
            facts[key] = dict(expression=expr, si=val, unit=expected, dependencies=sorted(symbols),
                              implicit_si=bool(implicit))
        require(values["wbb"] in [units.to_si(w, "mm") for w in WIDTHS], "unsupported-width", mm=WIDTHS)
        return facts
    except (ArithmeticError, ValueError, TypeError, SyntaxError) as exc:
        raise Error("invalid-expression", field=key) from exc


def diagnose(model):
    try:
        return dict(inputs=inputs(model), diagnostics=[])
    except Error as exc:
        return dict(inputs=None, diagnostics=[exc.payload()])


@lru_cache(maxsize=6)
def geometry_at(width):
    # Only the width varies in the admitted CAD program. Build on a pristine tree so
    # core remapping cannot discard the old signatures before tie detection.
    model = tutorial_busbar.build_model()
    geo = geometry.build_geometry(model, overrides={"wbb": width}, display=False)
    contacts = tutorial_busbar.bolt_contact_faces(geo)
    return geo, contacts


def unique_match(geo, level, signature):
    hit, score = geo.match(level, signature)
    require(hit is not None and score < geometry.MATCH_LIMIT, "lost-selection")
    _, alternate = geo.match(level, signature, exclude=(hit,))
    require(alternate > score, "ambiguous-selection")
    return hit


@lru_cache(maxsize=512)
def _matched(width, stamp, level, signature):
    # Only cache against the six immutable reference builds. Both the topology
    # and the complete prior signature participate. Worker meshes never use this.
    geo, _ = geometry_at(width)
    return unique_match(geo, level, signature)


def remap(model, geo, *, reference_width=None):
    stamp = topology(geo) if reference_width is not None else None
    changes = []
    for n in model.component.walk():
        sel = n.selection
        if not sel or not sel.entities:
            continue
        old = list(sel.entities)
        require(set(sel.sig) == set(map(str, old)), "unsigned-selection", node=n.tag)
        if reference_width is None:
            new = [unique_match(geo, sel.level, sel.sig[str(i)]) for i in old]
        else:
            new = [_matched(reference_width, stamp, sel.level, tuple(sel.sig[str(i)])) for i in old]
        require(len(new) == len(set(new)), "ambiguous-selection", node=n.tag)
        changes.append(dict(tag=n.tag, before=old, after=sorted(new),
                            mapping=list(zip(old, new)), status="unchanged" if old == new else "remapped"))
    geometry.remap_selections(model, geo)
    for change in changes:
        n = model.by_tag(change["tag"])
        require(n.selection.entities == change["after"] and not n.meta.get("lost"), "lost-selection")
    return changes


def topology(geo):
    return digest({level: [[i, geo.signature(level, i), geo.adj_up.get(level, {}).get(i, [])]
                           for i in geo.numbers[level]] for level in ("domain", "boundary")})


def faces(model, ids, project, revision):
    geo, contacts = geometry_at(inputs(model)["wbb"]["si"])
    remap(model, geo)
    stamp = topology(geo)
    scope = dict(project=project, revision=revision, component=ids[model.component.tag],
                 topology=stamp, build=digest([project, revision, stamp, model.component.child("geometry").to_dict()]))
    return dict(**scope, domains=len(geo.numbers["domain"]), boundaries=len(geo.numbers["boundary"]),
                terminals=[dict(ref=dict(**scope, level="boundary", number=i, signature=digest(sig),
                                         owner=ids[sig[7]]), bounds_m=geo.bbox_of["boundary"][i])
                           for i in contacts for sig in [geo.signature("boundary", i)]])


def assign(model, node, field, expression, display):
    if node.kind == "params":
        unit = PARAMETERS.get(field)
        require(unit, "unsupported", field=field)
    else:
        prop = node.type.prop(field)
        require(prop is not None and field_status(model, node, prop) == (True, None), "unsupported", field=field)
        unit = prop.unit
    if display is not None:
        require(display in {u for _, u in quantity_units.CHOICES.get(unit, ())} | {unit}, "display-unit")
        if node.kind == "params" and quantity_units._NUMBER.fullmatch(expression.strip()):
            expression = f"{expression.strip()}[{display}]"
        else:
            try:
                expression = quantity_units.convert_literal(expression, display, unit)
            except (ValueError, OverflowError) as exc:
                raise Error("invalid-expression") from exc
    if node.kind == "params":
        editing.set_parameters(node, {field: expression})
    else:
        node.props[field] = expression


def preview(state, command, agent=False):
    model = model_at(state)
    ids = state["ids"].copy()
    effects = {"results"}
    before = diagnose(model)
    written = set()
    selected = None
    previous_terminal = list(model.by_tag("pot1").selection.entities)
    for change in command.changes:
        n = resolve(model, ids, change.node)
        if change.op == "set":
            target = (change.node, change.field)
            require(target not in written, "duplicate-target")
            written.add(target)
            assign(model, n, change.field, change.expression, change.display_unit)
            if editing.global_change(n):
                effects.update(("geometry", "mesh"))
        elif change.op == "terminal":
            require(selected is None, "duplicate-target")
            require(n.kind == "ec.pot" and n.enabled and not n.type.selection_locked, "unsupported")
            refs = faces(model_at(state), ids, command.project, command.base)["terminals"]
            require(any(f["ref"] == change.face.model_dump() for f in refs), "stale-topology")
            selected = change.face.number
            geo, contacts = geometry_at(before["inputs"]["wbb"]["si"])
            for target, numbers in [(n, [selected]), (n.parent.child("ec.ground"), sorted(set(contacts)-{selected}))]:
                editing.change_selection(target, geo, entities=numbers)
                editing.sign_selection(target, geo)
        else:
            require(not agent, "forbidden")
            require(n.kind == "ec.pot", "unsupported")
            if change.op == "duplicate":
                require(n.enabled and len(n.parent.children) < 10, "unsupported")
                copy = Node.from_dict(n.to_dict())
                copy.tag = model.new_tag(n.type.prefix)
                copy.label = model.new_label(n.type.base_label(), n.parent)
                copy.enabled = False
                ids[copy.tag] = uid()
                n.parent.add(copy)
            else:
                require(not n.enabled, "unsupported")
                del ids[n.tag]
                n.parent.remove(n)
    facts = inputs(model)
    geo, contacts = geometry_at(facts["wbb"]["si"])
    mappings = remap(model, geo, reference_width=facts["wbb"]["si"])
    ec = model.component.child("physics.ec")
    require(set(ec.child("ec.pot").selection.entities + ec.child("ec.ground").selection.entities)
            == set(contacts), "lost-selection")
    require(selected is None or before["inputs"]["wbb"]["si"] == facts["wbb"]["si"], "stale-topology")
    candidate = {"model": model.to_dict(), "ids": ids}
    diff = dict(before=before, after=facts, effects=sorted(effects), mappings=mappings,
                potential_before=previous_terminal, potential_after=list(ec.child("ec.pot").selection.entities),
                changes=[c.model_dump() for c in command.changes], topology=topology(geo),
                nodes_added=sorted(ids.keys()-state["ids"].keys()),
                nodes_removed=sorted(state["ids"].keys()-ids.keys()), estimate=None)
    # New object UUIDs are allocated only for the adopted revision. Hash the semantic tree.
    diff["plan"] = digest([command.project, command.base, digest(state), diff, model.to_dict()])
    return candidate, diff
