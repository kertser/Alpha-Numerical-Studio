"""Generate an Elmer Solver Input File (.sif) from the model tree.

Assembly rules (COMSOL semantics mapped to Elmer):
  * every geometry domain is one Elmer body (body id = domain number);
  * per domain, contributions of all active physics features are merged, later
    features in a physics interface override earlier ones on the same entity;
  * boundaries with identical merged keywords share one Boundary Condition section.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from . import units
from .builder import ensure_solver_configs, physics_nodes
from .geometry import SHELL_PLANAR_SURFACES, cylindrical_shell_boundary_axis, shell_surface_kind
from .materials import MATPROPS
from .model import Model, Node, is_axisymmetric, space_dim
from .physics import (
    COUPLINGS, FEATURES, cylinder_buckling_issues, instance_variable, maxwell_materials, physics_def,
    plastic_materials, shell_buckling,
)

SIGMA_SB = 5.670374419e-08


# physics whose fields an identity pair keeps continuous (mortar projection of a scalar field)
MORTAR_PHYSICS = {"ht", "es", "ec", "pde"}


class SifError(ValueError):
    pass


# --------------------------------------------------------------------------- value helpers
def parse_list(text: str, params=None) -> list[float]:
    """Parse 'range(a,step,b)', 'a b c', 'a,b,c' (values may carry units)."""
    s = str(text).strip()
    out: list[float] = []
    for part in re.split(r"\s+(?![^()]*\))", s):
        part = part.strip().strip(",")
        if not part:
            continue
        m = re.fullmatch(r"range\((.+)\)", part)
        if m:
            args = [float(np.real(units.evaluate(a, params or {}))) for a in _split_args(m.group(1))]
            if len(args) != 3:
                raise SifError("range() takes (start, step, stop)")
            a, st, b = args
            if st == 0:
                raise SifError("range() step must be non-zero")
            n = int(math.floor((b - a) / st + 1e-9)) + 1
            out.extend(a + i * st for i in range(max(n, 0)))
        else:
            for p in part.split(","):
                if p.strip():
                    out.append(float(np.real(units.evaluate(p, params or {}))))
    return out


def time_groups(times) -> list[tuple[float, int]]:
    """Output times as runs of equal steps [(dt, n), ...] (Elmer's Timestep Sizes / Intervals arrays), so that
    'range(0,0.01,0.1) range(0.2,0.1,1) range(2,1,100)' marches with growing steps.  A time repeated where two
    ranges meet counts once."""
    ts = sorted(times)
    if len(ts) < 2:
        raise SifError("Time Dependent: specify at least two output times, e.g. range(0,0.1,1)")
    scale = max(abs(ts[-1] - ts[0]), 1e-30)
    keep = [ts[0]]
    for t in ts[1:]:
        if t - keep[-1] > 1e-9 * scale:
            keep.append(t)
    if len(keep) < 2 or list(times) != sorted(times):
        raise SifError("Time Dependent: output times must be increasing")
    groups: list[list] = []
    for dt in np.diff(keep):
        if groups and abs(dt - groups[-1][0]) <= 1e-6 * max(dt, groups[-1][0]):
            groups[-1][1] += 1
        else:
            groups.append([float(dt), 1])
    return [(dt, n) for dt, n in groups]


def _split_args(s):
    depth, cur, args = 0, "", []
    for ch in s:
        if ch == "," and depth == 0:
            args.append(cur)
            cur = ""
            continue
        depth += ch == "("
        depth -= ch == ")"
        cur += ch
    args.append(cur)
    return [a.strip() for a in args]


def fmt_num(v: float) -> str:
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    if v == 0:
        return "0.0"
    return f"{v:.12g}" if ("e" in f"{v:.12g}" or "." in f"{v:.12g}") else f"{v:.12g}.0"


FILE_KEYS = {"Solver Input File", "Output File Name", "Control Procedure", "Output File", "Restart File", "Filename"}
# the second result file: elemental fields averaged within each body, its nodes doubled at the body interfaces
SIDES_NAME = "sides"
# the file SaveScalars writes Elmer's global results ("res: ...") to, one row per saved frame
SCALARS_FILE = "scalars.dat"


def kw_line(key: str, val, indent="  ") -> str:
    if isinstance(val, bool):
        return f"{indent}{key} = Logical {'True' if val else 'False'}"
    if isinstance(val, int):
        return f"{indent}{key} = Integer {val}"
    if isinstance(val, float):
        return f"{indent}{key} = Real {fmt_num(val)}"
    if isinstance(val, tuple):
        return f"{indent}{key} = " + " ".join(f'"{x}"' for x in val)
    if isinstance(val, SifValue):
        return f"{indent}{key} = {val.text}"
    if isinstance(val, list):
        return f"{indent}{key}({len(val)}) = " + " ".join(str(x) for x in val)
    s = str(val)
    if key in FILE_KEYS:
        return f'{indent}{key} = File "{s}"'
    if s.startswith(("Variable ", "Equals ", "Real", "Integer", "Logical", "String", "-dofs")) or "[" in s:
        return f"{indent}{key} = {s}"
    if key in ("Equation", "Variable", "Exec Solver", "Linear System Solver", "Linear System Direct Method",
               "Linear System Iterative Method", "Linear System Preconditioning", "Flux Variable", "Flux Coefficient",
               "Potential Variable", "Output File Name", "Output Format", "Radiation", "Convection",
               "Timestepping Method", "Simulation Type", "Coordinate System", "Eigen System Select"):
        return f'{indent}{key} = String "{s}"' if key not in ("Variable",) else f"{indent}{key} = {s}"
    return f'{indent}{key} = String "{s}"'


@dataclass(frozen=True)
class SifValue:
    text: str
    depends: tuple = ()

    def __str__(self):
        return self.text


def _freeze(d: dict):
    return tuple(sorted((k, v.text if isinstance(v, SifValue) else v) for k, v in d.items()))


# --------------------------------------------------------------------------- context
@dataclass
class SolverEntry:
    physics: Node | None
    keywords: dict
    post: bool = False
    sid: int = 0
    domains: set | None = None


class SifContext:
    def __init__(self, model: Model, study: Node, step: Node, geo, n_nodes: int = 0, overrides=None,
                 only_physics=None):
        self.model = model
        self.study = study
        self.step = step
        self.structural_load_factor = 1.
        self.geo = geo                     # GeometryResult (numbering/adjacency)
        self.comp = model.component
        self.sdim = space_dim(self.comp)
        self.axi = is_axisymmetric(self.comp)
        self.params = model.parameters(overrides)
        # other components' coupling operators (comp1.aveop1(T)), evaluated on their solutions by the runner
        self.xrefs: dict[str, str] = {}
        for i, (text, v) in enumerate(((overrides or {}).get("__xrefs__") or {}).items()):
            self.xrefs[text] = f"xref{i}_"
            self.params[f"xref{i}_"] = float(v)
        self.n_nodes = n_nodes
        self.equation_extra: dict = {}
        self.acoustic_resistances: dict = {}
        self.nonlinear: set[str] = set()
        self.phys_nonlinear: dict[str, set[str]] = {}  # physics tag -> set of nonlinear variables
        self.warnings: list[str] = []
        # asked for by the physics: elemental fields to write per body (they jump at material interfaces), and
        # Elmer's global results ("res: ...") to write with SaveScalars
        self.plane_thermal = None
        self.side_fields: list[str] = []
        self.save_scalars = False
        self.components: list[dict] = []          # Elmer Circuit components (cir)
        self._seen_components: set[tuple] = set()
        self._current_physics: Node | None = None
        self.active = self._active_physics(only_physics)
        self.matc_defs: dict[str, str] = {}
        self.fields = self._fields()
        self.funcs, self.interp = self._functions()
        self.variables = self._variables()
        self.frequencies_hz = self._frequencies()
        self.freq_expr = self.scan_expression(self.frequencies_hz) if self.frequencies_hz else None

    def _frequencies(self) -> list[float]:
        if self.step.kind != "study.freq":
            return []
        try:
            ffac = units.unit_info(self.step.get("funit", "Hz"))[0]
            return [f * ffac for f in parse_list(self.step.get("freqs", "500"), self.params)]
        except Exception:
            return []

    @staticmethod
    def scan_expression(values) -> str:
        """A scalar or a piecewise constant value on Elmer's scan indices (Time = 1, 2, …)."""
        if len(values) == 1:
            return fmt_num(values[0])
        return "(" + "+".join(f"({fmt_num(v)})*(t>{i + 0.5})*(t<{i + 1.5})" for i, v in enumerate(values)) + ")"

    # -- active physics
    def _active_physics(self, only_physics=None) -> list[Node]:
        sel = self.step.props.get("physics", {})
        mp = self.comp.child("multiphysics")
        induction = mp.child("mp.ih") if mp and mp.enabled and self.step.kind == "study.freq" else None
        magnetic = self.comp.child("physics.mf")
        heat_from_eddy_currents = (induction and induction.enabled and magnetic and magnetic.enabled
                                  and sel.get(magnetic.tag, True))
        out = []
        for ph in physics_nodes(self.model):
            if only_physics and ph.kind not in only_physics:
                continue
            if ph.enabled and sel.get(ph.tag, True) and physics_def(ph.kind).elmer:
                pd = physics_def(ph.kind)
                skind = self.step.kind.split(".", 1)[1]
                if skind not in pd.studies and not (ph.kind == "physics.ht" and heat_from_eddy_currents):
                    raise SifError(f"{ph.label} does not support the {self.step.type.title} study step")
                out.append(ph)
        if not out:
            raise SifError("No physics interface is selected for solving in this study step")
        ids = [physics_def(p.kind).id for p in out]
        for p in out:
            for c in physics_def(p.kind).conflicts:
                if c in ids:
                    raise SifError(f"{p.label} cannot be solved together with {c} (both use the variable 'Potential')")
        return out

    def _fields(self):
        f = {"x": "Coordinate 1", "y": "Coordinate 2", "z": "Coordinate 3", "t": "Time",
             # derived fields other solvers provide (only written into the .sif where an expression uses them)
             "phil_flux_x": "phil Flux 1", "phil_flux_y": "phil Flux 2", "phil_flux_z": "phil Flux 3",
             "dphildx": "phil Grad 1", "dphildy": "phil Grad 2", "dphildz": "phil Grad 3",
             "phis_flux_x": "phis Flux 1", "phis_flux_y": "phis Flux 2", "phis_flux_z": "phis Flux 3",
             "dphisdx": "phis Grad 1", "dphisdy": "phis Grad 2", "dphisdz": "phis Grad 3",
             "u_spf_x": "Velocity 1", "u_spf_y": "Velocity 2", "u_spf_z": "Velocity 3"}
        if self.axi:
            f.update({"r": "Coordinate 1", "z": "Coordinate 2"})
        for ph in physics_nodes(self.model):
            inst = instance_variable(ph)
            if inst is not None:
                f.setdefault(*inst)
                continue
            for sym, (var, _lbl, _u) in physics_def(ph.kind).depvars.items():
                f.setdefault(sym, var)
            if physics_def(ph.kind).id == "cd" and any(c.enabled and c.kind == "cd.electrode" for c in ph.children):
                f.setdefault("phis", "phis")
        return f

    def _functions(self):
        funcs, interp = {}, {}
        g = self.model.global_defs
        for n in (g.children if g else []):
            if not n.enabled:
                continue
            if n.kind == "func.analytic":
                args = [a.strip() for a in str(n.get("args", "x")).split(",") if a.strip()]
                funcs[n.get("fname", n.tag)] = (args, str(n.get("expr", "0")))
            elif n.kind == "func.interp":
                pts = []
                for r in n.get("table", []):
                    try:
                        pts.append((float(units.evaluate(r.get("x", "0"), self.params)),
                                    float(units.evaluate(r.get("y", "0"), self.params))))
                    except Exception:
                        continue
                interp[n.get("fname", n.tag)] = sorted(pts)
        return funcs, interp

    def _variables(self):
        out = {}
        defs = self.comp.child("definitions") if self.comp else None
        for n in (defs.children if defs else []):
            if n.kind == "variables" and n.enabled:
                for r in n.get("table", []):
                    nm = str(r.get("name", "")).strip()
                    if nm:
                        out[nm] = str(r.get("expr", "0"))
        return out

    def _xsub(self, s: str) -> str:
        for text, sym in self.xrefs.items():
            s = s.replace(text, sym)
        if self.comp is not None:                       # its own component's prefix is allowed (comp1.T in comp1)
            s = re.sub(rf"(?<![\w.]){re.escape(self.comp.tag)}\.(?=[A-Za-z_])", "", s)
        if re.search(r"(?<![\w.])comp\w*\.\w", s) and any(re.search(rf"(?<![\w.]){c.tag}\.\w", s)
                                                         for c in self.model.components()):
            raise SifError(f"'{s}' uses another component: only its coupling operators can be used, and only when "
                           "that component is solved in the same study")
        return s

    def _expand(self, expr: str) -> str:
        s = self._xsub(str(expr))
        for _ in range(8):
            changed = False
            for nm, ex in self.variables.items():
                new = re.sub(rf"(?<![\w.]){re.escape(nm)}(?![\w(])", f"({ex})", s)
                if new != s:
                    s, changed = new, True
            if not changed:
                break
        return s

    # -- values
    def structural_load(self, expr) -> SifValue:
        factor = self.structural_load_factor
        return self.value(expr if factor == 1. else f"({factor!r})*({expr})")

    def value(self, expr) -> SifValue:
        if isinstance(expr, (int, float)):
            return SifValue(f"Real {fmt_num(float(expr))}")
        s = self._expand(str(expr).strip() or "0")
        if self.freq_expr is not None:
            s = re.sub(r"(?<![\w.])freq(?![\w(])", self.freq_expr, s)
        m = re.fullmatch(r"\s*(\w+)\(\s*(\w+)\s*\)\s*", s)
        if m and m.group(1) in self.interp and m.group(2) in self.fields:
            var = self.fields[m.group(2)]
            rows = "\n".join(f"      {fmt_num(x)} {fmt_num(y)}" for x, y in self.interp[m.group(1)])
            self._mark_dep([var])
            return SifValue(f"Variable {var}\n    Real\n{rows}\n    End", (var,))
        # inline analytic functions
        s = self._inline_funcs(s)
        try:
            r = units.to_matc(s, self.params, self.fields, self.matc_defs)
        except units.ExprError as exc:
            raise SifError(f"{exc}") from exc
        if isinstance(r, float):
            return SifValue(f"Real {fmt_num(r)}")
        variables, code = r
        self._mark_dep(variables)
        return SifValue(f'Variable {", ".join(variables)}\n    Real MATC "{code}"', tuple(variables))

    def _inline_funcs(self, s: str) -> str:
        for _ in range(4):
            changed = False
            for name, (args, body) in self.funcs.items():
                pat = re.compile(rf"(?<![\w.]){re.escape(name)}\(")
                m = pat.search(s)
                while m:
                    start = m.end()
                    depth, i = 1, start
                    while i < len(s) and depth:
                        depth += s[i] == "("
                        depth -= s[i] == ")"
                        i += 1
                    actual = _split_args(s[start:i - 1])
                    b = body
                    for a, v in zip(args, actual):
                        b = re.sub(rf"(?<![\w.]){re.escape(a)}(?![\w(])", f"({v})", b)
                    s = s[:m.start()] + f"({b})" + s[i:]
                    changed = True
                    m = pat.search(s)
            if not changed:
                break
        return self._inline_interp(s)

    def _inline_interp(self, s: str, *, force_compact=False) -> str:
        """Interpolation functions used inside a larger expression become piecewise-linear expressions
        (constant extrapolation), built from comparisons so that MATC can evaluate them."""
        for name, pts in self.interp.items():
            pat = re.compile(rf"(?<![\w.]){re.escape(name)}\(")
            m = pat.search(s)
            while m and len(pts) >= 2:
                start = m.end()
                depth, i = 1, start
                while i < len(s) and depth:
                    depth += s[i] == "("
                    depth -= s[i] == ")"
                    i += 1
                argument = s[start:i - 1]
                a = f"({argument})"
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if argument.strip() == "t" and "t" in self.params:
                    s = s[:m.start()] + f"({fmt_num(float(np.interp(self.params['t'], xs, ys)))})" + s[i:]
                    m = pat.search(s)
                    continue
                N = lambda v: f"({fmt_num(v)})"  # noqa: E731
                # Keep repeated kinetic laws and time tables multiplied by a
                # geometric weight out of Elmer's length-limited input lines.
                compact = force_compact or argument.strip() == "t" or (
                    self._current_physics is not None and self._current_physics.kind == "physics.cd")
                terms = [N(ys[0])]
                for k in range(len(xs) - 1):
                    x0, x1 = xs[k], xs[k + 1]
                    if x1 <= x0:
                        continue
                    slope = (ys[k + 1] - ys[k]) / (x1 - x0)
                    if compact:
                        terms.append(f"{N(slope)}*(stmin(stmax(u,{N(x0)}),{N(x1)})-{N(x0)})")
                        continue
                    lo = f"({a}*({a}>{N(x0)})+{N(x0)}*({a}<={N(x0)}))"          # max(a, x0)
                    cl = f"({lo}*({lo}<{N(x1)})+{N(x1)}*({lo}>={N(x1)}))"       # min(., x1)
                    terms.append(f"{N(slope)}*({cl}-{N(x0)})")
                if compact:
                    calls = []
                    for j in range(0, len(terms), 8):
                        fn = f"_pol{list(self.interp).index(name)}_{j}"
                        code = "+".join(terms[j:j+8])
                        self.matc_defs[fn] = f"$ function {fn}(u) {{ _{fn} = {code} }}"
                        calls.append(fn)
                    if force_compact:
                        combined = f"_pol{list(self.interp).index(name)}_all"
                        code = "+".join(f"{fn}(u)" for fn in calls)
                        self.matc_defs[combined] = f"$ function {combined}(u) {{ _{combined} = {code} }}"
                        terms = [f"{combined}({a})"]
                    else:
                        terms = [f"{fn}({a})" for fn in calls]
                s = s[:m.start()] + "(" + "+".join(terms) + ")" + s[i:]
                m = pat.search(s)
        return s

    def _mark_dep(self, variables):
        if self._current_physics is not None:
            tag = self._current_physics.tag
            if tag not in self.phys_nonlinear:
                self.phys_nonlinear[tag] = set()
            for v in variables:
                if not v.startswith("Coordinate") and v != "Time":
                    self.nonlinear.add(v)
                    self.phys_nonlinear[tag].add(v.lower())

    def material_for(self, domain: int) -> Node | None:
        mats = self.comp.child("materials")
        found = None
        for m in (mats.children if mats else []):
            if m.enabled and m.kind == "material" and m.selection is not None:
                if domain in m.selection.resolve(self.geo.numbers["domain"]):
                    found = m
        return found

    def _mat_expr(self, node: Node, key: str, domain: int | None, src_key=None) -> str:
        label = MATPROPS[key][0]
        src = node.get(src_key or f"{key}_src", "mat")
        if src == "user":
            return self._xsub(str(node.get(key, "0")))
        if domain is None:
            raise SifError(f"{node.label}: cannot resolve material property '{label}'")
        mat = self.material_for(domain)
        if mat is None:
            raise SifError(f"Undefined material in domain {domain} (required by {node.label} for '{label}'). "
                           f"Add a material and assign it to domain {domain}.")
        expr = (mat.get("values") or {}).get(key, "")
        if str(expr).strip() == "":
            raise SifError(f"Undefined material property '{label}' required by {node.label} "
                           f"(material '{mat.label}', domain {domain}).")
        return self._xsub(str(expr))

    def matval(self, node: Node, key: str, domain: int) -> SifValue:
        value = self.value(self._mat_expr(node, key, domain))
        if key == "E" and "Temperature" in value.depends and not any(ph.kind == "physics.ht" for ph in self.active):
            raise SifError("Tabulated Young’s modulus requires Heat Transfer in the same study step.")
        return value

    def matnum(self, node: Node, key: str, domain, src_key=None, boundary=False) -> str:
        if boundary and domain is None and node.selection is not None:
            bnds = node.selection.resolve(self.geo.numbers["boundary"])
            for b in bnds:
                ups = self.geo.adj_up["boundary"].get(b, [])
                if ups:
                    domain = ups[0]
                    break
        return self._mat_expr(node, key, domain, src_key)

    def selection_measure(self, node: Node, level: str) -> float:
        """Total length/area/volume (SI) of a feature's selection; 2D: per unit depth; axisymmetric: revolved."""
        ents = node.selection.resolve(self.geo.numbers[level]) if node.selection else []
        meas = self.geo.measure.get(level, {})
        if self.axi:
            total = 0.0
            for e in ents:   # Pappus: revolved area = 2*pi*r_centroid*length (bbox centre as centroid estimate)
                bb = self.geo.bbox_of[level][e]
                total += 2 * math.pi * 0.5 * (bb[0] + bb[3]) * self.geo.scale * meas.get(e, 0.0)
            return total
        return float(sum(meas.get(e, 0.0) for e in ents))

    def pde_var(self, node: Node) -> str:
        ph = node if node.kind.startswith("physics.") else node.ancestor("physics.")
        return str(ph.get("depvar", "u")) if ph else "u"

    def nl_iters(self, ph: Node, default: int) -> int:
        return default if self.is_nonlinear_physics(ph) else 1

    def is_nonlinear_physics(self, ph: Node) -> bool:
        """Return True if the physics is inherently nonlinear (own variables in nonlinear set,
        or physics is inherently nonlinear like Navier-Stokes)."""
        pd = physics_def(ph.kind)
        inst = instance_variable(ph)
        own = {inst[1]} if inst else {v for (v, _l, _u) in pd.depvars.values()}
        if self.nonlinear & own:
            return True
        # Thermal radiation is nonlinear even with constant surface inputs.
        if pd.id == "ht" and any(n.enabled and n.kind in ("ht.radiation", "ht.enclosure") for n in ph.children):
            return True
        if pd.id == "spf":
            return True
        return False

    def solver_settings(self, ph: Node, nl: dict) -> dict:
        sols = ensure_solver_configs(self.model, self.study)
        cfg = next((c for c in sols.children if c.props.get("physics") == ph.tag), None)
        pd = physics_def(ph.kind)
        dofs = {"solid": self.sdim, "plate": 3, "spf": self.sdim + 1, "acpr": 2}.get(pd.id, 1) * max(self.n_nodes, 1)
        lin = (cfg.get("lin", "auto") if cfg else "auto")
        out = dict(nl)
        if lin == "auto":
            # a scalar elliptic problem on a 3D (quadratic) mesh factorizes slowly; Krylov + ILU wins early
            limit = 30_000 if self.sdim == 3 and pd.id == "cd" else 150_000
            lin = "direct" if dofs < limit or self.step.kind == "study.eigen" else "iterative"
        if lin == "direct":
            out.update({"Linear System Solver": "Direct",
                        "Linear System Direct Method": cfg.get("direct", "UMFPack") if cfg else "UMFPack"})
        else:
            method = cfg.get("iter", "BiCGStabl") if cfg else "BiCGStabl"
            prec = cfg.get("prec", "ILU1") if cfg else "ILU1"
            tol = float(units.evaluate(cfg.get("tol", "1e-10"))) if cfg else 1e-10
            maxit = int(cfg.get("maxit", 1000)) if cfg else 1000
            out.update({"Linear System Solver": "Iterative", "Linear System Iterative Method": method,
                        "Linear System Max Iterations": maxit, "Linear System Convergence Tolerance": tol,
                        "Linear System Preconditioning": prec, "Linear System Residual Output": 50,
                        # Elmer's own default: a linear solve that runs out of iterations stops the run, so an
                        # unconverged field is never presented as a solution
                        "Linear System Abort Not Converged": True})
            if method == "BiCGStabl":
                out["BiCGstabl polynomial degree"] = 4
        if cfg:
            if int(cfg.get("nl_maxit", 0) or 0) > 0:
                out["Nonlinear System Max Iterations"] = int(cfg.get("nl_maxit"))
            try:
                out["Nonlinear System Convergence Tolerance"] = float(units.evaluate(cfg.get("nl_tol", "1e-7")))
                relax = float(units.evaluate(cfg.get("relax", "1")))
                # the solver configuration's damping overrides the interface's own (e.g. the Newton damping of
                # electrode kinetics) only when the user changed it from the default 1
                if relax != 1.0 or "Nonlinear System Relaxation Factor" not in out:
                    out["Nonlinear System Relaxation Factor"] = relax
            except Exception:
                pass
            if str(cfg.get("extra", "")).strip():
                out["__extra__"] = str(cfg.get("extra"))
        if str(ph.get("solver_extra", "")).strip():
            out["__extra2__"] = str(ph.get("solver_extra"))
        return out


# --------------------------------------------------------------------------- builder
def _features(ph: Node, level: str) -> list[Node]:
    out = []
    for f in ph.children:
        if not f.enabled:
            continue
        nt = f.type
        if nt.selection == level:
            out.append(f)
    return out


def _feature_fns(kind: str, section: str):
    return [f.fn for f in FEATURES.values() if f.kind == kind and f.section == section and f.fn is not None]


# study steps where Elmer's normal-tangential constraint is wrong (Elmer 9 and 26.2): the harmonic solve keeps the
# rotated components, so normal and tangential values land in x and y; the eigensolver's frequencies come out
# high (a rod on rollers: 1306 Hz for the exact 1262 Hz, which the Cartesian constraint gives)
NT_UNROTATED = ("study.freq", "study.eigen")


def _cartesian_roller(ctx: SifContext, b: int, kws: dict) -> dict:
    """A roller (normal displacement zero) on a boundary perpendicular to a coordinate axis, as that Cartesian
    component; other boundaries cannot be constrained this way."""
    bb = ctx.geo.bbox_of["boundary"][b]
    ext = [abs(bb[i + 3] - bb[i]) for i in range(ctx.sdim)]
    size = max(ext) or 1.0
    flat = [i for i, e in enumerate(ext) if e <= 1e-6 * size]       # (boxes are stored without OCC's padding)
    if len(flat) != 1 and ctx.step.kind == "study.eigen":
        msg = (f"Boundary {b}: the roller/symmetry condition on this inclined or curved boundary uses Elmer's "
               "normal-tangential constraint, which shifts eigenfrequencies (a few percent in a test case)")
        if msg not in ctx.warnings:
            ctx.warnings.append(msg)
        return kws
    if len(flat) != 1:
        raise SifError(f"Boundary {b}: a roller or symmetry condition in a Frequency Domain study needs a boundary "
                       "perpendicular to the x, y or z axis (Elmer's harmonic solver does not rotate a "
                       "normal-tangential constraint back)")
    out = {k: v for k, v in kws.items() if k != "Normal-Tangential Displacement" and not k.startswith("Displacement ")}
    out[f"Displacement {flat[0] + 1}"] = kws.get("Displacement 1", 0.0)
    return out


def contact_sliding(pair, parameters, dimension, normal_axis):
    """Return the steady sliding law in the original global frame."""
    coefficient = float(units.evaluate(pair.get("sliding_friction", "0"), parameters)) if pair else 0.
    if coefficient == 0:
        return None
    if not np.isfinite(coefficient) or coefficient < 0:
        raise SifError("The sliding friction coefficient must be finite and nonnegative.")
    if normal_axis is None:
        raise SifError("Set sliding friction on one complete Cartesian contact boundary.")
    direction = np.array([float(units.evaluate(pair.get("slide_"+axis, "0"), parameters)) for axis in "xyz"])
    length = float(np.hypot.reduce(direction))
    if not np.isfinite(length) or length == 0:
        raise SifError("Set a nonzero source sliding direction along the contact boundary.")
    direction /= length
    if abs(direction[normal_axis]) > 1e-9 or np.any(np.abs(direction[dimension:]) > 1e-9):
        raise SifError("Set the source sliding direction in the contact tangent plane.")
    direction[normal_axis] = 0.
    direction[dimension:] = 0.
    direction /= np.linalg.norm(direction)
    return dict(coefficient=coefficient, direction=direction.tolist())


def cartesian_face(bounds, dimension=3):
    """Axis normal to an axis-aligned plane, excluding collapsed edges."""
    extent = [abs(bounds[i+3] - bounds[i]) for i in range(dimension)]
    flat = [i for i, size in enumerate(extent) if size <= 1e-10*max(extent)]
    return flat[0] if len(flat) == 1 else None


def flow_axis(face, domain=None, dimension=3):
    """Return component index and outward sign for a normal inlet."""
    axis = cartesian_face(face, dimension)
    if axis is None:
        return None
    if domain is None:
        return axis, None
    tol = 1e-10*(domain[axis+3]-domain[axis])
    if abs(face[axis]-domain[axis]) <= tol:
        return axis, -1
    if abs(face[axis]-domain[axis+3]) <= tol:
        return axis, 1
    return None


def _cartesian_flow(ctx, b, kws):
    # Elmer rotates a shared node once. Independent normal constraints on
    # intersecting faces therefore need Cartesian components in this route.
    face = ctx.geo.bbox_of["boundary"][b]
    speed = isinstance(kws.get("Velocity 1"), SifValue)
    domains = ctx.geo.adj_up["boundary"][b]
    if speed and len(domains) != 1:
        raise SifError(f"Boundary {b}: an exterior inlet is required")
    frame = flow_axis(face, ctx.geo.bbox_of["domain"][domains[0]] if speed else None, ctx.sdim)
    if frame is None:
        raise SifError(f"Boundary {b}: cannot verify the normal for intersecting flow conditions")
    axis, sign = frame
    out = {k: v for k, v in kws.items() if k != "Normal-Tangential Velocity" and not k.startswith("Velocity ")}
    if "Velocity 2" in kws:
        # Outlet normal flow or prescribed normal speed, both with zero tangential velocity.
        for i in range(ctx.sdim):
            if i != axis:
                out[f"Velocity {i+1}"] = 0.
    if "Velocity 1" in kws:
        value = kws["Velocity 1"]
        if isinstance(value, SifValue):
            # Constant inward speed in the stationary engineering contract.
            if value.depends or not value.text.startswith("Real "):
                raise SifError(f"Boundary {b}: a constant exterior inlet speed is required")
            value = sign*float(value.text[5:])
        out[f"Velocity {axis+1}"] = value
    return out


def _rigid_stop(ctx, face, feature):
    adjacent = ctx.geo.adj_up["boundary"].get(face, ())
    frame = (flow_axis(ctx.geo.bbox_of["boundary"][face], ctx.geo.bbox_of["domain"][adjacent[0]], ctx.sdim)
             if len(adjacent) == 1 else None)
    if frame is None:
        raise SifError(f"{feature.label}: use an exterior face on a Cartesian extreme of the solid.")
    axis, sign = frame
    limit = "Upper" if sign > 0 else "Lower"
    return {f"Displacement {axis+1} {limit} Limit": ctx.value(f"{sign}*({feature.get('gap')})")}


def _bc_kind(key: str) -> str | None:
    if key.startswith(("Displacement", "Normal-Tangential Displacement")):
        return "constraint"
    if key.startswith(("Force", "Normal Force", "Spring")):
        return "load"
    return None


def _stack_solid_bc(old: dict, new: dict) -> dict:
    """A later Solid Mechanics boundary feature replaces the earlier one, except that a constraint (displacement,
    roller) and a load (force, pressure, spring) on one boundary act together, as in COMSOL: a later load replaces
    the earlier loads and keeps the constraints, and the other way round."""
    kinds = {_bc_kind(k) for k in new}
    if len(kinds) != 1 or None in kinds:
        return dict(new)
    kind = kinds.pop()
    keep = {k: v for k, v in old.items() if _bc_kind(k) not in (None, kind)}
    return {**keep, **new}


def _entities(ctx: SifContext, node: Node, level: str, within=None) -> list[int]:
    avail = ctx.geo.numbers[level]
    if node.selection is None:
        return list(avail)
    ents = node.selection.resolve(avail)
    if within is not None:
        ents = [e for e in ents if e in within]
    return ents


def heat_monitor_faces(model, step):
    """Resolve the authored temperature features before writing native masks."""
    interface = model.component.child("physics.ht")
    nodes = {n.tag: n for n in interface.children if n.enabled and n.kind == "ht.temperature"
             and n.meta.get("assignment") and n.selection.entities} if interface and interface.enabled else {}
    return [dict(tag=n.tag, label=n.label, boundaries=list(n.selection.entities))
            for tag in step.meta.get("heat_monitors", []) if (n := nodes.get(tag))]


@dataclass
class SifResult:
    text: str
    meta: dict = field(default_factory=dict)


def _merge(target: dict, kws: dict, owners: dict, ph: Node, where: str):
    """Add an interface's keywords to a section.  Elmer reads a keyword once per section, so two interfaces that
    give one keyword different values would silently overwrite each other: an error instead."""
    for k, v in kws.items():
        text = v.text if isinstance(v, SifValue) else str(v)
        prev = owners.get(k.lower())
        if prev is not None and prev[0] is not ph and prev[1] != text:
            raise SifError(f"{ph.label} and {prev[0].label} both set the Elmer keyword '{k}' in {where}, to different "
                           f"values ({prev[1]} and {text}): their solvers would read one value. Solve them on "
                           "different domains or in separate study steps.")
        owners[k.lower()] = (ph, text)
        target[k] = v


# Elmer solvers that prefix their keywords with the variable name, so that several instances can share a body
_NAMESPACED = {"AdvectionDiffusion"}


def _check_solvers(solvers, phys_domains):
    """Two interfaces cannot solve one Elmer variable, nor share a body with a solver that reads unprefixed
    keywords (ModelPDE's Diffusion Coefficient, ...): the second would overwrite the first."""
    seen: dict = {}
    for s in solvers:
        if s.post or s.physics is None:
            continue
        var = re.sub(r"^-dofs\s+\d+\s+", "", str(s.keywords.get("Variable", ""))).split("[")[0].strip()
        ph = s.physics
        other = seen.get(var.lower())
        if other is not None and other is not ph:
            hint = ("give each its own dependent variable name" if physics_def(ph.kind).instance_var else
                    "one interface covers several domains: select them in its Domain Selection and remove the other")
            raise SifError(f"{ph.label} and {other.label} both solve the Elmer variable '{var}'; {hint}.")
        seen[var.lower()] = ph
    by_proc: dict = {}
    for s in solvers:
        proc = s.keywords.get("Procedure")
        if s.post or s.physics is None or not isinstance(proc, tuple) or proc[0] in _NAMESPACED:
            continue
        for other in by_proc.get(proc, []):
            common = sorted(set(phys_domains.get(s.physics.tag, [])) & set(phys_domains.get(other.tag, [])))
            if other is not s.physics and common:
                tds = "tds" in (physics_def(s.physics.kind).id, physics_def(other.kind).id)
                raise SifError(f"{s.physics.label} and {other.label} both use Elmer's {proc[0]} solver in domain "
                               f"{', '.join(map(str, common))}, which reads the same keywords for both"
                               + ("; turn on streamline diffusion in the species transport (AdvectionDiffusion keeps "
                                  "each species' keywords apart)" if tds else
                                  "; solve them on different domains or in separate study steps") + ".")
        by_proc.setdefault(proc, []).append(s.physics)


PRESTRESS_LOADS = ("solid.bload", "solid.bodyload", "solid.gravity", "solid.rotframe", "solid.prestress")


def _prestress_keywords(s, analysis: str, ctx):
    """Solid Mechanics, prestressed eigenfrequency or linear buckling.  Elmer's StressSolve does two passes: a static
    solve with the loads of the model, then an eigenvalue solve in which the geometric stiffness of the stress found
    by the first pass is added to the stiffness (Geometric Stiffness: frequencies of the stressed structure) or
    stands in place of the mass (Stability Analysis: eigenvalues are the load factors that buckle it)."""
    if ctx.axi:
        # StressSolve stops with "Only cartesian coordinate system is allowed" for either option
        raise SifError(f"{s.physics.label}: prestressed eigenfrequencies and linear buckling are not available for an "
                       "axisymmetric model (Elmer's geometric stiffness works in Cartesian coordinates only); use a "
                       "2D or 3D component, or the plain Eigenfrequency analysis")
    kw = s.keywords
    kw["Geometric Stiffness" if analysis == "prestress" else "Stability Analysis"] = True
    kw["Eigen System Select"] = "Smallest Magnitude"
    def drives_stress(f):
        if f.kind != "solid.disp":      # a prescribed displacement stresses the structure only when it is not zero
            return f.kind in PRESTRESS_LOADS
        return any(f.get(f"on{c}", False) and str(f.get(f"u{c}", "0")).strip() not in ("", "0", "0.0") for c in "xyz")

    loaded = [f for f in s.physics.children if f.enabled and drives_stress(f)]
    if not loaded:
        ctx.warnings.append(f"{s.physics.label}: no load or prescribed displacement, so the static pass leaves no stress "
                            "and the geometric stiffness is zero (the result equals the plain eigenfrequencies)")


def _parallel_solvers(solvers, ctx, nproc):
    """Settings that work on MPI processes.  Elmer's parallel direct solve is MUMPS only: a UMFPACK or banded
    solve is switched to MUMPS, which many builds lack (the run then stops), so they become BiCGStab with ILU(0).
    The Newton line search (CheckStepSize) fails in parallel runs (Elmer 26.2: 'Maximum number of linesearch steps
    taken without success' on a cell that converges in three full steps), so it is left out."""
    swapped, nols = [], []
    for s in solvers:
        kw = s.keywords
        name = str(kw.get("Equation", ""))
        if kw.pop("Nonlinear System Linesearch", None):
            nols.append(name)
        if kw.get("Eigen Analysis") or kw.get("Linear System Solver") != "Direct" \
                or str(kw.get("Linear System Direct Method", "")).lower() == "mumps":
            continue
        kw.pop("Linear System Direct Method", None)
        kw.update({"Linear System Solver": "Iterative", "Linear System Iterative Method": "BiCGStab",
                   "Linear System Preconditioning": "ILU0", "Linear System Max Iterations": 5000,
                   "Linear System Convergence Tolerance": 1e-10, "Linear System Abort Not Converged": True})
        swapped.append(name)
    if swapped:
        ctx.warnings.append(f"Parallel run on {nproc} MPI processes: {', '.join(swapped)} solved with BiCGStab and "
                            f"ILU(0) instead of a direct solver (UMFPACK runs serially only; choose MUMPS in the "
                            f"Solver Configurations if this Elmer has it)")
    if nols:
        ctx.warnings.append(f"Parallel run on {nproc} MPI processes: Newton line search off for {', '.join(nols)} "
                            f"(it fails in Elmer's parallel runs); lower the Newton damping factor if the "
                            f"iteration does not converge")


def lanczos_vectors(neig: int, ndof: int) -> int | None:
    """Size of the Krylov space to ask ARPACK for, or None to leave Elmer's default.

    ARPACK's space cannot be larger than the system it works on, and Elmer's system leaves out the constrained
    degrees of freedom: asking for more vectors than there are free ones stops the solve ("Error with DNAUPD, info =
    -9999", seen on a 6 node mesh with one face fixed, 9 of 18 dofs free, from 10 vectors up).  The constrained
    count is not known here, so the space is limited to half of all dofs; a coarse mesh with more than half of its dofs
    constrained can still exceed it (Elmer then stops with the DNAUPD error)."""
    wide = max(4 * neig, neig + 12)
    ncv = min(wide, max(ndof // 2, neig + 2))
    return ncv if ncv > neig + 1 else None


def build_sif(model: Model, study: Node, step: Node, geo, n_nodes: int = 0, overrides=None,
              output_name="case", continuation: str | None = None, quasi_static_time: float | None = None,
              skip_post: bool = False, save_restart: bool = False, initial_restart: bool = False,
              nproc: int = 1, structural_load_factor: float = 1., only_physics=None, contact_heat=(),
              axial_current_factor: float | None = None, coulomb_case="stick", coulomb_direction=None) -> SifResult:
    """*continuation*: for a stationary step, "save" writes the solution as an Elmer restart file
    (mesh/restart.result); "reuse" also starts from mesh/previous.result (the previous sweep step's).

    *nproc*: the MPI processes ElmerSolver_mpi runs on; above 1 the solvers get settings that work in parallel.

    *quasi_static_time*: one time step of a Time Dependent study whose geometry moves (deforming electrodes): the
    physics are solved as stationary on the present shape, with the time `t` in expressions fixed to this value (s)."""
    ctx = SifContext(model, study, step, geo, n_nodes, overrides, only_physics)
    ctx.structural_load_factor = structural_load_factor
    if quasi_static_time is not None:
        ctx.fields.pop("t", None)
        ctx.params["t"] = float(quasi_static_time)
    sd, axi = ctx.sdim, ctx.axi
    domains = list(geo.numbers["domain"])
    boundaries = [b for b in geo.numbers["boundary"] if geo.adj_up["boundary"].get(b)]

    # physics domain sets
    phys_domains = {ph.tag: _entities(ctx, ph, "domain") for ph in ctx.active}
    mp = ctx.comp.child("multiphysics")
    nitf = mp.child("mp.nitf") if mp and mp.enabled else None
    if nitf and nitf.enabled and nitf.meta.get("conjugate"):
        by_kind = {ph.kind: ph.tag for ph in ctx.active}
        region = _entities(ctx, nitf, "domain")
        if (len(region) != 1 or len(domains) < 2 or nitf.selection.all
                or "physics.spf" not in by_kind or "physics.ht" not in by_kind):
            raise SifError("Select one fluid domain and retain heat transfer in the full body.")
        phys_domains[by_kind["physics.spf"]] = region
    phys_bnds = {ph.tag: set(geo.boundaries_of_domains(phys_domains[ph.tag])) for ph in ctx.active}
    enclosure_radiation = any(ph.kind == "physics.ht" and any(
        node.kind == "ht.enclosure" and node.enabled for node in ph.children) for ph in ctx.active)

    # ---- per-domain sections
    mat = {d: {} for d in domains}
    bf = {d: {} for d in domains}
    ic = {d: {} for d in domains}
    eqx = {d: {} for d in domains}
    owners: dict = {}                 # (section, entity) -> {keyword: (interface, value)}
    for ph in ctx.active:
        ctx._current_physics = ph
        doms = set(phys_domains[ph.tag])
        for f in _features(ph, "domain"):
            for d in _entities(ctx, f, "domain", doms):
                for sec, target in (("material", mat), ("bodyforce", bf), ("ic", ic), ("equation", eqx)):
                    for fn in _feature_fns(f.kind, sec):
                        _merge(target[d], fn(f, ctx, d), owners.setdefault((sec, d), {}), ph, f"domain {d}")
        if ph.kind == "physics.acpr" and any("Sound Source" in bf[d] for d in doms):
            # A missing body force can leave WaveSolver's last source value in use.
            for d in doms:
                bf[d].setdefault("Sound Source", 0.)
    # multiphysics couplings
    electrode_heat = False
    internal_electrode_heat = False
    active_kinds = {physics_def(p.kind).id for p in ctx.active}
    for c in (mp.children if mp and mp.enabled else []):
        if not c.enabled or c.kind not in COUPLINGS:
            continue
        cp = COUPLINGS[c.kind]
        if not set(cp["requires"]) <= active_kinds:
            ctx.warnings.append(f"{c.label} skipped: requires {', '.join(cp['requires'])} in this study step")
            continue
        if c.kind == "mp.ech":
            electrode_heat = c.get("bnd_heat", True)
            internal_electrode_heat = electrode_heat and c.get("solid_heat", False)
        for d in _entities(ctx, c, "domain"):
            for sec, fn in cp["sections"].items():
                target = {"material": mat, "bodyforce": bf, "ic": ic, "equation": eqx}[sec]
                target[d].update(fn(c, ctx, d))

    # ---- boundaries (merged across physics)
    acoustic_resistances = []
    bc = {b: {} for b in boundaries}
    for ph in ctx.active:
        ctx._current_physics = ph
        pb = phys_bnds[ph.tag]
        pdom = set(phys_domains[ph.tag])
        exterior = {b for b in pb if len(set(geo.adj_up["boundary"].get(b, [])) & pdom) == 1}
        per: dict[int, dict] = {}
        for f in _features(ph, "boundary"):
            if f.kind in FEATURES and FEATURES[f.kind].section == "post":
                continue                      # results-only features (e.g. Exterior Field Calculation)
            fns = _feature_fns(f.kind, "bc")
            # Default insulation and walls act on exterior boundaries only.
            selected = _entities(ctx, f, "boundary", exterior if f.meta.get("default") else pb)
            if f.kind == "shell.diaphragm" and (
                not shell_buckling(ctx.step) or shell_surface_kind(ctx.comp.child("geometry")) != "geom.shellCylinder"
            ):
                raise SifError("Use Shell End Diaphragm in a quarter-cylinder buckling study.")
            by_domain = {None: selected}
            if f.kind in ("acpr.nacc", "acpr.imp"):
                by_domain = {}
                for b in selected:
                    adjacent = pdom.intersection(geo.adj_up["boundary"].get(b, ()))
                    if len(adjacent) != 1:
                        raise SifError(f"{f.label}: boundary {b} needs one adjacent acoustic domain.")
                    domain, = adjacent
                    by_domain.setdefault(domain, []).append(b)
            for domain, faces in by_domain.items():
                kws = {}
                for fn in fns:
                    kws.update(fn(f, ctx, domain))
                if impedance := ctx.acoustic_resistances.get((f.tag, domain)):
                    acoustic_resistances.append(dict(node=f.tag, boundaries=faces, domain=domain, **impedance))
                for b in faces:
                    values = _rigid_stop(ctx, b, f) if f.kind == "solid.stop" else kws
                    if (f.kind == "acpr.pwr" and step.kind == "study.time" and axi
                            and cartesian_face(geo.bbox_of["boundary"][b], 2) != 1):
                        raise SifError("Use Plane Wave Radiation on an axial end of the annular meridian.")
                    if f.kind == "shell.simple":
                        axis = cartesian_face(geo.bbox_of["boundary"][b], 2)
                        if axis is None or shell_surface_kind(ctx.comp.child("geometry")) not in SHELL_PLANAR_SURFACES:
                            raise SifError(f"{f.label}: use a Cartesian edge of a flat shell.")
                        rotation = f"Theta {axis+1}" if shell_buckling(ctx.step) else f"DNU {2-axis}"
                        values = {**kws, rotation: 0.}
                        if f.get("type") == "normal":
                            values[f"U {axis+1}"] = 0.
                    if b in per and physics_def(ph.kind).id == "solid":
                        per[b] = _stack_solid_bc(per[b], values)
                    elif b in per and ph.kind == "physics.shell":
                        per[b].update(values)
                    else:
                        per[b] = dict(values)
        align_flow = ph.kind == "physics.spf" and any(
            f.meta.get("configured") and (f.kind == "spf.symmetry" or
            (f.kind == "spf.wall" and f.get("cond") == "slip")) for f in _features(ph, "boundary"))
        for b, kws in per.items():
            if b in bc:
                if align_flow and kws.get("Normal-Tangential Velocity"):
                    kws = _cartesian_flow(ctx, b, kws)
                if kws.get("Normal-Tangential Displacement") and (
                        ctx.step.kind in NT_UNROTATED or
                        ctx.axi and cartesian_face(ctx.geo.bbox_of["boundary"][b], ctx.sdim) is not None):
                    kws = _cartesian_roller(ctx, b, kws)
                _merge(bc[b], kws, owners.setdefault(("bc", b), {}), ph, f"boundary {b}")
    if electrode_heat:
        from .physics import cd_es_heat
        active = {physics_def(p.kind).id: p for p in ctx.active}
        ctx._current_physics = active["ht"]
        shared = phys_bnds[active["ht"].tag] & phys_bnds[active["cd"].tag]
        for f in _features(active["cd"], "boundary"):
            if (f.kind == "cd.es" or f.kind == "cd.ies" and internal_electrode_heat) and (expr := cd_es_heat(f)):
                for b in _entities(ctx, f, "boundary", shared):
                    if b in shared and "Temperature" not in bc[b]:
                        if "Heat Flux" in bc[b]:
                            raise ValueError(f"Heat flux already assigned on electrode {b}")
                        bc[b]["Heat Flux"] = ctx.value(expr)
    ctx._current_physics = None

    heat_active = any(phase.kind == "physics.ht" for phase in ctx.active)
    heat_monitors = heat_monitor_faces(model, step) if heat_active else []
    if heat_active and step.meta.get("heat_monitors"):
        if (step.kind != "study.time" or quasi_static_time is not None or nproc != 1
                or len(heat_monitors) != len(step.meta["heat_monitors"])):
            raise SifError("Boundary heat monitoring requires a prepared serial transient study on a fixed mesh.")
        for index, monitor in enumerate(heat_monitors, 1):
            for face in monitor["boundaries"]:
                if face not in bc or "Temperature" not in bc[face]:
                    raise SifError("A boundary heat monitor requires a prescribed temperature condition.")
                bc[face][f"Studio Heat Monitor {index}"] = True

    # ---- identity pairs of an assembly: the field is continuous across the two sides (Elmer: the source side's
    # boundary condition names the destination's as its mortar boundary; the solver applies the projection)
    from .geometry import active_pairs
    mortar = set()
    pair_names: list[tuple[str, list, list]] = []
    thermal_contacts, electrical_contacts = [], []
    mechanical_contacts = []
    solid_contact = (ctx.active[0] if len(ctx.active) == 1 and ctx.active[0].kind == "physics.solid"
                     and ctx.sdim in (2, 3) and not ctx.axi and step.kind == "study.stationary"
                     and not ctx.active[0].get("nlgeom") else None)
    for tag, src, dst in active_pairs(model, geo):
        pair = model.by_tag(tag)
        clearance = geo.pair_clearance_m.get(pair.meta.get("pair_key") if pair is not None else tag)
        if clearance and not solid_contact:
            raise SifError("An assembly pair with initial clearance requires stationary linear Solid Mechanics")
        mode = pair.get("tangential_contact", "sliding") if pair is not None else "sliding"
        automatic = mode == "coulomb"
        sticking = mode == "sticking" or automatic and coulomb_case == "stick"
        friction = mode == "sliding" and pair is not None and units.evaluate(pair.get("sliding_friction", "0"), ctx.params) > 0
        if friction and (not solid_contact or nproc != 1):
            raise SifError("Steady sliding contact requires a serial stationary linear Solid Mechanics study.")
        if (sticking or automatic) and (not solid_contact or nproc != 1 or len(src) != 1 or len(dst) != 1):
            raise SifError("Sticking contact requires matched Cartesian boundaries and serial stationary linear Solid Mechanics.")
        coefficient = float(units.evaluate(pair.get("sliding_friction", "0"), ctx.params)) if automatic else None
        if automatic and (not np.isfinite(coefficient) or coefficient <= 0.):
            raise SifError("Set a positive friction coefficient for automatic Coulomb contact.")
        if solid_contact:
            axis = cartesian_face(geo.bbox_of["boundary"][src[0]], ctx.sdim) if len(src) == 1 else None
            if (sticking or automatic) and axis is None:
                raise SifError("Use a Cartesian boundary for sticking contact.")
            sliding = contact_sliding(pair, ctx.params, ctx.sdim, axis) if friction else None
            if automatic and coulomb_case == "slide":
                sliding = dict(coefficient=coefficient, direction=list(coulomb_direction))
            for side, faces in (("source", src), ("destination", dst)):
                for b in faces:
                    bc[b].update({"Name": f"{tag} {side}", "Normal-Tangential Displacement": True,
                                  "Mass Consistent Normals": True})
            for b in src:
                bc[b].update({"Mortar BC": ("__pair__", tag), "Mortar BC Nonlinear": True,
                              ("Plane Projector" if ctx.sdim == 3 else "Flat Projector"): True,
                              "Galerkin Projector": True})
                if sticking:
                    bc[b].update({"Stick Contact": True, "Mortar BC Static": True})
                elif automatic and coulomb_case == "free":
                    bc[b]["Mortar BC Static"] = True
                elif sliding:
                    direction = " ".join(fmt_num(value) for value in sliding["direction"])
                    bc[b].update({"Slide Contact": True, "Dynamic Friction Coefficient": sliding["coefficient"],
                                  "Contact Velocity(3)": SifValue("Real "+direction)})
            pair_names.append((tag, src, dst))
            record = dict(pair=tag, source=src, destination=dst)
            if clearance:
                record["initial_clearance_m"] = clearance
            if sticking:
                record["sticking"] = True
            if automatic:
                record["coulomb"] = dict(coefficient=coefficient)
            if sliding:
                record["sliding"] = sliding
            mechanical_contacts.append(record)
            continue
        users = [ph for ph in ctx.active if physics_def(ph.kind).id in MORTAR_PHYSICS
                 and set(src) & phys_bnds[ph.tag] and set(dst) & phys_bnds[ph.tag]]
        if not users:
            continue
        mortar |= {ph.tag for ph in users}
        resistance, electric_resistance = 0., 0.
        resistance_law = None
        if pair and any(ph.kind == "physics.ht" for ph in users):
            resistance = float(units.evaluate(pair.get("rth", "0"), ctx.params))
            if not math.isfinite(resistance) or resistance < 0:
                raise SifError("Areal thermal resistance must be nonnegative and finite.")
        if pair and any(ph.kind == "physics.ec" for ph in users):
            from .contact_joule import resistance_table_name

            expression = pair.get("electrical_resistance", "0")
            name = resistance_table_name(expression)
            if name:
                if (step.kind not in ("study.stationary", "study.time") or nproc != 1 or active_kinds != {"ec", "ht"}
                        or len(src) != 1 or len(dst) != 1
                        or any(cartesian_face(geo.bbox_of["boundary"][face], ctx.sdim) is None for face in src + dst)):
                    raise SifError("Temperature-dependent joint resistance requires Joule Heating "
                                   "with one process and matching Cartesian boundaries.")
                samples = ctx.interp.get(name)
                if not samples or any(not np.isfinite([t, r]).all() or min(t, r) <= 0 for t, r in samples):
                    raise SifError("Use a positive interpolation table for temperature-dependent joint resistance.")
                resistance_law = dict(table=name, samples=[list(row) for row in samples])
            else:
                electric_resistance = float(units.evaluate(expression, ctx.params))
                if not math.isfinite(electric_resistance) or electric_resistance < 0:
                    raise SifError("Areal electrical resistance must be nonnegative and finite.")
        for b in dst:
            if b in bc:
                bc[b]["Name"] = f"{tag} destination"
        for b in src:
            if b in bc:
                bc[b]["Name"] = f"{tag} source"
                bc[b]["Mortar BC"] = ("__pair__", tag)
                if resistance:
                    bc[b]["Mortar BC Resistivity Temperature"] = ctx.value(resistance)
                if resistance_law or electric_resistance:
                    # The scalar current and mortar assemblies can use different angular measures.
                    if ctx.axi and axial_current_factor is None:
                        raise SifError("Check the selected Elmer's axial current normalization before solving this pair.")
                    factor = axial_current_factor if ctx.axi else 1.
                    if resistance_law:
                        effective = expression if factor == 1. else f"({expression})/({factor!r})"
                    else:
                        effective = electric_resistance/factor
                    bc[b]["Mortar BC Resistivity Potential"] = ctx.value(effective)
        pair_names.append((tag, src, dst))
        if resistance:
            thermal_contacts.append(dict(pair=tag, source=src, destination=dst, resistance_m2K_W=resistance))
        if electric_resistance or resistance_law:
            record = dict(pair=tag, source=src, destination=dst)
            if resistance_law:
                record["resistance_law"] = resistance_law
            else:
                record["resistance_ohm_m2"] = electric_resistance
            if any(ph.kind == "physics.ht" for ph in users):
                record["source_heat_fraction"] = float(units.evaluate(pair.get("source_heat_fraction", ".5"), ctx.params))
            electrical_contacts.append(record)
    independent_tables = None
    mixed_programs = None
    contact_drive = None
    contact_feedback = bool(electrical_contacts and active_kinds == {"ec", "ht"} and (
        any("resistance_law" in row for row in electrical_contacts) or any(
            isinstance(value := material.get("Electric Conductivity"), SifValue) and "Temperature" in value.depends
            for material in mat.values())))
    dynamic_contact = bool(contact_feedback and step.kind == "study.time")
    if contact_feedback and nproc != 1:
        raise SifError("Use one solver process for electrothermal contact feedback.")
    if dynamic_contact:
        if ctx.comp.get("sdim") != "2D":
            raise SifError("Transient electrothermal contact feedback requires a planar component.")
        temperature_jumps = {row["pair"] for row in thermal_contacts}
        for contact in electrical_contacts:
            if "resistance_law" in contact and contact["pair"] in temperature_jumps:
                raise SifError("Use a continuous thermal contact with transient temperature-dependent joint resistance.")
            faces = contact["source"] + contact["destination"]
            axes = {cartesian_face(geo.bbox_of["boundary"][b], 2) for b in faces}
            if len(contact["source"]) != 1 or len(contact["destination"]) != 1 or len(axes) != 1 or None in axes:
                raise SifError("Use a matching pair of straight edges for transient electrothermal contact feedback.")
            contact["normal_axis"], = axes
            current_name = f'Volume Current {contact["normal_axis"]+1}'
            fraction = contact["source_heat_fraction"]
            local_resistance = (contact["resistance_law"]["table"]+"(T)" if "resistance_law" in contact
                                else fmt_num(contact["resistance_ohm_m2"]))
            variables = {"T": "Temperature", "joint_current": current_name}
            for side, share in (("source", fraction), ("destination", 1-fraction)):
                formula = ctx._inline_interp(f"({share})*({local_resistance})*joint_current^2", force_compact=True)
                names, code = units.to_matc(formula, {}, variables, ctx.matc_defs)
                boundary, = contact[side]
                if "Heat Flux" in bc[boundary]:
                    raise SifError("Use the paired contact heat source as the heat flux on these boundaries.")
                bc[boundary]["Heat Flux"] = SifValue(f'Variable {", ".join(names)}\n    Real MATC "{code}"', tuple(names))
    elif electrical_contacts and step.kind == "study.time" and quasi_static_time is None and ctx.sdim in (2, 3):
        currents = next((p for p in ctx.active if p.kind == "physics.ec"), None)
        if currents is not None and any(p.kind == "physics.ht" for p in ctx.active):
            from .contact_joule import (
                independent_voltage_samples, independent_voltage_tables, mixed_drive_programs,
                scheduled_drive, voltage_pair, voltage_pair_samples,
            )

            def constant_input(node, key, expression):
                value = ctx.value(expression)
                return float(value.text.removeprefix("Real ")) if value.text.startswith("Real ") else None

            try:
                if not ctx.axi:
                    mixed_programs = mixed_drive_programs(currents, constant_input)
                    independent_tables = ([row["table"] for row in mixed_programs] if mixed_programs
                                          else independent_voltage_tables(currents, constant_input))
                if independent_tables:
                    if any(name not in ctx.interp for name in independent_tables):
                        raise ValueError("Use interpolation tables for the independently scheduled electrical inputs.")
                    end = step.meta.get("seconds", 0.)*step.meta.get("outputs", 0) or None
                    samples, predictors = independent_voltage_samples(independent_tables, ctx.interp, end)
                    contact_drive = dict(tables=independent_tables, samples=samples.tolist(), predictors=predictors.tolist())
                    if mixed_programs:
                        for program, maximum in zip(mixed_programs, abs(samples[:, 1:]).max(axis=0), strict=True):
                            program["scale"] = float(maximum)
                        contact_drive["mixed_programs"] = mixed_programs
                terminals = None if ctx.axi or independent_tables else voltage_pair(currents, constant_input)
                drive = None if independent_tables or terminals else scheduled_drive(currents, constant_input, spatial=not ctx.axi)
            except ValueError as error:
                raise SifError(str(error)) from error
            if terminals:
                if any(row.get("table") and row["table"] not in ctx.interp for row in terminals):
                    raise SifError("Use interpolation tables for the scheduled terminal potentials.")
                values = voltage_pair_samples(terminals, ctx.interp)
                samples = values[:, [0, 1]].copy()
                samples[:, 1] -= values[:, 2]
                when, peak = map(float, max(samples, key=lambda point: abs(point[1])))
                contact_drive = dict(terminals=terminals, terminal_samples=values.tolist(), samples=samples.tolist(),
                                     reference_time_s=when, reference_voltage_V=peak)
            elif drive:
                table, quantity = drive
                if table not in ctx.interp:
                    raise SifError("Use an interpolation table for the scheduled contact drive.")
                samples = ctx.interp[table]
                when, peak = max(samples, key=lambda point: abs(point[1]))
                contact_drive = dict(table=table, samples=samples, reference_time_s=when,
                                     **{"reference_"+quantity: peak})
    for heating in contact_heat:
        for side, (faces, share) in enumerate(((heating.source, heating.source_fraction),
                                               (heating.destination, 1-heating.source_fraction))):
            if independent_tables:
                coordinates = ("joint_x", "joint_y", "joint_z")[:ctx.sdim]
                excitation = ([f'{row["table"]}(t)/({row["scale"]:.17g})' for row in mixed_programs]
                              if mixed_programs else [f"{name}(t)" for name in independent_tables])
                expression = heating.flux_expression(share, side, coordinates, excitation)
                variables = {symbol: f"Coordinate {i}" for i, symbol in enumerate(coordinates, 1)}
                variables["t"] = "Time"
                names, code = units.to_matc(ctx._inline_funcs(expression), {}, variables, ctx.matc_defs)
                flux = SifValue(f'Variable {", ".join(names)}\n    Real MATC "{code}"', tuple(names))
            elif contact_drive:
                reference = contact_drive.get("reference_voltage_V", contact_drive.get("reference_current_density_A_m2"))
                if terminals := contact_drive.get("terminals"):
                    a, b = [f"{row['table']}(t)" if "table" in row else f"({row['constant_V']:.17g})"
                            for row in terminals]
                    excitation = f"({a}-{b})"
                else:
                    excitation = f"{contact_drive['table']}(t)"
                factor = f"({excitation}/({reference:.17g}))^2" if reference else "0"
                if ctx.sdim == 3 or heating.scheduled_shape is not None:
                    coordinates = ("joint_x", "joint_y", "joint_z")[:ctx.sdim]
                    variables = {symbol: f"Coordinate {i}" for i, symbol in enumerate(coordinates, 1)}
                    variables["t"] = "Time"
                    shape = heating.flux_expression(share, side, coordinates)
                    formula = ctx._inline_funcs(f"({shape})*({factor})")
                    names, code = units.to_matc(formula, {}, variables, ctx.matc_defs)
                    flux = SifValue(f'Variable {", ".join(names)}\n    Real MATC "{code}"', tuple(names))
                else:
                    mean_flux = heating.power/heating.measure
                    if max(abs(heating.flux_density-mean_flux)) > 1e-9 + 1e-5*mean_flux:
                        raise SifError("Scheduled contact heating requires a uniform native heat flux on each paired edge.")
                    flux = ctx.value(f"{mean_flux*share:.17g}*({factor})")
            elif ctx.sdim == 3 and heating.law:
                coordinates = ("joint_x", "joint_y", "joint_z")
                variables = {symbol: f"Coordinate {i}" for i, symbol in enumerate(coordinates, 1)}
                shape = heating.flux_expression(share, side, coordinates)
                formula = ctx._inline_interp(shape, force_compact=True)
                names, code = units.to_matc(formula, {}, variables, ctx.matc_defs)
                flux = SifValue(f'Variable {", ".join(names)}\n    Real MATC "{code}"', tuple(names))
            else:
                flux = SifValue(heating.sif_flux(share, side))
            for boundary in faces:
                if "Heat Flux" in bc[boundary]:
                    raise SifError("Use the paired contact heat source as the heat flux on these boundaries.")
                bc[boundary]["Heat Flux"] = flux
    meta_pairs = [{"pair": t, "source": s_, "destination": d_} for t, s_, d_ in pair_names]

    contact_ambient_radiation = (bool(contact_heat or dynamic_contact) and step.kind == "study.time"
                                 and any(values.get("Radiation") == "Idealized" for values in bc.values()))
    # ---- solvers (species transport last: it reads the flow velocity and the electrolyte potential's gradient)
    solvers: list[SolverEntry] = []
    coupling_min = 0            # a solver may demand more coupling iterations than the study default
    coupling_tol_min = 0.0      # ... and a looser coupling tolerance (a tighter one is unreachable for it)
    expansion = mp.child("mp.te") if mp and mp.enabled and step.kind == "study.time" else None
    thermal_first = bool(expansion and expansion.enabled and
                         {p.kind for p in ctx.active} == {"physics.ht", "physics.solid"})
    induction = mp.child("mp.ih") if mp and mp.enabled and step.kind == "study.freq" else None
    magnetic = ctx.comp.child("physics.mf")
    induction_feedback = bool(induction and induction.enabled and magnetic
                              and "temperature" in ctx.phys_nonlinear.get(magnetic.tag, ()))
    first = "physics.ht" if thermal_first else "physics.mf" if induction and induction.enabled else None
    if dynamic_contact:
        first = "physics.ec"
    for ph in sorted(ctx.active, key=lambda p: (p.kind == "physics.tds", p.kind != first)):
        ctx._current_physics = ph
        pd = physics_def(ph.kind)
        for s in pd.solvers(ph, ctx):
            post = bool(s.pop("__post__", False))
            if contact_ambient_radiation and ph.kind == "physics.ht" and not post:
                # Recovery uses the same linearized boundary mass and load at every archived time.
                s["Nonlinear System Newton After Iterations"] = 0
            circ = s.pop("__circuit__", None)
            sdoms = s.pop("__domains__", None)
            coupling_min = max(coupling_min, int(s.pop("__coupling_min__", 0)))
            coupling_tol_min = max(coupling_tol_min, float(s.pop("__coupling_tol_min__", 0.0)))
            solvers.append(SolverEntry(ph, s, post, domains=set(sdoms) if sdoms is not None else None))
            solvers[-1].circuit = circ
    ctx._current_physics = None
    # CircuitsAndDynamics adds the circuit unknowns to the field solver's matrix, so it must run before the field
    # solver (Elmer's circuits2D cases: Circuits solver first); its output solvers run after everything else.
    solvers.sort(key=lambda s: {"build": 0, "output": 2}.get(getattr(s, "circuit", None), 1))
    for s in solvers:
        if heat_monitors and s.physics is not None and s.physics.kind == "physics.ht" and not s.post:
            s.keywords["Calculate Loads"] = True
        if s.physics is not None and s.physics.tag in mortar and not s.post:
            s.keywords["Apply Mortar BCs"] = True
            if ((thermal_contacts or contact_heat or dynamic_contact) and s.physics.kind == "physics.ht"
                    or electrical_contacts and s.physics.kind == "physics.ec"):
                s.keywords["Calculate Loads"] = True
        if mechanical_contacts and s.physics is solid_contact and not s.post:
            s.keywords.update({"Procedure": ("ElasticSolve", "ElasticSolver"), "Large Deflection": False,
                               "Elasticity Solver Linear": True,
                               "Apply Contact BCs": True, "Apply Mortar BCs": True, "Save Contact": True,
                               "Optimize Bandwidth": False, "Calculate Loads": True,
                               "Nonlinear System Convergence Without Constraints": True,
                               **ctx.solver_settings(solid_contact, {"Nonlinear System Max Iterations": 30,
                                                                   "Nonlinear System Convergence Tolerance": 1e-9})})
    _check_solvers(solvers, phys_domains)
    if skip_post:                  # an intermediate solve (e.g. a deforming-electrode predictor): no derived fields
        for s in solvers:
            if s.post and s.keywords.get("Procedure") == ("FluxSolver", "FluxSolver"):
                s.keywords["Exec Solver"] = "Never"
    skind = step.kind
    transient = skind == "study.time" and quasi_static_time is None
    eigen = skind == "study.eigen"
    freq = skind == "study.freq"
    meta = {"kind": skind, "times": [], "freqs": [], "neig": 0, "warnings": ctx.warnings, "physics": [p.tag for p in ctx.active],
            "physics_kinds": [physics_def(p.kind).id for p in ctx.active],
            "axi": bool(ctx.axi)}
    # results of species other than c, under their own names (alias, Elmer array, component, label, unit, kind)
    catalog = []
    for ph in ctx.active:
        inst = instance_variable(ph)
        if inst is None or physics_def(ph.kind).id != "tds" or inst[1] == "Concentration":
            continue
        sym, v, t = inst[0], inst[1].lower(), ph.tag
        catalog += [(sym, v, None, f"Concentration {sym}", "mol/m^3", "scalar"),
                    (f"{t}.tflux", f"{v} flux", "vec", f"Diffusive flux of {sym}", "mol/(m^2*s)", "vector"),
                    (f"{t}.tfluxMag", f"{v} flux", "mag", f"Diffusive flux magnitude of {sym}", "mol/(m^2*s)",
                     "scalar"),
                    (f"{t}.ntflux", f"{v} loads", "-bflux", f"Normal total flux of {sym} (outward)", "mol/(m^2*s)",
                     "scalar")]
    meta["catalog"] = catalog
    # variables of a physics active on some domains only: results leave them undefined elsewhere (Elmer writes 0)
    var_domains = {}
    for s in solvers:
        sdoms = s.domains if s.domains is not None else (phys_domains.get(s.physics.tag, domains) if s.physics else domains)
        if s.physics is None or set(sdoms) >= set(domains):
            continue
        var = str(s.keywords.get("Variable", "") or s.keywords.get("Flux Variable", ""))
        names = [var.split("[")[0]] + re.findall(r"([A-Za-z][\w ]*?):\d+", var)
        for nm in (n.strip().lower() for n in names if n.strip()):
            var_domains[nm] = sorted(int(d) for d in sdoms)
    meta["var_domains"] = var_domains
    meta["pairs"] = meta_pairs
    if thermal_contacts:
        meta["thermal_contacts"] = thermal_contacts
    if electrical_contacts:
        meta["electrical_contacts"] = electrical_contacts
    if axial_current_factor is not None:
        meta["axial_current_factor"] = axial_current_factor
    if contact_heat:
        meta["contact_joule_heat"] = [heating.record(normalized=True) if mixed_programs else heating.record()
                                     for heating in contact_heat]
    if contact_drive:
        meta["contact_joule_drive"] = contact_drive
    if dynamic_contact:
        meta["contact_transient_feedback"] = True
    elif contact_feedback:
        meta["contact_conductivity_feedback"] = True
    if contact_ambient_radiation:
        meta["contact_ambient_radiation"] = "newton"
    if mechanical_contacts:
        meta["mechanical_contacts"] = mechanical_contacts
    analysis = str(step.get("analysis", "modal") or "modal") if eigen else "modal"
    meta["analysis"] = analysis
    if axi and step.kind in ("study.time", "study.eigen") and "acpr" in active_kinds:
        meta["acoustic_annulus"] = True
    if acoustic_resistances:
        meta["acoustic_resistances"] = acoustic_resistances
    facet_buckling = analysis == "buckling" and "shell" in active_kinds
    if facet_buckling:
        surface = shell_surface_kind(ctx.comp.child("geometry"))
        if nproc != 1:
            raise SifError("Use one Elmer process for shell buckling.")
        shell = next(ph for ph in ctx.active if ph.kind == "physics.shell")
        if surface == "geom.shellCylinder":
            edge_axes = {b: cylindrical_shell_boundary_axis(bounds) for b, bounds in geo.bbox_of["boundary"].items()}
            problem = next(cylinder_buckling_issues(
                shell, edge_axes, lambda n: _entities(ctx, n, "boundary", phys_bnds[shell.tag]),
                lambda n, key: units.evaluate(n.get(key, "0"), ctx.params)), None)
            if problem:
                raise SifError(problem[0])
        elif surface in SHELL_PLANAR_SURFACES:
            explicit = [n for n in shell.children if n.enabled and n.meta.get("assignment")]
            if any(n.kind in ("shell.pressure", "shell.symmetry") for n in explicit):
                raise SifError("Use clamped or simply supported edges and an in-plane reference load for shell buckling.")
            loads = [n for n in explicit if n.kind == "shell.edge_load"]
            if not loads or any(units.evaluate(n.get("qz", "0"), ctx.params) for n in loads):
                raise SifError("Set an in-plane Shell Edge Load with zero transverse force for buckling.")
        else:
            raise SifError("Use a flat mid-surface or quarter-cylinder for shell buckling.")
        meta["facet_shell_buckling"] = True
        meta["facet_shell_surface"] = surface
    if eigen:
        neig = int(step.get("neig", 6))
        meta["neig"] = neig
        closed_acoustic = False
        if "acpr" in active_kinds:
            if analysis != "modal" or nproc != 1:
                raise SifError("Use a serial modal study for acoustic eigenfrequencies.")
            acoustic = ctx.comp.child("physics.acpr")
            closed_acoustic = not any(n.kind == "acpr.soft" and n.enabled for n in acoustic.children)
            meta["acoustic_modes"] = "hard" if closed_acoustic else "pressure-release"
        for s in solvers:
            pid = None if s.post or s.physics is None else physics_def(s.physics.kind).id
            if pid in ("solid", "plate", "beam", "shell", "acpr"):
                s.keywords["Eigen Analysis"] = True
                s.keywords["Eigen System Values"] = neig
                s.keywords["Eigen System Select"] = "Smallest Magnitude"
                # Elmer 26.2's ARPACK default (a Krylov space of about 2*neig) skips modes when few are asked for:
                # a fixed-free rod with neig = 2 returned 1 and 5 times the first frequency, missing the 3rd.
                # A larger space makes the lowest neig modes the ones returned.
                dofs = 6 if pid in ("beam", "shell") else 1 if pid == "acpr" else ctx.sdim
                ncv = lanczos_vectors(neig, dofs * max(ctx.n_nodes, 1))
                if ncv:
                    s.keywords["Eigen System Lanczos Vectors"] = ncv
                s.keywords["Eigen System Convergence Tolerance"] = 1e-9
                # the shift is a frequency (Hz); a buckling analysis has load factors, for which it means nothing
                shift = 0.0 if analysis == "buckling" else float(np.real(units.evaluate(step.get("shift", "0") or "0", ctx.params)))
                if shift:
                    s.keywords["Eigen System Shift"] = float((2 * math.pi * shift) ** 2)
                elif pid == "acpr" and closed_acoustic:
                    # An inviscid sound-hard cavity has a constant-pressure null mode.
                    s.keywords["Eigen System Shift"] = -1.0
                s.keywords["Linear System Solver"] = "Direct"
                s.keywords["Linear System Direct Method"] = s.keywords.get("Linear System Direct Method", "UMFPack")
                for k in [k for k in s.keywords if k.startswith("Linear System Iterative") or k.startswith("Linear System Precond")]:
                    del s.keywords[k]
                if pid == "solid":
                    s.keywords["Calculate Stresses"] = False
                    if analysis != "modal":
                        _prestress_keywords(s, analysis, ctx)
                elif not (analysis == "modal" or pid == "shell" and facet_buckling):
                    raise SifError(f"{s.physics.label}: prestressed and buckling analyses are available for Solid "
                                   "Mechanics only")
    if nproc > 1:
        _parallel_solvers(solvers, ctx, nproc)

    result_prefix = "../results/" if enclosure_radiation else ""
    scalar_prefix = "results/" if enclosure_radiation else ""
    out_solver = {"Equation": "Result Output", "Procedure": ("ResultOutputSolve", "ResultOutputSolver"),
                  "Output File Name": result_prefix+output_name,
                  "Output Format": "vtu", "Vtu Format": True,
                  "Binary Output": True, "Single Precision": False, "Save Geometry Ids": True,
                  "Exec Solver": "After Saving"}
    if eigen:
        out_solver["Number of EigenModes"] = int(step.get("neig", 6))
        if facet_buckling:
            out_solver["Eigen Vector Component"] = "complex"
    if freq and any(s.keywords.get("Harmonic Analysis") for s in solvers):
        # Elmer 9 keeps a harmonic solution as a complex mode ("<var> HarmonicMode1"): write both parts
        out_solver["Eigen Vector Component"] = "complex"
    solvers.append(SolverEntry(None, out_solver, True))
    if ctx.side_fields and not eigen:
        # Elmer's nodal fields are continuous, so a field that jumps at a material interface (H at a permeability
        # step) is averaged across it.  Its elemental twin, averaged within each body only, goes to a second file
        # whose nodes are doubled at the body interfaces; the first file keeps the nodal fields, for the plots.
        side = {**out_solver, "Equation": "Result Output Sides", "Output File Name": SIDES_NAME,
                "Discontinuous Bodies": True}
        fields = list(dict.fromkeys(ctx.side_fields))
        for j, name in enumerate(fields, 1):
            side[f"Vector Field {j}"] = name
        solvers.append(SolverEntry(None, side, True))
        meta["side_fields"] = fields
    if transient and (field := step.meta.get("domain_monitor")):
        if nproc != 1 or field not in ("temperature", "concentration", "pressure"):
            raise SifError("Domain monitoring requires a supported serial transient field.")
        monitor = {"Equation": "Domain Monitor", "Procedure": ("SaveData", "SaveScalars"),
                   "Filename": scalar_prefix+"monitor.dat", "Scalars Prefix": "ans_monitor:", "Exec Solver": "After Timestep", "Variable 1": "Time"}
        for i, op in enumerate(("min", "int mean", "max"), 2):
            monitor[f"Variable {i}"] = field.title()
            monitor[f"Operator {i}"] = op
        solvers.append(SolverEntry(None, monitor, True))
    for index, _ in enumerate(heat_monitors, 1):
        monitor = {"Equation": f"Boundary Heat Monitor {index}", "Procedure": ("SaveData", "SaveScalars"),
                   "Filename": scalar_prefix+f"heat-monitor-{index}.dat", "Exec Solver": "After Timestep", "Variable 1": "Time",
                   "Variable 2": "Temperature Loads", "Operator 2": "boundary sum", "Mask Name 2": f"Studio Heat Monitor {index}"}
        solvers.append(SolverEntry(None, monitor, True))
    if ctx.save_scalars:
        solvers.append(SolverEntry(None, {"Equation": "Save Scalars", "Procedure": ("SaveData", "SaveScalars"),
                                          "Filename": SCALARS_FILE, "Parallel Reduce": True,
                                          "Exec Solver": "After Saving"}, True))
        meta["scalars"] = SCALARS_FILE
    for i, s in enumerate(solvers, 1):
        s.sid = i

    # ---- equations per domain
    eq_sections: list[dict] = []
    eq_index: dict = {}
    body_eq = {}
    for d in domains:
        active_ids = [s.sid for s in solvers if s.physics is not None
                      and d in (s.domains if s.domains is not None else phys_domains.get(s.physics.tag, []))]
        if not active_ids:
            body_eq[d] = None
            continue
        kw = {"Active Solvers": active_ids, **ctx.equation_extra, **eqx[d]}
        key = _freeze({k: (tuple(v) if isinstance(v, list) else v) for k, v in kw.items()})
        if key not in eq_index:
            eq_sections.append(kw)
            eq_index[key] = len(eq_sections)
        body_eq[d] = eq_index[key]

    def dedupe(per: dict):
        secs, idx, assign = [], {}, {}
        for d, kw in per.items():
            if not kw:
                assign[d] = None
                continue
            key = _freeze(kw)
            if key not in idx:
                secs.append(kw)
                idx[key] = len(secs)
            assign[d] = idx[key]
        return secs, assign

    mat_secs, body_mat = dedupe(mat)
    bf_secs, body_bf = dedupe(bf)
    ic_secs, body_ic = dedupe(ic)

    # ---- simulation section
    sim: dict = {"Max Output Level": 5,
                 "Coordinate System": "Axi Symmetric" if axi else f"Cartesian {3 if sd == 1 or ctx.comp.get('sdim') == '2Dsurf' else sd}D",
                 "Coordinate Mapping": [1, 2, 3]}
    if mechanical_contacts:
        sim["Initialize Dirichlet Conditions"] = False
    n_primary = sum(1 for s in solvers if not s.post)
    coupling = max(int(step.get("coupling", 30) or 30), coupling_min)
    if transient:
        tfac = units.unit_info(step.get("tunit", "s"))[0]
        times = [t * tfac for t in parse_list(step.get("times", "range(0,0.1,1)"), ctx.params)]
        if len(times) < 2:
            raise SifError("Time Dependent: specify at least two output times, e.g. range(0,0.1,1)")
        sub = max(int(step.get("substeps", 1) or 1), 1)
        groups = time_groups(times)
        # Elmer saves at the FIRST step of each output block (MOD(step-1, interval) == 0, counted within each
        # timestep interval) and always at the last step.  To save at the end of every block of `sub` steps, each
        # group runs sub-1 unsaved steps first, then (n-1)*sub+1 steps saved every sub steps.
        sizes, counts, outs = [], [], []
        for dt, n in groups:
            if sub > 1:
                sizes.append(fmt_num(dt / sub))
                counts.append(sub - 1)
                outs.append(0)
            sizes.append(fmt_num(dt / sub))
            counts.append((n - 1) * sub + 1)
            outs.append(sub)
        maxwell = any(ph.kind == "physics.solid" and maxwell_materials(ph) for ph in ctx.active)
        plastic = any(ph.kind == "physics.solid" and plastic_materials(ph) for ph in ctx.active)
        sim.update({"Simulation Type": "Transient", "Timestepping Method": "BDF",
                    "BDF Order": 1 if maxwell else int(step.get("bdf", "2")),
                    "Timestep Sizes": sizes, "Timestep Intervals": counts, "Output Intervals": outs,
                    # One-way expansion uses the current heat solution for each mechanical step.
                    "Steady State Max Iterations": coupling if n_primary > 1 and not thermal_first else 1})
        if plastic or any(ph.kind in ("physics.beam", "physics.shell", "physics.acpr") for ph in ctx.active):
            sim["Timestepping Method"] = "Bossak"
            sim.pop("BDF Order")
        if plastic:
            meta["j2_plasticity"] = True
        meta["times"], t = [], times[0]
        for dt, n in groups:
            meta["times"] += [t + (i + 1) * dt for i in range(n)]
            t += n * dt
        meta["t0"] = times[0]
    elif freq:
        ffac = units.unit_info(step.get("funit", "Hz"))[0]
        freqs = [f * ffac for f in parse_list(step.get("freqs", "500"), ctx.params)]
        if not freqs:
            raise SifError("Frequency Domain: no frequencies given")
        meta["freqs"] = freqs
        if len(freqs) == 1:
            # Elmer reads "Frequency" (ListGetAngularFrequency, Lists.F90: omega = 2 pi Frequency, and only if there
            # is none "Angular Frequency"), the same for every harmonic solver, MagnetoDynamics2DHarmonic included
            sim.update({"Simulation Type": "Steady State", "Steady State Max Iterations": 1, "Output Intervals": [1],
                        "Frequency": float(freqs[0])})
        else:
            rows = "\n".join(f"      {i + 1} {fmt_num(f)}" for i, f in enumerate(freqs))
            sim.update({"Simulation Type": "Scanning", "Timestep Intervals": [len(freqs)], "Timestep Sizes": ["1"],
                        "Output Intervals": [1], "Steady State Max Iterations": 1,
                        "Frequency": SifValue(f"Variable Time\n    Real\n{rows}\n    End")})
        if induction_feedback:
            sim["Steady State Max Iterations"] = 40
            meta["induction_feedback"] = True
            if len(freqs) == 1:
                sim["Output Intervals"] = [0]
            for s in solvers:
                if not s.post:
                    s.keywords["Steady State Convergence Tolerance"] = 1e-8
                if len(freqs) == 1 and s.keywords.get("Procedure") in (
                        ("ResultOutputSolve", "ResultOutputSolver"), ("SaveData", "SaveScalars")):
                    s.keywords["Exec Solver"] = "After Simulation"
    else:
        sim.update({"Simulation Type": "Steady State", "Steady State Max Iterations": coupling if n_primary > 1 else 1,
                    "Output Intervals": [1]})
        if n_primary > 1:                              # segregated coupling of several physics
            # Elmer saves a steady-state run at every coupling iteration (hundreds of VTU files and an ever-growing
            # restart file); save the converged solution once, at the end
            sim["Output Intervals"] = [0]
            for s in solvers:
                if s.keywords.get("Procedure") in (("ResultOutputSolve", "ResultOutputSolver"),
                                                   ("SaveData", "SaveScalars")):
                    s.keywords["Exec Solver"] = "After Simulation"
            try:
                ctol = float(units.evaluate(str(step.get("coupling_tol", "1e-6") or "1e-6")))
            except Exception:
                ctol = 1e-6
            if ctol < coupling_tol_min:
                ctx.warnings.append(f"Coupling tolerance {ctol:g} raised to {coupling_tol_min:g}: the turbulence "
                                    "solve does not settle below that (k-epsilon stalls near 1e-4 at 1e-6)")
                ctol = coupling_tol_min
            try:
                crel = float(units.evaluate(str(step.get("coupling_relax", "1") or "1")))
            except Exception:
                crel = 1.0
            for s in solvers:
                if not s.post:
                    s.keywords["Steady State Convergence Tolerance"] = ctol
                    if crel != 1.0:
                        s.keywords["Steady State Relaxation Factor"] = crel
        if continuation in ("save", "reuse"):           # parametric continuation (COMSOL: reuse previous solution)
            sim["Output File"] = "restart.result"
            if continuation == "reuse":
                sim.update({"Restart File": "previous.result", "Restart Position": 0})
    if save_restart and not eigen and not freq and "Output File" not in sim:
        sim["Output File"] = "restart.result"          # another study may start from this solution
    if initial_restart and "Restart File" not in sim:
        sim.update({"Restart File": "initial.result", "Restart Position": 0})    # (the runner copies it in)
    sim["Solver Input File"] = "case.sif"
    # what the runner needs to judge convergence from Elmer's ComputeChange lines (nonlinear and coupling)
    def _num(v, default):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default
    # Dependent variables per physics (for cross-dependency detection)
    phys_depvars = {}
    for ph in ctx.active:
        pd = physics_def(ph.kind)
        inst = instance_variable(ph)
        own = {inst[1]} if inst else {v for (v, _l, _u) in pd.depvars.values()}
        phys_depvars[ph.tag] = {v.lower() for v in own}
    # Cross-dependencies: physics A depends on physics B's variables
    # Build dependency graph using per-physics nonlinear variables tracked in _mark_dep
    phys_deps = {tag: set() for tag in phys_depvars}
    for tag, depvars in phys_depvars.items():
        # Variables this physics depends on from its own nonlinear set
        own_nonlinear = ctx.phys_nonlinear.get(tag, set())
        for other_tag, other_depvars in phys_depvars.items():
            if other_tag != tag and (own_nonlinear & other_depvars):
                phys_deps[tag].add(other_tag)
    # Detect cyclic dependencies (two-way coupling): A depends on B and B depends on A
    # (or a single physics with two coupled domains such as cd.elyte <-> cd.electrode)
    phys_cross = {tag: False for tag in phys_depvars}
    for ph in ctx.active:
        if physics_def(ph.kind).id == "cd" and any(c.enabled and c.kind == "cd.electrode" for c in ph.children):
            phys_cross[ph.tag] = True
        if induction_feedback and ph.kind in ("physics.ht", "physics.mf"):
            phys_cross[ph.tag] = True
    for tag, deps in phys_deps.items():
        for other_tag in deps:
            if tag in phys_deps.get(other_tag, set()):
                phys_cross[tag] = True
                phys_cross[other_tag] = True
    meta["convergence"] = {
        "ss_maxit": int(sim.get("Steady State Max Iterations", 1) or 1),
        "solvers": [{"equation": str(s.keywords.get("Equation", "")).lower(), "post": bool(s.post),
                     "nl_maxit": int(_num(s.keywords.get("Nonlinear System Max Iterations"), 1)),
                     "nl_tol": _num(s.keywords.get("Nonlinear System Convergence Tolerance"), 1e-7),
                     "ss_tol": _num(s.keywords.get("Steady State Convergence Tolerance"), 1e-6),
                     "is_nonlinear": ctx.is_nonlinear_physics(s.physics) if s.physics else False,
                     "cross_depends": phys_cross.get(s.physics.tag, False) if s.physics else False}
                    for s in solvers if s.keywords.get("Equation")]}

    g = [0, 0, -1] if sd == 3 else [0, -1, 0]
    consts = {"Gravity": f"Real {g[0]} {g[1]} {g[2]} 9.80665", "Stefan Boltzmann": SIGMA_SB,
              "Permittivity of Vacuum": 8.8541878128e-12, "Permeability of Vacuum": 1.25663706212e-6,
              "Boltzmann Constant": 1.380649e-23, "Unit Charge": 1.602176634e-19}
    # Override with model-defined constants
    gnode = model.root.child("global")
    cnode = gnode.child("constants") if gnode else None
    if cnode and cnode.enabled:
        for row in cnode.get("values", []):
            nm = str(row.get("name", "")).strip()
            if nm:
                raw = str(row.get("expr", "0")).strip()
                try:                    # a number, with or without Elmer's "Real" (a bare text would be written as a String)
                    consts[nm] = float(raw[5:] if raw.lower().startswith("real ") else raw)
                except ValueError:
                    consts[nm] = raw

    # ---- write
    L = []
    w = L.append
    from .. import __version__
    w(f"! Generated by Studio {__version__}  (model: {model.root.label}, {study.label} / {step.label})")
    w("Check Keywords \"Warn\"\n")
    # MATC circuit definitions for CircuitsAndDynamics solver
    if hasattr(ctx, "circuit_matc_defs") and ctx.circuit_matc_defs:
        for line in ctx.circuit_matc_defs:
            w(line)
    for line in ctx.matc_defs.values():
        w(line)
    # ViewFactors resolves mesh.nodes below the results directory when it
    # runs as a separate native process. Keep the mesh path reachable there.
    result_directory = "." if enclosure_radiation else "results"
    w(f'Header\n  Mesh DB "." "mesh"\n  Include Path ""\n  Results Directory "{result_directory}"\nEnd\n')
    w("Simulation")
    for k, v in sim.items():
        if k == "Coordinate Mapping":
            w("  Coordinate Mapping(3) = 1 2 3")
        elif isinstance(v, list):
            w(f"  {k}({len(v)}) = " + " ".join(str(x) for x in v))
        else:
            w(kw_line(k, v))
    w("End\n")
    w("Constants")
    for k, v in consts.items():
        if k == "Gravity":
            w(f"  Gravity(4) = {g[0]} {g[1]} {g[2]} 9.80665")
        else:
            w(kw_line(k, v))
    w("End\n")
    for d in domains:
        w(f"Body {d}")
        w(f"  Name = \"Domain {d}\"")
        w(f"  Target Bodies(1) = {d}")
        if body_eq.get(d):
            w(f"  Equation = {body_eq[d]}")
        if body_mat.get(d):
            w(f"  Material = {body_mat[d]}")
        if body_bf.get(d):
            w(f"  Body Force = {body_bf[d]}")
        if body_ic.get(d):
            w(f"  Initial Condition = {body_ic[d]}")
        w("End\n")
    for s in solvers:
        w(f"Solver {s.sid}")
        if s.physics is not None:
            w(f"  ! {s.physics.label} ({s.physics.tag})")
        kws = dict(s.keywords)
        extra = [kws.pop("__extra__", ""), kws.pop("__extra2__", "")]
        if "Exec Solver" not in kws:
            kws = {"Exec Solver": "Always", **kws}
        for k, v in kws.items():
            if k == "Variable":
                w(f"  Variable = {v}")
            else:
                w(kw_line(k, v))
        for e in extra:
            for line in str(e).splitlines():
                if line.strip():
                    w("  " + line.strip())
        w("End\n")
    # Elmer Circuit components (CircuitsAndDynamics): written after the solvers
    for i, comp in enumerate(ctx.components, 1):
        w(f"Component {i}")
        for k, v in comp.items():
            w(kw_line(k, v))
        w("End\n")
    for i, kw in enumerate(eq_sections, 1):
        w(f"Equation {i}")
        for k, v in kw.items():
            if k == "Active Solvers":
                w(f"  Active Solvers({len(v)}) = " + " ".join(map(str, v)))
            else:
                w(kw_line(k, v))
        w("End\n")
    for title, secs in (("Material", mat_secs), ("Body Force", bf_secs), ("Initial Condition", ic_secs)):
        for i, kw in enumerate(secs, 1):
            w(f"{title} {i}")
            for k, v in kw.items():
                w(kw_line(k, v))
            w("End\n")
    # boundary conditions grouped by identical keyword sets
    groups: dict = {}
    order = []
    for b in boundaries:
        if not bc[b]:
            continue
        key = _freeze(bc[b])
        if key not in groups:
            groups[key] = (bc[b], [])
            order.append(key)
        groups[key][1].append(b)
    dest_index = {kw.get("Name"): i for i, (kw, _bl) in ((i, groups[k]) for i, k in enumerate(order, 1))}
    for key in order:
        kw = groups[key][0]
        v = kw.get("Mortar BC")
        if isinstance(v, tuple) and v[0] == "__pair__":
            kw["Mortar BC"] = SifValue(f"Integer {dest_index[f'{v[1]} destination']}")
    for i, key in enumerate(order, 1):
        kw, bl = groups[key]
        w(f"Boundary Condition {i}")
        w(f"  Target Boundaries({len(bl)}) = " + " ".join(map(str, bl)))
        for k, v in kw.items():
            w(kw_line(k, v))
        w("End\n")
    if len(domains) == 1 and nitf and nitf.enabled and nitf.get("buoy") and {"ht", "spf"} <= active_kinds:
        flow = next(ph for ph in ctx.active if ph.kind == "physics.spf")
        if not any(f.kind in ("spf.inlet", "spf.outlet", "spf.open") for f in _features(flow, "boundary")):
            # A pressure gauge fixes the additive null space without opening a wall.
            corner = min(geo.bbox_of.get("point", {}).values(), default=geo.bbox)
            position = [0.5*(a+b)*geo.scale for a, b in zip(corner[:3], corner[3:], strict=True)]
            w(f"Boundary Condition {len(order) + 1}")
            w('  Name = "Cavity pressure reference"')
            w("  Target Coordinates(1,3) = Real " + " ".join(f"{value:.16g}" for value in position))
            w("  Pressure = Real 0.0")
            w("End\n")
            meta["pressure_reference_m"] = position
    meta["solvers"] = [{"sid": s.sid, "physics": s.physics.tag if s.physics else None,
                        "equation": s.keywords.get("Equation"), "post": s.post} for s in solvers]
    if ctx.plane_thermal is not None:
        meta["plane_thermal"] = ctx.plane_thermal
    meta["nonlinear"] = sorted(ctx.nonlinear)
    text = "\n".join(L) + "\n"
    prelude = [line for call, line in units.MATC_PRELUDE.items() if call in text]
    if prelude:                                       # MATC helper functions, defined before any section uses them
        head, rest = text.split("\n", 1)
        text = head + "\n" + "\n".join(prelude) + "\n" + rest
    return SifResult(text, meta)
