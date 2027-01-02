"""Native Foundation case inputs for a rectangular two-phase tank."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import dicts


MODULE = "incompressibleVoF"
FRACTION = "alpha.liquid"


@dataclass(frozen=True)
class Tank:
    liquid_density: float
    liquid_viscosity: float
    gas_density: float
    gas_viscosity: float
    surface_tension: float
    gravity: float
    liquid_width: float | None = None
    liquid_height: float | None = None
    vent_boundary: int | None = None
    vent_pressure_Pa: float = 0.
    initial_drop: dict | None = None


def fill_diagnostic(lower, upper, dimension, width, height, drop=None):
    if drop:
        if dimension != 3:
            return "Use a 3D rectangular tank for a spherical liquid fill."
        center = np.asarray(drop["center_m"])
        radius = drop["radius_m"]
        if np.any(center-radius <= lower) or np.any(center+radius >= upper):
            return "Place the whole initial droplet inside the tank with gas around it."
    elif not (width and height and 0 < width <= (upper[0]-lower[0])*(1+1e-10) and 0 < height < upper[1]-lower[1]):
        return "Set the initial liquid width and height inside the tank, with space for gas above the liquid."


def spherical_fraction(lower, upper, center, radius):
    """Integrate cut cells over X and Y with an exact spherical chord in Z."""
    lo, hi = lower-center, upper-center
    near = np.maximum(np.maximum(lo, -hi), 0.)
    far = np.maximum(abs(lo), abs(hi))
    radius2 = radius*radius
    full = np.einsum("ij,ij->i", far, far) <= radius2
    cut = np.flatnonzero(~full & (np.einsum("ij,ij->i", near, near) < radius2))
    values = full.astype(float)
    nodes, weights = np.polynomial.legendre.leggauss(12)
    nodes, weights = (nodes+1)*.5, weights*.5
    for start in range(0, len(cut), 512):
        ids = cut[start:start+512]
        left, right = lo[ids], hi[ids]
        widths = right-left
        x = left[:, :1]+widths[:, :1]*nodes
        y = left[:, 1:2]+widths[:, 1:2]*nodes
        chord = np.sqrt(np.maximum(radius2-x[:, :, None]**2-y[:, None, :]**2, 0.))
        depth = np.maximum(np.minimum(chord, right[:, None, None, 2]) -
                           np.maximum(-chord, left[:, None, None, 2]), 0.)
        values[ids] = np.einsum("cij,i,j->c", depth, weights, weights)/widths[:, 2]
    return np.clip(values, 0., 1.)


def initial_fraction(mesh, tank):
    """Intersect native rectangular cells with the submitted liquid region."""
    points = mesh.points[mesh.cells]
    lower, upper = points.min(axis=1), points.max(axis=1)
    if drop := tank.initial_drop:
        return spherical_fraction(lower, upper, np.asarray(drop["center_m"]), drop["radius_m"])
    origin = mesh.points.min(axis=0)[:2]
    ends = origin + (tank.liquid_width, tank.liquid_height)
    overlap = np.clip((ends-lower[:, :2])/(upper[:, :2]-lower[:, :2]), 0., 1.)
    return overlap.prod(axis=1)


def write_transport(folder, tank):
    constant = Path(folder)/"constant"

    def write(name, content, kind="dictionary"):
        dicts.write(constant/name, dicts.header(kind, name, "constant") + content)

    write("g", f"dimensions [0 1 -2 0 0 0 0];\nvalue (0 {-tank.gravity:.15g} 0);\n",
          "uniformDimensionedVectorField")
    write("phaseProperties", f"phases (liquid gas);\nsigma {tank.surface_tension:.15g};\n")
    write("momentumTransport", "simulationType laminar;\n")
    for phase, density, viscosity in (("liquid", tank.liquid_density, tank.liquid_viscosity),
                                      ("gas", tank.gas_density, tank.gas_viscosity)):
        write(f"physicalProperties.{phase}",
              f"viscosityModel constant;\nrho {density:.15g};\nnu {viscosity/density:.15g};\n")


def schemes():
    return dicts.header("dictionary", "fvSchemes", "system") + """
    ddtSchemes { default Euler; }
    gradSchemes { default Gauss linear; }
    divSchemes
    {
        default none;
        div(phi,alpha) Gauss interfaceCompression vanLeer 1;
        div(rhoPhi,U) Gauss linearUpwind grad(U);
        div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
    }
    laplacianSchemes { default Gauss linear uncorrected; }
    interpolationSchemes { default linear; }
    snGradSchemes { default uncorrected; }
