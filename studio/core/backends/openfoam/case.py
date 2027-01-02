"""Model -> OpenFOAM case: what is refused, how each Studio feature maps onto a boundary condition, and the files.

Studio is SI throughout. Single-phase incompressible flow uses kinematic pressure p/rho and nu = mu/rho.
Pressures are divided by rho on the way in (boundary values, initial values) and the pressure result is multiplied
by rho on the way out. Two-phase flow uses physical pressure in pascals. Heat conduction is written for laplacianFoam as
dT/dt = DT lap(T) + Q/(rho Cp) with DT = k/(rho Cp).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

import numpy as np

from ... import units
from ...builder import explicit_step_refusal, physics_nodes, step_components, study_steps
from ...model import Model, Node, is_axisymmetric
from ...physics import COUPLINGS, FEATURES, INLET_RATE_UNITS, inlet_rate_value, physics_def
from ...sif import SifContext, SifError, _entities, _features, parse_list, time_groups
from .dialect import OPENCFD, RANS_MODELS
from . import dicts, vof
from .blocks import BlockLayout

SUPPORTED_PHYSICS = {"spf": "Single-Phase Flow", "ht": "Heat Transfer in Solids"}
SUPPORTED_FEATURES = {
    "spf": {"spf.fp", "spf.init", "spf.wall", "spf.inlet", "spf.outlet", "spf.symmetry"},
    "ht": {"ht.solid", "ht.init", "ht.source", "ht.temperature", "ht.heatflux", "ht.insulation", "ht.symmetry"}}
WHY_NOT = {
    "spf.vf": "a Volume Force (a momentum source is not mapped yet)",
    "spf.gravity": "Gravity (a momentum source is not mapped yet)",
    "spf.open": "an Open Boundary (traction-free with backflow has no exact counterpart among OpenFOAM's standard "
                "conditions; use an Outlet)",
    "ht.fluid": "a Fluid domain (convection by a velocity field is not part of laplacianFoam)",
    "ht.radiation": "Surface-to-Ambient Radiation (nonlinear in T; not mapped)",
}
STEP_WHY = {"study.eigen": "an Eigenfrequency study (OpenFOAM has no eigenvalue solver here)",
            "study.freq": "a Frequency Domain study (OpenFOAM solves in time only)"}


class FoamRefusal(RuntimeError):
    """The model cannot be solved faithfully by the OpenFOAM backend (the message says why and what to do)."""


def _fail(msg: str):
    raise FoamRefusal(msg + " Choose Elmer as the solver backend for this study.")


# --------------------------------------------------------------------------- quick check
def check_model(model: Model, study: Node) -> str | None:
    """The first reason the study cannot be solved by OpenFOAM, found without building the geometry; None if none."""
    try:
        _check(model, study)
    except FoamRefusal as exc:
        return str(exc)
    return None


def _check(model: Model, study: Node):
    """Every component the study solves (each one a separate OpenFOAM case), or the active one."""
    comps = model.components()
    if not comps:
        _fail("The model has no component.")
    why = explicit_step_refusal(study, "OpenFOAM")
    if why:
        raise FoamRefusal(why)
    for step in study_steps(study):
        if step.kind in STEP_WHY:
            _fail(f"{step.label} is {STEP_WHY[step.kind]}.")
        if str(step.get("initsol", "") or ""):
            _fail(f"{step.label} takes its initial values from another study's solution, which the OpenFOAM "
                  "backend does not map.")
    solved = [c for c in comps if any(c in step_components(model, s) for s in study_steps(study))] or [model.component]
    for comp in solved:
        with model.scoped(comp):
            _check_component(model, study, comp)


def _check_component(model: Model, study: Node, comp: Node):
    from ...study_runner import cross_references
    where = f" ({comp.label})" if len(model.components()) > 1 else ""
    if is_axisymmetric(comp):
        _fail(f"2D axisymmetric components{where} are not supported by the OpenFOAM backend (a wedge mesh is not "
              "verified).")
    refs = cross_references(model, comp)
    if refs:
        _fail(f"{comp.label} uses another component's results ({refs[0][0]}); values passed between components "
              "are not mapped to OpenFOAM.")
    steps = study_steps(study)
    for step in steps:
        sel = step.props.get("physics", {})
        active = [ph for ph in physics_nodes(model, comp) if ph.enabled and sel.get(ph.tag, True)]
        if len(active) > 1:
            _fail(f"{step.label} solves {len(active)} physics interfaces together{where} "
                  f"({', '.join(p.label for p in active)}); the OpenFOAM backend solves one at a time.")
        for ph in active:
            pid = physics_def(ph.kind).id
            if pid not in SUPPORTED_PHYSICS:
                _fail(f"{ph.label} is not supported by the OpenFOAM backend, which solves single-phase flow and "
                      "Heat Transfer in Solids only.")
            if pid == "spf" and ph.get("stokes", False):
                _fail(f"{ph.label}: Stokes flow (neglected inertia) is not mapped to OpenFOAM.")
            for f in ph.children:
                if not f.enabled or f.kind in SUPPORTED_FEATURES[pid]:
                    continue
                if f.kind in FEATURES and FEATURES[f.kind].section == "post":
                    continue
                _fail(f"{f.label} ({ph.label}{', ' + comp.label if where else ''}) is "
                      f"{WHY_NOT.get(f.kind, 'a feature the OpenFOAM backend does not map')}.")
    mp = comp.child("multiphysics")
    for c in (mp.children if mp is not None and mp.enabled else []):
        if c.enabled and c.kind in COUPLINGS:
            _fail(f"{c.label} is a multiphysics coupling; the OpenFOAM backend solves single physics only.")


# --------------------------------------------------------------------------- plan
@dataclass
class FoamPlan:
    physics: str                              # spf | ht
    app: str                                  # simpleFoam | pimpleFoam | laplacianFoam
    transient: bool
    params: dict
    bcs: dict = field(default_factory=dict)   # boundary -> (kind, {name: expression})
    patch_types: dict = field(default_factory=dict)
    init: dict = field(default_factory=dict)  # domain -> {name: expression}
    sources: dict = field(default_factory=dict)  # domain -> Q (W/m^3)
    rho: float = 1.0
    mu: float = 1.0
    k: float = 1.0
    cp: float = 1.0
    turbulence: str | None = None            # key in RANS_MODELS; None for laminar flow
    turb_intensity: float = 0.05              # RANS inlet turbulence intensity I (fraction of the inflow speed)
    turb_length: float | None = None          # Inherited RANS turbulence length in metres.
    turb_length_rule: str = "legacy"
    sa_ratio: float = 3.0                     # Modified viscosity divided by molecular viscosity
    inlet_turbulence: dict = field(default_factory=dict)
    resolved_turbulence: list = field(default_factory=list)
    nproc: int = 1                            # >1 => run in parallel (decomposePar / mpirun / reconstructPar)
    tol: float = 1e-7                         # SIMPLE: initial-residual tolerance
    maxit: int = 2000
    lin_tol: float = 1e-10
    lin_maxit: int = 1000
    nonorthogonal: int = 0
    pressure_correctors: int = 2
    outer_correctors: int = 1
    relaxation: float | None = None
    t0: float = 0.0
    dt: float = 1.0
    nsteps: int = 1
    sub: int = 1
    out_times: list = field(default_factory=list)   # output times (s), after t0
    ddt: str = "steadyState"
    labels: dict = field(default_factory=dict)      # boundary -> feature label (for messages)
    sdim: int = 2
    inlet_rates: dict = field(default_factory=dict)  # boundary -> (inlet group tag, total volumetric rate)
    inlet_groups: dict = field(default_factory=dict)  # boundary -> authored inlet feature tag
    tank: vof.Tank | None = None

    @property
    def turbulence_variables(self):
        return RANS_MODELS[self.turbulence][1] if self.turbulence else ()

    @property
    def DT(self) -> float:
        return self.k / (self.rho * self.cp)


class _Expr:
    """Studio expressions reduced to SI numbers of parameters and x, y, z (evaluated at face or cell centres)."""

    def __init__(self, ctx: SifContext):
        self.ctx = ctx

    def text(self, expr, what: str, space=True) -> str:
        ctx = self.ctx
        s = ctx._inline_funcs(ctx._expand(str(expr).strip() or "0"))
        try:
            syms = units.free_symbols(s) - set(ctx.params)
        except units.ExprError as exc:
            _fail(f"{what}: {exc}.")
        if "t" in syms:
            _fail(f"{what} depends on time ('{expr}'); time-dependent values are not mapped to OpenFOAM.")
        extra = syms - ({"x", "y", "z"} if space else set())
        if extra:
            dep = "space" if extra <= {"x", "y", "z"} else "the solution or an unknown symbol"
            _fail(f"{what} depends on {dep} ('{expr}': {', '.join(sorted(extra))}); the OpenFOAM backend needs "
                  f"{'a constant' if not space else 'parameters and x, y, z only'} here.")
        try:
            units.evaluate(s, {**ctx.params, "x": 0.0, "y": 0.0, "z": 0.0})
        except Exception as exc:
            _fail(f"{what}: cannot evaluate '{expr}' ({exc}).")
        return s

    def const(self, expr, what: str) -> float:
        return float(np.real(units.evaluate(self.text(expr, what, space=False), self.ctx.params)))


def evaluate_at(expr: str, params: dict, pts: np.ndarray) -> np.ndarray:
    """An expression of parameters and x, y, z (SI) at points (N, 3): an array of N values."""
    v = units.evaluate(expr, {**params, "x": pts[:, 0], "y": pts[:, 1], "z": pts[:, 2]})
    return np.broadcast_to(np.real(np.asarray(v, float)), (len(pts),)).copy()


def _solver_config(study: Node, ph: Node) -> Node | None:
    sols = study.child("study.solvers")
    return next((c for c in (sols.children if sols else []) if c.props.get("physics") == ph.tag), None)


def plan_case(model: Model, study: Node, step: Node, layout: BlockLayout, overrides=None) -> FoamPlan:
    _check(model, study)
    try:
        ctx = SifContext(model, study, step, layout.geo, 0, overrides)
    except SifError as exc:
        raise FoamRefusal(str(exc)) from exc
    ex = _Expr(ctx)
    geo = layout.geo
    ph = ctx.active[0]
    pid = physics_def(ph.kind).id
    doms = list(geo.numbers["domain"])
    phd = _entities(ctx, ph, "domain")
    if set(phd) != set(doms):
        _fail(f"{ph.label} covers domains {sorted(phd)} of {sorted(doms)}; the OpenFOAM backend meshes every domain "
              "and needs the physics on all of them.")
    transient = step.kind == "study.time"
    app = {"spf": "pimpleFoam" if transient else "simpleFoam", "ht": "laplacianFoam"}[pid]
    P = FoamPlan(pid, app, transient, dict(ctx.params), sdim=layout.sdim)

    closure = ph.get("turbulence_model", "laminar")
    if closure not in (None, "laminar") and closure not in RANS_MODELS:
        _fail(f"{ph.label}: unknown turbulence model '{closure}'.")
    P.turbulence = None if closure == "laminar" else closure
    if P.turbulence == "spalart_allmaras":
        P.sa_ratio = ex.const(ph.get("sa_ratio", "3"), f"{ph.label}: modified viscosity ratio")
        if not 0 < P.sa_ratio <= 1000:
            _fail(f"{ph.label}: the modified viscosity ratio must be greater than zero and at most 1000.")
    elif P.turbulence:
        P.turb_length_rule = ph.get("turb_length_rule", "legacy")
        P.turb_intensity = ex.const(ph.get("turb_intensity", "0.05"), f"{ph.label}: turbulence intensity")
        if not 0 < P.turb_intensity <= 1:
            _fail(f"{ph.label}: the turbulence intensity must be a fraction in (0, 1] (it is {P.turb_intensity:g}).")
        if str(ph.get("turb_length", "") or "").strip():
            P.turb_length = ex.const(ph.get("turb_length"), f"{ph.label}: turbulence length scale")
            if P.turb_length <= 0:
                _fail(f"{ph.label}: the turbulence length scale must be positive (it is {P.turb_length:g} m).")

    # ---- MPI parallelism: the study's Number of MPI processes (the setting the Elmer path uses)
    try:
        P.nproc = max(int(study.get("np", 1) or 1), 1)
    except (TypeError, ValueError):
        _fail(f"{study.label}: the number of MPI processes must be a positive integer (it is '{study.get('np')}').")

    # ---- materials: one constant value for all domains
    def material(kind, keys):
        vals = {k: {} for k in keys}
        for f in _features(ph, "domain"):
            if f.kind != kind:
                continue
            for d in _entities(ctx, f, "domain", set(phd)):
                for k in keys:
                    try:
                        e = ctx._mat_expr(f, k, d)
                    except SifError as exc:
                        raise FoamRefusal(str(exc)) from exc
                    vals[k][d] = ex.const(e, f"{f.label}: {k} in domain {d}")
        out = {}
        for k in keys:
            got = vals[k]
            missing = [d for d in phd if d not in got]
            if missing:
                _fail(f"{ph.label}: no {kind} feature gives '{k}' in domains {missing}.")
            v = list(got.values())
            if max(v) - min(v) > 1e-12 * max(abs(x) for x in v):
                _fail(f"{ph.label}: '{k}' differs between domains ({', '.join(f'{d}: {x:g}' for d, x in got.items())}); "
                      "the OpenFOAM backend solves with one constant value.")
            if v[0] <= 0:
                _fail(f"{ph.label}: '{k}' must be positive (it is {v[0]:g}).")
            out[k] = v[0]
        return out

    if pid == "spf":
        m = material("spf.fp", ["rho", "mu"])
        P.rho, P.mu = m["rho"], m["mu"]
    else:
        m = material("ht.solid", ["k", "rho", "Cp"])
        P.k, P.rho, P.cp = m["k"], m["rho"], m["Cp"]

    # ---- initial values and sources per domain (later features override earlier ones, as in the .sif)
    init_kind = f"{pid}.init"
    for f in _features(ph, "domain"):
        for d in _entities(ctx, f, "domain", set(phd)):
            if f.kind == init_kind:
                if pid == "spf":
                    P.init[d] = {c: ex.text(f.get(f"u{c}", "0"), f"{f.label}: u{c}") for c in "xyz"}
                    P.init[d]["p"] = ex.text(f.get("p0", "0"), f"{f.label}: pressure")
                else:
                    P.init[d] = {"T": ex.text(f.get("T0", "293.15[K]"), f"{f.label}: temperature")}
            elif f.kind == "ht.source":
                P.sources[d] = ex.const(f.get("Q0", "0"), f"{f.label}: heat source in domain {d}")

    # ---- boundary conditions (default features on the exterior only; later features override earlier ones)
    pb = set(geo.boundaries_of_domains(phd))
    exterior = {b for b in pb if len(set(geo.adj_up["boundary"].get(b, [])) & set(phd)) == 1}
    per: dict = {}
    for f in _features(ph, "boundary"):
        if f.kind in FEATURES and FEATURES[f.kind].section == "post":
            continue
        selected = _entities(ctx, f, "boundary", exterior if f.meta.get("default") else pb)
        if f.kind == "spf.inlet" and f.get("type") in INLET_RATE_UNITS and not selected:
            _fail(f"{f.label}: select at least one exterior inlet boundary.")
        for b in selected:
            earlier = per.get(b)
            if earlier is not None and not earlier.meta.get("default") and (
                    f.get("type") in INLET_RATE_UNITS or earlier.get("type") in INLET_RATE_UNITS):
                _fail(f"{f.label} and {earlier.label} overlap at boundary {b}. Use disjoint flow boundary conditions.")
            per[b] = f
    for b, f in sorted(per.items()):
        if b not in exterior:
            _fail(f"{f.label} acts on interior boundary {b}; a condition between two domains would need a baffle, "
                  "which the OpenFOAM backend does not create.")
        P.labels[b] = f.label
        if P.turbulence and f.kind == "spf.inlet":
            P.inlet_turbulence[b] = f.meta.get("inlet_turbulence", {})
            P.inlet_groups[b] = f.tag
        if f.kind == "spf.inlet" and f.get("type") in INLET_RATE_UNITS:
            try:
                rate = inlet_rate_value(f, ctx)
            except SifError as exc:
                raise FoamRefusal(str(exc)) from exc
            if f.get("type") == "mass_rate":
                rate /= P.rho
            P.inlet_rates[b] = (f.tag, rate)
            P.bcs[b], P.patch_types[b] = ("inlet_normal", {}), "patch"
        else:
            P.bcs[b], P.patch_types[b] = _bc(f, ex, pid)
            if "Ks" in P.bcs[b][1] and not P.turbulence:
                _fail(f"{f.label}: select a RANS closure for sand-grain roughness.")
            if "Ks" in P.bcs[b][1] and P.turbulence == "spalart_allmaras":
                _fail(f"{f.label}: use a smooth no-slip wall for Spalart–Allmaras.")
    for b in exterior - set(per):
        P.bcs[b], P.patch_types[b] = (("wall", {}), "wall") if pid == "spf" else (("zero", {}), "patch")

    # ---- solver settings
    cfg = _solver_config(study, ph)
    if cfg is not None:
        if int(cfg.get("nl_maxit", 0) or 0) > 0:
            P.maxit = int(cfg.get("nl_maxit"))
        P.tol = ex.const(cfg.get("nl_tol", "1e-7"), "Solver: nonlinear tolerance")
        P.lin_tol = ex.const(cfg.get("tol", "1e-10"), "Solver: linear tolerance")
        P.lin_maxit = int(cfg.get("maxit", 1000) or 1000)
    if numerics := study.meta.get("foam_options", {}).get("numerics"):
        P.lin_tol = numerics["linear_tolerance"]
        P.lin_maxit = numerics["linear_iterations"]
        P.nonorthogonal = numerics["nonorthogonal"]
        if transient:
            P.pressure_correctors = numerics.get("pressure_correctors") or 2
            P.outer_correctors = numerics.get("outer_correctors") or 1
        else:
            P.maxit = numerics.get("iterations") or 2000
            P.tol = numerics.get("residual_tolerance") or 1e-7
            P.relaxation = numerics.get("relaxation")
    if transient:
        tfac = units.unit_info(step.get("tunit", "s"))[0]
        times = [t * tfac for t in parse_list(step.get("times", "range(0,0.1,1)"), ctx.params)]
        if len(times) < 2:
            _fail(f"{step.label}: give at least two output times.")
        groups = time_groups(times)
        if len(groups) != 1:
            _fail(f"{step.label}: the output times are not equally spaced; the OpenFOAM backend runs one fixed "
                  "time step.")
        dt, n = groups[0]
        P.sub = max(int(step.get("substeps", 1) or 1), 1)
        P.t0, P.dt, P.nsteps = times[0], dt / P.sub, n * P.sub
        P.out_times = [times[0] + (i + 1) * dt for i in range(n)]
        P.ddt = "backward" if str(step.get("bdf", "2")) == "2" else "Euler"
    if tank := study.meta.get("foam_options", {}).get("free_surface"):
        if (pid != "spf" or not transient or P.sdim not in (2, 3) or P.turbulence or P.t0 != 0.
                or len(doms) != 1 or len(layout.block_list()) != 1):
            raise FoamRefusal("The free-surface study requires one fixed rectangular tank.")
        if any(ex.const(e, "Initial flow") != 0. for initial in P.init.values() for e in initial.values()):
            raise FoamRefusal("Start the two-phase tank from rest with the computed hydrostatic pressure.")
        lower = np.asarray([axis[0] for axis in layout.coords])*geo.scale
        upper = np.asarray([axis[-1] for axis in layout.coords])*geo.scale
        height = upper[1]-lower[1]
        P.tank = vof.Tank(P.rho, P.mu, **tank)
        if P.tank.gas_density >= P.rho:
            raise FoamRefusal("Use a gas density below the liquid density.")
        if warning := vof.fill_diagnostic(lower, upper, P.sdim, P.tank.liquid_width, P.tank.liquid_height,
                                          P.tank.initial_drop):
            raise FoamRefusal(warning)
        openings = [b for b, (kind, _) in P.bcs.items() if kind != "wall"]
        if openings:
            b = openings[0]
            top = layout.coords[1][-1]
            bounds = geo.bbox_of["boundary"][b]
            if (len(openings) != 1 or per[b].kind != "spf.outlet" or P.bcs[b][0] != "pressure"
                    or any(abs(bounds[i]-top)*geo.scale > height*1e-10 for i in (1, 4))):
                face = "edge" if P.sdim == 2 else "face"
                raise FoamRefusal(f"Use no-slip walls and at most one Outlet with the Pressure condition on the top {face}.")
            pressure = ex.const(per[b].get("p0", "0"), f"{per[b].label}: atmospheric pressure")
            if not np.isfinite(pressure):
                raise FoamRefusal("Use a finite constant pressure at the atmospheric opening.")
            P.tank = replace(P.tank, vent_boundary=b, vent_pressure_Pa=pressure)
        P.app = vof.MODULE
        P.ddt = "Euler"
    return P


def _bc(f: Node, ex: _Expr, pid: str):
    """(kind, expressions) and the patch type of one boundary feature."""
    lab = f.label
    if f.kind == "spf.wall":
        condition = f.get("cond", "noslip")
        if condition == "rough":
            height = ex.const(f.get("Ks"), f"{lab}: sand-grain roughness height")
            roughness_constant = ex.const(f.get("Cs"), f"{lab}: roughness constant")
            if not np.isfinite(height) or height < 0 or not .5 <= roughness_constant <= 1:
                _fail(f"{lab}: use a nonnegative roughness height and a constant between 0.5 and 1.0.")
            return ("wall", dict(Ks=dicts.fmt(height), Cs=dicts.fmt(roughness_constant))), "wall"
        return (("wall", {}) if condition == "noslip" else ("slip", {})), "wall"
    if f.kind == "spf.inlet":
        if f.get("type", "velocity") == "pressure":
            return ("pressure", {"p": ex.text(f.get("p0", "0"), f"{lab}: pressure")}), "patch"
        if f.get("spec", "normal") == "normal":
            return ("inlet_normal", {"U0": ex.text(f.get("U0", "0"), f"{lab}: normal inflow velocity")}), "patch"
        return ("inlet_field", {c: ex.text(f.get(f"u{c}", "0"), f"{lab}: u{c}") for c in "xyz"}), "patch"
    if f.kind == "spf.outlet":
        kind = "pressure_normal" if f.get("normal", False) else "pressure"
        return (kind, {"p": ex.text(f.get("p0", "0"), f"{lab}: pressure")}), "patch"
    if f.kind == "spf.symmetry":
        return ("symmetry", {}), "symmetryPlane"
    if f.kind == "ht.temperature":
        return ("temp", {"T": ex.text(f.get("T0", "293.15[K]"), f"{lab}: temperature")}), "patch"
    if f.kind in ("ht.insulation", "ht.symmetry"):
        return ("zero", {}), "patch"
    if f.kind == "ht.heatflux":
        if f.get("type", "general") == "general":
            return ("flux", {"q": ex.text(f.get("q0", "0"), f"{lab}: heat flux")}), "patch"
        return ("conv", {"h": ex.text(f.get("h", "10"), f"{lab}: heat transfer coefficient"),
                         "Text": ex.text(f.get("Text", "293.15[K]"), f"{lab}: external temperature")}), "patch"
    _fail(f"{lab} is {WHY_NOT.get(f.kind, 'a feature the OpenFOAM backend does not map')}.")


# --------------------------------------------------------------------------- dictionaries
def _control(P: FoamPlan, dialect=OPENCFD) -> str:
    if P.app == "simpleFoam":
        start, end, dt, wc, wi = 0, P.maxit, 1, "timeStep", P.maxit
    elif P.transient:
        start, end, dt, wc, wi = P.t0, P.t0 + P.nsteps * P.dt, P.dt, "timeStep", P.sub
    else:                                           # laplacianFoam, steady: one solve
        start, end, dt, wc, wi = 0, 1, 1, "timeStep", 1
    return (dicts.header("dictionary", "controlDict", "system")
            + dialect.control(P)
            + f"startFrom       startTime;\nstartTime       {start:.15g};\n"
              f"stopAt          endTime;\nendTime         {end:.15g};\ndeltaT          {dt:.15g};\n"
              f"writeControl    {wc};\nwriteInterval   {wi};\npurgeWrite      0;\nwriteFormat     ascii;\n"
              "writePrecision  15;\nwriteCompression off;\ntimeFormat      general;\ntimePrecision   12;\n"
              "runTimeModifiable false;\n")


def _schemes(P: FoamPlan) -> str:
    ddt = P.ddt if P.transient else "steadyState"
    if P.physics == "spf":
        div = ("    default         none;\n"
               f"    div(phi,U)      {'bounded ' if not P.transient else ''}Gauss linearUpwind grad(U);\n"
               "    div((nuEff*dev2(T(grad(U))))) Gauss linear;\n")
        if P.turbulence:
            # steady SIMPLE: the bounded form; transient pimpleFoam: no "bounded" (it removes div(phi) from a steady
            # equation, which a transient one does not need) and limitedLinear, as ESI's pimpleFoam RAS tutorials
            # (TJunction) use for the turbulence quantities
            for q in P.turbulence_variables:
                s = "Gauss limitedLinear 1" if P.transient else f"bounded Gauss linearUpwind grad({q})"
                div += f"    {f'div(phi,{q})':<15} {s};\n"
    else:
        div = "    default         none;\n"
    # kOmegaSST (and any wall-distance model) reads fvSchemes/wallDist at start-up
    wall_dist = "\nwallDist\n{\n    method          meshWave;\n}\n" if P.physics == "spf" and P.turbulence else ""
    return (dicts.header("dictionary", "fvSchemes", "system")
            + f"ddtSchemes\n{{\n    default         {ddt};\n}}\n\ngradSchemes\n{{\n    default         Gauss linear;\n}}\n\n"
              f"divSchemes\n{{\n{div}}}\n\nlaplacianSchemes\n{{\n    default         Gauss linear corrected;\n}}\n\n"
              "interpolationSchemes\n{\n    default         linear;\n}\n\nsnGradSchemes\n{\n    default         corrected;\n}\n"
            + wall_dist)


def _solution(P: FoamPlan, dialect=OPENCFD) -> str:
    tol, mi = f"{P.lin_tol:.6g}", P.lin_maxit
    if P.physics == "ht":
        return (dicts.header("dictionary", "fvSolution", "system")
                + f"solvers\n{{\n    T\n    {{\n        solver          PCG;\n        preconditioner  DIC;\n"
                  f"        tolerance       {tol};\n        relTol          0;\n        maxIter         {mi};\n    }}\n}}\n\n"
                  "SIMPLE\n{\n    nNonOrthogonalCorrectors 0;\n}\n")
    if P.app == "simpleFoam":
        relax = dialect.steady_relaxation(P)
        tsol = "".join(
            f"    {name}\n    {{\n        solver          smoothSolver;\n"
            f"        smoother        symGaussSeidel;\n"
            f"        tolerance       {tol};\n        relTol          0.1;\n        maxIter         {mi};\n    }}\n"
            for name in P.turbulence_variables
        )
        tres = "".join(f"        {name:<15} {P.tol:.6g};\n" for name in P.turbulence_variables)
        trelax = "".join(f"        {name:<15} {relax:g};\n" for name in P.turbulence_variables)
        return (dicts.header("dictionary", "fvSolution", "system")
                + f"solvers\n{{\n    p\n    {{\n        solver          GAMG;\n        smoother        GaussSeidel;\n"
                  f"        tolerance       {tol};\n        relTol          0.01;\n        maxIter         {mi};\n    }}\n"
                  f"    U\n    {{\n        solver          smoothSolver;\n        smoother        symGaussSeidel;\n"
                  f"        tolerance       {tol};\n        relTol          0.1;\n        maxIter         {mi};\n    }}\n"
                  f"{tsol}}}\n\n"
                  f"SIMPLE\n{{\n    nNonOrthogonalCorrectors {P.nonorthogonal};\n    consistent      yes;\n    pRefCell        0;\n"
                  f"    pRefValue       0;\n    residualControl\n    {{\n        p               {P.tol:.6g};\n"
                  f"        U               {P.tol:.6g};\n{tres}}}\n}}\n\n"
                  f"relaxationFactors\n{{\n    equations\n    {{\n        U               {relax:g};\n"
                  f"{trelax}        \".*\"            {relax:g};\n"
                  "    }\n}\n")
    # PIMPLE solves every transported field twice (name and nameFinal); the RAS fields need entries as well
    tnames = ("U", *P.turbulence_variables)
    upat = "(" + "|".join(f"{n}|{n}Final" for n in tnames) + ")"
    return (dicts.header("dictionary", "fvSolution", "system")
            + f"solvers\n{{\n    \"(p|pFinal)\"\n    {{\n        solver          GAMG;\n        smoother        GaussSeidel;\n"
              f"        tolerance       {tol};\n        relTol          0;\n        maxIter         {mi};\n    }}\n"
              f"    \"{upat}\"\n    {{\n        solver          smoothSolver;\n        smoother        symGaussSeidel;\n"
              f"        tolerance       {tol};\n        relTol          0;\n        maxIter         {mi};\n    }}\n}}\n\n"
              f"PIMPLE\n{{\n    nOuterCorrectors {P.outer_correctors};\n    nCorrectors     {P.pressure_correctors};\n"
              f"    nNonOrthogonalCorrectors {P.nonorthogonal};\n"
              "    pRefCell        0;\n    pRefValue       0;\n}\n")


def _fv_options(P: FoamPlan) -> str | None:
    src = {d: q for d, q in P.sources.items() if q != 0}
    if not src:
        return None
    body = ""
    for d, q in sorted(src.items()):
        body += (f"heatSource_dom{d}\n{{\n    type            scalarSemiImplicitSource;\n    selectionMode   cellZone;\n"
                 f"    cellZone        dom{d};\n    volumeMode      specific;\n    injectionRateSuSp\n    {{\n"
                 f"        T               ({q / (P.rho * P.cp):.15g} 0);\n    }}\n}}\n\n")
    return dicts.header("dictionary", "fvOptions", "system") + body


def write_case(P: FoamPlan, layout: BlockLayout, case: str, dialect=OPENCFD, *, block_mesh=True):
    """system/ and constant/ (the fields in 0/ need the mesh: write_fields after blockMesh)."""
    from .blocks import block_mesh_dict
    if block_mesh:
        dicts.write(os.path.join(case, "system", "blockMeshDict"), block_mesh_dict(layout, P.patch_types))
    if P.tank and (not dialect.modular or not block_mesh):
        raise FoamRefusal("Use a rectangular block mesh with the OpenFOAM Foundation free-surface solver.")
    dicts.write(os.path.join(case, "system", "controlDict"), _control(P, dialect))
    if P.nproc > 1:
        dicts.write(os.path.join(case, "system", "decomposeParDict"), _decompose_par_dict(P))
    if P.tank:
        dicts.write(os.path.join(case, "system", "fvSchemes"), vof.schemes())
        dicts.write(os.path.join(case, "system", "fvSolution"), vof.solution(P.lin_tol, P.lin_maxit, P.pressure_correctors))
        vof.write_transport(case, P.tank)
        return
    dicts.write(os.path.join(case, "system", "fvSchemes"), _schemes(P))
    dicts.write(os.path.join(case, "system", "fvSolution"), _solution(P, dialect))
    if dialect.modular and P.physics == "ht":
        if source := dialect.heat_source(P):
            dicts.write(os.path.join(case, "constant", "fvModels"), source)
    elif fo := _fv_options(P):
        dicts.write(os.path.join(case, "system", "fvOptions"), fo)
    if P.physics == "spf" and dialect.modular:
        for name, content in dialect.transport(P).items():
            dicts.write(os.path.join(case, "constant", name), content)
    elif P.physics == "spf":
        dicts.write(os.path.join(case, "constant", "transportProperties"),
                    dicts.header("dictionary", "transportProperties", "constant")
                    + f"transportModel  Newtonian;\n\n// nu = mu/rho = {P.mu:.15g}/{P.rho:.15g}\n"
                      f"nu              {P.mu / P.rho:.15g};\n")
        dicts.write(os.path.join(case, "constant", "turbulenceProperties"),
                    _turbulence_properties(P))
    else:
        thermal_properties = "physicalProperties" if dialect.modular else "transportProperties"
        dicts.write(os.path.join(case, "constant", thermal_properties),
                    dicts.header("dictionary", thermal_properties, "constant")
                    + f"// DT = k/(rho Cp) = {P.k:.15g}/({P.rho:.15g}*{P.cp:.15g})\n"
                      f"DT              DT [0 2 -1 0 0 0 0] {P.DT:.15g};\n")


def _turbulence_properties(P: FoamPlan) -> str:
    """constant/turbulenceProperties for OpenCFD releases."""
    if not P.turbulence:
        return (dicts.header("dictionary", "turbulenceProperties", "constant")
                + "simulationType  laminar;\n")
    tm = RANS_MODELS[P.turbulence][0]
    return (dicts.header("dictionary", "turbulenceProperties", "constant")
            + f"simulationType  RAS;\n\nRAS\n{{\n    RASModel      {tm};\n    turbulence    on;\n    printCoeffs   on;\n}}\n")


def _decompose_par_dict(P: FoamPlan) -> str:
    """system/decomposeParDict: split the mesh over P.nproc subdomains (scotch, simple)."""
    method = "scotch" if P.nproc > 2 else "simple"
    return (dicts.header("dictionary", "decomposeParDict", "system")
            + f"numberOfSubdomains {P.nproc};\n"
              f"method             {method};\n\n"
              f"simpleCoeffs\n{{\n    n                ({P.nproc} 1 1);\n    delta            1e-10;\n}}\n\n"
              f"scotchCoeffs\n{{\n}}\n\n"
              "hierarchicalCoeffs\n{\n    n                (1 1 1);\n    delta            1e-10;\n    order            xyz;\n}\n")


CMU = 0.09                                          # the k-epsilon / k-omega model constant C_mu
_OPEN = ("inlet_normal", "inlet_field", "pressure", "pressure_normal")


def inlet_hydraulic_diameter(points, faces, normals, dimension, wall_edges, symmetry_edges):
    """Return 4A/P for a connected planar opening bounded by walls or symmetry."""
    if not len(faces) or not np.allclose(normals, normals[:1], atol=1e-8, rtol=0):
        return None
    xyz = points[faces]
    relative = xyz - xyz[0, 0]
    span = float(np.ptp(xyz, axis=(0, 1)).max())
    if not span or np.max(np.abs(relative @ normals[0])) > 1e-8 * span:
        return None
    local = xyz - xyz[:, :1]
    area = float(.5 * np.linalg.norm(np.cross(local, np.roll(local, -1, axis=1)).sum(axis=1), axis=1).sum())
    edges = np.sort(np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1).reshape(-1, 2), axis=1)
    unique, inverse, counts = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    if (counts > 2).any():
        return None
    # Each internal edge links two faces. An aggregate of disconnected openings
    # has no single inlet length, even when all its faces share a plane.
    owners = np.argsort(inverse, kind="stable") // faces.shape[1]
    shared = (np.cumsum(counts) - 2)[counts == 2]
    neighbours = [[] for _ in faces]
    for left, right in zip(owners[shared], owners[shared + 1], strict=True):
        neighbours[left].append(right)
        neighbours[right].append(left)
    reachable, queue = {0}, [0]
    for face in queue:
        for other in neighbours[face]:
            if other not in reachable:
                reachable.add(other)
                queue.append(other)
    if len(reachable) != len(faces):
        return None
    outer_edges = unique[counts == 1]
    if dimension == 2:
        # Native planar flow has artificial caps normal to the extrusion axis.
        # The only physical perimeter edges span the thickness.
        a, b = outer_edges.T
        outer_edges = outer_edges[points[a, 2] != points[b, 2]]
    rim = {tuple(edge) for edge in outer_edges}
    if rim - wall_edges - symmetry_edges:
        return None
    wetted = np.asarray(sorted(rim & wall_edges), dtype=int).reshape(-1, 2)
    outer = points[wetted]
    perimeter = float(np.linalg.norm(outer[:, 0] - outer[:, 1], axis=1).sum())
    return 4 * area / perimeter if area > 0 and perimeter > 0 else None


def turbulence_scales(P: FoamPlan, specs: dict, speed_init: float = 0.0) -> dict:
    """Resolve each inlet and seed the domain from the largest inlet k."""
    P.resolved_turbulence.clear()
    vel = {b: s for b, s in specs.items() if s["kind"] in ("inlet_normal", "inlet_field")}
    inlets = {b: specs[b] for b in sorted(set(vel) | set(P.inlet_turbulence)) if b in specs}
    if not inlets:
        inlets = {b: s for b, s in specs.items() if s["kind"] in _OPEN}
    if not inlets:
        raise FoamRefusal("RANS initialization requires an inlet or pressure opening.")
    if P.turbulence == "spalart_allmaras":
        resolved = {}
        nu = P.mu/P.rho
        for boundary in inlets:
            override = P.inlet_turbulence.get(boundary, {})
            if override and override.get("method") != "modified_viscosity_ratio":
                raise FoamRefusal(f"{P.labels.get(boundary, boundary)}: select a modified viscosity ratio or inherit physics defaults.")
            ratio = override.get("viscosity_ratio", P.sa_ratio)
            modified = ratio*nu
            nut = modified*ratio**3/(ratio**3+7.1**3)
            values = dict(nuTilda=np.array([modified]), nut=np.array([nut]))
            resolved[boundary] = values
            P.resolved_turbulence.append(dict(boundary=boundary, label=P.labels.get(boundary),
                                              basis="Prescribed modified viscosity ratio" if override else "Inherited modified viscosity ratio",
                                              modified_viscosity_ratio=ratio, molecular_nu_m2_s=nu,
                                              values={name: [float(a[0]), float(a[0])] for name, a in values.items()}))
        seed = max(resolved.values(), key=lambda values: values["nuTilda"][0])
        return {**{name: float(a[0]) for name, a in seed.items()}, **resolved}
    pressure = [float(np.mean(s["p"])) for s in specs.values() if "p" in s]
    pressure_speed = float(np.sqrt(2 * np.ptp(pressure))) if len(pressure) > 1 else 0.
    uref = max((float(np.linalg.norm(s["U"], axis=1).max()) for s in vel.values()),
               default=speed_init or pressure_speed)
    resolved = {}
    for b, spec in inlets.items():
        override = P.inlet_turbulence.get(b, {})
        speed = (np.linalg.norm(spec["U"], axis=1) if b in vel else
                 np.array([override.get("speed_m_s", uref)]))
        method = override.get("method", "intensity")
        if method == "modified_viscosity_ratio":
            raise FoamRefusal(f"{P.labels.get(b, b)}: choose a two-equation inlet specification or inherit physics defaults.")
        I = override.get("intensity", P.turb_intensity)
        length_source = override.get("length_source", "inherit")
        length = (None if length_source == "hydraulic" else override.get("length_m", P.turb_length))
        diameter = spec.get("hydraulic_diameter")
        derivation = {}
        if method == "viscosity_ratio":
            if b not in vel and "speed_m_s" not in override:
                raise FoamRefusal(f"{P.labels.get(b, b)}: enter an operating speed for the viscosity-ratio specification.")
            basis = "Intensity and turbulent viscosity ratio"
            length = None
            k = np.maximum(1.5 * (speed * I)**2, 1e-12)
            ratio = override["viscosity_ratio"]
            nu = P.mu / P.rho
            omega = k / (ratio * nu)
            eps = CMU * k * omega
            derivation = dict(viscosity_ratio=ratio, molecular_nu_m2_s=nu)
        elif method == "intensity":
            basis = "Inlet length override" if "length_m" in override else "Inherited length"
            if length is None:
                if P.turb_length_rule == "legacy" and length_source == "inherit":
                    # Preserve the legacy qualified planar scale and 3D rectangular estimate.
                    ext = np.sort(spec["extent"][:P.sdim])[::-1]
                    size = float(ext[0])
                    if P.sdim == 3:
                        size = float(2 * ext[0] * ext[1] / (ext[0] + ext[1])) if size > 0 else 0.
                    length = .07 * size
                    basis = "Legacy inlet scale"
                else:
                    if diameter is None:
                        raise FoamRefusal(f"{P.labels.get(b, b)}: enter a turbulence length, a viscosity ratio, "
                                          "or direct quantities. Automatic hydraulic diameter needs a planar internal-flow opening.")
                    length = .07 * diameter
                    basis = "0.07 × hydraulic diameter"
                    if spec.get("opening_patches", 1) > 1:
                        derivation["opening_patches"] = spec["opening_patches"]
            if not np.isfinite(length) or length <= 0:
                raise FoamRefusal(f"{P.labels.get(b, b)}: the turbulence length must be positive.")
            if b not in vel and P.turb_length_rule != "legacy" and "speed_m_s" not in override:
                raise FoamRefusal(f"{P.labels.get(b, b)}: specify a reference speed or direct turbulence quantities "
                                  "for a pressure-driven inlet.")
            k = np.maximum(1.5 * (speed * I)**2, 1e-12)
            eps = CMU**.75 * k**1.5 / length
            omega = eps / (CMU * k)
        else:
            basis = "Prescribed k and " + ("ε" if method == "k_epsilon" else "ω")
            length, I = None, None
            k = np.full(len(speed), override["k"])
            if method == "k_epsilon":
                eps = np.full(len(speed), override["dissipation"])
                omega = eps / (CMU * k)
            else:
                omega = np.full(len(speed), override["dissipation"])
                eps = CMU * k * omega
        nut = k / omega
        values = dict(k=k, epsilon=eps, omega=omega, nut=nut)
        if not all(np.isfinite(a).all() and (a > 0).all() for a in values.values()):
            raise FoamRefusal(f"{P.labels.get(b, b)}: the inlet turbulence values must be finite and positive.")
        resolved[b] = values
        P.resolved_turbulence.append(dict(boundary=b, label=P.labels.get(b), basis=basis,
                                          intensity=I, length_m=length, hydraulic_diameter_m=diameter,
                                          speed_m_s=[float(speed.min()), float(speed.max())] if I is not None else None,
                                          values={name: [float(a.min()), float(a.max())]
                                                  for name, a in values.items()}, **derivation))
    # The peak k provides a reproducible initial scale, including for pressure backflow
    # on outlets. The imposed values for other patches are independent.
    first = max(resolved, key=lambda b: float(resolved[b]["k"].max()))
    initial = resolved[first]
    scale = next(row["length_m"] for row in P.resolved_turbulence if row["boundary"] == first)
    index = int(initial["k"].argmax())
    return {**{key: float(vals[index]) for key, vals in initial.items()}, "L": scale, "U": uref, **resolved}


def _turb_bc(specs: dict, ref: dict, field: str) -> str:
    """Write the transport-variable and eddy-viscosity patch conditions for the selected closure."""
    v0 = ref[field]
    wall = {"k": "kqRWallFunction", "epsilon": "epsilonWallFunction", "omega": "omegaWallFunction",
            "nuTilda": "fixedValue", "nut": "nutLowReWallFunction" if "nuTilda" in ref else "nutkWallFunction"}[field]
    body = ""
    for b, s in sorted(specs.items()):
        kind, nf = s["kind"], len(s["faces"])
        if kind == "symmetry":
            body += _entry(f"bnd{b}", "type symmetryPlane;")
        elif kind == "wall":
            values = s["values"]
            if field == "nut" and "Ks" in values:
                body += _entry(f"bnd{b}", "type nutkRoughWallFunction;\n"
                               f"Ks {dicts.field_value(values['Ks'], nf)};\n"
                               f"Cs {dicts.field_value(values['Cs'], nf)};\nvalue uniform 0;")
            else:
                value = 0. if field in ("nut", "nuTilda") else v0
                body += _entry(f"bnd{b}", f"type {wall};\nvalue uniform {dicts.fmt(value)};")
        elif field == "nut":
            value = dicts.field_value(ref[b][field], nf) if b in ref and kind in ("inlet_normal", "inlet_field") else "uniform " + dicts.fmt(v0)
            body += _entry(f"bnd{b}", f"type calculated;\nvalue {value};")
        elif kind in ("inlet_normal", "inlet_field"):
            body += _entry(f"bnd{b}", f"type fixedValue;\nvalue {dicts.field_value(ref[b][field], nf)};")
        elif kind in ("pressure", "pressure_normal"):
            opening = float(ref[b][field][0]) if b in ref else v0
            body += _entry(f"bnd{b}", f"type inletOutlet;\ninletValue uniform {dicts.fmt(opening)};\n"
                                      f"value uniform {dicts.fmt(v0)};")
        else:                                           # slip
            body += _entry(f"bnd{b}", "type zeroGradient;")
    return body


def _turbulence_fields(P: FoamPlan, tdir: str, n_cells: int, specs: dict, empty: str, speed_init: float = 0.0) -> None:
    """Initialize the closure's transported scalars and turbulent kinematic viscosity."""
    dimensions = {"k": "[0 2 -2 0 0 0 0]", "epsilon": "[0 2 -3 0 0 0 0]", "omega": "[0 0 -1 0 0 0 0]",
                  "nut": "[0 2 -1 0 0 0 0]", "nuTilda": "[0 2 -1 0 0 0 0]"}
    ref = turbulence_scales(P, specs, speed_init)
    for name in (*P.turbulence_variables, "nut"):
        text = (dicts.header("volScalarField", name, "0")
                + f"dimensions      {dimensions[name]};\n\ninternalField   uniform {dicts.fmt(ref[name])};\n\n"
                  f"boundaryField\n{{\n{_turb_bc(specs, ref, name)}{empty}}}\n")
        dicts.write(os.path.join(tdir, name), text)

