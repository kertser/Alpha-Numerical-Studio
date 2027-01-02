"""Version 1. No client-supplied identity, permissions, paths or executable names."""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError


class Error(Exception):
    def __init__(self, code, **details):
        super().__init__(code)
        self.code = code
        self.details = details

    def payload(self):
        return {"error": self.code, "details": self.details}


def require(condition, code, **details):
    if not condition:
        raise Error(code, **details)


def uid():
    return uuid.uuid4().hex


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(value):
    data = value if isinstance(value, bytes) else encode(value).encode()
    return hashlib.sha256(data).hexdigest()


def decode(data):
    def unique(items):
        result = dict(items)
        require(len(result) == len(items), "duplicate-field")
        return result

    def number(text):
        x = float(text)
        require(math.isfinite(x), "nonfinite")
        return x

    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=number, parse_float=number)
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise Error("invalid-json") from exc


Id = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
Hash = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
Key = Annotated[str, Field(pattern="^[a-zA-Z0-9_.-]{1,64}$")]
Revision = Annotated[int, Field(ge=1, le=2**53 - 1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Scope(Record):
    project: Id
    revision: Revision


class Entity(Scope):
    component: Id
    build: Hash
    topology: Hash
    level: Literal["boundary"]
    number: Annotated[int, Field(gt=0)]
    owner: Id
    signature: Hash


class SetValue(Record):
    op: Literal["set"]
    node: Id
    field: Key
    expression: Annotated[str, Field(max_length=160)]
    display_unit: Annotated[str, Field(max_length=24)] | None = None


class Terminal(Record):
    op: Literal["terminal"]
    node: Id
    face: Entity


class Copy(Record):
    op: Literal["duplicate", "delete"]
    node: Id


Change = Annotated[Union[SetValue, Terminal, Copy], Field(discriminator="op")]
Changes = Annotated[list[Change], Field(min_length=1, max_length=12)]


class Request(Record):
    version: Literal[1]
    project: Id


class History(Request):
    op: Literal["revision"]
    revision: Revision


class Snapshot(Request):
    op: Literal["snapshot"]


class Base(Request):
    base: Revision


class Read(Base):
    op: Literal["geometry", "preflight"]


class Describe(Base):
    op: Literal["describe"]
    node: Id


class Preview(Base):
    op: Literal["preview", "draft"]
    changes: Changes


class Write(Base):
    key: Key


class Commit(Write):
    op: Literal["commit", "propose"]
    changes: Changes
    plan: Hash


class Undo(Write):
    op: Literal["undo"]


class Decide(Write):
    op: Literal["adopt", "reject"]
    proposal: Id
    plan: Hash


class Submit(Write):
    op: Literal["mesh", "solve"]
    study: Id


class Stop(Request):
    op: Literal["stop"]
    run: Id
    key: Key


class ForceJob(Request):
    op: Literal["force-job"]
    run: Id
    attempt: Id
    key: Key


class RetryJob(Write):
    op: Literal["retry-job"]
    run: Id
    attempt: Id


class Query(Request):
    op: Literal["run", "evidence"]
    run: Id


class Evaluate(Request):
    op: Literal["evaluate"]
    run: Id
    artifact: Hash
    field: Literal["T"]
    frame: Literal[0]
    association: Literal["point"]
    method: Literal["volume_mean", "nodal_mean", "minimum", "maximum"]


class Events(Request):
    op: Literal["events"]
    after: Annotated[int, Field(ge=0, le=2**53 - 1)]


Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f/\\]+$")]
Expression = Annotated[str, Field(max_length=160)]
Level = Literal["object", "domain", "boundary", "edge", "point"]


class Parameter(Record):
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,31}$")]
    expr: Expression
    descr: Annotated[str, Field(max_length=256, pattern=r"^[^\x00-\x1f]*$")] = ""


class Parameters(Record):
    op: Literal["parameters"]
    rows: Annotated[list[Parameter], Field(max_length=64)]


class Component(Record):
    op: Literal["component"]
    dimension: Literal["1D", "2D", "2Daxi", "2Dsurf", "3D"]


class Rename(Record):
    op: Literal["rename"]
    node: Id
    label: Label


class Sequence(Record):
    op: Literal["duplicate", "delete", "enable", "disable", "earlier", "later", "clear-mesh"]
    node: Id


class DeleteFeatures(Record):
    op: Literal["delete-features"]
    nodes: Annotated[list[Id], Field(min_length=2, max_length=160)]


class Transfer(Record):
    op: Literal["transfer"]
    node: Id
    destination: Id
    mode: Literal["copy", "move"]


class Reorder(Record):
    op: Literal["reorder"]
    node: Id
    anchor: Id
    side: Literal["before", "after"]


class Settings(Record):
    fields: dict[Key, Union[Expression, bool, int, Annotated[list[Id], Field(max_length=32)]]]
    support: Hash | None = None


class Insert(Settings):
    op: Literal["insert"]
    parent: Id
    kind: Key


class Configure(Settings):
    op: Literal["configure"]
    node: Id


class NamedSelection(Record):
    op: Literal["selection"]
    name: Label
    build: Hash
    level: Level
    numbers: Annotated[list[Annotated[int, Field(gt=0)]], Field(min_length=1, max_length=512)]


class ForgetSelection(Record):
    op: Literal["forget"]
    name: Label


class Prepare(Record):
    op: Literal["prepare"]
    build: Hash


class Wizard(Record):
    op: Literal["wizard"]
    build: Hash
    physics: Literal["heat", "joule"]
    stationary: bool


class GuidedModel(Record):
    op: Literal["guided-model"]
    dimension: Literal["1D", "2D", "2Daxi", "2Dsurf", "3D"]
    interfaces: list[Literal["ht", "ec", "spf", "solid", "es", "tds", "pde", "cd", "acpr", "plate", "beam", "shell",
                             "mf", "cir", "optics"]] = Field(default_factory=list, max_length=13)
    study: Literal["stationary", "time", "eigen", "freq", "raytrace"] | None = None
    build: Hash | None = None


class DisplayValue(Base):
    op: Literal["display-value"]
    expression: Expression
    source_unit: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.*/^()-]{1,64}$")]
    target_unit: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.*/^()-]{1,64}$")]


class Interface(Record):
    second_species: bool = False
    op: Literal["interface"]
    kind: Literal["ht", "ec", "mp.jh", "mp.ih", "mp.te", "mp.nitf", "mp.ech", "stationary", "time", "eigen", "freq", "spf", "solid", "es", "tds", "pde", "cd", "acpr", "plate", "beam", "shell", "mf", "cir", "optics", "raytrace"]
    also: Literal["ht", "ec", "mp.jh", "mp.ih", "mp.te", "mp.nitf", "mp.ech", "stationary", "time", "eigen", "freq", "spf", "solid", "es", "tds", "pde", "cd", "acpr", "plate", "beam", "shell", "mf", "cir", "optics", "raytrace"] | None = None

    flow: ConfigureFlow | None = None


class OpticalLine(Record):
    wavelength_nm: Annotated[int | float, Field(gt=0, le=100000)]
    weight: Annotated[int | float, Field(ge=0, le=1e9)]
    absorption_per_m: Annotated[int | float, Field(ge=0, le=1e9)]


class SpectralInterval(Record):
    minimum_nm: Annotated[int | float, Field(gt=0, le=100000)]
    maximum_nm: Annotated[int | float, Field(gt=0, le=100000)]
    width_nm: Annotated[int | float, Field(ge=1e-6, le=100000)]
    interpretation: Literal["lines", "density"]
    reference: Literal["full", "interval"]


class StaticExposure(Record):
    duration_s: Annotated[int | float, Field(gt=0, le=1e12)]
    scoring: Literal["cells", "voxels", "detectors"]
    quantity: Literal["fluence", "absorbed_volume", "incident", "absorbed_surface"]


