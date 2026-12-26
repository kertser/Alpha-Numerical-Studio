"""Bounded, constant-valued native definitions. Tables never extrapolate."""
from __future__ import annotations

import math

import numpy as np

from studio.core import units

from . import domain, modeling
from .contracts import Error, require

KINDS = ("variables", "func.analytic", "func.interp")


def scalar(text, env, expected=None, field="expression"):
    values, dims = env
    modeling.bounded(text)
    try:
        symbols = units.free_symbols(text)
        require(symbols <= values.keys(), "unknown-symbol", field=field, symbols=sorted(symbols-values.keys()))
        value = float(units.evaluate(text, values))
        dim, _, warnings = units.expr_dims(text, dims)
        require(math.isfinite(value) and abs(value) <= 1e12, "range", field=field)
        require(dim is not None and not warnings and (expected is None or dim == units.unit_dims(expected)),
                "dimension", field=field, expected=expected, actual=units.fmt_dim(dim), warnings=warnings)
        return value, dim
    except (ArithmeticError, ValueError, TypeError, SyntaxError, RecursionError) as exc:
        raise Error("invalid-expression", field=field) from exc


def define(model, node, change):
    if node:
        require(node.kind == change.kind, "unsupported-kind")
    else:
        parent = model.component.child("definitions") if change.kind == "variables" else model.global_defs
        node = model.create(change.kind, parent)
    name = change.name
    require("__" not in name and name not in units.CONSTANTS and name not in units.MATH_FUNCS
            and name not in {"x", "y", "z", "t", "T", "V", "freq"}, "reserved-name")
    node.label = name
    if change.kind == "func.interp":
        require(len(change.table) >= 2 and not change.expression, "table")
        node.props.update(fname=name, table=[row.model_dump() for row in change.table])
    else:
        require(not change.table and change.expression.strip(), "incomplete")
        if change.kind == "variables":
            node.props["table"] = [dict(name=name, expr=change.expression)]
        else:
            node.props.update(fname=name, args="x", expr=change.expression)
    return node


def points(node, env):
    xy = [(scalar(r["x"], env), scalar(r["y"], env)) for r in node.get("table")]
    require(all((x[1], y[1]) == (xy[0][0][1], xy[0][1][1]) for x, y in xy), "dimension")
    xs, ys = zip(*[(x[0], y[0]) for x, y in xy])
    require(all(a < b for a, b in zip(xs, xs[1:])), "unordered-table")
    return xs, ys, xy[0][0][1], xy[0][1][1]


def analytic(node, x, env):
    values, dims = env
    return scalar(node.get("expr"), ({**values, "x": x}, {**dims, "x": (units.unit_dims(""), False)}))


def inspect(model):
    env = modeling.parameters(model)
    names = set(env[0])
    facts = {}
    local = ({**env[0]}, {**env[1]})
    for node in model.root.walk():
        if node.kind not in KINDS:
            continue
        if node.kind == "variables":
            row = node.get("table")[0]
            name, expr = row["name"], row["expr"]
            value, dim = scalar(expr, env)
            local[0][name], local[1][name] = value, (dim, False)
            data = dict(si=value, expression=expr, dependencies=sorted(units.free_symbols(expr)))
        else:
            name = node.get("fname")
            if node.kind == "func.interp":
                xs, ys, dx, dim = points(node, env)
                data = dict(table=node.get("table"), interval=[xs[0], xs[-1]], argument=units.fmt_dim(dx),
                            dependencies=sorted({s for row in node.get("table") for v in row.values()
                                                 for s in units.free_symbols(v)}))
            else:
                expr = node.get("expr")
                _, dim = analytic(node, 1., env)
                data = dict(expression=expr, argument="1", dependencies=sorted(units.free_symbols(expr)-{"x"}))
        require(name not in names, "duplicate-name", name=name)
        names.add(name)
        facts[node.tag] = dict(name=name, kind=node.kind, unit=units.fmt_dim(dim), **data)
    return local, facts


def sample(model, ids, cmd):
    env = modeling.parameters(model)
    node = domain.resolve(model, ids, cmd.node)
    a, da = scalar(cmd.start, env)
    b, db = scalar(cmd.end, env)
    require(da == db and a < b, "interval")
    xs = np.linspace(a, b, cmd.count)
    if node.kind == "func.interp":
        x, y, dx, dy = points(node, env)
        require(dx == da, "dimension")
        require(x[0] <= a and b <= x[-1], "outside-table")
        ys = np.interp(xs, x, y).tolist()
    else:
        require(node.kind == "func.analytic" and da == units.unit_dims(""), "unsupported-argument")
        values = [analytic(node, float(x), env) for x in xs]
        dy = values[0][1]
        ys = [y for y, _ in values]
    return dict(x=xs.tolist(), y=ys, x_unit=units.fmt_dim(da), y_unit=units.fmt_dim(dy))