"""


def solution(tolerance, iterations, correctors):
    return dicts.header("dictionary", "fvSolution", "system") + f"""
    solvers
    {{
        "alpha.liquid.*"
        {{
            nCorrectors 2;
            nSubCycles 1;
            MULESCorr yes;
            MULES {{ nIter 10; tolerance 1e-3; }}
            solver smoothSolver;
            smoother symGaussSeidel;
            tolerance {tolerance:.6g};
            relTol 0;
            maxIter {iterations};
        }}
        "(p_rgh|pcorr).*"
        {{
            solver PCG;
            preconditioner DIC;
            tolerance {tolerance:.6g};
            relTol 0;
            maxIter {iterations};
        }}
        "U.*"
        {{
            solver smoothSolver;
            smoother symGaussSeidel;
            tolerance {tolerance:.6g};
            relTol 0;
            maxIter {iterations};
        }}
    }}
    PIMPLE
    {{
        pRefCell 0;
        pRefValue 0;
        momentumPredictor yes;
        nOuterCorrectors 1;
        nCorrectors {correctors};
        nNonOrthogonalCorrectors 0;
    }}
"""


def write_fields(folder, mesh, tank):
    vent = f"bnd{tank.vent_boundary}" if tank.vent_boundary is not None else None
    for patch in mesh.patches:
        types = ("patch",) if patch["name"] == vent else ("wall", "empty")
        if patch["type"] not in types:
            raise ValueError("A two-phase tank needs impermeable walls outside its atmospheric opening.")
    alpha = initial_fraction(mesh, tank)
    # Hydrostatic column pressure, with the pressure datum at the opening
    # when present. The closed case uses the PIMPLE cell reference.
    if drop := tank.initial_drop:
        level = drop["center_m"][1]
        capillary = 2*tank.surface_tension/drop["radius_m"]
    else:
        level = mesh.points[:, 1].min()+tank.liquid_height
        capillary = 0.
    p_rgh = alpha*((tank.liquid_density-tank.gas_density)*tank.gravity*level+capillary)
    if vent:
        p_rgh += tank.vent_pressure_Pa + tank.gas_density*tank.gravity*mesh.points[:, 1].max()
    atmosphere = {
        "U": "type pressureInletOutletVelocity; value uniform (0 0 0);",
        "p_rgh": f"type prghPressure; p uniform {tank.vent_pressure_Pa:.15g}; value uniform 0;",
        FRACTION: "type inletOutlet; inletValue uniform 0; value uniform 0;",
    }
    for name, kind, dimensions, initial, wall in (
        ("U", "volVectorField", "[0 1 -1 0 0 0 0]", "uniform (0 0 0)", "type noSlip;"),
        ("p_rgh", "volScalarField", "[1 -1 -2 0 0 0 0]", dicts.field_value(p_rgh, len(p_rgh)),
         "type fixedFluxPressure; value uniform 0;"),
        (FRACTION, "volScalarField", "[0 0 0 0 0 0 0]", dicts.field_value(alpha, len(alpha)), "type zeroGradient;"),
    ):
        conditions = {patch["name"]: ("type empty;" if patch["type"] == "empty" else wall) for patch in mesh.patches}
        if vent:
            if vent not in conditions:
                raise ValueError("The atmospheric opening is absent from the native mesh.")
            conditions[vent] = atmosphere[name]
        boundaries = "\n".join(f"    {name} {{ {body} }}" for name, body in conditions.items())
        dicts.write(Path(folder)/"0"/name, dicts.header(kind, name, "0") +
                    f"dimensions {dimensions};\ninternalField {initial};\nboundaryField\n{{\n{boundaries}\n}}\n")
