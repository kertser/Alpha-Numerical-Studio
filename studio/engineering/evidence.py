"""The W2 quantity definition, check and linked data blocks. See experiments/p2/PROTOCOL.md."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from studio.core import elmer, project
from studio.core.results import Solution, topology_to_npz

from .fields import require_native_order
from .contracts import Evidence, digest, require
from .domain import WIDTHS, geometry_at, inputs, topology

FIELD = dict(field="T", unit="K", association="point", frame=0, step=0, configuration="undeformed",
             study="stationary", selection="all domains", dtype="float64", components=1)
PROTOCOL = dict(version="tutorial-busbar/1", quantity=FIELD, source="tests/test_tutorial_busbar.py",
                evaluation="Solution.evaluate and Solution.integrate(average=True)",
                domains=7, minimum_peak_exclusive_K=300, maximum_span_exclusive_K=10,
                widths_mm=list(WIDTHS), trend="strictly decreasing volume mean",
                reference=dict(V0=0.02, Text=293.15, T0=293.15, h=5.0, terminal="upper"))


def check(protocol, row):
    """Run checks at publication only. Do not upgrade old evidence on read."""
    require(protocol == PROTOCOL and row["source"]["quantity"] == FIELD, "evidence-mismatch")
    require(row.get("returncode") == 0 and row.get("execution") == "completed"
            and row.get("criteria") and row.get("protocol") == protocol, "missing-evidence")
    q = row["values"]
    require(all(np.isfinite(list(q.values()))) and q["minimum"] <= q["maximum"], "invalid-values")
    ref = {k: row["conditions"][k] for k in protocol["reference"]}
    applicable = ref == protocol["reference"]
    first = q["width_mm"] == WIDTHS[0]
    tests = {"domains": row["mesh"]["domains"] == protocol["domains"]}
    if applicable and first:
        tests.update(peak=q["maximum"] > protocol["minimum_peak_exclusive_K"],
                     span=q["maximum"]-q["minimum"] < protocol["maximum_span_exclusive_K"])
    passed = all(tests.values())
    supported = (applicable and first and row["convergence"] == "converged"
                 and row.get("diagnostics") == [] and passed)
    return dict(checks=tests, verification="pass" if supported else
                "fail" if not passed else "inconclusive", series="not evaluated",
                physical_validation="unknown", uncertainty="not quantified",
                claim=dict(scope="50 mm tutorial bounds only", supported=supported,
                           evidence=row["source"], limits="No mesh refinement or experimental comparison."))


def series(rows):
    require(len(rows) == len(WIDTHS), "incomplete-series")
    for width, row in zip(WIDTHS, rows):
        Evidence.model_validate(row)
        finding = check(PROTOCOL, row)
        require(finding["verification"] == row["verification"] and not row["diagnostics"]
                and row["source"]["quantity"] == FIELD and row["values"]["width_mm"] == width
                and row["protocol"] == PROTOCOL and row["conditions"] == PROTOCOL["reference"]
                and row["convergence"] == "converged" and row["checks"]["domains"], "evidence-mismatch")
    means = [r["values"]["volume_mean"] for r in rows]
    return dict(protocol=PROTOCOL, sources=[r["source"] for r in rows],
                passed=rows[0]["verification"] == "pass" and all(a > b for a, b in zip(means, means[1:])),
                volume_mean_K=means, physical_validation="unknown")


def mesh_metadata(mesh):
    kinds = {t for blocks in mesh.bulk.values() for t, _ in blocks}
    if mesh.sdim == 1:
        family = "line"
    elif mesh.sdim == 3:
        family = "hexahedron" if kinds == {5} else "tetrahedron"
    elif kinds in ({2, 3}, {9, 10}):
        family = "triangle-quadrilateral"
    else:
        family = "quadrilateral" if kinds in ({3}, {10}) else "triangle"
    return dict(nodes=len(mesh.nodes), domains=len(mesh.bulk), elements=mesh.stats["elements"],
                topology=topology(mesh.geometry), order=mesh.order, family=family)


def convergence(meta, log, *, one_pass=False):
    """Require the iteration evidence for the solver's actual coupling mode."""
    history = elmer.RunState()
    for line in log.splitlines():
        history.feed(line)
    criteria = meta["convergence"]
    required = {s["equation"] for s in criteria["solvers"] if not s["post"]}
    coupled = criteria["ss_maxit"] > 1 or any(s.get("cross_depends") for s in criteria["solvers"] if not s["post"])
    has_coupling_history = any(kind == "SS" and eq.strip().lower() in required
                               for _, eq, kind, _, _ in history.conv)
    # Transient steps and independent frequency points can each run as a
    # one-pass solve. An iterated coupling still needs its SS history.
    iteration_kind = "NS" if one_pass and not coupled and not has_coupling_history else "SS"
    observed = {eq.strip().lower(): {"iteration": it, "relative_change": rel}
                for _, eq, kind, rel, it in history.conv if kind == iteration_kind and np.isfinite(rel)}
    status = meta["status"]
    if status == "converged" and (not required or not required <= observed.keys()
                                  or elmer.convergence_problems(history.conv, criteria)):
        status = "unknown"
    return status, dict(criteria, observed=observed, iteration_kind=iteration_kind)