def _normals(pm, fl) -> np.ndarray:
    p = pm.points[pm.faces[fl]]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return n / np.linalg.norm(n, axis=1)[:, None]


def boundary_specs(P: FoamPlan, pm) -> dict:
    """Per patch: the face list, outward normals, centres (SI) and the evaluated boundary values (SI, not kinematic)."""
    out = {}
    areas, group_areas = {}, {}
    for b, (group, _) in P.inlet_rates.items():
        points = pm.points[pm.faces[pm.patch_faces(f"bnd{b}")]]
        # Polygon area vector, using local coordinates for translated geometry.
        points = points - points[:, :1]
        areas[b] = .5 * np.linalg.norm(np.cross(points, np.roll(points, -1, axis=1)).sum(axis=1), axis=1).sum()
        if not np.isfinite(areas[b]) or areas[b] <= 0:
            _fail(f"{P.labels[b]}: boundary {b} has no finite inlet area.")
        group_areas[group] = group_areas.get(group, 0.) + areas[b]
    depth = float(np.ptp(pm.points[:, 2])) if P.sdim == 2 and areas else 1.
    walls, symmetry = set(), set()
    if P.turbulence:
        for b, (kind, _) in P.bcs.items():
            if kind not in ("wall", "symmetry"):
                continue
            faces = pm.faces[pm.patch_faces(f"bnd{b}")]
            edges = np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1).reshape(-1, 2)
            rim = walls if kind == "wall" else symmetry
            rim.update(tuple(edge) for edge in np.sort(edges, axis=1))
    openings = {}
    for b, (kind, ex) in P.bcs.items():
        fl = pm.patch_faces(f"bnd{b}")
        C = pm.face_centres[fl]
        n = _normals(pm, fl)
        vals = {k: evaluate_at(e, P.params, C) for k, e in ex.items()}
        own = pm.owner[fl]
        d = np.abs(np.einsum("ij,ij->i", n, C - pm.cell_centres[own]))
        pts = pm.points[np.unique(pm.faces[fl])]
        out[b] = {"kind": kind, "faces": fl, "normals": n, "centres": C, "values": vals, "cells": own, "delta": d,
                  "extent": np.ptp(pts, axis=0)}
        if P.turbulence and (kind in ("inlet_normal", "inlet_field") or b in P.inlet_turbulence or kind in _OPEN):
            openings.setdefault(P.inlet_groups.get(b, b), []).append(b)
        if b in P.inlet_rates:
            group, rate = P.inlet_rates[b]
            speed = rate * depth / group_areas[group]
            if not np.isfinite(speed) or speed <= 0:
                _fail(f"{P.labels[b]}: the specified rate and area do not yield a positive finite speed.")
            vals["U0"] = np.full(len(fl), speed)
            out[b]["volume_flow_rate"] = speed * areas[b]
    for boundaries in openings.values():
        # One authored inlet can be split into several CAD faces. Shared seams
        # are internal to that opening and do not contribute to the wetted rim.
        faces = np.concatenate([out[b]["faces"] for b in boundaries])
        normals = np.concatenate([out[b]["normals"] for b in boundaries])
        diameter = inlet_hydraulic_diameter(pm.points, pm.faces[faces], normals, P.sdim, walls, symmetry)
        for b in boundaries:
            if diameter is None and len(boundaries) > 1:
                # An inlet condition may also target separate openings. Retain
                # their own scale if a patch has a complete physical rim.
                out[b]["hydraulic_diameter"] = inlet_hydraulic_diameter(
                    pm.points, pm.faces[out[b]["faces"]], out[b]["normals"], P.sdim, walls, symmetry)
            else:
                out[b]["hydraulic_diameter"] = diameter
                out[b]["opening_patches"] = len(boundaries)
    return out


