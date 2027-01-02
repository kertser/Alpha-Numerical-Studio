"""Bounded stationary admissions. The registry is shared by editing and execution."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Route:
    formulation: str
    material: tuple[str, ...]
    boundaries: tuple[str, ...]
    fields: tuple[str, ...]
    evidence: str
    restriction: str
    version: int = 1
    dimension: int = 3
    study: str = "stationary"
    backend: str = "Elmer"
    mesher: str = "Gmsh"
    element: str = "tetra10"
    initial: str = "stationary defaults"


ROUTES = {
    "shell": Route("Elastic shell · ShellSolver", ("E", "nu", "rho"), ("shell.symmetry", "shell.clamped", "shell.simple", "shell.edge_load"),
                   ("shell_displacement", "shell_radial_displacement", "shell_director_change"), "experiments/p3d/test_shell.py",
                   "A flat surface with clamped or simply supported edges, or a symmetric quarter-cylinder. One homogeneous section.",
                   dimension=2, element="quadrilateral4"),
    "beam": Route("Timoshenko beam · BeamSolver3D", ("E", "nu", "rho"), ("beam.fixed", "beam.tip"),
                  ("beam_displacement", "beam_rotation"), "experiments/p3d/test_beam.py",
                  "A straight beam with one fixed end, shared axes and optional segment sections. "
                  "Stationary point or uniform line loads. Dynamics qualified for one constant section.",
                  dimension=1, element="line2"),
    "mf": Route("Planar magnetic fields · MagnetoDynamics2D", ("mur", "sigma"),
                ("mf.pot", "mf.pmc"), ("flux_density", "magnetic_potential", "current_density"),
                "experiments/p3d/test_magnetic.py", "Stationary current sources and stranded coils. Harmonic eddy currents driven by magnetic potential.",
                dimension=2, element="triangle6"),
    "plate": Route("Reissner–Mindlin plate · Smitc", ("E", "nu", "rho"),
                   ("plate.clamped", "plate.simple", "plate.disp"), ("deflection", "rotation_x", "rotation_y"),
                   "experiments/p3d/test_plate.py", "2D midsurface with linear triangles, one thickness. Stationary and unloaded eigenfrequency.",
                   dimension=2, element="triangle3"),
    "acpr": Route("Helmholtz pressure waves", ("rho", "c"),
                  ("acpr.pressure", "acpr.soft", "acpr.nacc", "acpr.imp", "acpr.pwr", "acpr.swr"),
                  ("acoustic_phasor", "sound_level"), "experiments/p3d/test_acoustics.py",
                  "Conforming Cartesian or axisymmetric fluid domains with pressure and normal velocity continuity. Monopole sources prescribe complex volume injection. Spherical radiation uses a single lossless 3D fluid.",
                  study="freq"),
    "cd": Route("Primary and secondary current distribution", ("sigma",),
                ("cd.ies", "cd.epot", "cd.egnd", "cd.encd", "cd.pot", "cd.es", "cd.ncd", "cd.sym"), ("phil",),
                "experiments/p3d/test_electrodes.py",
                "Single electrolyte or one solid electrode coupled to one electrolyte in stationary Cartesian studies. Full stack heating adds both phases’ Joule losses and interface activation."),
    "pde": Route("Scalar coefficient form", (), ("pde.dir", "pde.flux"), ("u",),
                 "experiments/p3d/test_pde.py",
                 "Dimensionless u with SI diffusion, absorption, source and convection on conforming domains."),
    "tds": Route("Advection–diffusion · SUPG or Galerkin", (), ("tds.conc", "tds.flux", "tds.sym", "tds.outflow"),
                 ("concentration",), "experiments/p3d/test_species.py",
                 "One species and domain, prescribed or computed velocity. First-order reactions require Galerkin."),
    "es": Route("Electrostatic potential", ("epsr",), ("es.ground", "es.pot", "es.scd", "es.terminal", "es.infinity"),
                ("potential",), "experiments/p3d/test_electrical.py",
                "Connected dielectrics with continuous potential, fixed potential or charge. One terminal against ground. Spherical infinity requires one 3D domain."),
    "ec": Route("Steady current conservation", ("sigma",), ("ec.ground", "ec.pot", "ec.ncd"),
                ("potential",), "experiments/p3d/test_electrical.py",
                "Connected conductors in perfect contact with potential or normal current. Add heat transfer for Joule heating."),
    "spf": Route("Incompressible laminar Navier–Stokes or Stokes", ("rho", "mu"),
                 ("spf.inlet", "spf.outlet", "spf.symmetry", "spf.wall", "spf.open"), ("velocity", "pressure"),
                 "experiments/p3c/test_routes.py", "One domain, velocity, pressure or rate inlet, pressure outlet or open boundary, default no-slip walls"),
    "solid": Route("Isotropic elasticity", ("E", "nu", "rho"),
                   ("solid.fixed", "solid.bload", "solid.disp", "solid.roller", "solid.symmetry", "solid.spring"),
                   ("displacement", "stress"),
                   "experiments/p3c/test_routes.py", "One domain. Small strain or stationary finite elasticity. Fixed supports for modes and buckling."),
}


def route(model):
    if model.component.child("physics.ht"):
        return None
    return next((k for k in ROUTES if model.component.child("physics."+k)), None)


def registry(planar=False):
    records = {key: asdict(value) for key, value in ROUTES.items()}
    if planar:
        for kind in ("cd", "ec", "es"):
            records[kind].update(dimension=2, element="triangle6")
        records["tds"].update(dimension=2, element="triangle6",
                              restriction="One species and domain. Prescribed or computed stationary velocity. First-order reactions require Galerkin.")
        records["pde"].update(dimension=2, element="triangle6")
        records["spf"].update(dimension=2, element="triangle3", formulation="Laminar, Stokes or RANS k-epsilon",
                              restriction="Stationary single domain. Elmer k-epsilon uses wall functions.")
        records["acpr"].update(dimension=2, element="triangle6",
                               boundaries=[b for b in ROUTES["acpr"].boundaries if b != "acpr.swr"])
        records["solid"].update(dimension=2, element="triangle6",
                                boundaries=[b for b in ROUTES["solid"].boundaries if b != "solid.spring"],
                                restriction="Small-strain plane stress or plane strain. Transient response uses fixed supports and boundary loads.")
    return records