def temperature(folder, model, mesh, physics):
    import pyvista as pv

    sol = Solution(str(folder))
    meta = sol.meta
    require(meta["returncode"] == 0 and meta["status"] in ("converged", "not converged")
            and meta["convergence"] and meta["physics"] == physics
            and meta["params"] == model.parameters() and sol.kind == "study.stationary"
            and meta["comp"] == model.component.tag and meta["step_index"] == 0
            and len(sol.frames) == 1 and sol.describe("T")[1] == "K", "evidence-mismatch")
    grid = pv.read(sol.frames[0].file)
    values = sol.evaluate("T", 0)
    require_native_order(grid.points, mesh.nodes, mesh.scale)
    require(values.shape == (len(mesh.nodes),) and values.dtype == np.float64 and np.isfinite(values).all()
            and np.array_equal(grid.point_data.get("temperature"), values)
            and np.array_equal(sol.topo.nodes, mesh.nodes), "field-mismatch")
    return sol, values


def measure(folder, model, mesh, intent, work):
    sol, values = temperature(folder, model, mesh, ["ec", "ht"])
    meta = sol.meta
    facts = inputs(model)
    width = facts["wbb"]["si"]
    contacts = geometry_at(width)[1]
    terminal = model.component.child("physics.ec").child("ec.pot").selection.entities
    conditions = {k: facts[k]["si"] for k in ("V0", "h", "T0", "Text")}
    conditions["terminal"] = "upper" if terminal == [contacts[-1]] else "lower"
    data = dict(width_mm=next(w for w in WIDTHS if w * .001 == width), minimum=float(values.min()),
                maximum=float(values.max()), nodal_mean=float(values.mean()),
                volume_mean=float(sol.integrate("T", 0, "domain", None, average=True)))
    archive = work / "result.esm"
    project.save(model, str(archive), str(work))
    blob = archive.read_bytes()
    source = {k: intent[k] for k in ("project", "revision", "study", "run", "attempt", "input_hash")}
    source.update(artifact=digest(blob), field_hash=digest(values.astype("<f8").tobytes()),
                  mesh_hash=digest((Path(folder)/"mesh.npz").read_bytes()), quantity=FIELD)
    status, criteria = convergence(meta, (Path(folder)/"solver.log").read_text(errors="replace"))
    row = dict(source=source, values=data, conditions=conditions, mesh=mesh_metadata(mesh),
               protocol=intent["protocol"], execution="completed", returncode=meta["returncode"],
               convergence=status, criteria=criteria, diagnostics=meta["diagnostics"],
               environment=meta["computational_environment"], elapsed=meta["elapsed"])
    row.update(check(row["protocol"], row))
    block = dict(id=intent["attempt"], revision=1, origin="simulation", source=source, data=[data],
                 status="draft", caption="Stationary busbar temperatures", linked=True,
                 chart=dict(x="width_mm", series=["volume_mean", "maximum"], scale="linear", interpolation="none"),
                 table=dict(columns=list(data), precision=6),
                 units={k: "mm" if k == "width_mm" else "K" for k in data})
    row["block"] = block
    Evidence.model_validate(row)
    return row, blob


def mesh_record(mesh, work):
    path = work / "mesh.npz"
    topology_to_npz(mesh, path)
    blob = path.read_bytes()
    return dict(mesh=mesh_metadata(mesh), artifact=digest(blob), execution="mesh-built"), blob