class SpectralCoefficientTable(Record):
    citation: Annotated[str, Field(min_length=1, max_length=480, pattern=r"^[^\x00-\x1f]+$")]
    samples_nm: Annotated[list[Annotated[list[Annotated[int | float, Field(ge=0, le=1e9)]],
                                         Field(min_length=2, max_length=2)]],
                          Field(min_length=2, max_length=4096)]


class OpticalLoss(SpectralCoefficientTable):
    quantity: Literal["absorption_per_m", "kappa"]


class AcousticImpedanceTable(Record):
    citation: Annotated[str, Field(min_length=1, max_length=480, pattern=r"^[^\x00-\x1f]+$")]
    samples_hz: Annotated[list[Annotated[list[Annotated[int | float, Field(ge=-1e12, le=1e12)]],
                                         Field(min_length=3, max_length=3)]],
                          Field(min_length=2, max_length=4096)]


class SourceSpectrum(Record):
    interpretation: Literal["lines", "density"]
    reference: Literal["full", "interval"]
    citation: Annotated[str, Field(min_length=1, max_length=480, pattern=r"^[^\x00-\x1f]+$")]
    samples_nm: Annotated[list[Annotated[list[Annotated[int | float, Field(ge=0, le=1e9)]],
                                         Field(min_length=2, max_length=2)]],
                          Field(min_length=1, max_length=4096)]


class OpticalParameters(Record):
    loss: OpticalLoss | None = None
    exposure: StaticExposure | None = None
    interval: SpectralInterval | None = None
    lines: Annotated[list[OpticalLine], Field(min_length=1, max_length=16)]
    packets: Annotated[int, Field(ge=100, le=1000000)]
    batches: Annotated[int, Field(ge=2, le=64)]
    seed: Annotated[int, Field(ge=1, le=2147483647)]
    threads: Literal[1, 2]
    path_depth: Annotated[int, Field(ge=0, le=256)] = 16
    mesh_size: Annotated[int, Field(ge=1, le=9)]
    grid: Annotated[list[Annotated[int, Field(ge=1, le=128)]], Field(min_length=3, max_length=3)]


class WindowIllumination(OpticalParameters):
    build: Hash
    power: Expression
    refractive_index: Expression
    side: Literal["upper", "lower"] = "upper"


class RayAnalysis(Record):
    op: Literal["add-ray-analysis"]
    window: WindowIllumination | None = None


class OpticalBound(Record):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    lower: Annotated[float, Field(ge=0, le=1e12)]
    upper: Annotated[float, Field(gt=0, le=1e12)]


class OpticalSearch(Record):
    bounds: Annotated[list[OpticalBound], Field(min_length=1, max_length=4)]
    detector: Id
    goal: Literal["maximize", "minimize", "target"]
    target_W: Annotated[float, Field(ge=-1e12, le=1e12)]
    evaluations: Annotated[int, Field(ge=3, le=64)]
    packets: Annotated[int, Field(ge=100, le=100000, multiple_of=4)]
    tolerance: Annotated[float, Field(ge=1e-5, le=.25)]


class OpticalSettings(OpticalParameters):
    search: OpticalSearch | None = None
    op: Literal["configure-optics"]
    study: Id


class FrequencySettings(Record):
    op: Literal["configure-frequency"]
    study: Id
    frequencies: Annotated[list[Expression], Field(min_length=1, max_length=32)]


class EigenSettings(Record):
    op: Literal["configure-eigen"]
    analysis: Literal["modal", "prestress", "buckling"] = "modal"
    study: Id
    modes: int = Field(ge=1, le=12)
    shift: Expression


class OutputGrid(Record):
    study: Id
    interval: Expression
    outputs: int = Field(ge=1, le=64)
    substeps: int = Field(ge=1, le=32)


class ChangeStudy(Record):
    op: Literal["change-study"]
    study: Id
    kind: Literal["stationary", "time", "freq", "eigen"]


class TimeSettings(OutputGrid):
    op: Literal["configure-time"]
    monitor: bool | None = None
    heat_monitors: Annotated[list[Id], Field(max_length=4)] | None = None
    initial_temperature_run: Id | None = None
    bdf: Literal["1", "2"]


class MotionSettings(OutputGrid):
    op: Literal["configure-motion"]
    integrator: Literal["heun", "euler"]
    cfl: float = Field(gt=0, le=0.5)


class DynamicsSettings(OutputGrid):
    op: Literal["configure-dynamics"]
    sine_frequency: Expression | None = None


class ConfigureSolid(Record):
    op: Literal["configure-solid"]
    kinematics: Literal["small-strain", "finite-deformation", "plane-stress", "plane-strain",
                        "finite-plane-stress", "finite-plane-strain", "axisymmetric", "finite-axisymmetric"]
    finite_material: Literal["saint-venant-kirchhoff", "neo-hookean"] | None = None


class BlockDistribution(Record):
    nx: Annotated[int, Field(ge=2, le=10000)]
    ny: Annotated[int, Field(ge=2, le=10000)]
    expansion_y: Annotated[int | float, Field(ge=1, le=100)]
    nz: Annotated[int, Field(ge=2, le=10000)] | None = None
    expansion_z: Annotated[int | float, Field(ge=1, le=100)] | None = None


class FoamTurbulence(Record):
    length_rule: Literal["legacy", "hydraulic"] = "legacy"
    closure: Literal["k_epsilon", "k_omega_sst", "rng_k_epsilon", "realizable_k_epsilon", "spalart_allmaras"]
    intensity: Annotated[int | float, Field(gt=0, le=1)] = .05
    length_m: Annotated[int | float, Field(gt=0, le=1e6)] | None = None
    modified_viscosity_ratio: Annotated[int | float, Field(gt=0, le=1000)] | None = None


class FoamNumerics(Record):
    linear_tolerance: Annotated[int | float, Field(ge=1e-14, le=.1)] = 1e-10
    linear_iterations: Annotated[int, Field(ge=1, le=4000)] = 1000
    nonorthogonal: Annotated[int, Field(ge=0, le=6)] = 0
    residual_tolerance: Annotated[int | float, Field(ge=1e-14, le=.1)] | None = None
    iterations: Annotated[int, Field(ge=1, le=6000)] | None = None
    relaxation: Annotated[int | float, Field(gt=0, le=1)] | None = None
    pressure_correctors: Annotated[int, Field(ge=1, le=8)] | None = None
    outer_correctors: Annotated[int, Field(ge=1, le=8)] | None = None


class SphericalLiquidFill(Record):
    center_m: Point3
    radius_m: Annotated[Number, Field(gt=0, le=1e6)]


class FreeSurfaceTank(Record):
    liquid_width: Annotated[Number, Field(gt=0, le=1e6)] | None = None
    liquid_height: Annotated[Number, Field(gt=0, le=1e6)] | None = None
    initial_drop: SphericalLiquidFill | None = None
    gas_density: Annotated[Number, Field(gt=0, le=1e6)]
    gas_viscosity: Annotated[Number, Field(gt=0, le=1e6)]
    surface_tension: Annotated[Number, Field(ge=0, le=1e6)]
    gravity: Annotated[Number, Field(ge=0, le=1e3)] = 9.81


class FlowBackend(Record):
    distribution: BlockDistribution | None = None
    turbulence: FoamTurbulence | None = None
    numerics: FoamNumerics | None = None
    free_surface: FreeSurfaceTank | None = None
    op: Literal["flow-backend"]
    study: Id
    backend: Literal["elmer", "openfoam"]
    version: Literal["13", "14"] | None = None
    processes: Annotated[int, Field(ge=1, le=8)] | None = None
    cell_size_m: Annotated[int | float, Field(gt=0, le=1e6)] | None = None


class ConfigureFlow(Record):
    op: Literal["configure-flow"]
    formulation: Literal["laminar", "stokes", "k_epsilon", "rans"]
    turbulence: FoamTurbulence | None = None


