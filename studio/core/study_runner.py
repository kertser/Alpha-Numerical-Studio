"""Compute a study: (parametric sweep) x (study steps) -> mesh, SIF, ElmerSolver run, solution folder.

Blocking by design; the GUI runs it in a worker thread and receives events through
``on_event(kind, payload)``. ``stop()`` kills the running solver process.
"""
from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

import numpy as np

from . import contact_coulomb, contact_joule, units
from .backends import study_backend
from .builder import explicit_step_refusal, physics_nodes, step_components, study_steps, study_sweep
from .elmer import (ElmerInstall, RunState, parallel_problem, partition_command, result_files, solver_command,
                    write_case)
from .meshing import build_mesh
from .model import Model, Node
from .results import Solution, has_uniform_acoustic_mode, mode_shape_problems, topology_to_npz, write_solution_meta
from .sif import build_sif, parse_list
from .solver_runtime import elmer_environment, elmer_mpi_problem
from .update_activity import protect_simulation


def physics_ancestor(node: Node) -> Node | None:
    """Return the physics.* ancestor of *node*, or None if not under a physics interface."""
    n = node
    while n is not None:
        if n.kind.startswith("physics."):
            return n
        n = n.parent
    return None


def sweep_combinations(model: Model, sweep: Node | None) -> list[dict]:
    """Parameter overrides (SI) for each run of a Parametric Sweep: [{}] without a sweep.

    The first parameter comes from the node's own fields, further ones from its 'More parameters' table;
    'specified' pairs the i-th values (lists must be equally long), 'all' takes every combination."""
    if sweep is None or not str(sweep.get("pname", "")).strip():
        return [{}]
    known = dict(model.parameter_rows())
    rows = [(sweep.get("pname"), sweep.get("pvalues", ""), sweep.get("punit", ""))]
    rows += [(r.get("name", ""), r.get("values", ""), r.get("unit", "")) for r in (sweep.get("more") or [])
             if str(r.get("name", "")).strip()]
    lists = []
    for name, vals, unit in rows:
        name = str(name).strip()
        if name not in known:
            raise RuntimeError(f"Parametric Sweep: '{name}' is not a global parameter")
        v = parse_list(vals, model.parameters())
        if not v:
            raise RuntimeError(f"Parametric Sweep: empty value list for '{name}'")
        u = str(unit or "").strip()
        lists.append((name, [units.to_si(x, u) if u else x for x in v]))
    if sweep.get("stype", "specified") == "all":
        combos = [{}]
        for name, vals in lists:
            combos = [{**c, name: v} for c in combos for v in vals]
        return combos
    n = len(lists[0][1])
    if any(len(vals) != n for _nm, vals in lists):
        raise RuntimeError("Parametric Sweep: specified combinations need value lists of equal length")
    return [{name: vals[i] for name, vals in lists} for i in range(n)]


def component_dir(model: Model, study_dir: str, comp_tag: str) -> str:
    """Where a component's solutions of a study go: the study folder for the first component (as files written
    before several components existed), a subfolder named after the component for the others."""
    comps = model.components()
    return study_dir if not comps or comps[0].tag == comp_tag else os.path.join(study_dir, comp_tag)


_XREF = re.compile(r"(?<![\w.])(comp\w*)\.(\w+)(\()?")

# Elmer's keyword-checking messages (ModelDescription.F90, CheckKeyWord): a keyword
# was not found in the section it was used in ("Unlisted keyword"), given the wrong
# type ("is given wrong type"), or a section is not referenced by any body
# ("not used in any Body"). With "Check Keywords Warn" (what sif.py writes) Elmer
# keeps running, so these are user-visible warnings that an emitted SIF keyword is
# being ignored by the solver -- exactly the silent-ignore this guard prevents.
_KEYWORD_PROBLEM = re.compile(
    r"Unlisted keyword:|is given wrong type:|not used in any Body", re.IGNORECASE
)
_UNLISTED_IN_VALUES = re.compile(
    r"Unlisted keyword:\s*\[([^\]]*)\]\s*in section:\s*\[(?:initial|boundary) condition", re.IGNORECASE)
_VARIABLE = re.compile(r"^\s+Variable\s*=\s*(.+?)\s*$", re.M)
_UNLISTED_IN_BODY_FORCE = re.compile(r"Unlisted keyword:\s*\[([^\]]*)\]\s*in section:\s*\[body force", re.IGNORECASE)
_CIRCUIT_SOURCE = re.compile(r'^\s*\$\s*C\.\d+\.source\.\d+\s*=\s*"([^"]+)"', re.M)


def solver_variables(sif_text: str) -> set[str]:
    """The names (lower case) of the variables the solvers of a SIF solve: `-dofs 2 Displacement` gives
    displacement, `Flow Solution[Velocity:2 Pressure:1]` gives flow solution."""
    out = set()
    for v in _VARIABLE.findall(sif_text):
        v = re.sub(r"\[.*\]$", "", v.strip())
        v = re.sub(r"^(?:-\w+(?:\s+\d+)?\s+)+", "", v)
        out.add(v.strip().lower())
    return out


def circuit_sources(sif_text: str) -> set[str]:
    """The body-force keywords (lower case) that carry the values of a SIF's circuit sources.  The circuit
    definition names each source (``$ C.1.source.1 = "vsource1"``) and CircuitsAndDynamics reads the body-force
    keyword of that name, ``<name> re`` and ``<name> im`` in a frequency study: names chosen by the model, which
    SOLVER.KEYWORDS cannot list."""
    out = set()
    for name in _CIRCUIT_SOURCE.findall(sif_text):
        name = name.strip().lower()
        out |= {name, f"{name} re", f"{name} im"}
    return out


