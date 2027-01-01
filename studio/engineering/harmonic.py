"""Cycle reductions and elastic stress for archived structural phasors."""

import re

import numpy as np

from .gradients import on_simplices
from .strain import FULL, axisymmetric_gradient


PHASOR = "elastic_stress_phasor"
PEAK = "Peak elastic von Mises stress"
RMS = "Elastic von Mises RMS"
COMPONENTS = [quadrature+" "+part for quadrature in ("Re", "Im") for part in FULL]
AMPLITUDES = [part+" amplitude" for part in FULL]
LAYOUT = "Elastic stress · Jacobian-weighted nodal recovery · exp(iωt)"


def cycle_norm(real, imaginary):
    """Peak and RMS norms of Re[(real + i imaginary) exp(iωt)]."""
    norm = np.hypot.reduce(np.column_stack((real, imaginary)), axis=1)
    scale = np.where(norm > 0, norm, 1)[:, None]
    real, imaginary = real/scale, imaginary/scale
    rr = np.einsum("ij,ij->i", real, real)
    ii = np.einsum("ij,ij->i", imaginary, imaginary)
    ri = np.einsum("ij,ij->i", real, imaginary)
    # The largest eigenvalue of the normalized two-column Gram matrix.
    peak = norm * np.sqrt((rr + ii + np.hypot(rr-ii, 2*ri))/2)
    return peak, norm/np.sqrt(2)


def isotropic_material(deck, constant, dimension):
    """Recognize the generated single-domain linear isotropic Elmer deck."""
    active = {line.strip() for line in deck.splitlines() if not line.lstrip().startswith("!")}
    if not {
        'Equation = String "Linear Elasticity"', 'Procedure = "StressSolve" "StressSolver"',
        f"Variable = -dofs {dimension} Displacement", "Harmonic Analysis = Logical True",
        "Displace Mesh = Logical False",
    } <= active:
        return None
    blocks = re.findall(r"(?ims)^Material[ \t]+\d+[ \t]*\r?$(.*?)^End[ \t]*\r?$", deck)
    if len(blocks) != 1:
        return None
    entries = [line.split("=", 1)[0].strip().lower() for line in blocks[0].splitlines()
               if line.strip() and not line.lstrip().startswith("!")]
    if not set(entries) <= {"youngs modulus", "poisson ratio", "density", "rayleigh damping",
                            "rayleigh damping alpha", "rayleigh damping beta"}:
        return None
    young = constant(deck, "Youngs Modulus")
    poisson = constant(deck, "Poisson Ratio", positive=False)
    if young is None or poisson is None or not -1 < poisson < .5:
        return None
    return young, poisson, dimension == 2 and "Plane Stress = Logical True" in active


def stress_layout(sol):
    if sol.meta.get("axi"):
        return LAYOUT + " · Axisymmetric basis (r, Y, hoop)"
    if sol.sdim == 2:
        if sol.harmonic_elastic_material[2]:
            return LAYOUT + " · Plane stress"
        return LAYOUT + " · Plane strain"
    return LAYOUT


def recover_elastic_stress(sol, displacement):
    if (len(sol.topo.bulk) != 1 or sol.meta.get("var_domains") or
            not (parameters := getattr(sol, "harmonic_elastic_material", None))):
        return None
    young, poisson, plane_stress = parameters
    twice_mu = young/(1+poisson)
    lame = twice_mu*poisson/(1-poisson if plane_stress else 1-2*poisson)
    vector = displacement[:, :3] + 1j*displacement[:, 3:]
    gradient = on_simplices(sol, vector)
    if gradient is not None and sol.sdim == 2:
        gradient = (axisymmetric_gradient(sol, vector, gradient) if sol.meta.get("axi") else
                    np.pad(gradient, ((0, 0), (0, 1), (0, 1))))
    if gradient is None:
        return None
    with np.errstate(over="ignore", invalid="ignore"):
        stress = (twice_mu*.5)*(gradient + gradient.transpose(0, 2, 1))
        stress[:, (0, 1, 2), (0, 1, 2)] += (lame*gradient.trace(axis1=1, axis2=2))[:, None]
        if plane_stress:
            stress[:, 2, 2] = 0.
    components = stress[:, [0, 1, 2, 0, 1, 0], [0, 1, 2, 1, 2, 2]]
    result = np.concatenate((components.real, components.imag), axis=1)
    return result if np.isfinite(result).all() else None


def stress_equivalents(values):
    """Cycle maximum and RMS of sqrt(3/2 dev(σ):dev(σ))."""
    # Differences avoid cancellation of three nearly equal large normal stresses.
    # Together with physical shears, these coordinates preserve the Mises norm.
    def mises_coordinates(a):
        normal = (a[:, :3] - a[:, [1, 2, 0]]) / np.sqrt(2)
        return np.concatenate((normal, np.sqrt(3)*a[:, 3:]), axis=1)

    real, imaginary = (mises_coordinates(part) for part in np.hsplit(values, 2))
    peak, rms = cycle_norm(real, imaginary)
    return {PEAK: peak, RMS: rms,
            **dict(zip(AMPLITUDES, np.hypot(values[:, :6], values[:, 6:]).T, strict=True))}