class ConfigureCoupling(Record):
    op: Literal["configure-coupling"]
    study: Id
    iterations: int = Field(ge=2, le=1000)
    tolerance: float = Field(ge=1e-14, le=1e-6)
    relaxation: Annotated[int | float, Field(gt=0, le=1)]


class ConfigureSolver(Record):
    op: Literal["configure-solver"]
    study: Id
    interface: Literal["ht", "ec", "spf", "solid", "es", "tds", "pde", "cd", "acpr", "plate", "beam", "shell", "mf"]
    species_interface: Id | None = None
    linear: Literal["auto", "direct", "iterative"] = "auto"
    method: Literal["BiCGStabl", "GMRES"] = "BiCGStabl"
    tolerance: float = Field(default=1e-10, ge=1e-14, le=1e-10)
    iterations: int = Field(default=1000, ge=1, le=10000)
    nonlinear: float = Field(default=1e-7, ge=1e-14, le=1e-7)
    limit: int = Field(default=0, ge=0, le=1000)
    load_increments: int | None = Field(default=None, ge=1, le=24)


class MaterialOrigin(Record):
    """Descriptive user-supplied attribution. Never used to look up or trust values."""
    name: Label
    grade: Annotated[str, Field(max_length=120, pattern=r"^[^\x00-\x1f]*$")]
    citation: Annotated[str, Field(min_length=1, max_length=480, pattern=r"^[^\x00-\x1f]+$")]
    conditions: Annotated[str, Field(max_length=200, pattern=r"^[^\x00-\x1f]*$")]
    acknowledged: bool


class RayTable(Record):
    text: Annotated[str, Field(min_length=1, max_length=131072)]
    length_unit: Literal["m", "mm", "cm", "um"]
    exterior: Literal["void", "ambient"]


class OpticalLayer(Record):
    n: Annotated[int | float, Field(gt=0, le=1000)]
    k: Annotated[int | float, Field(ge=0, le=1000)]
    thickness_nm: Annotated[int | float, Field(gt=0, le=1e8)]


class AngularScatter(Record):
    A: Annotated[int | float, Field(gt=0, le=1e6)]
    B: Annotated[int | float, Field(ge=0, le=1e6)]
    g: Annotated[int | float, Field(ge=0, le=10)]


class OpticalCoating(Record):
    layers: Annotated[list[OpticalLayer], Field(max_length=12)]
    brdf: AngularScatter | None = None
    btdf: AngularScatter | None = None


class InletTurbulence(Record):
    method: Literal["intensity", "viscosity_ratio", "k_epsilon", "k_omega", "modified_viscosity_ratio"]
    length_source: Literal["inherit", "hydraulic", "manual"] = "inherit"
    intensity: Annotated[int | float, Field(gt=0, le=1)] | None = None
    length_m: Annotated[int | float, Field(gt=0, le=1e6)] | None = None
    speed_m_s: Annotated[int | float, Field(gt=0, le=1e6)] | None = None
    viscosity_ratio: Annotated[int | float, Field(gt=0, le=1e6)] | None = None
    k: Annotated[int | float, Field(gt=0, le=1e12)] | None = None
    dissipation: Annotated[int | float, Field(gt=0, le=1e18)] | None = None


class VolumePhase(Record):
    law: Literal["Rayleigh", "isotropic", "tabulated"]
    table: Annotated[list[Annotated[list[Annotated[int | float, Field(ge=-1, le=1e12)]],
                                    Field(min_length=2, max_length=2)]],
                     Field(min_length=2, max_length=4096)] | None = None


class PersonalCard(Record):
    name: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^/\\\x00-\x1f]+$")]
    grade: Annotated[str, Field(max_length=120, pattern=r"^[^\x00-\x1f]*$")]
    conditions: Annotated[str, Field(max_length=200, pattern=r"^[^\x00-\x1f]*$")]
    citation: Annotated[str, Field(min_length=1, max_length=480, pattern=r"^[^\x00-\x1f]+$")]
    properties: dict[Key, Annotated[str, Field(max_length=60)]]
    index_nm: Annotated[list[Annotated[list[Annotated[int | float, Field(gt=0, le=1e12)]], Field(min_length=2, max_length=2)]],
                        Field(min_length=2, max_length=4096)] | None = None
    medium_loss: OpticalLoss | None = None
    medium_scattering: SpectralCoefficientTable | None = None


class ConductivityOrientation(Record):
    x_deg: Annotated[int | float, Field(ge=-360, le=360)] = 0
    y_deg: Annotated[int | float, Field(ge=-360, le=360)] = 0
    z_deg: Annotated[int | float, Field(ge=-360, le=360)] = 0


class Assignment(Record):
    inlet_turbulence: InletTurbulence | None = None
    electrode: Id | None = None
    species_interface: Id | None = None
    coating: OpticalCoating | None = None
    rays: RayTable | None = None
    op: Literal["assign"]
    kind: Literal["material", "mp.te", "mp.nitf", "mp.ech", "ht.temperature", "ht.heatflux", "ec.pot", "ec.ground",
                  "ht.init", "ec.init", "mesh.mapped", "mesh.distribution", "mesh.bl", "mesh.size", "local.size",
                  "optics.medium", "optics.raysrc", "optics.regsrc", "optics.surfsrc", "optics.detector", "optics.finish",
                  "mf.ecd", "mf.coil", "mf.pot", "mf.pmc", "cir.resistor", "cir.vsource", "cir.isource",
                  "beam.section", "beam.segment_section", "beam.fixed", "beam.tip", "beam.line_load",
                  "shell.section", "shell.local_section", "shell.symmetry", "shell.clamped", "shell.simple", "shell.diaphragm",
                  "shell.pressure", "shell.edge_load", "plate.lemm", "plate.load", "plate.simple", "plate.clamped", "plate.disp",
                  "acpr.start", "acpr.src", "acpr.pulse", "acpr.pressure", "acpr.soft", "acpr.nacc", "acpr.imp", "acpr.pwr", "acpr.swr", "acpr.efc",
                  "cd.electrode", "cd.ies", "cd.epot", "cd.egnd", "cd.encd", "cd.er", "cd.es", "cd.pot", "cd.init", "cd.ncd", "cd.sym", "cd.source",
                  "pde.cfeq", "pde.init", "pde.dir", "pde.flux",
                  "dg.pnmv", "tds.esc", "tds.tp", "tds.init", "tds.conc", "tds.flux", "tds.reac", "tds.sym", "tds.outflow",
                  "spf.inlet", "spf.outlet", "spf.init", "spf.open", "spf.symmetry",
                  "spf.wall", "spf.gravity", "spf.vf", "solid.fixed", "solid.bload", "solid.damp", "solid.maxwell", "solid.plastic",
                  "solid.roller", "solid.symmetry", "solid.spring", "solid.disp", "solid.stop",
                  "solid.bodyload", "solid.gravity", "solid.rotframe", "ht.source", "ht.fluid",
                  "ht.radiation", "ht.enclosure", "ht.symmetry", "ec.ncd", "es.pot", "es.ground",
                  "es.init", "es.infinity", "es.scd", "es.scharge", "es.terminal"]
    variant: Literal["radiating", "plane_px", "plane_nx", "plane_py", "plane_ny", "plane_pz", "plane_nz",
                     "auto", "manual",
                     "geometric", "reverse_geometric", "normal_speed", "flux_speed", "mean_speed", "moving_avg_bv", "moving_avg_primary", "moving_pulse_primary", "moving_primary", "avg_primary", "avg_linear", "avg_bv", "avg_lim", "avg_tafel_a", "avg_tafel_c", "bv_conc", "expr", "electrolyte", "activation", "stack", "mirror", "diffuse", "absorber", "coating", "absolute", "incident", "escaped", "entered",
                     "forward", "backward", "net",
                     "exitance", "collimated", "Lambertian", "isotropic", "background", "domain_override", "stranded", "massive", "film_primary", "film_linear", "film_bv", "current_primary", "current_bv", "current_linear", "current_lim", "current_tafel_a",
                     "current_tafel_c", "primary", "bv", "linear", "lim", "tafel_a", "tafel_c", "forced", "boussinesq", "conjugate", "supg", "galerkin", "flow_supg", "flow_galerkin", "migration", "faraday", "nernst", "mt", "normal", "field", "mass_rate", "volume_rate", "noslip", "slip", "rough",
                     "traction", "force", "total", "pressure", "convective", "general", "conversion", "free", "fixed",
                     "w", "thx", "thy", "w_thx", "w_thy", "thx_thy", "w_thx_thy",
                     "x", "y", "z", "xy", "yz", "xz", "xyz"] | None = None
    node: Id | None = None
    build: Hash
    numbers: Annotated[list[Annotated[int, Field(gt=0)]], Field(max_length=512)] = []
    named: Label | None = None
    repair_named: Label | None = None
    target_level: Literal["domain", "boundary", "edge", "point"] | None = None
    algorithm: Literal["1", "4", "10"] | None = None
    library: Label | None = None
    custom: MaterialOrigin | None = None
    conductivity_mode: Literal["isotropic", "directional"] | None = None
    conductivity_orientation: ConductivityOrientation | None = None
    index_card: PersonalCard | None = None
    volume_phase: VolumePhase | None = None
    medium_loss: OpticalLoss | None = None
    medium_scattering: SpectralCoefficientTable | None = None
    acoustic_impedance: AcousticImpedanceTable | None = None
    source_spectrum: SourceSpectrum | None = None
    emitting_domain: Annotated[int, Field(gt=0)] | None = None
    fields: dict[Key, Expression] = {}