def keyword_problems(lines, variables=(), seen: set | None = None, sources=()) -> list[str]:
    """Return the solver.log lines that report a keyword as not found / not used / wrong type, each once.
    Used both live (in :meth:`_run_elmer`) and by tests.

    A value given in an Initial or Boundary Condition under the name of a variable the solvers solve for (`u` of a
    Coefficient Form PDE, `phil` of a Current Distribution) is not a keyword Elmer could list in SOLVER.KEYWORDS,
    and Elmer reads it: those lines are left out; pass the names from :func:`solver_variables`.  The same holds for
    the body-force keyword of a circuit source, which the circuit definition names: pass :func:`circuit_sources`.
    A line that repeats (a parallel run reports it once per partition) is returned once; *seen* carries that memory
    from one call to the next."""
    names = {v.lower() for v in variables}
    source_names = {s.lower() for s in sources}
    seen = set() if seen is None else seen
    out = []
    for ln in lines:
        if not _KEYWORD_PROBLEM.search(ln):
            continue
        m = _UNLISTED_IN_VALUES.search(ln)
        if m and m.group(1).strip().lower() in names:
            continue
        m = _UNLISTED_IN_BODY_FORCE.search(ln)
        if m and m.group(1).strip().lower() in source_names:
            continue
        key = ln.strip()
        if key not in seen:
            seen.add(key)
            out.append(ln)
    return out


def cross_references(model: Model, comp: Node, step: Node | None = None) -> list[tuple[str, str, str, str]]:
    """References from *comp*'s settings to other components: [(text, component tag, name, argument)]; the
    argument is None for a plain name (comp1.T), which equations cannot use. Only enabled features are scanned.
    If *step* is given, only features from physics interfaces active in that study step are scanned."""
    tags = {c.tag for c in model.components()}
    out, seen = [], set()

    def scan(text: str):
        for m in _XREF.finditer(text):
            ctag = m.group(1)
            if ctag not in tags or ctag == comp.tag:
                continue
            if m.group(3):                                  # an operator call: take its parenthesized argument
                depth, i = 1, m.end()
                while i < len(text) and depth:
                    depth += text[i] == "("
                    depth -= text[i] == ")"
                    i += 1
                full, arg = text[m.start():i], text[m.end():i - 1]
            else:
                full, arg = m.group(0), None
            if full not in seen:
                seen.add(full)
                out.append((full, ctag, m.group(2), arg))

    def walk(v):
        if isinstance(v, str):
            if "comp" in v:
                scan(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)

    # Determine active physics tags for this component in the given step
    active_physics_tags = None
    if step is not None:
        sel = step.props.get("physics", {}) or {}
        active_physics_tags = {ph.tag for ph in physics_nodes(model, comp) if ph.enabled and sel.get(ph.tag, True)}

    for n in comp.walk():
        if not getattr(n, "enabled", True):
            continue
        # Skip features from physics not active in the study step
        if active_physics_tags is not None:
            ph = physics_ancestor(n)
            if ph is not None and ph.tag not in active_physics_tags:
                continue
        walk(n.props)
    return out


def component_order(model: Model, step: Node | None = None) -> list[Node]:
    """Components in solving order for *step*: one whose expressions use another component's results comes after it.
    A circular use is an error naming the components. If *step* is given, only cross-references from physics
    active in that step are considered."""
    comps = model.components()
    deps = {c.tag: {t for _f, t, _n, _a in cross_references(model, c, step)} for c in comps}
    order, state = [], {}

    def visit(c, path):
        if state.get(c.tag) == 2:
            return
        if state.get(c.tag) == 1:
            cyc = path[path.index(c.tag):] + [c.tag]
            raise RuntimeError("Components use each other's results in a circle: " + " -> ".join(cyc)
                               + ". One-way couplings between components only.")
        state[c.tag] = 1
        for t in sorted(deps[c.tag]):
            visit(next(x for x in comps if x.tag == t), path + [c.tag])
        state[c.tag] = 2
        order.append(c)
    for c in comps:
        visit(c, [])
    return order


def cross_values(model: Model, comp: Node, solved: dict, overrides=None) -> dict:
    """Values of the other components' coupling operators *comp* uses (comp1.aveop1(T)), evaluated on their
    solutions of this run. Returned as {"__xrefs__": {text: value}} for the Elmer input of *comp*."""
    refs = cross_references(model, comp)
    if not refs:
        return {}
    from .nodes import bind_results
    from .results import Solution
    vals = {}
    for full, ctag, name, arg in refs:
        other = next(c for c in model.components() if c.tag == ctag)
        if arg is None:
            raise RuntimeError(f"{comp.label} uses {full}: a field of {other.label} cannot enter the equations of "
                               f"another component; use a coupling operator of {other.label}, e.g. "
                               f"{ctag}.aveop1(...) (Definitions > Component Couplings)")
        if ctag not in solved:
            raise RuntimeError(f"{comp.label} uses {full}, but {other.label} is not solved before it in this study "
                               "(solve both components in the study, or in an earlier step)")
        with model.scoped(other):
            sol = Solution(solved[ctag])
            sol = bind_results(model, sol)
            if name not in getattr(sol, "operators", {}):
                raise RuntimeError(f"{comp.label} uses {full}: {other.label} has no coupling operator '{name}'")
            v = sol.evaluate(f"{name}({arg})", sol.frame_index("last"))
        vals[full] = float(np.ravel(v)[0])
    return {"__xrefs__": vals}


def initial_solution(model: Model, workdir: str, step: Node, comp: Node, mesh) -> str | None:
    """The restart file of the study a step takes its initial values from (Values of Dependent Variables >
    Solution), for *comp*: its last solution, which must be on the same mesh. None when the step has no such
    setting."""
    tag = str(step.get("initsol", "") or "")
    if not tag:
        return None
    src = model.by_tag(tag)
    if src is None:
        raise RuntimeError(f"{step.label}: the study it takes initial values from no longer exists")
    folders = sorted(glob.glob(os.path.join(component_dir(model, os.path.join(workdir, tag), comp.tag), "sol_*_*")),
                     key=lambda p: tuple(int(x) for x in re.findall(r"\d+", os.path.basename(p))))
    folders = [f for f in folders if os.path.isfile(os.path.join(f, "mesh", "restart.result"))]
    if not folders:
        raise RuntimeError(f"{step.label} starts from {src.label}, which has no solution of {comp.label}: "
                           f"compute {src.label} first")
    last = folders[-1]
    try:
        old = np.load(os.path.join(last, "mesh.npz"))["nodes"]
        same = old.shape == np.shape(mesh.nodes) and np.allclose(old, mesh.nodes, rtol=0,
                                                                  atol=1e-9 * (np.ptp(old) or 1))
    except Exception:  # noqa: BLE001
        same = False
    if not same:
        raise RuntimeError(f"{step.label} starts from {src.label}, whose solution is on another mesh: compute "
                           f"{src.label} again with the current mesh")
    return os.path.join(last, "mesh", "restart.result")