def _entry(name: str, body: str) -> str:
    return f"    {name}\n    {{\n" + "\n".join(f"        {line}" for line in body.strip().splitlines()) + "\n    }\n"


def write_fields(P: FoamPlan, pm, case: str, start_name: str = "0"):
    """0/U and 0/p (Laminar Flow) or 0/T (heat), with per-face values where they vary."""
    specs = boundary_specs(P, pm)
    if P.tank:
        vof.write_fields(case, pm, P.tank)
        if P.tank.vent_boundary is not None:
            vent = specs[P.tank.vent_boundary]
            vent["p"] = vent["values"]["p"]
        return specs
    dom = pm.cell_zone()
    cc = pm.cell_centres
    tdir = os.path.join(case, start_name)
    empty = _entry("frontAndBack", "type empty;") if P.sdim == 2 else ""

    def internal(name):
        v = np.zeros(pm.n_cells)
        for d, ex in P.init.items():
            sel = dom == d
            if name in ex and np.any(sel):
                v[sel] = evaluate_at(ex[name], P.params, cc[sel])
        return v

    if P.physics == "spf":
        U = np.column_stack([internal(c) for c in "xyz"])
        if P.sdim == 2:
            U[:, 2] = 0.0
        pk = internal("p") / P.rho
        ub, pbody = "", ""
        for b, s in sorted(specs.items()):
            kind, n, nf = s["kind"], s["normals"], len(s["faces"])
            if kind == "wall":
                ub += _entry(f"bnd{b}", "type noSlip;")
            elif kind == "slip":
                ub += _entry(f"bnd{b}", "type slip;")
            elif kind in ("inlet_normal", "inlet_field"):
                if kind == "inlet_normal":
                    val = -s["values"]["U0"][:, None] * n
                else:
                    val = np.column_stack([s["values"][c] for c in "xyz"])
                if P.sdim == 2:
                    val[:, 2] = 0.0
                s["U"] = val
                condition = "type fixedValue;"
                if "volume_flow_rate" in s:
                    condition = f"type flowRateInletVelocity;\nvolumetricFlowRate {dicts.fmt(s['volume_flow_rate'])};"
                ub += _entry(f"bnd{b}", f"{condition}\nvalue {dicts.field_value(val, nf)};")
            elif kind == "pressure":
                ub += _entry(f"bnd{b}", "type zeroGradient;")
            elif kind == "pressure_normal":
                nn = n[0]
                vf = np.eye(3) - np.outer(nn, nn)
                st = [vf[0, 0], vf[0, 1], vf[0, 2], vf[1, 1], vf[1, 2], vf[2, 2]]
                ub += _entry(f"bnd{b}", "type directionMixed;\nrefValue uniform (0 0 0);\nrefGradient uniform (0 0 0);\n"
                                        f"valueFraction uniform {dicts.fmt(st)};\nvalue uniform (0 0 0);")
            elif kind == "symmetry":
                ub += _entry(f"bnd{b}", "type symmetryPlane;")
            if kind in ("pressure", "pressure_normal"):
                pv = s["values"]["p"] / P.rho
                s["p"] = pv
                pbody += _entry(f"bnd{b}", f"type fixedValue;\nvalue {dicts.field_value(pv, nf)};")
            elif kind == "symmetry":
                pbody += _entry(f"bnd{b}", "type symmetryPlane;")
            else:
                pbody += _entry(f"bnd{b}", "type zeroGradient;")
        dicts.write(os.path.join(tdir, "U"), dicts.header("volVectorField", "U", start_name)
                    + f"dimensions      [0 1 -1 0 0 0 0];\n\ninternalField   {dicts.field_value(U, len(U))};\n\n"
                      f"boundaryField\n{{\n{ub}{empty}}}\n")
        dicts.write(os.path.join(tdir, "p"), dicts.header("volScalarField", "p", start_name)
                    + "// kinematic pressure p/rho (m^2/s^2); Studio converts it back to Pa\n"
                      f"dimensions      [0 2 -2 0 0 0 0];\n\ninternalField   {dicts.field_value(pk, len(pk))};\n\n"
                      f"boundaryField\n{{\n{pbody}{empty}}}\n")
        if P.turbulence:
            _turbulence_fields(P, tdir, pm.n_cells, specs, empty, float(np.linalg.norm(U, axis=1).max()))
    else:
        T = internal("T")
        tb = ""
        for b, s in sorted(specs.items()):
            kind, nf = s["kind"], len(s["faces"])
            if kind == "temp":
                tb += _entry(f"bnd{b}", f"type fixedValue;\nvalue {dicts.field_value(s['values']['T'], nf)};")
            elif kind == "zero":
                tb += _entry(f"bnd{b}", "type zeroGradient;")
            elif kind == "flux":
                g = s["values"]["q"] / P.k
                tb += _entry(f"bnd{b}", f"type fixedGradient;\ngradient {dicts.field_value(g, nf)};")
            elif kind == "conv":
                h, Te = s["values"]["h"], s["values"]["Text"]
                f = h / (h + P.k / s["delta"])
                s["f"] = f
                tb += _entry(f"bnd{b}", f"type mixed;\nrefValue {dicts.field_value(Te, nf)};\n"
                                        f"refGradient uniform 0;\nvalueFraction {dicts.field_value(f, nf)};\n"
                                        f"value {dicts.field_value(Te, nf)};")
        dicts.write(os.path.join(tdir, "T"), dicts.header("volScalarField", "T", start_name)
                    + f"dimensions      [0 0 0 1 0 0 0];\n\ninternalField   {dicts.field_value(T, len(T))};\n\n"
                      f"boundaryField\n{{\n{tb}{empty}}}\n")
    return specs


def time_name(t: float) -> str:
    """OpenFOAM's directory name of time t (timeFormat general, timePrecision 12)."""
    return f"{t:.12g}"