class RemoveInput(Record):
    op: Literal["remove-input"]
    node: Id


class Sample(Record):
    x: Expression
    y: Expression


class Definition(Record):
    op: Literal["define"]
    kind: Literal["variables", "func.analytic", "func.interp"]
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,31}$")]
    expression: Expression = ""
    argument: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,31}$")] = "x"
    argument_unit: Annotated[str, Field(max_length=32, pattern=r"^[A-Za-z0-9µ°*/() ^-]*$")] = ""
    output_unit: Annotated[str, Field(max_length=32, pattern=r"^[A-Za-z0-9µ°*/() ^-]*$")] = ""
    table: Annotated[list[Sample], Field(max_length=64)] = []
    node: Id | None = None


class Science(Base):
    op: Literal["science"]
    final_build: Hash | None = None


class SampleFunction(Base):
    op: Literal["sample"]
    node: Id
    start: Expression
    end: Expression
    count: Annotated[int, Field(ge=2, le=128)]


class MeshAsset(Write):
    op: Literal["generate-mesh"]
    component: Id


class FieldAddress(Request):
    frame: int | None = Field(default=None, ge=0, lt=64)
    run: Id
    revision: Revision
    artifact: Hash
    mesh: Hash
    field: Key
    checksum: Hash


Number = int | float
Coordinate = Annotated[Number, Field(ge=-1e9, le=1e9)]
Point3 = Annotated[list[Coordinate], Field(min_length=3, max_length=3)]


class PlotPlane(Record):
    level: Number | None = None
    additionalLevels: Annotated[list[Number], Field(min_length=1, max_length=2)] | None = None
    normal: list[Number] = Field(min_length=3, max_length=3)
    position: Annotated[Number, Field(gt=0, lt=1)]
    additional: Annotated[list[Annotated[Number, Field(gt=0, lt=1)]], Field(min_length=1, max_length=2)] | None = None
    additionalNormals: Annotated[list[Point3 | None], Field(min_length=1, max_length=2)] | None = None
    contours: Literal[0, 8]
    outline: bool


def section_planes(normal, position, additional, additional_normals):
    extra = additional or []
    require(additional_normals is None or len(additional_normals) == len(extra), "invalid-plane")
    directions = [normal, *(n if n is not None else normal for n in (additional_normals or [None] * len(extra)))]
    planes = []
    for direction, fraction in zip(directions, [position, *extra], strict=True):
        length = math.hypot(*direction)
        require(math.isfinite(length) and length > 1e-12 and 0 < fraction < 1, "invalid-plane")
        unit = [x / length for x in direction]
        for other, previous in planes:
            dot = sum(a * b for a, b in zip(unit, other, strict=True))
            require(1 - abs(dot) > 1e-12 or abs(fraction - (previous if dot >= 0 else 1 - previous)) > 1e-6,
                    "duplicate-section")
        planes.append((unit, fraction))
    return planes


def isosurface_levels(level, additional):
    levels = [level, *(additional or ())]
    require(all(value is not None and math.isfinite(value) for value in levels) and
            len(set(map(float, levels))) == len(levels), "invalid-isosurface")
    return levels


class Deformation(Record):
    scale: Literal["auto"] | Annotated[Number, Field(ge=0)] = "auto"
    phase_deg: Annotated[Number, Field(ge=-360, le=360)] = 0
    outline: bool = False


class PlotFlow(Record):
    mode: Literal["arrows", "streamlines"]
    axis: Literal[0, 1]
    station: int = Field(gt=0, lt=100)
    density: Literal[6, 12, 24]
    checksum: Hash


class PlotCamera(Record):
    position: Point3
    target: Point3
    up: Point3
    scale: Annotated[Number, Field(gt=0, le=1e9)]
    angle: Annotated[Number, Field(gt=0, lt=180)]
    parallel: bool
    fitSpan: Annotated[list[Annotated[Number, Field(gt=0, le=1e9)]], Field(min_length=2, max_length=2)] | None = None


class PlotVolume(Record):
    resolution: Literal[32, 48, 64]
    opacity: Annotated[Number, Field(ge=.05, le=1)] = .65
    floor: Annotated[Number, Field(ge=0, lt=1)] = 0
    crop: Annotated[list[Coordinate], Field(min_length=6, max_length=6)] | None = None


class PlotAnnotation(Record):
    end: Literal["minimum", "maximum"]
    node: Annotated[int, Field(ge=0, lt=2**31)]
    label: Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f]+$")] | None = None


class PlotDisplay(Record):
    divisions: Literal[4, 8, 12, 20] | None = None
    contourLevels: Annotated[list[Number], Field(min_length=1, max_length=19)] | None = None
    flow: PlotFlow | None = None
    plane: PlotPlane | None = None
    volume: PlotVolume | None = None
    deformation: Deformation | None = None
    palette: Literal["Viridis", "Cividis", "Classic Studio", "Blue–red"] = "Viridis"
    limits: Literal["symmetric"] | Annotated[list[Number], Field(min_length=2, max_length=2)] | None = None
    center: Number | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    camera: PlotCamera | None = None
    axes: bool | None = None
    edges: bool | None = None
    annotation: PlotAnnotation | None = None


class PlotAddress(FieldAddress):
    name: str = Field(min_length=1, max_length=64)
    derived: bool


class PlotHistory(PlotAddress):
    op: Literal["plot-history"]
    before: Revision | None = None


class SavePlot(PlotAddress):
    op: Literal["save-plot"]
    key: Id
    previous: Annotated[int, Field(ge=0, le=2**53-2)]
    display: PlotDisplay


class ProjectPlotReference(Record):
    plot: Hash
    version: Revision


class ProjectPlots(Request):
    op: Literal["project-plots"]
    entry: ProjectPlotReference | None = None
    before: Revision | None = None


class NodalStatistics(FieldAddress):
    op: Literal["nodal-statistics"]
    boundary_map: bool = False


class SpatialSamples(PlotAddress):
    op: Literal["spatial-samples"]
    start_m: Point3
    end_m: Point3 | None = None
    count: Annotated[int, Field(ge=2, le=256)] = 65