def study_order(model: Model) -> list[Node]:
    """Studies in the order their dependencies need: one that starts from another study's solution after it.
    A circle is an error."""
    sts = model.studies()
    deps = {st.tag: {str(s.get("initsol", "") or "") for s in st.children} - {"", st.tag} for st in sts}
    order, state = [], {}

    def visit(st, path):
        if state.get(st.tag) == 2:
            return
        if state.get(st.tag) == 1:
            raise RuntimeError("Studies start from each other's solutions in a circle: "
                               + " -> ".join(path[path.index(st.tag):] + [st.tag]))
        state[st.tag] = 1
        for t in sorted(deps[st.tag]):
            src = model.by_tag(t)
            if src is not None:
                visit(src, path + [st.tag])
        state[st.tag] = 2
        order.append(st)
    for st in sts:
        visit(st, [])
    return order


class StudyCancelled(Exception):
    pass


class CurrentControl:
    """An Electrode Surface with a total current (COMSOL: Electrode phase potential condition, Total current): the
    study adjusts the electrode's potential phis_<tag> by secant steps until the current entering the electrolyte
    through it, cd.<tag>.Itot (the sum of the nodal reactions), is the set one.  The current rises with the potential
    (anodic positive).  One such electrode per component, in stationary studies."""
    MAXIT, STEP, MAXSTEP = 40, 0.05, 0.5

    def __init__(self, model, comp, step, overrides, *, allow_deforming=False):
        es = [f for ph in comp.children if ph.kind == "physics.cd" and ph.enabled for f in ph.children
              if f.kind == "cd.es" and f.enabled and f.get("control", "potential") in ("current", "avg_current")]
        self.node = es[0] if es else None
        if self.node is None:
            return
        if len(es) > 1:
            raise RuntimeError(f"{es[1].label}: one electrode per component can use current control. Give the "
                               "others an electric potential")
        if step.kind != "study.stationary" and not allow_deforming:
            raise RuntimeError(f"{self.node.label}: a current-controlled electrode needs a Stationary study step")
        params = model.parameters({k: v for k, v in (overrides or {}).items() if not isinstance(v, dict)})
        ev = lambda e: float(np.real(units.evaluate(str(e), params)))  # noqa: E731
        self.average = self.node.get("control") == "avg_current"
        self.unit_label = "A/m^2" if self.average else "A"
        self._base_params = params
        self._last_slope = None
        self.phi = ev(self.node.get("phis", "0[V]"))
        self.param = f"phis_{self.node.tag}"
        self.tried: list[tuple[float, float]] = []
        self.model = model
        self.begin_step(0.)

    def begin_step(self, t):
        expr = self.node.get("iavg", "100[A/m^2]") if self.average else self.node.get("Iset", "0[A]")
        self.target = float(np.real(units.evaluate(str(expr), {**self._base_params, "t": float(t)})))
        if not np.isfinite(self.target):
            raise RuntimeError("Invalid electrode current target")
        self.tried = []

    def overrides(self, base):
        return {**(base or {}), self.param: self.phi}

    def measure(self, folder, mesh) -> float:
        from .nodes import bind_results
        from .results import Solution
        sol = bind_results(self.model, Solution(folder), mesh.geometry)
        fi = sol.frame_index("last")
        total = float(np.nanmean(sol.evaluate(f"cd.{self.node.tag}.Itot", fi)))
        return self.observable(sol, fi, total)

    def observable(self, sol, fi, total):
        if not self.average:
            return total
        from .model import selection_entities
        boundaries = sorted(selection_entities(self.node, sol.meta))
        area = sol.integrate("1", fi, "boundary", boundaries, revolved=bool(sol.meta.get("axi")))
        if not np.isfinite(area) or area <= 0:
            raise RuntimeError(f"{self.node.label}: zero electrode area for average current density control")
        return total / area

    def update(self, current: float) -> bool:
        """Record the current at the present potential; True when it is the set one, else take the next step."""
        self.tried.append((self.phi, current))
        f = current - self.target
        if abs(f) <= max(1e-6 * abs(self.target), 1e-12 * max(abs(current), 1.0)):
            return True
        if len(self.tried) >= self.MAXIT:
            raise RuntimeError(f"{self.node.label}: the target {self.target:.6g} {self.unit_label} was not reached in "
                               f"{self.MAXIT} solves (last {current:.6g} {self.unit_label} at {self.phi:.6g} V)")
        step = -self.STEP if f > 0 else self.STEP
        if len(self.tried) > 1:
            (p0, i0), (p1, i1) = self.tried[-2], self.tried[-1]
            slope = (i1 - i0) / (p1 - p0) if p1 != p0 else 0.0
            if slope > 0 and np.isfinite(slope):
                self._last_slope = slope
                step = -f / slope
        elif self._last_slope:
            step = -f / self._last_slope
        self.phi += float(np.clip(step, -self.MAXSTEP, self.MAXSTEP))
        return False


