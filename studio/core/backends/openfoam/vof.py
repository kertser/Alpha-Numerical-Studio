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
    liquid_width: float
    liquid_height: float
    vent_boundary: int | None = None
    vent_pressure_Pa: float = 0.


def initial_fraction(mesh, tank):
    """Intersect each cell with the XY fill profile extended through the tank depth."""
    points = mesh.points[mesh.cells]
    origin = mesh.points.min(axis=0)[:2]
    ends = origin + (tank.liquid_width, tank.liquid_height)
    lower, upper = points.min(axis=1)[:, :2], points.max(axis=1)[:, :2]
    overlap = np.clip((ends-lower)/(upper-lower), 0., 1.)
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
    p_rgh = alpha*(tank.liquid_density-tank.gas_density)*tank.gravity*(mesh.points[:, 1].min()+tank.liquid_height)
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