class NativeSamples(FieldAddress):
    op: Literal["native-samples"]
    start: Annotated[int, Field(ge=0, lt=250000)]
    count: Annotated[int, Field(gt=0, le=1024)]


class CellEvaluation(Request):
    op: Literal["cell-evaluation"]
    run: Id
    revision: Revision
    artifact: Hash
    expressions: Annotated[list[Expression], Field(max_length=8)] = Field(default_factory=list)
    frame: Annotated[int, Field(ge=0, lt=64)] | None = None


class AnalysisRun(Record):
    run: Id
    revision: Revision
    artifact: Hash


class MeshFaceRange(Request):
    op: Literal["mesh-face-range"]
    run: Id
    revision: Revision
    artifact: Hash
    region: Literal["internal", "boundary"]
    metric: Literal["angle", "skewness"]
    minimum: Annotated[Number, Field(ge=0)]
    maximum: Annotated[Number, Field(ge=0)] | None = None
    page: Annotated[int, Field(ge=0, le=400)] = 0
    inspect: Annotated[int, Field(ge=0, lt=600000)] | None = None
    reference: AnalysisRun | None = None


class AnalysisField(AnalysisRun):
    frame: Annotated[int, Field(ge=0, lt=64)] | None = None
    mesh: Hash
    field: Key
    checksum: Hash
    name: Annotated[str, Field(min_length=1, max_length=64)]
    derived: bool


class ProfileArc(Record):
    plane: Literal["xy", "yz", "zx"]
    radius_m: Annotated[Number, Field(gt=0, le=1e9)]
    start_deg: Annotated[Number, Field(ge=-360, le=360)]
    stop_deg: Annotated[Number, Field(ge=-360, le=720)]
    plot: Literal["polar", "angle", "distance"] = "polar"
    tangential: Literal[True] | None = None


class Directivity(Record):
    normalization: Literal["peak", "axis", "pressure"]
    axis_deg: Annotated[Number, Field(ge=-360, le=360)] = 0
    log_frequency: bool = False


class ProfileCurve(Record):
    minimum: Coordinate
    maximum: Coordinate
    unit: Literal["m", "mm", "um"]
    x: Annotated[str, Field(min_length=1, max_length=160)]
    y: Annotated[str, Field(min_length=1, max_length=160)]
    z: Annotated[str, Field(min_length=1, max_length=160)]


class ProfilePlotScale(Record):
    values: bool = False
    frequency: bool = False


class ProfileAnalysis(Record):
    kind: Literal["profile"]
    source: AnalysisField
    reference: AnalysisField | None = None
    overlay_frames: Annotated[list[Annotated[int, Field(ge=0, lt=64)]], Field(min_length=2, max_length=4)] | None = None
    comparison_view: Literal["difference", "relative"] | None = None
    history_axis: Literal["time", "frequency"] | None = None
    probes_m: Annotated[list[Point3], Field(min_length=1, max_length=3)] | None = None
    probe_index: Annotated[int, Field(ge=1, le=3)] | None = None
    probe_view: Literal["difference"] | None = None
    phasor: Literal["amplitude", "rms", "phase", "real", "imaginary"] | None = None
    phasor_axis: Literal["x", "y", "z", "xx", "yy", "zz", "xy", "yz", "xz"] | None = None
    phasor_view: Literal["polar"] | None = None
    plot_scale: ProfilePlotScale | None = None
    arc: ProfileArc | None = None
    curve: ProfileCurve | None = None
    exterior_tag: Key | None = None
    directivity: Directivity | None = None
    start_m: Point3
    via_m: Annotated[list[Point3], Field(min_length=1, max_length=32)] | None = None
    end_m: Point3 | None = None
    count: Annotated[int, Field(ge=2, le=256)] = 65


class ArchivedSelection(Record):
    label: Label
    checksum: Hash


class IntegralAnalysis(Record):
    kind: Literal["integral"]
    source: AnalysisField
    level: Literal["domain", "boundary"]
    entities: Annotated[list[Annotated[int, Field(gt=0)]], Field(max_length=512)]
    selection: ArchivedSelection | None = None
    revolved: bool
    magnetic_force: Literal[True] | None = None
    moment_origin_m: Point3 | None = None
    stress_domain: Annotated[int, Field(gt=0)] | None = None
    history_axis: Literal["time", "frequency"] | None = None
    reduction: Literal["mean", "integral", "outward"] | None = None
    plot_scale: ProfilePlotScale | None = None
    expression: Expression | None = None
    expressions: Annotated[list[Expression], Field(min_length=2, max_length=8)] | None = None


class DistributionAnalysis(Record):
    kind: Literal["distribution"]
    source: AnalysisField
    unit: Annotated[str, Field(min_length=1, max_length=64)]
    bins: int = Field(ge=2, le=64)
    threshold: Number | None = None
    weight: Literal["spatial"] | None = None
    domains: Annotated[list[Annotated[int, Field(gt=0)]], Field(min_length=1, max_length=64)] | None = None


class DifferenceAnalysis(Record):
    kind: Literal["field-difference"]
    source: AnalysisField
    reference: AnalysisField


class TemporalWindow(Record):
    first: Annotated[int, Field(ge=0, lt=63)]
    last: Annotated[int, Field(ge=1, lt=64)]
    statistic: Literal["mean", "fluctuation"]


class TemporalFieldAnalysis(Record):
    kind: Literal["temporal-field"]
    source: AnalysisField
    window: TemporalWindow


class CartesianGridAnalysis(Record):
    kind: Literal["cartesian-grid"]
    source: AnalysisField
    dimension: Literal[2, 3]
    minimum_m: Point3
    maximum_m: Point3
    counts: Annotated[list[Annotated[int, Field(ge=1, le=65)]], Field(min_length=3, max_length=3)]


class FoamFlowAnalysis(Record):
    kind: Literal["foam-flow"]
    source: AnalysisRun
    quantity: Literal["flow", "pressure", "pressure-drop"]
    boundaries: Annotated[list[Annotated[int, Field(gt=0)]], Field(min_length=1, max_length=64)]
    plot_scale: ProfilePlotScale | None = None


class FoamDomainFlowAnalysis(Record):
    kind: Literal["foam-domain-flow"]
    source: AnalysisRun
    domains: Annotated[list[Annotated[int, Field(gt=0)]], Field(min_length=2, max_length=2)]
    quantity: Literal["net", "a-to-b", "b-to-a"] = "net"
    plot_scale: ProfilePlotScale | None = None


class SectionPortAnalysis(Record):
    kind: Literal["section-port"]
    source: AnalysisRun
    boundary: Annotated[int, Field(gt=0)]
    quantity: Literal["flow", "pressure", "temperature", "heat", "advective-c", "advective-c2", "mixed-c", "mixed-c2"]
    reference_temperature_K: Annotated[Number, Field(ge=0)] | None = None
    plot_scale: ProfilePlotScale | None = None


class ThermalReactionAnalysis(Record):
    kind: Literal["thermal-reaction"]
    source: AnalysisRun
    monitor: Key | None = None
    quantity: Literal["power", "energy"]
    plot_scale: ProfilePlotScale | None = None


class SupportReactionAnalysis(Record):
    kind: Literal["support-reaction"]
    source: AnalysisRun
    support: Key
    axis: Literal["x", "y", "z"]
    plot_scale: ProfilePlotScale | None = None


class PdeDiffusionAnalysis(Record):
    kind: Literal["pde-diffusion"]
    source: AnalysisRun
    domain: Annotated[int, Field(gt=0)]
    boundary: Annotated[int, Field(gt=0)] | None = None
    plot_scale: ProfilePlotScale | None = None