class StudyRunError(RuntimeError):
    """A solver run ended without a usable result. Carries the status ("failed" or "not converged"), the case folder
    (kept: its meta.json holds status and diagnostics; None when there is none) and the diagnostics, so the
    headless CLI can report them as JSON with exit code 1 instead of an internal error (3)."""

    def __init__(self, message: str, status: str = "failed", folder: str | None = None,
                 diagnostics: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.folder = folder
        self.diagnostics = list(diagnostics or [])


class StudyNotConverged(StudyRunError):
    """Iterations reached their maximum without meeting the tolerance (the solution folder is kept, its meta.json
    says status 'not converged' with the diagnostics). A run that failed is a StudyRunError, not a
    StudyNotConverged."""

    def __init__(self, message: str, status: str = "not converged", folder: str | None = None,
                 diagnostics: list[str] | None = None):
        super().__init__(message, status, folder, diagnostics)


def judge_run(rs, sif_meta, folder, label) -> tuple[str, list[str]]:
    """The status of one ElmerSolver run: ('failed', [message]) when Elmer stopped or wrote no result,
    ('not converged', [problems]) when nonlinear or coupling iterations ran out, else ('converged', [])."""
    from .elmer import convergence_problems
    if getattr(rs, "returncode", 0) != 0 or not result_files(folder):
        said = [e for e in rs.errors if "ERROR::" in e or "Numerical Error" in e]   # Elmer's message
        err = (said or rs.errors or [f"ElmerSolver exited with code {getattr(rs, 'returncode', '?')}"])[-1]
        return "failed", [f"{label}: {err}"]
    problems = convergence_problems(rs.conv, sif_meta.get("convergence"))
    return ("not converged", [f"{label}: {p}" for p in problems]) if problems else ("converged", [])


class StudyRunner:
    def __init__(self, model: Model, study: Node, workdir: str, inst: ElmerInstall | None, on_event=None,
                 mesh_cache=None, *, foam=None, lease_fds=(), initial_restart=None):
        self.model = model
        self.study = study
        self.workdir = workdir
        self.inst = inst.snapshot() if inst is not None else None
        self.foam = foam.snapshot() if foam is not None else None
        self.initial_restart = initial_restart
        self._solver_environments = {}
        self._axial_current_factor = None
        self.on_event = on_event or (lambda k, p: None)
        self._proc: subprocess.Popen | None = None
        self._stop = threading.Event()
        self.lease_fds = lease_fds
        self.mesh_cache = mesh_cache
        self.folders: list[str] = []
        self._killer = None                # a backend's own process-tree kill (OpenFOAM runs under bash)

    def emit(self, kind, payload=None):
        try:
            self.on_event(kind, payload)
        except Exception:
            pass

    def stop(self):
        self._stop.set()
        if self._killer is not None:
            try:
                self._killer()
            except Exception:
                pass
        p = self._proc
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass

    def request_stop(self):
        """Cooperative cancellation for the externally supervised runner."""
        self._stop.set()
        process = self._proc
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass

    def study_dir(self) -> str:
        return os.path.join(self.workdir, self.study.tag)

    @protect_simulation
    def run(self) -> list[str]:
        try:
            return self._run()
        finally:
            if self._swept_named:       # named selections follow the geometry; put them back on the unswept one
                from .geometry import build_geometry
                for comp in self.model.components():
                    try:
                        with self.model.scoped(comp):
                            build_geometry(self.model, display=False)
                    except Exception:
                        pass

    @property
    def _swept_named(self) -> bool:
        sweep = study_sweep(self.study)
        return sweep is not None and any(n.selection is not None and n.selection.named for n in self.model.root.walk())

    def comp_dir(self, comp: Node) -> str:
        return component_dir(self.model, self.study_dir(), comp.tag)

    def _run(self) -> list[str]:
        if study_backend(self.study) == "openfoam":
            from .backends.openfoam.runner import FoamStudy
            return FoamStudy(self).run()
        if study_backend(self.study) == "nastran":
            from .backends.nastran.runner import NastranStudy
            return NastranStudy(self).run()
        if study_backend(self.study) == "opencourant":
            from .backends.opencourant import OpCourantStudy
            return OpCourantStudy(self).run()
        if study_backend(self.study) == "optical":
            from .ray_optics import OpticalStudy
            return OpticalStudy(self).run()
        why = explicit_step_refusal(self.study, "Elmer")
        if why:
            raise RuntimeError(why)
        if self.inst is None:
            raise RuntimeError("Elmer was not found. Set the Elmer installation folder in Preferences.")
        steps = study_steps(self.study)
        if not steps:
            raise RuntimeError(f"{self.study.label} has no study steps")
        sweep = study_sweep(self.study)
        combos = sweep_combinations(self.model, sweep)
        pname = next(iter(combos[0]), None) if combos[0] else None
        values = [c.get(pname) if pname else None for c in combos]
        sdir = self.study_dir()
        if os.path.isdir(sdir):
            shutil.rmtree(sdir, ignore_errors=True)
        os.makedirs(sdir, exist_ok=True)
        # the components each step solves, ordered so that a component whose expressions use another's results
        # (comp1.aveop1(T)) is solved after it
        plan = [[c for c in component_order(self.model, step) if c in step_components(self.model, step)] for step in steps]
        order_max = max((len(component_order(self.model, step)) for step in steps), default=1)
        increments = 1
        if len(steps) == 1 and steps[0].kind == "study.stationary" and len(plan[0]) == 1:
            active = physics_nodes(self.model, plan[0][0])
            if len(active) == 1 and active[0].kind == "physics.solid" and active[0].get("nlgeom"):
                configs = self.study.child("study.solvers")
                setting = next((cfg for cfg in configs.children if cfg.get("physics") == active[0].tag), None) if configs else None
                if setting:
                    increments = max(1, min(24, int(setting.meta.get("load_increments", 1))))
        load_work = tempfile.mkdtemp(prefix="_structural-load-", dir=self.workdir) if increments > 1 else None
        total = max(1, len(values) * sum(len(p) for p in plan) * increments)
        job = 0
        t_start = time.time()
        reuse = sweep is not None and len(values) > 1 and sweep.get("reuse", "auto") != "off"
        previous: dict = {}         # (component, step index) -> (restart file, mesh nodes) of the last sweep run
        cache = self.mesh_cache if isinstance(self.mesh_cache, dict) else (
            {self.model.components()[0].tag: self.mesh_cache} if self.mesh_cache is not None and self.model.components()
            else {})
        stages = ((vi, increment) for vi in range(len(values)) for increment in range(1, increments+1))
        for vi, increment in stages:
            val = values[vi]
            factor = increment/increments
            final_increment = increment == increments
            overrides = dict(combos[vi]) if combos[vi] else None
            if pname and increment == 1:
                desc = ", ".join(f"{k} = {v:g}" for k, v in combos[vi].items())
                self.emit("message", f"Parametric sweep: {desc}  ({vi + 1}/{len(values)})")
                self.emit("sweep", f"{desc} ({vi + 1}/{len(values)})")
            if increment == 1:
                meshes = {}
                load_history = []
            if increments > 1:
                self.emit("load-step", (increment, increments))
            solved: dict = {}                      # component tag -> its latest solution folder in this run
            for si, step in enumerate(steps):
                if self._stop.is_set():
                    raise StudyCancelled()
                for comp in plan[si]:
                    with self.model.scoped(comp):
                        if comp.tag not in meshes:
                            self.emit("progress", (job / total, f"Meshing {comp.label}" if order_max > 1 else "Meshing"))
                            if overrides is None and comp.tag in cache:
                                mesh = cache[comp.tag]
                            else:
                                mesh = build_mesh(self.model, overrides, inst=self.inst)
                                mesh.comp_tag = comp.tag
                                self.emit("mesh", mesh)
                                for m in mesh.messages:
                                    self.emit("message", m)
                            meshes[comp.tag] = mesh
                            st = mesh.stats
                            self.emit("message", (f"{comp.label}: " if order_max > 1 else "")
                                      + f"Mesh: {st['elements']} domain elements, {st['boundary_elements']} boundary "
                                      f"elements, {st['nodes']} nodes (order {st['order']}).")
                        mesh = meshes[comp.tag]
                        xvals = cross_values(self.model, comp, solved, overrides)
                        step_overrides = {**(overrides or {}), **xvals} or None
                        if xvals:
                            self.emit("message", f"{comp.label}: " + ", ".join(
                                f"{k} = {v:.6g}" for k, v in xvals["__xrefs__"].items()))
                        folder = os.path.join(self.comp_dir(comp), f"sol_{vi}_{si}")
                        if not final_increment:
                            folder = os.path.join(load_work, f"{vi}_{increment}")
                        from .deforming import DeformingRun, deforming_setup
                        dsetup = deforming_setup(self.model, step)
                        if dsetup is not None:                     # deforming electrodes: one solve per time step
                            os.makedirs(folder, exist_ok=True)
                            DeformingRun(self, dsetup, step, mesh, folder, step_overrides, combos[vi], (pname, val)).run()
                            self.folders.append(folder)
                            job += 1
                            self.emit("progress", (job / total, "Done"))
                            solved[comp.tag] = folder
                            continue
                        cont = None
                        prev = previous.get((comp.tag, si)) if increment > 1 or increments == 1 else None
                        if (reuse or increments > 1) and step.kind == "study.stationary":
                            same = prev is not None and prev[1].shape == np.shape(mesh.nodes) and \
                                np.allclose(prev[1], mesh.nodes, rtol=0, atol=1e-12 * (np.ptp(prev[1]) or 1))
                            cont = "reuse" if same and os.path.exists(prev[0]) else "save"
                        if increment > 1 and cont != "reuse":
                            raise StudyRunError(f"Load increment {increment}: the previous restart is unavailable",
                                                "failed", folder)
                        ctrl = CurrentControl(self.model, comp, step, step_overrides)
                        while True:                    # once, or until a total-current electrode carries its current
                            if ctrl.node is not None:
                                step_overrides = ctrl.overrides(step_overrides)
                            init = self.initial_restart or initial_solution(self.model, self.workdir, step, comp, mesh)
                            options = dict(continuation=cont, save_restart=True, initial_restart=init is not None,
                                           nproc=self.nproc, structural_load_factor=factor)
                            currents = comp.child("physics.ec")
                            if (comp.get("sdim") == "2Daxi" and currents and currents.enabled
                                    and step.props.get("physics", {}).get(currents.tag, True)):
                                options["axial_current_factor"] = self._check_axial_current(step, job, total)
                            sif_args = (self.model, self.study, step, mesh.geometry, len(mesh.nodes), step_overrides)
                            sif = build_sif(*sif_args, **options)
                            automatic = [pair for pair in sif.meta.get("mechanical_contacts", ()) if "coulomb" in pair]
                            if automatic and (len(automatic) != 1 or increments > 1 or cont == "reuse" or init is not None):
                                message = "Automatic Coulomb contact needs one pair and a fresh stationary load."
                                raise StudyRunError(message, "failed", folder, [message])
                            predictor_potential = None
                            if (sif.meta.get("electrical_contacts")
                                    and {self.model.by_tag(tag).kind for tag in sif.meta["physics"]} ==
                                    {"physics.ec", "physics.ht"} and not (
                                        sif.meta.get("contact_conductivity_feedback") or sif.meta.get("contact_transient_feedback")
                                    )):
                                joint_heat, predictor_hash, predictor_potential = self._contact_heat(
                                    sif_args, sif.meta["electrical_contacts"], mesh, step, job, total,
                                    sif.meta.get("contact_joule_drive"))
                                sif = build_sif(*sif_args, **options, contact_heat=joint_heat)
                                sif.meta["contact_potential_sha256"] = predictor_hash
                            for w in sif.meta.get("warnings", []):
                                self.emit("warning", w)
                            write_case(folder, mesh.to_elmer(), sif.text)
                            if predictor_potential is not None:
                                np.save(os.path.join(folder, "contact-potential.npy"), predictor_potential, allow_pickle=False)
                            if init is not None:
                                shutil.copyfile(init, os.path.join(folder, "mesh", "initial.result"))
                                label = ("archived temperature" if self.initial_restart else
                                         self.model.by_tag(step.get("initsol")).label)
                                self.emit("message", f"{step.label}: initial values from {label}")
                            if cont == "reuse":
                                shutil.copyfile(prev[0], os.path.join(folder, "mesh", "previous.result"))
                                previous_case = "load increment" if increments > 1 else "parameter"
                                self.emit("message", f"{step.label}: starting from the previous {previous_case}'s solution")
                            topology_to_npz(mesh, os.path.join(folder, "mesh.npz"))
                            self.emit("message", f"{step.label}: solving {', '.join(sif.meta['physics'])} "
                                                 f"(case folder {folder})")
                            if step.kind == "study.time":           # probes follow the output steps as they are written
                                live = dict(sif.meta, comp=comp.tag, tunit=step.get("tunit", "s"))
                                tfac = units.unit_info(live["tunit"])[0]
                                live["times"] = [t / tfac for t in live.get("times", [])]
                                self.emit("live", (folder, live))
                            rs = self._run_elmer(folder, step, job, total, solver_variables(sif.text), circuit_sources(sif.text))
                            if sif.meta.get("contact_conductivity_feedback"):
                                sif, rs = self._contact_feedback(sif_args, options, mesh, step, folder, sif, rs, job, total)
                            if automatic:
                                sif, rs = self._automatic_contact(
                                    sif_args, options, mesh, step, folder, sif, rs, automatic[0], job, total)
                            meta = dict(sif.meta)
                            meta["selections"] = {n.tag: list(n.selection.entities) for n in self.model.root.walk()
                                                  if n.selection is not None and n.selection.named}
                            # the geometry selections themselves, so that results made later (a Line Graph on a Box Selection)
                            # resolve them as this run's geometry did
                            for tag, (_lvl, ents) in getattr(mesh.geometry, "named", {}).items():
                                meta["selections"].setdefault(tag, [int(e) for e in ents])
                            meta.update({"comp": comp.tag, "xrefs": xvals.get("__xrefs__", {}),
                                         "eigen": rs.eigen, "sweep_param": pname, "sweep_value": val,
                                         "sweep_params": dict(combos[vi]) if combos[vi] else {},
                                         "step_index": si, "sweep_index": vi, "tunit": step.get("tunit", "s"),
                                         "returncode": getattr(rs, "returncode", None), "elapsed": time.time() - t_start})
                            if facet_buckling := meta.get("facet_shell_buckling"):
                                # FacetShellSolve assembles the membrane resultants with the opposite eigenvalue
                                # convention to the load multiplier shown in Study.
                                meta["native_eigen"] = list(rs.eigen)
                                meta["eigen"] = [-value for value in rs.eigen]
                            if meta.get("acoustic_modes") == "hard" and rs.eigen and has_uniform_acoustic_mode(folder):
                                meta["native_acoustic_eigen"] = list(rs.eigen)
                                meta["eigen"] = [0., *rs.eigen[1:]]
                            if step.kind == "study.time":
                                tfac = units.unit_info(step.get("tunit", "s"))[0]
                                meta["times"] = [t / tfac for t in meta.get("times", [])]
                            status, diagnostics = judge_run(rs, sif.meta, folder, step.label)
                            shapes = []
                            if step.kind == "study.eigen" and status != "failed":
                                # eigenvalues without mode shapes: say so, the plots would show zeros as a result
                                shapes = [f"{step.label}: {p}" for p in mode_shape_problems(
                                    folder, len(rs.eigen), facet_eigen=rs.eigen if facet_buckling else ())]
                                diagnostics = diagnostics + shapes
                            meta.update({"status": status, "diagnostics": diagnostics,
                                         # provenance: the inputs this solution was computed from (results evaluate with these
                                         # parameter values, not later edits of the model)
                                         "params": dict(self.model.parameters(overrides))})
                            processes = getattr(rs, "processes", self.nproc)
                            if processes not in self._solver_environments:
                                self._solver_environments[processes] = elmer_environment(self.inst, processes)
                            meta["computational_environment"] = self._solver_environments[processes]
                            if ctrl.node is not None:            # the potential this solution was computed with
                                meta["params"][ctrl.param] = ctrl.phi
                            if increments > 1 and status == "converged":
                                trace = [row for row in rs.conv if row[2] == "NS"]
                                entry = dict(factor=factor)
                                if trace:
                                    entry.update(iterations=trace[-1][-1], relative_change=trace[-1][3])
                                load_history.append(entry)
                                if final_increment:
                                    meta["load_continuation"] = load_history
                            write_solution_meta(folder, meta)
                            with open(os.path.join(folder, "model.json"), "w") as f:
                                f.write(self.model.to_json())
                            with open(os.path.join(folder, "solver.log"), "w", errors="replace") as f:
                                f.write("\n".join(rs.lines))
                            if increments > 1 and status != "converged":
                                message = f"Load increment {increment}/{increments} at {factor:.1%}"
                                notes = [message + ". " + line for line in diagnostics]
                                raise StudyRunError(notes[0] if notes else message, status, folder, notes)
                            if status == "failed":
                                raise StudyRunError(diagnostics[0] or f"{label}: solver run failed",
                                                    "failed", folder, diagnostics)
                            for d in shapes:
                                self.emit("warning", f"NO MODE SHAPE: {d}")
                            if status == "not converged":
                                if self.study.get("nonconv", "stop") != "keep":
                                    raise StudyNotConverged("; ".join(diagnostics) + ". Raise the maximum number of iterations "
                                                        "or the damping in the study's Solver Configurations, or choose to "
                                                        "keep unconverged solutions in the study settings.",
                                                        "not converged", folder, diagnostics)
                                for d in diagnostics:
                                    self.emit("warning", f"NOT CONVERGED: {d}")
                            if ctrl.node is None:
                                break
                            current = ctrl.measure(folder, mesh)
                            self.emit("message", f"{ctrl.node.label}: phis = {ctrl.phi:.6g} V gives {current:.6g} {ctrl.unit_label} "
                                                  f"(set: {ctrl.target:.6g} {ctrl.unit_label})")
                            if ctrl.update(current):
                                break
                        if final_increment:
                            self.folders.append(folder)
                        if cont:
                            previous[(comp.tag, si)] = (os.path.join(folder, "mesh", "restart.result"), np.array(mesh.nodes, float))
                        job += 1
                        self.emit("progress", (job / total, "Done"))
                        if rs.eigen:
                            import math
                            fs = ", ".join(f"{math.sqrt(abs(l)) / (2 * math.pi):.6g}" for l in rs.eigen)
                            self.emit("message", f"Eigenfrequencies (Hz): {fs}")
                        solved[comp.tag] = folder
        if load_work:
            shutil.rmtree(load_work, ignore_errors=True)
        self.emit("message", f"Solution time: {time.time() - t_start:.1f} s")
        return self.folders

    def _contact_feedback(self, sif_args, options, mesh, step, folder, sif, result, job, total):
        contacts = sif.meta["electrical_contacts"]
        revolved = sif.meta["axi"]
        resistance_law = any("resistance_law" in row for row in contacts)
        iteration_options = dict(options, initial_restart=True, continuation="save")
        previous = previous_temperature = None
        history = []
        for iteration in range(25):
            status, diagnostics = judge_run(result, sif.meta, folder, step.label)
            if status != "converged":
                message = "A stationary electrothermal contact iteration did not converge."
                raise StudyRunError(message, status, folder, diagnostics or [message])
            fields = Solution(folder, sif.meta).arrays(0)
            potential = fields.get("potential")
            temperature = fields.get("temperature") if resistance_law else None
            if potential is None or potential.shape != (len(mesh.nodes),) or not np.isfinite(potential).all():
                raise StudyRunError("The contact feedback solve did not return its native potential.", "failed", folder)
            try:
                heat = [contact_joule.profile(mesh, potential, row, revolved=revolved, temperature=temperature)
                        for row in contacts]
            except ValueError as error:
                raise StudyRunError(str(error), "failed", folder, [str(error)]) from error
            checksum = contact_joule.potential_checksum(potential)
            change = float(np.max(abs(potential-previous))) if previous is not None else None
            entry = dict(iteration=iteration, power=sum(profile.power for profile in heat),
                         potential_sha256=checksum, maximum_potential_change_V=change)
            metadata = dict(history=history, potential_tolerance_V=1e-10 + 1e-10*float(np.ptp(potential)))
            temperature_converged = True
            if resistance_law:
                delta = float(np.max(abs(temperature-previous_temperature))) if previous_temperature is not None else None
                temperature_tolerance = 1e-8 + 1e-10*float(np.ptp(temperature))
                entry.update(temperature_sha256=contact_joule.potential_checksum(temperature),
                             maximum_temperature_change_K=delta)
                metadata["temperature_tolerance_K"] = temperature_tolerance
                temperature_converged = delta is not None and delta <= temperature_tolerance
                previous_temperature = temperature.copy()
            history.append(entry)
            if change is not None and change <= metadata["potential_tolerance_V"] and temperature_converged:
                sif.meta["contact_conductivity_feedback"] = metadata
                return sif, result
            if iteration == 24:
                break
            previous = potential.copy()
            restart = os.path.join(folder, "mesh", "restart.result")
            if not os.path.isfile(restart):
                raise StudyRunError("The contact feedback iteration did not save its native restart.", "failed", folder)
            # write_case replaces the solved VTU. Preserve the native state before staging the new deck.
            with tempfile.TemporaryDirectory(prefix="contact-feedback-", dir=self.workdir) as staging:
                saved = os.path.join(staging, "restart.result")
                shutil.copyfile(restart, saved)
                sif = build_sif(*sif_args, **iteration_options, contact_heat=heat)
                sif.meta["contact_potential_sha256"] = checksum
                write_case(folder, mesh.to_elmer(), sif.text)
                shutil.copyfile(saved, os.path.join(folder, "mesh", "initial.result"))
            self.emit("message", f"{step.label}: updating contact heat from the coupled potential ({iteration+1})")
            result = self._run_elmer(folder, step, job, total, solver_variables(sif.text))
        message = "Stationary contact heat and temperature-dependent electrical properties did not reach a fixed point."
        raise StudyRunError(message, "not converged", folder, [message])

    def _contact_heat(self, sif_args, contacts, mesh, step, job, total, drive=None):
        dimension = self.model.component.get("sdim")
        revolved = dimension == "2Daxi"
        studied = (dimension in ("2D", "2Daxi", "3D") and mesh.sdim == (3 if dimension == "3D" else 2)
                   and step.kind in ("study.stationary", "study.time"))
        if not studied or self.nproc != 1:
            raise StudyRunError("Use a serial stationary or transient study for paired contact heating.",
                                "failed", self.workdir)
        independent = bool(drive and "tables" in drive)
        predictors = drive["predictors"] if independent else [(drive["reference_time_s"] if drive else 0.,)]
        self.emit("message", f"{step.label}: resolving the electrical potential on both contact sides")
        samples = [self._contact_potential(sif_args, mesh, step, job, total, time, revolved)
                   for time, *_ in predictors]
        try:
            if independent:
                amplitudes = np.asarray(predictors)[:, 1:]
                if programs := drive.get("mixed_programs"):
                    amplitudes = amplitudes/np.array([row["scale"] for row in programs])
                potential = np.linalg.solve(amplitudes, np.stack(samples))
                profile = (contact_joule.independent_face_profile if dimension == "3D"
                           else contact_joule.independent_edge_profile)
                heat = [profile(mesh, potential, row) for row in contacts]
            else:
                potential, = samples
                heat = [contact_joule.profile(mesh, potential, row, revolved=revolved,
                                             scheduled_edge=bool(drive) and dimension == "2D") for row in contacts]
        except (ValueError, np.linalg.LinAlgError) as error:
            reason = str(error)
            raise StudyRunError(reason, "failed", self.workdir, [reason]) from error
        return heat, contact_joule.potential_checksum(potential), potential.copy() if drive else None

    def _contact_potential(self, sif_args, mesh, step, job, total, time, revolved):
        import pyvista as pv

        predictor = build_sif(*sif_args, only_physics={"physics.ec"},
                              quasi_static_time=time if step.kind == "study.time" else None,
                              axial_current_factor=self._axial_current_factor if revolved else None)
        with tempfile.TemporaryDirectory(prefix="contact-potential-", dir=self.workdir) as folder:
            write_case(folder, mesh.to_elmer(), predictor.text)
            rs = self._run_elmer(folder, step, job, total, solver_variables(predictor.text))
            status, diagnostics = judge_run(rs, predictor.meta, folder, step.label)
            outputs = result_files(folder)
            if status != "converged" or len(outputs) != 1:
                reason = "The electrical contact predictor did not return a converged potential."
                raise StudyRunError(reason, "failed", folder, diagnostics or [reason])
            grid = pv.read(outputs[0])
            potential = grid.point_data.get("potential")
            xyz = mesh.nodes*mesh.scale
            if (potential is None or grid.points.shape != xyz.shape
                    or not np.allclose(grid.points, xyz, rtol=0, atol=1e-12*np.ptp(xyz))):
                reason = "The electrical contact predictor has an incompatible native mesh."
                raise StudyRunError(reason, "failed", folder, [reason])
            return np.array(potential, dtype=np.float64, copy=True)

    def _automatic_contact(self, sif_args, options, mesh, step, folder, sif, rs, pair, job, total):
        from pathlib import Path
        from hashlib import sha256

        status, _ = judge_run(rs, sif.meta, folder, step.label)
        if status != "converged":
            return sif, rs
        sol = Solution(folder, sif.meta)
        coefficient = pair["coulomb"]["coefficient"]
        try:
            trial = contact_coulomb.trial_regime(sol, pair, coefficient)
        except ValueError as error:
            raise StudyRunError(str(error), "failed", folder, [str(error)]) from error
        pair["coulomb"].update(trial)
        if trial["regime"] != "slide":
            return sif, rs

        output, = result_files(folder)
        saved_trial = Path(folder)/"contact-stick-trial.vtu"
        shutil.move(output, saved_trial)
        trial["stick_trial_sha256"] = sha256(saved_trial.read_bytes()).hexdigest()
        free = build_sif(*sif_args, **options, coulomb_case="free")
        self.emit("message", f"{step.label}: resolving the free tangential motion of the contact")
        with tempfile.TemporaryDirectory(prefix="coulomb-motion-", dir=self.workdir) as scratch:
            write_case(scratch, mesh.to_elmer(), free.text)
            topology_to_npz(mesh, os.path.join(scratch, "mesh.npz"))
            predictor = self._run_elmer(scratch, step, job, total, solver_variables(free.text))
            status, diagnostics = judge_run(predictor, free.meta, scratch, step.label)
            if status != "converged":
                raise StudyRunError("The frictionless motion predictor did not converge.", "failed", folder, diagnostics)
            motion = Solution(scratch, free.meta)
            try:
                engaged, _, _ = contact_coulomb.traction(motion, pair)
                jump = contact_coulomb.tangent_jump(motion, pair)[engaged]
                combined = jump.sum(axis=0)
                norm = np.linalg.norm(combined)
                tolerance = contact_coulomb.contact_tolerance(motion)
                if norm <= tolerance or not np.isfinite(norm):
                    raise ValueError("The frictionless predictor has no single tangential motion direction.")
                direction = combined/norm
                contact_coulomb.verify_sliding(jump, direction, tolerance)
            except ValueError as error:
                raise StudyRunError(str(error), "failed", folder, [str(error)]) from error
            free_output, = result_files(scratch)
            saved_free = Path(folder)/"contact-free-trial.vtu"
            shutil.copyfile(free_output, saved_free)
            trial["free_trial_sha256"] = sha256(saved_free.read_bytes()).hexdigest()

        final = build_sif(*sif_args, **options, coulomb_case="slide", coulomb_direction=direction.tolist())
        final.meta["mechanical_contacts"][0]["coulomb"].update(trial)
        write_case(folder, mesh.to_elmer(), final.text)
        self.emit("message", f"{step.label}: solving the sliding contact state")
        return final, self._run_elmer(folder, step, job, total, solver_variables(final.text))

    @property
    def nproc(self) -> int:
        """MPI processes of this study's Elmer runs: the study's Number of MPI processes when this Elmer can run
        them, else 1, with a warning (once) that says what is missing."""
        if getattr(self, "_nproc", None) is None:
            n = max(1, int(self.study.get("np", 1) or 1))
            why = parallel_problem(self.inst, n)
            if not why and n > 1 and self.inst is not None:
                why = elmer_mpi_problem(self.inst)
            if why:
                self.emit("warning", f"{self.study.label}: running serially instead of on {n} MPI processes: {why}.")
                n = 1
            self._nproc = n
        return self._nproc

    def _check_axial_current(self, step, job, total):
        from .current_scaling import annular_probe, axial_factor

        if self._axial_current_factor is not None:
            return self._axial_current_factor
        self.emit("message", f"{step.label}: checking the angular measure of the selected electric current solver")
        mesh, sif, expected = annular_probe()
        with tempfile.TemporaryDirectory(prefix="current-normalization-", dir=self.workdir) as folder:
            write_case(folder, mesh, sif)
            result = self._run_elmer(folder, step, job, total, solver_variables(sif), processes=1)
            files = result_files(folder)
            if result.returncode == 0 and len(files) == 1:
                self._axial_current_factor = axial_factor(files[0], expected)
        if self._axial_current_factor is None:
            raise StudyRunError("The selected Elmer did not pass the axisymmetric current normalization check.",
                                "failed", self.workdir)
        return self._axial_current_factor

    def _run_elmer(self, folder, step, job, total, variables=(), sources=(), *, processes=None) -> RunState:
        nproc = self.nproc if processes is None else processes
        seen_keywords: set = set()
        pc = partition_command(self.inst, nproc)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if pc:
            r = subprocess.run(pc, cwd=folder, env=self.inst.env(), capture_output=True, text=True, errors="replace",
                               creationflags=flags)
            if not os.path.isdir(os.path.join(folder, "mesh", f"partitioning.{nproc}")):
                tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-5:])
                self.emit("warning", f"{step.label}: ElmerGrid did not partition the mesh into {nproc} parts "
                                     f"(exit code {r.returncode}); running serially.\n{tail}")
                nproc = 1
        rs = RunState()
        rs.processes = nproc
        self._proc = subprocess.Popen(solver_command(self.inst, nproc), cwd=folder, env=self.inst.env(),
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                                      creationflags=flags, bufsize=1, **({"pass_fds": self.lease_fds} if self.lease_fds else {}))
        for line in self._proc.stdout:
            line = line.rstrip("\n")
            ev = rs.feed(line)
            self.emit("log", line)
            for problem in keyword_problems([line], variables, seen_keywords, sources):
                self.emit("warning", problem)
            if ev == "conv":
                self.emit("conv", rs.conv[-1])
            elif ev == "step" and rs.step[1]:
                frac = (job + rs.step[0] / rs.step[1]) / total
                self.emit("progress", (frac, f"{step.label}: step {rs.step[0]}/{rs.step[1]}"))
            elif ev == "error":
                self.emit("error_line", line)
            if self._stop.is_set():
                break
        self._proc.wait()
        rs.returncode = self._proc.returncode
        self._proc = None
        if self._stop.is_set():
            raise StudyCancelled()
        return rs