class AcousticPowerAnalysis(Record):
    kind: Literal["acoustic-power"]
    source: AnalysisRun
    quantity: Literal["active", "reactive", "absorption", "source-active", "source-reactive"]
    domain: Annotated[int, Field(gt=0)] | None = None
    boundary: Annotated[int, Field(gt=0)] | None = None
    plot_scale: ProfilePlotScale | None = None


class CellView(Record):
    through_cell: Annotated[int, Field(ge=0, lt=100000)] | None = None
    index: Annotated[int, Field(ge=0, lt=8)]
    normal: Literal[0, 1, 2]
    percent: Annotated[int, Field(ge=1, le=99)]
    edges: bool
    palette: Literal["Viridis", "Cividis", "Blue–red"]


class CellDistribution(Record):
    index: Annotated[int, Field(ge=0, lt=8)]
    bins: Annotated[int, Field(ge=2, le=64)] = 16
    threshold: Number | None = None


class CellAnalysis(Record):
    kind: Literal["cells"]
    view: CellView | None = None
    distribution: CellDistribution | None = None
    source: AnalysisRun
    expressions: Annotated[list[Expression], Field(min_length=1, max_length=8)]
    frame: Annotated[int, Field(ge=0, lt=64)] | None = None
    window: TemporalWindow | None = None


class WallBand(Record):
    axis: Literal["x", "y", "z"]
    lower_m: Number
    upper_m: Number


class WallAnalysis(Record):
    kind: Literal["wall"]
    source: AnalysisRun
    boundary: Annotated[int, Field(ge=1, le=2147483647)]
    quantity: Literal["shear", "y_plus", "friction_velocity", "skin_friction"]
    reference_speed_m_s: Annotated[Number, Field(gt=0, le=1e9)] | None = None
    band: WallBand | None = None
    frame: Annotated[int, Field(ge=0, lt=64)] | None = None
    history: bool = False
    plot_scale: ProfilePlotScale | None = None


class DetectorAnalysis(Record):
    kind: Literal["detector"]
    source: AnalysisRun
    detector: Annotated[int, Field(ge=0, lt=64)]
    response: Literal["transmission", "responsivity", "quantum_efficiency"]
    profile_source: Annotated[str, Field(min_length=1, max_length=512)]
    spectrum: Annotated[str, Field(min_length=1, max_length=8192)]
    use_band_centres: bool


class PhotochemicalAnalysis(Record):
    boundaries: Annotated[list[Annotated[int, Field(ge=1, le=2147483647)]], Field(min_length=1, max_length=128)] | None = None
    kind: Literal["photochemistry"]
    source: AnalysisRun
    species: Annotated[str, Field(min_length=1, max_length=100)]
    reaction: Annotated[str, Field(min_length=1, max_length=150)]
    profile_source: Annotated[str, Field(min_length=1, max_length=512)]
    conditions: Annotated[str, Field(min_length=1, max_length=512)]
    duration_s: Annotated[int | float, Field(gt=0, le=1e12)]
    spectrum: Annotated[str, Field(min_length=1, max_length=8192)]
    physical_spectrum: bool
    use_band_centres: bool


class ParticleAnalysis(Record):
    kind: Literal["particle-trace"]
    source: AnalysisRun
    release: ParticleRelease | InletRelease | SpatialRelease
    stokes: StokesSphere | None = None


class StreamlineAnalysis(Record):
    kind: Literal["streamlines"]
    source: AnalysisField
    start_m: Point3
    end_m: Point3 | None = None
    count: Annotated[int, Field(ge=2, le=8)] = 5
    maximum_length_m: Annotated[Number, Field(gt=0, le=1e9)]
    direction: Literal["both", "forward", "backward"] = "both"


AnalysisSpec = Annotated[DetectorAnalysis | ProfileAnalysis | CellAnalysis | WallAnalysis | IntegralAnalysis | FoamFlowAnalysis | FoamDomainFlowAnalysis |
                         PhotochemicalAnalysis | DistributionAnalysis | ThermalReactionAnalysis | SupportReactionAnalysis | ParticleAnalysis | DifferenceAnalysis |
                         StreamlineAnalysis | TemporalFieldAnalysis | CartesianGridAnalysis | AcousticPowerAnalysis | SectionPortAnalysis | PdeDiffusionAnalysis,
                         Field(discriminator="kind")]


class Analyses(Request):
    op: Literal["analyses"]


class AnalysisReferences(Request):
    op: Literal["analysis-references"]
    source: AnalysisField
    before_run: Id | None = None
    identical_mesh: bool = False


class CellAnalysisSources(Request):
    op: Literal["cell-analysis-sources"]
    source: AnalysisRun
    before_run: Id | None = None
    window: TemporalWindow | None = None


class WallAnalysisSources(Request):
    op: Literal["wall-analysis-sources"]
    spec: WallAnalysis
    before_run: Id | None = None


class EvaluateAnalysis(Request):
    op: Literal["evaluate-analysis"]
    spec: AnalysisSpec


class SaveAnalysis(Request):
    op: Literal["save-analysis"]
    key: Id
    analysis: Id
    previous: Annotated[int, Field(ge=0, lt=2**53-1)]
    title: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
    spec: AnalysisSpec


class RemoveAnalysis(Request):
    op: Literal["remove-analysis"]
    key: Id
    analysis: Id
    previous: Revision


class ReportSection(Record):
    analysis: Id
    version: Revision


class ProjectReports(Request):
    op: Literal["project-reports"]
    report: Id | None = None


class SaveProjectReport(Request):
    op: Literal["save-project-report"]
    key: Id
    report: Id
    previous: Annotated[int, Field(ge=0, lt=2**53-1)]
    title: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
    sections: Annotated[list[ReportSection | ProjectPlotReference], Field(min_length=1, max_length=12)]


class RemoveProjectReport(Request):
    op: Literal["remove-project-report"]
    key: Id
    report: Id
    previous: Revision


class PersonalLibrary(Request):
    op: Literal["personal-materials"]
    revision: Revision | None = None


class SaveMaterials(Request):
    op: Literal["save-materials"]
    previous: Annotated[int, Field(ge=0)]
    cards: Annotated[list[PersonalCard], Field(max_length=500)]


class ParticleInertia(Record):
    wall_restitution: Annotated[Number, Field(gt=0, le=1)] | None = None
    acceleration_m_s2: Annotated[list[Number], Field(min_length=3, max_length=3)] | None = None
    relaxation_s: Number = Field(ge=2e-9, le=1e6)
    initial_slip_m_s: Annotated[list[Number], Field(min_length=3, max_length=3)]


class StokesSphere(Record):
    diameter_m: Number = Field(gt=0)
    density_kg_m3: Number = Field(gt=0)
    gravity_m_s2: Annotated[list[Number], Field(min_length=3, max_length=3)]
    initial_slip_m_s: Annotated[list[Number], Field(min_length=3, max_length=3)]
    wall_restitution: Annotated[Number, Field(gt=0, le=1)] | None = None
    drag_model: Literal["schiller-naumann"] | None = None


class ParticleRelease(Record):
    inertia: ParticleInertia | None = None
    x: float | int
    y: float | int
    z: float | int
    duration: float | int = Field(gt=0, le=1e6)
    step: float | int = Field(ge=1e-9, le=1e6)
    delay: float | int = Field(default=0, ge=0, le=1e6)


class ScheduledRelease(Record):
    inertia: ParticleInertia | None = None
    count: int = Field(ge=1, le=64)
    pulses: int = Field(ge=1, le=8)
    period: float | int = Field(ge=1e-9, le=1e6)
    seed: int = Field(ge=0, le=2147483647)
    duration: float | int = Field(gt=0, le=1e6)
    step: float | int = Field(ge=1e-9, le=1e6)
    integrate_pressure: bool = False
    delay: float | int = Field(default=0, ge=0, le=1e6)


class InletRelease(ScheduledRelease):
    mode: Literal["inlet"]
    distribution: Literal["flux", "uniform"]


class SpatialRelease(ScheduledRelease):
    mode: Literal["line", "region"]
    distribution: Literal["uniform", "random"]
    first: Annotated[list[Number], Field(min_length=3, max_length=3)]
    last: Annotated[list[Number], Field(min_length=3, max_length=3)]


class ConfigureTrace(Record):
    op: Literal["configure-trace"]
    release: ParticleRelease | InletRelease | SpatialRelease | None


class SolveFoam(Write):
    op: Literal["solve-foam"]
    study: Id


class TraceRays(Write):
    op: Literal["trace-rays"]
    study: Id


class DoseInputs(Request):
    op: Literal["dose-inputs"]


class PowerPoint(Record):
    time_s: Annotated[Number, Field(ge=0, le=1e12)]
    fraction: Annotated[Number, Field(ge=0, le=1)]


class BandPowerSchedule(Record):
    band: Annotated[int, Field(ge=0, lt=16)]
    points: Annotated[list[PowerPoint], Field(min_length=2, max_length=128)]


class OpticalExposureFrame(Record):
    optical: Id
    time_s: Annotated[Number, Field(gt=0, le=1e12)]


class ParticleDose(Write):
    op: Literal["particle-dose"]
    power_schedule: Annotated[list[PowerPoint], Field(min_length=2, max_length=128)] | None = None
    band_power_schedules: Annotated[list[BandPowerSchedule], Field(min_length=1, max_length=16)] | None = None
    optical_frames: Annotated[list[OpticalExposureFrame], Field(min_length=1, max_length=3)] | None = None
    flow: Id
    optical: Id


class OpticalVolume(Request):
    duration_s: Annotated[int | float, Field(gt=0, le=1e12)] | None = None
    op: Literal["optical-volume"]
    run: Id
    artifact: Hash
    quantity: Literal["fluence_rate", "absorbed_power_density"]
    band: Annotated[int, Field(ge=0)] | None = None


class OpticalSpectrum(Request):
    op: Literal["optical-spectrum"]
    run: Id
    artifact: Hash
    detector: Annotated[int, Field(ge=0, lt=64)]


class OpticalMedia(Request):
    op: Literal["optical-media"]
    run: Id
    artifact: Hash


class OpticalPaths(Request):
    op: Literal["optical-paths"]
    run: Id
    artifact: Hash
    band: Annotated[int, Field(ge=0, lt=16)] | None = None
    page: Annotated[int, Field(ge=0, le=312)] = 0


class PassiveReference(Request, AnalysisRun):
    op: Literal["passive-reference"]


class InertialReference(Request, AnalysisRun):
    op: Literal["inertial-reference"]
    inertia: ParticleInertia


class MechanicalContactProfile(Request, AnalysisRun):
    op: Literal["mechanical-contact-profile"]
    pair: Key


class ExposureHistory(Request):
    op: Literal["exposure-history"]
    run: Id
    artifact: Hash
    particle: Annotated[int, Field(ge=0, lt=64)]
    band: Annotated[int, Field(ge=0, lt=16)] | None = None


class Compute(Write):
    op: Literal["compute"]
    study: Id
    mesh: Id


class SweepAxis(Record):
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,31}$")]
    values: list[Expression] = Field(min_length=1, max_length=16)


class ConfigureSweep(Record):
    op: Literal["configure-sweep"]
    study: Id
    mode: Literal["paired", "cartesian"]
    axes: list[SweepAxis] = Field(max_length=4)


class SolveSweepCase(Write):
    op: Literal["solve-sweep-case"]
    study: Id
    case: Annotated[int, Field(ge=0, lt=32)]


class SweepPointProbe(Record):
    xyz_m: Point3
    field: Key
    quantity: Literal["value", "magnitude", "x", "y", "z", "amplitude", "rms"]


class SweepResponse(Request):
    op: Literal["sweep-response"]
    revision: Revision
    study: Id
    time_s: Annotated[Number, Field(gt=0)] | None = None
    frequency_Hz: Annotated[Number, Field(gt=0)] | None = None
    probe: SweepPointProbe | None = None


class SweepReview(Request):
    op: Literal["sweep-review"]
    run: Id


class SaveSweepRepair(Write):
    op: Literal["save-sweep-repair"]
    run: Id
    previous: Annotated[int, Field(ge=0)]
    selections: Annotated[dict[Id, Annotated[list[Annotated[int, Field(ge=1, le=4096)]],
                                            Field(min_length=1, max_length=256)]],
                          Field(min_length=1, max_length=128)]


class ControlSweep(Write):
    op: Literal["control-sweep"]
    study: Id
    action: Literal["run", "pause", "resume", "cancel"]


CadChange = Annotated[Union[Parameters, Component, Rename, Sequence, DeleteFeatures, Reorder, Transfer, Insert, Configure,
                            NamedSelection, ForgetSelection, Prepare, Interface, Assignment, RemoveInput, Definition, Wizard, GuidedModel, RayAnalysis, ConfigureCoupling, ConfigureSolver, ConfigureTrace, ConfigureSolid, ConfigureFlow, FlowBackend, ChangeStudy, TimeSettings, MotionSettings, DynamicsSettings, EigenSettings, FrequencySettings, OpticalSettings, ConfigureSweep], Field(discriminator="op")]


class ModelPreview(Base):
    op: Literal["model-preview"]
    final_build: Hash | None = None
    change: CadChange


class ModelHistory(Write):
    op: Literal["model-history"]
    direction: Literal["undo", "redo"]


class ModelCommit(Write):
    op: Literal["model-commit"]
    final_build: Hash | None = None
    change: CadChange
    plan: Hash


class Library(Base):
    op: Literal["library"]
    node: Id
    kind: Key | None = None
    choices: dict[Key, Key] = Field(default_factory=dict)


class CadEvaluate(Base):
    op: Literal["cad-evaluate"]
    node: Id
    kind: Key | None = None
    choices: dict[Key, Key] = Field(default_factory=dict)
    expressions: Annotated[dict[Key, Expression], Field(max_length=32)] = Field(default_factory=dict)
    rows: Annotated[list[Parameter], Field(max_length=64)] | None = None


class Construct(Base):
    op: Literal["construct"]
    target: Id
    attempt: Id


class BuildActivity(Base):
    op: Literal["build-activity"]
    attempt: Id


class CadActivity(Record):
    attempt: Id
    revision: Revision
    stage: Literal["starting", "feature", "import", "topology", "tessellation", "validation", "encoding"]
    node: Id | None = None


class CancelBuild(Request):
    op: Literal["cancel-build"]
    attempt: Id


class Upload(Base):
    op: Literal["upload"]
    format: Literal["step", "stp", "iges", "igs", "brep"]
    checksum: Hash
    offset: Annotated[int, Field(ge=0, lt=2097152)]
    chunk: Annotated[str, Field(min_length=4, max_length=49152)]
    final: bool


COMMAND = TypeAdapter(Annotated[Union[History, Snapshot, Read, Describe, Preview, Commit, Undo,
                                      Decide, Submit, Stop, ForceJob, RetryJob, Query, Evaluate, Events, ModelPreview,
                                      ModelCommit, ModelHistory, Library, CadEvaluate, Construct, CancelBuild, BuildActivity, Upload,
                                      Science, SampleFunction, MeshAsset, Compute, TraceRays, DoseInputs, ParticleDose, ExposureHistory, OpticalVolume, OpticalSpectrum, OpticalMedia, OpticalPaths, SolveFoam, SolveSweepCase, SweepResponse, SweepReview, SaveSweepRepair, ControlSweep, DisplayValue, PersonalLibrary, SaveMaterials, NativeSamples, NodalStatistics, SpatialSamples, CellEvaluation, MeshFaceRange, PlotHistory, SavePlot, ProjectPlots,
                                      Analyses, AnalysisReferences, CellAnalysisSources, WallAnalysisSources, EvaluateAnalysis, SaveAnalysis, RemoveAnalysis,
                                      ProjectReports, SaveProjectReport, RemoveProjectReport, PassiveReference, InertialReference, MechanicalContactProfile],
                                Field(discriminator="op")])


def parse(data):
    # Match exact JSON primitive types, including numeric literals (True == 1 in Python).
    try:
        cmd = COMMAND.validate_python(data)
        require(encode(cmd.model_dump(exclude_unset=True)) == encode(data), "malformed")
        return cmd
    except (ValidationError, ValueError, TypeError, RecursionError) as exc:
        raise Error("malformed") from exc


class Artifact(Request):
    run: Id
    artifact: Hash


class Event(Request):
    seq: Revision
    time: float
    producer: Literal["owner", "worker", "agent"]
    kind: Key
    data: dict


class Quantity(Record):
    field: Literal["T"]
    unit: Literal["K"]
    association: Literal["point"]
    frame: Literal[0]
    step: Literal[0]
    study: Literal["stationary"]
    configuration: Literal["undeformed"]
    selection: Literal["all domains"]
    dtype: Literal["float64"]
    components: Literal[1]


class Source(Scope):
    study: Id
    run: Id
    attempt: Id
    input_hash: Hash
    artifact: Hash
    field_hash: Hash
    mesh_hash: Hash
    quantity: Quantity


class Values(Record):
    width_mm: int
    volume_mean: float
    nodal_mean: float
    maximum: float
    minimum: float


class Chart(Record):
    x: Literal["width_mm"]
    series: list[Literal["volume_mean", "nodal_mean", "maximum", "minimum"]]
    scale: Literal["linear"]
    interpolation: Literal["none"]


class Table(Record):
    columns: list[Literal["width_mm", "volume_mean", "nodal_mean", "maximum", "minimum"]]
    precision: Annotated[int, Field(ge=1, le=17)]


class ReportBlock(Record):
    id: Id
    revision: Revision
    origin: Literal["simulation"]
    source: Source
    data: list[Values]
    status: Literal["draft"]
    caption: str
    linked: Literal[True]
    chart: Chart
    table: Table
    units: dict[str, Literal["mm", "K"]]


class Claim(Record):
    scope: str
    supported: bool
    evidence: Source
    limits: str


class Evidence(Record):
    source: Source
    values: Values
    conditions: dict
    mesh: dict
    protocol: dict
    execution: Literal["completed"]
    returncode: Literal[0]
    convergence: Literal["converged", "not converged", "unknown"]
    criteria: dict
    diagnostics: list[str]
    environment: dict
    elapsed: float
    checks: dict[str, bool]
    verification: Literal["pass", "fail", "inconclusive"]
    series: Literal["not evaluated"]
    physical_validation: Literal["unknown"]
    uncertainty: Literal["not quantified"]
    claim: Claim
    block: ReportBlock


class CadSource(Record):
    project: Id
    revision: Revision
    component: Id
    target: Id
    build: Hash
    topology: Hash


class CadEntity(Record):
    number: Annotated[int, Field(gt=0)]
    owners: list[Id]
    signature: list[float | str]
    bounds: list[float]
    up: list[int]
    down: list[int]
    measure: float | None


class CadSet(Record):
    source: CadSource
    level: Level
    entities: list[CadEntity]


class CadSupport(CadSet):
    prefix: Hash


class CadNode(Record):
    node: Id
    kind: str
    tag: str
    label: str
    enabled: bool
    editable: bool
    parent: Id | None
    uses: list[Id]
    operands: dict[str, list[Id]]
    transferable: bool
    construction: Hash | None
    component: Id | None
    dimension: Literal["1D", "2D", "2Daxi", "2Dsurf", "3D"] | None
    unit: str | None
    support: CadSupport | None
    pair_key: str | None = None


class CadParameter(Parameter):
    si: float
    unit: str
    symbols: list[str]


class Lineage(Record):
    project: Id
    revision: Revision
    hash: Hash


class CadSnapshot(Record):
    can_undo: bool = False
    can_redo: bool = False
    capability: Literal["cad-v1"]
    project: Id
    revision: Revision
    model_hash: Hash
    lineage: Lineage | None = None
    historical: bool | None = None
    nodes: list[CadNode]
    parameters: list[CadParameter]
    selections: dict[str, CadSet]


class CadImport(Record):
    node: Id
    asset: Annotated[str, Field(pattern=r"^[0-9a-f]{64}\.(step|stp|iges|igs|brep)$")]
    unit: str
    bodies: int
    measure: float
    heal: bool
    tolerance: float
    messages: list[str]


class CadMapping(Record):
    previous: int
    status: Literal["lost-selection", "ambiguous-selection", "unchanged", "remapped"]
    number: int | None = None


class CadGroup(Record):
    level: Level
    numbers: list[int]


class CadMetric(Record):
    centroid: list[float]
    normal: list[float]
    radius: float | None


class CadAssemblyPair(Record):
    key: str
    source: list[int]
    destination: list[int]
    initial_clearance_m: float | None = Field(default=None, gt=0)


class CadBuild(CadSource):
    smooth: dict[str, list[list[int]]] = Field(default_factory=dict)
    pairs: list[CadAssemblyPair] = Field(default_factory=list)
    dimension: Literal[1, 2, 3]
    final: bool
    local: bool
    unit: str
    scale: float
    prefix: Hash
    packet: Hash
    kernel: str
    messages: list[str]
    entities: dict[str, list[CadEntity]]
    metrics: dict[str, list[CadMetric]]
    frames: dict[str, list[list[float]]]
    imports: list[CadImport]
    named: dict[str, CadGroup]
    mappings: dict[str, list[CadMapping]]


class CadOption(Record):
    id: str
    label: str


class CadQuantity(Record):
    value: float
    unit: str


class CadEvaluation(Record):
    revision: Revision
    quantities: dict[str, CadQuantity]
    issues: dict[str, str]


class CadField(Record):
    dimension: str
    key: Key
    label: str
    editor: str
    section: str
    unit: str
    choices: list[CadOption]
    value: Union[str, bool, int, list[Id]]
    help: str


class CadKind(Record):
    kind: Key
    title: str


class CadLibrary(Record):
    node: Id
    revision: Revision
    fields: list[CadField]
    kinds: list[CadKind]


class Axes(Record):
    """Optional identities absent from the single stationary frame."""
    time_s: float | None = None
    frequency_Hz: float | None = None
    load_factor: float | None = None
    mode: int | None = None
    phase: str | None = None
    species: str | None = None


class NativeField(Record):
    """Metadata only. A declaration does not confer permission to solve or render."""
    version: Literal[1]
    name: str
    alias: str
    unit: str
    association: Literal["point", "cell", "face", "integration-point", "particle", "quadrature", "global"]
    components: list[str]
    dtype: Literal["float64", "complex128"]
    dimension: Literal[1, 2, 3]
    layout: str
    hash: Hash
    component: Id
    regions: list[int]
    coordinates: str
    frame: int
    axes: Axes | None = None
    study: str
    native: Hash
    mesh: Hash
    transfer_from: Hash | None = None


class MeshTopology(Record):
    """Native topology references. The NPZ carries grouped Gmsh connectivity."""
    version: Literal[1]
    component: Id
    inventory: Hash
    native: Hash
    frame: str
    regions: list[int]
    unit: str
    family: Literal["line", "hexahedron", "tetrahedron", "triangle", "quadrilateral", "triangle-quadrilateral", "polyhedron"]
    order: int
    nodes: int
    elements: int
    # Future face-based adapters retain original orientation and region-local addressing.
    faces: Hash | None = None
    owner: Hash | None = None
    neighbour: Hash | None = None
    edges: Hash | None = None
    previous_mesh: Hash | None = None
    time_s: float | None = None
