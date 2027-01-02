"""Source metadata for actual native arrays. No projection between meshes."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from collections import OrderedDict
from threading import Lock
import io
import math
from pathlib import Path
import re
import tempfile
import zipfile

import numpy as np
from studio.core import units
from studio.core.results import mode_suffix

from . import beam, electric, flow_gradients, harmonic, ion_flux, magnetic_force, meridian, plate, plasticity, quadrature, shell, solid_motion, strain, thermal, traction
from .contracts import Error, NativeField, PlotAddress, digest, require

XYZ = ["x", "y", "z"]
FLUID_FIELDS = frozenset(("pressure", "velocity", *flow_gradients.PRESSURES, *flow_gradients.QUANTITIES,
                         *thermal.FLUID_QUANTITIES))
FLUID_LAYOUT = "Elmer fluid domain"
# Elmer publishes the unit terminal solution under a distinct VTU array name.
ARRAY_NAMES = {"kinetic_energy": "kinetic energy", "dissipation_rate": "kinetic dissipation", "terminal_potential": "potential ConstraintMode1"}
BEAM_FIELDS = {"beam_displacement": ("u", "m", XYZ), "beam_rotation": ("theta", "rad", XYZ)}
BEAM_MODES = {"beam_mode": ("u", "a.u.", XYZ), "beam_rotation_mode": ("theta", "a.u.", XYZ)}
SHELL_MODES = {"shell_mode": ("u", "a.u.", XYZ), "shell_director_mode": ("dnu", "a.u.", XYZ),
               "shell_radial_mode": ("shell.ur", "a.u.", [])}
EMBEDDED_MODES = BEAM_MODES | SHELL_MODES
MODES = frozenset(("mode_shape", "plate_mode", "acoustic_mode", *EMBEDDED_MODES))
SHELL_FIELDS = {"shell_displacement": ("u", "m", XYZ), "shell_director_change": ("dnu", "1", XYZ),
                "shell_radial_displacement": ("shell.ur", "m", []), "shell_normal_displacement": ("shell.uz", "m", [])}
ARRAY_NAMES.update({name: alias for name, (alias, _, _) in (BEAM_FIELDS | SHELL_FIELDS).items()})
JOULE_SOURCE = "native_joule_heat"
ARRAY_NAMES[JOULE_SOURCE] = "joule heating"
# Native FluxSolver vectors, already scaled in physical SI units. A scalar
# potential alone does not establish that the corresponding vector was saved.
TRANSPORT = {
    "electrolyte_current": ("phil", "cd", "phil flux", "cd.Il", "A/m^2"),
    "electrode_current": ("phis", "cd", "phis flux", "cd.Is", "A/m^2"),
    "heat_flux": ("temperature", "ht", "temperature flux", "ht.tflux", "W/m^2"),
}
ARRAY_NAMES.update({name: entry[2] for name, entry in TRANSPORT.items()})
ELECTRODE_CURRENTS = ("electrode_current", "electrolyte_current")
ELECTRODE_CURRENT_LAYOUT = "Elmer domain current density"
PLATE_AXES = {"deflection": 0, "rotation_x": 1, "rotation_y": 2}
MAGNETIC = {"flux_density": ("mf.normB", "T", []), "magnetic_potential": ("mf.Az", "Wb/m", []),
            "current_density": ("mf.normJ", "A/m^2", [])}
EM_VECTORS = {
    "flux_density_phasor": ("mf.B", "magnetic flux density", "T"),
    "magnetic_field_phasor": ("mf.H", "magnetic field strength", "A/m"),
    "current_density_phasor": ("mf.J", "current density", "A/m^2"),
}
HARMONIC_MAGNETICS = ({"mf"}, {"mf", "cir"}, {"mf", "ht"})
VECTOR_PARTS = ["Re x", "Re y", "Re z", "Im x", "Im y", "Im z"]
BEAM_PHASORS = {"beam_displacement_phasor": ("u", "m", VECTOR_PARTS),
                "beam_rotation_phasor": ("theta", "rad", VECTOR_PARTS)}
SHELL_PHASORS = {"shell_displacement_phasor": ("u", "m", VECTOR_PARTS),
                 "shell_director_phasor": ("dnu", "1", VECTOR_PARTS)}
EMBEDDED_PHASORS = BEAM_PHASORS | SHELL_PHASORS
ACOUSTIC_VECTORS = {
    "acoustic_velocity": ("acpr.v", "m/s", VECTOR_PARTS),
    "active_intensity": ("acpr.I", "W/m^2", XYZ),
    "reactive_intensity": ("acpr.Q", "W/m^2", XYZ),
}
HARMONIC_KINEMATICS = {
    "solid_velocity_phasor": ("solid.v", "m/s", VECTOR_PARTS),
    "solid_acceleration_phasor": ("solid.a", "m/s^2", VECTOR_PARTS),
}
HARMONIC_FORMULA = {"solid_velocity_phasor": "v = iωU", "solid_acceleration_phasor": "a = −ω²U"}
PHASOR_VECTORS = set(EM_VECTORS) | {"displacement_phasor", "acoustic_velocity", *EMBEDDED_PHASORS, *HARMONIC_KINEMATICS}
SCATTERING = {
    "incident_phasor": ("acpr.p_i", "Pa", ["Real", "Imaginary"]),
    "scattered_phasor": ("acpr.p_s", "Pa", ["Real", "Imaginary"]),
    "scattered_level": ("acpr.Lp_s", "dB", []),
}
SPECIES_FIELDS = {"c": "concentration", "c2": "concentration_c2"}

POINT = {**{name: (symbol, "mol/m^3", []) for symbol, name in SPECIES_FIELDS.items()},
         **{name: (alias, unit, XYZ) for name, (_, _, _, alias, unit) in TRANSPORT.items()},
         **BEAM_FIELDS, **EMBEDDED_MODES, **EMBEDDED_PHASORS, **beam.SECTION_FIELDS, **SHELL_FIELDS, **shell.QUANTITIES,
         **thermal.QUANTITIES, **plate.QUANTITIES, **strain.QUANTITIES, **solid_motion.QUANTITIES, **electric.QUANTITIES, **ion_flux.QUANTITIES, **flow_gradients.PRESSURES, **flow_gradients.QUANTITIES, **SCATTERING, **ACOUSTIC_VECTORS, **HARMONIC_KINEMATICS, **MAGNETIC, **{key: (alias, unit, VECTOR_PARTS) for key, (alias, _, unit) in EM_VECTORS.items()}, "az_phasor": ("mf.Az", "Wb/m", ["Real", "Imaginary"]),
         "eddy_loss": ("mf.Q_loss", "W/m^3", []), JOULE_SOURCE: ("ec.Qrh", "W/m^3", []),
         **plasticity.QUANTITIES,
         "plate_mode": ("plate.w", "a.u.", []), "deflection": ("plate.w", "m", []), "rotation_x": ("plate.thx", "rad", []),
         "transient_acoustic_pressure": ("acpr.p", "Pa", []),
         "acoustic_pressure_rate": ("acpr.dpdt", "Pa/s", []),
         "acoustic_mode": ("acpr.mode", "a.u.", []),
         "rotation_y": ("plate.thy", "rad", []), "sound_level": ("acpr.Lp", "dB", []), "acoustic_phasor": ("acpr.absp", "Pa", ["Real", "Imaginary"]), "electrolyte_heat": ("cd.Qjh", "W/m^3", []), "phis": ("cd.phis", "V", []), "phil": ("cd.phil", "V", []), "u": ("pde.u", "1", []),
         "displacement_phasor": ("solid.dispAmp", "m", VECTOR_PARTS),
         harmonic.PHASOR: ("solid.sigma", "Pa", harmonic.COMPONENTS),
         "mode_shape": ("solid.u_vec", "a.u.", XYZ), "terminal_potential": ("V", "V", []), "temperature": ("T", "K", []), "potential": ("V", "V", []),
         "kinetic_energy": ("spf.k", "m^2/s^2", []), "dissipation_rate": ("spf.ep", "m^2/s^3", []),
         "velocity": ("spf.u_vec", "m/s", XYZ), "pressure": ("p", "Pa", []),
         "liquid_fraction": ("alpha.liquid", "1", []),
         "displacement": ("solid.u_vec", "m", XYZ),
         "stress": ("solid.sx", "Pa", ["xx", "yy", "zz", "xy", "yz", "xz"])}


CYLINDRICAL_STRESS = ["Radial", "Axial", "Hoop", "Radial–axial shear"]


def validate(record, array, count):
    alias, unit, components = POINT[record["name"]]
    native_layout = record.get("layout", "")
    if native_layout in ("Elmer plane stress components", "Elmer planar stress components"):
        require(record["name"] == "stress" and record["dimension"] == 2, "field-mismatch")
        components = components[:4]
    if native_layout == "Elmer axisymmetric stress components":
        require(record["name"] == "stress" and record["dimension"] == 2, "field-mismatch")
        components = CYLINDRICAL_STRESS
    layout = native_layout.removeprefix(FLUID_LAYOUT + " · ")
    if record["name"] in thermal.TEMPORAL:
        require(record["study"] == "study.time" and layout.startswith("Temporal derivative · "), "field-mismatch")
    elif record["name"] == "dynamic_viscosity":
        require(native_layout == thermal.VISCOSITY_LAYOUT and record["dimension"] in (2, 3), "field-mismatch")
    elif record["name"] in thermal.QUANTITIES:
        require(layout.startswith("Temperature gradient · "), "field-mismatch")
    if record["name"] in beam.SECTION_FIELDS:
        require(native_layout == beam.SECTION_LAYOUT and record["dimension"] == 1 and record["study"] == "study.stationary",
                "field-mismatch")
    if record["name"] in plate.QUANTITIES:
        require(native_layout == plate.LAYOUT and record["dimension"] == 2, "field-mismatch")
    if record["name"] in shell.QUANTITIES:
        require(native_layout == shell.LAYOUT and record["dimension"] == 2
                and record["study"] == "study.stationary", "field-mismatch")
    if record["name"] in strain.QUANTITIES:
        require(native_layout == strain.LAYOUT and record["dimension"] in (2, 3), "field-mismatch")
        if components and record["dimension"] == 2:
            require(record["components"] in (strain.PLANE, strain.AXIAL), "field-mismatch")
            components = record["components"]
    shape = (count, len(components)) if components else (count,)
    require(record["association"] == "point" and record["unit"] == unit
            and record["components"] == components and record["alias"] == alias
            and array.shape == shape and array.dtype == np.float64 and np.isfinite(array).all()
            and digest(array.astype("<f8").tobytes()) == record["hash"], "field-mismatch")


def require_native_order(points, nodes, scale):
    """Check each native point in place, allowing only VTU serialization roundoff."""
    require(points.shape == nodes.shape and nodes.ndim == 2 and len(nodes) and
            np.isfinite(scale) and scale > 0 and np.isfinite(nodes).all() and
            np.isfinite(points).all(), "field-mismatch")
    span = np.ptp(nodes, axis=0).max()
    # Decimal serialization can cross a rounded coordinate bin even with
    # identical ordering. Bound absolute error by both precision and extent.
    tolerance = min(32*np.finfo(float).eps*np.abs(nodes).max(), span*1e-10)
    require(span > 0 and np.all(np.abs(points/scale - nodes) <= tolerance), "field-mismatch")


def native_vector_phasor(sol, frame, variable):
    parts = (variable, variable + " im")
    # Solution normalizes version-specific HarmonicMode1 suffixes.
    arrays = sol.arrays(frame)
    require(sol.kind == "study.freq" and all(k in arrays and
            arrays[k].shape == (len(sol.topo.nodes), 3) and arrays[k].dtype == np.float64
            for k in parts), "field-mismatch")
    return np.column_stack([arrays[k] for k in parts])


def displacement_phasor(sol, frame):
    return native_vector_phasor(sol, frame, "displacement")


def is_harmonic_solid(sol):
    return sol.kind == "study.freq" and sol.sdim in (2, 3) and sol.meta.get("physics") == ["solid"] and not sol.moving


def harmonic_kinematics(displacement, frequency):
    """Time derivatives of Re[U exp(i angular_frequency t)] at a saved frequency."""
    require(np.isfinite(frequency) and frequency > 0, "field-mismatch")
    omega = 2 * np.pi * frequency
    with np.errstate(over="ignore", invalid="ignore"):
        velocity = omega * np.concatenate((-displacement[:, 3:], displacement[:, :3]), axis=1)
        acceleration = -(omega * omega) * displacement
    layout = "From archived displacement · exp(iωt)"
    require(np.isfinite(velocity).all() and np.isfinite(acceleration).all(), "field-mismatch")
    return {name: (value, layout + " · " + HARMONIC_FORMULA[name])
            for name, value in zip(HARMONIC_KINEMATICS, (velocity, acceleration), strict=True)}


def field_record(sol, name, component, frame=0, *, with_array=False):
    import pyvista as pv

    if sol.moving:
        require(sol.frame_index(frame) == frame, "field-mismatch")
    path = Path(sol.frames[frame].file)
    grid = pv.read(path)
    require_native_order(grid.points, sol.topo.nodes, sol.scale)
    alias, unit, components = POINT[name]
    modal = name in MODES
    # Bare u in the legacy expression catalogue means x displacement.
    # The standalone scalar solver publishes its own native u instead.
    if name == "u":
        from studio.core.physics import PHYSICS
        require(sol.meta["physics"] == ["pde"], "field-mismatch")
        observed = PHYSICS["pde"].depvars["u"][2]
    elif name in EMBEDDED_MODES:
        dimension, physics = (2, "shell") if name in SHELL_MODES else (1, "beam")
        require(sol.sdim == dimension and sol.physics_kinds == (physics,) and sol.kind == "study.eigen", "field-mismatch")
        observed = unit
    elif name in EMBEDDED_PHASORS:
        dimension, physics = (2, "shell") if name in SHELL_PHASORS else (1, "beam")
        require(sol.sdim == dimension and sol.physics_kinds == (physics,) and sol.kind == "study.freq", "field-mismatch")
        observed = unit
    elif name in BEAM_FIELDS or name in beam.SECTION_FIELDS or name in SHELL_FIELDS:
        dimension, physics = (2, "shell") if name in SHELL_FIELDS else (1, "beam")
        step_kinds = ("study.stationary", "study.time") if name in BEAM_FIELDS or name in SHELL_FIELDS else ("study.stationary",)
        require(sol.sdim == dimension and sol.physics_kinds == (physics,) and sol.kind in step_kinds, "field-mismatch")
        observed = unit
    elif name in thermal.QUANTITIES:
        observed = thermal.QUANTITIES[name][1]
    elif name in plate.QUANTITIES:
        observed = plate.QUANTITIES[name][1]
    elif name in shell.QUANTITIES:
        observed = shell.QUANTITIES[name][1]
    elif name in strain.QUANTITIES:
        observed = strain.QUANTITIES[name][1]
    elif name in solid_motion.QUANTITIES:
        observed = solid_motion.QUANTITIES[name][1]
    elif name in plasticity.QUANTITIES:
        observed = plasticity.QUANTITIES[name][1]
    elif name in electric.QUANTITIES:
        observed = electric.QUANTITIES[name][1]
    elif name in ion_flux.QUANTITIES:
        observed = ion_flux.UNIT
    elif name in flow_gradients.PRESSURES:
        observed = "Pa"
    elif name in flow_gradients.QUANTITIES:
        observed = flow_gradients.QUANTITIES[name][1]
    elif name in SCATTERING:
        observed = SCATTERING[name][1]
    elif name in ACOUSTIC_VECTORS:
        observed = ACOUSTIC_VECTORS[name][1]
    elif name in HARMONIC_KINEMATICS:
        observed = HARMONIC_KINEMATICS[name][1]
    elif name == harmonic.PHASOR:
        observed = "Pa"
    elif name in EM_VECTORS:
        from studio.core.results import CATALOG
        _, stem, observed = EM_VECTORS[name]
        require(any(item[0] == alias and item[1] == stem and item[4] == observed and item[5] == "vector"
                    for item in CATALOG), "field-mismatch")
    elif name == "az_phasor":
        # The harmonic solver splits Az into two real-valued arrays.
        from studio.core.physics import PHYSICS
        observed = PHYSICS["mf"].depvars["Az"][2]
    elif name == "liquid_fraction":
        require(sol.meta.get("backend") == "openfoam" and sol.meta.get("foam", {}).get("tank"), "field-mismatch")
        observed = "1"
    else:
        observed = sol.describe(alias)[1]
    require(modal == (sol.kind == "study.eigen") and observed == ("m" if name in ("mode_shape", "plate_mode") else unit),
            "field-mismatch")
    layout = "native"
    if name in beam.SECTION_FIELDS:
        require(name in getattr(sol, "beam_section_actions", {}), "beam-evidence")
        array = sol.beam_section_actions[name]
        layout = beam.SECTION_LAYOUT
    elif name in ("shell_radial_displacement", "shell_normal_displacement"):
        require("u" in grid.point_data, "field-mismatch")
        displacement = grid.point_data["u"]
        xyz = sol.topo.nodes
        require(displacement.shape == (len(xyz), 3), "field-mismatch")
        if name == "shell_normal_displacement":
            require(np.ptp(xyz[:, 2]) <= 1e-10*np.ptp(xyz, axis=0).max(), "field-mismatch")
            array = displacement[:, 2]
            layout = "Native shell displacement along global +Z"
        else:
            coordinates = xyz[:, :2]
            radius = np.hypot(*coordinates.T)
            require((radius > 0).all(), "field-mismatch")
            array = np.sum(displacement[:, :2]*coordinates, axis=1)/radius
            layout = "Native shell displacement projected onto the radial direction about global Z"
    elif name in thermal.QUANTITIES:
        recovered = thermal.recover(sol, frame)
        require(name in recovered, "field-mismatch")
        array = recovered[name]
        layout = thermal.layout(sol, name)
    elif name in plate.QUANTITIES:
        recovered = plate.recover(sol)
        require(name in recovered and frame == 0, "field-mismatch")
        array = recovered[name]
        layout = plate.LAYOUT
    elif name in shell.QUANTITIES:
        recovered = shell.recover(sol)
        require(name in recovered and frame == 0, "field-mismatch")
        array = recovered[name]
        layout = shell.LAYOUT
    elif name in strain.QUANTITIES:
        recovered = strain.recover(sol)
        require(name in recovered and frame == 0, "field-mismatch")
        array = recovered[name]
        if components:
            components = strain.components(sol)
        layout = strain.LAYOUT
    elif name in electric.QUANTITIES:
        recovered = electric.recover(sol, frame)
        require(name in recovered, "field-mismatch")
        array = recovered[name]
        layout = electric.layout(sol, name)
    elif name in TRANSPORT:
        primary, physics, layout, _, _ = TRANSPORT[name]
        scoped = name in ELECTRODE_CURRENTS and sol.sdim in (2, 3) and primary in sol.meta.get("var_domains", {})
        require(sol.kind == "study.stationary" and physics in sol.meta.get("physics", ())
                and (len(sol.topo.bulk) == 1 or scoped) and layout in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[layout])
    elif name == "electrolyte_heat":
        require(set(sol.meta["physics"]) == {"cd", "ht"} and sol.kind == "study.stationary"
                and {"phil grad", "phil flux"} <= set(grid.point_data), "field-mismatch")
        array = sol.evaluate(alias, frame)
        layout = "Derived from nodal electrolyte current and potential gradient"
    elif name in EM_VECTORS:
        require(sol.kind == "study.freq" and sol.sdim == 2
                and set(sol.physics_kinds) in HARMONIC_MAGNETICS, "field-mismatch")
        array = harmonic_vector(grid, stem, len(sol.topo.nodes))
        require(array is not None, "field-mismatch")
        layout = magnetic_phasor_layout(sol, stem)
    elif name in ("az_phasor", "eddy_loss"):
        require(sol.sdim == 2 and sol.kind == "study.freq"
                and set(sol.physics_kinds) in HARMONIC_MAGNETICS, "field-mismatch")
        if name == "az_phasor":
            raw = sol.arrays(frame)
            require("az re" in raw and "az im" in raw, "field-mismatch")
            array = np.column_stack((raw["az re"], raw["az im"]))
            layout = "A_phi re, A_phi im" if sol.meta.get("axi") else "Az re, Az im"
        else:
            array = sol.evaluate(alias, frame)
            layout = "Elmer nodal Joule heating"
    elif name in MAGNETIC:
        require(sol.sdim == 2 and sol.kind in ("study.stationary", "study.time") and sol.meta["physics"] in (["mf"], ["mf", "cir"]), "field-mismatch")
        array = sol.evaluate(alias, frame)
        layout = "Nodal vector magnitude" if name != "magnetic_potential" else ("A_phi" if sol.meta.get("axi") else "az")
    elif name in EMBEDDED_MODES:
        facet = sol.meta.get("facet_shell_buckling")
        rotation = facet and name == "shell_director_mode"
        radial = name == "shell_radial_mode"
        if radial:
            require(sol.meta.get("facet_shell_surface") == "geom.shellCylinder", "field-mismatch")
        native = "theta" if rotation else "u" if radial else alias
        layout = native + mode_suffix(sol.frames[frame].mode, sol.meta.get("native_eigen", ()))
        require(layout in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[layout])
        if rotation:
            array = sol.facet_shell_director(array)
            layout = "Director change from " + layout
        elif radial:
            array = np.sum(array*sol.cylindrical_shell_normals(), axis=1)
            layout = "Radial projection of " + layout
    elif name == "plate_mode":
        require(sol.sdim == 2 and sol.meta["physics"] == ["plate"], "field-mismatch")
        layout = f"deflection EigenMode{sol.frames[frame].mode}"
        require(layout in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[layout])[:, 0]
    elif name in PLATE_AXES:
        require(sol.sdim == 2 and sol.meta["physics"] == ["plate"], "field-mismatch")
        raw = np.asarray(grid.point_data["deflection"])
        require(raw.shape == (len(sol.topo.nodes), 3), "field-mismatch")
        array = raw[:, PLATE_AXES[name]]
        layout = "Deflection "+str(PLATE_AXES[name]+1)
    elif name in ion_flux.QUANTITIES:
        fluxes = ion_flux.recover(sol, frame)
        require(name in fluxes, "field-mismatch")
        array = fluxes[name]
        layout = ion_flux.layout(sol, name)
    elif name in flow_gradients.PRESSURES:
        require({"velocity", "pressure"} <= set(grid.point_data), "field-mismatch")
        values = flow_gradients.pressure_fields(sol, np.asarray(grid.point_data["velocity"]),
                                               np.asarray(grid.point_data["pressure"]))
        require(name in values, "field-mismatch")
        array = values[name]
        layout = flow_gradients.pressure_layout(sol)
    elif name in flow_gradients.QUANTITIES:
        require("velocity" in grid.point_data, "field-mismatch")
        gradients = flow_gradients.recover(sol, np.asarray(grid.point_data["velocity"]))
        require(name in gradients, "field-mismatch")
        array = gradients[name]
        layout = gradient_layout(sol)
    elif name in ("transient_acoustic_pressure", "acoustic_pressure_rate"):
        primary = name == "transient_acoustic_pressure"
        native = "acoustic pressure" if primary else "acoustic pressure velocity"
        revolved = sol.meta.get("axi") and sol.meta.get("acoustic_annulus")
        require(sol.kind == "study.time" and sol.meta["physics"] == ["acpr"]
                and (sol.sdim in (2, 3) and not sol.meta.get("axi") or sol.sdim == 2 and revolved)
                and native in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[native])
        layout = "Elmer instantaneous acoustic pressure" if primary else "Elmer time derivative of acoustic pressure"
        if revolved:
            layout += " on the annular meridian"
    elif name == "acoustic_mode":
        revolved = sol.meta.get("axi") and sol.meta.get("acoustic_annulus")
        native = f"acoustic pressure EigenMode{sol.frames[frame].mode}"
        require(sol.kind == "study.eigen" and sol.meta["physics"] == ["acpr"]
                and (sol.sdim in (2, 3) and not sol.meta.get("axi") or sol.sdim == 2 and revolved)
                and native in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[native])
        layout = "Elmer acoustic pressure eigenmode on the annular meridian" if revolved else "Elmer acoustic pressure eigenmode"
    elif name == "sound_level":
        require(sol.kind == "study.freq" and sol.meta["physics"] == ["acpr"], "field-mismatch")
        array = sol.evaluate(alias, frame)
        layout = "Derived RMS pressure level re 20 µPa, floor 1e-30 Pa"
    elif name in ACOUSTIC_VECTORS:
        vectors = acoustic_vectors(sol, frame)
        require(name in vectors, "field-mismatch")
        array, layout = vectors[name]
    elif name == "acoustic_phasor" or name in SCATTERING:
        # ResultOutputSolver can publish the two pressure components separately.
        # Solution.arrays normalizes those and packed vectors to the same node order.
        wave = sol.arrays(frame).get("pressure wave")
        require(sol.kind == "study.freq" and wave is not None, "field-mismatch")
        require(wave.ndim == 2 and (wave.shape[1] == 2 or
                wave.shape[1] == 3 and np.all(wave[:, 2] == 0)), "field-mismatch")
        array = wave[:, :2]
        layout = "Elmer pressure wave"
        if name in SCATTERING:
            from studio.core.physics import INCIDENT_DIRS

            wave = getattr(sol, "incident_wave", None)
            require(sol.sdim == 3 and sol.meta["physics"] == ["acpr"] and wave
                    and wave["direction"] in INCIDENT_DIRS and wave["speed_m_s"] > 0
                    and wave["amplitude_Pa"] > 0, "incident-field-mismatch")
            k = 2 * np.pi * sol.frames[frame].value / wave["speed_m_s"]
            projection = sol.topo.nodes @ INCIDENT_DIRS[wave["direction"]] * sol.scale
            incident = wave["amplitude_Pa"] * np.exp(-1j * k * projection)
            background = np.column_stack((incident.real, incident.imag))
            array = background if name == "incident_phasor" else array - background
            layout = ("Plane wave" if name == "incident_phasor" else "Total minus plane wave")
            layout += f" · {wave['direction']} · {wave['amplitude_Pa']:g} Pa · {wave['speed_m_s']:g} m/s"
            if name == "scattered_level":
                array = 20 * np.log10(np.maximum(np.hypot(*array.T) / np.sqrt(2), 1e-30) / 20e-6)
    elif name in EMBEDDED_PHASORS or name == "displacement_phasor":
        variable = alias if name in EMBEDDED_PHASORS else "displacement"
        layout = f"Elmer {variable} and {variable} im"
        array = native_vector_phasor(sol, frame, variable)
    elif name in HARMONIC_KINEMATICS:
        require(is_harmonic_solid(sol), "field-mismatch")
        array, layout = harmonic_kinematics(displacement_phasor(sol, frame), sol.frames[frame].value)[name]
    elif name in solid_motion.QUANTITIES:
        array = solid_motion.recover(sol, frame).get(name)
        require(array is not None, "field-mismatch")
        layout = solid_motion.layout(sol, name)
    elif name in plasticity.QUANTITIES:
        array = plasticity.nodal_state(sol, grid, name)
        layout = plasticity.LAYOUT
    elif name == harmonic.PHASOR:
        require(is_harmonic_solid(sol), "field-mismatch")
        array = harmonic.recover_elastic_stress(sol, displacement_phasor(sol, frame))
        require(array is not None, "field-mismatch")
        layout = harmonic.stress_layout(sol)
    elif name == "stress" and sol.meta.get("plane_thermal"):
        require(sol.sdim == 2 and not sol.meta.get("axi")
                and set(sol.meta["physics"]) == {"ht", "solid"}, "field-mismatch")
        components = components[:4]
        layout = "Elmer planar stress components"
        array = sol.arrays(frame)["stress"][:, :4]
    elif name == "stress" and name not in grid.point_data:
        # ResultOutputSolve publishes separate arrays. Do not fabricate absent shear components.
        if sol.sdim == 2:
            components = components[:4]
            layout = "Elmer planar stress components"
        names = ["stress_"+component for component in components]
        require(all(key in grid.point_data for key in names), "field-mismatch")
        array = np.column_stack([grid.point_data[key] for key in names])
        if sol.meta.get("axi"):
            require(sol.sdim == 2, "field-mismatch")
            components = CYLINDRICAL_STRESS
            layout = "Elmer axisymmetric stress components"
    else:
        native_name = ARRAY_NAMES.get(name, name)
        if modal:
            native_name = f"displacement EigenMode{sol.frames[frame].mode}"
        if native_name != name:
            layout = native_name
        require(native_name in grid.point_data, "field-mismatch")
        array = np.asarray(grid.point_data[native_name])
    if sol.meta.get("backend") == "openfoam":
        layout = "OpenFOAM cell-to-node reconstruction"
    if name == "liquid_fraction":
        require(np.all((0. <= array) & (array <= 1.)), "field-mismatch")
        layout = "OpenFOAM bounded average of incident native cell volume fractions"
    regions = sorted(sol.topo.bulk)
    variable = TRANSPORT[name][0] if name in ELECTRODE_CURRENTS else "phil" if name == "electrolyte_heat" else name
    if variable in ("phil", "phis") and variable in sol.meta.get("var_domains", {}):
        regions = sol.meta["var_domains"][variable]
        require(sol.sdim in (2, 3) and len(regions) == 1 and set(regions) < set(sol.topo.bulk), "field-mismatch")
        if name == "electrolyte_heat":
            mask = sol._node_mask("domain", regions)
            require(mask is not None and np.isnan(array[~mask]).all(), "field-mismatch")
            # Match the native VTU padding convention. Never expose padding as samples.
            array = np.where(mask, array, 0.)
            layout = "Derived electrolyte domain heating"
        elif name in ELECTRODE_CURRENTS:
            mask = sol._node_mask("domain", regions)
            require(mask is not None and mask.any() and array.shape == (len(mask), 3), "field-mismatch")
            array = np.where(mask[:, None], array, 0.)
            layout = ELECTRODE_CURRENT_LAYOUT + " · " + layout
        else:
            layout = "Elmer domain potential"
    if name in FLUID_FIELDS and (region := flow_gradients.fluid_domain(sol)) is not None:
        regions = [region]
        mask = sol._node_mask("domain", regions)
        require(mask is not None and np.all(array[~mask] == 0), "field-mismatch")
        layout = FLUID_LAYOUT if layout == "native" else FLUID_LAYOUT + " · " + layout
    record = dict(version=1, dimension=sol.sdim, layout=layout, name=name, alias=alias, association="point", unit=unit,
                  components=components, dtype="float64", hash=digest(array.astype("<f8").tobytes()),
                  component=component, regions=regions, coordinates="Cartesian", frame=frame,
                  study=sol.kind, native=digest(path.read_bytes()), mesh=digest((path.parent.parent/"mesh.npz").read_bytes()))
    if name in ("transient_acoustic_pressure", "acoustic_pressure_rate", "acoustic_mode") and sol.meta.get("acoustic_annulus"):
        record["coordinates"] = "Meridional X radius, Y axial"
    if modal:
        if name not in SHELL_MODES:
            require(np.any(array), "empty-mode")
        key = "load_factor" if sol.meta["analysis"] == "buckling" else "frequency_Hz"
        record["axes"] = {"mode": sol.frames[frame].mode, key: sol.frames[frame].value}
    if sol.kind == "study.freq":
        record["axes"] = dict(frequency_Hz=sol.frames[frame].value)
    if sol.kind == "study.time":
        record["axes"] = dict(time_s=sol.frames[frame].value)
    validate(record, array, len(sol.topo.nodes))
    validated = NativeField.model_validate(record).model_dump(exclude_none=True)
    return (validated, array) if with_array else validated


def is_fluid_field(record):
    return record["name"] in FLUID_FIELDS and record.get("layout", "").startswith(FLUID_LAYOUT)


def scope_thermal_field(sol, record):
    if record["name"] in thermal.FLUID_QUANTITIES and (region := flow_gradients.fluid_domain(sol)) is not None:
        return dict(record, regions=[region], layout=FLUID_LAYOUT + " · " + record["layout"])
    return record


def selection(record):
    layout = record.get("layout", "")
    scoped = (is_fluid_field(record) or layout in ("Elmer domain potential", "Derived electrolyte domain heating")
              or layout.startswith(ELECTRODE_CURRENT_LAYOUT))
    return "domain "+str(record["regions"][0]) if scoped else "all domains"


def field_nodes(sol, record):
    if selection(record) != "all domains":
        indices = np.flatnonzero(sol._node_mask("domain", record["regions"]))
        require(len(indices) > 0, "field-mismatch")
        return indices
    return None


def summary(array, record, indices=None):
    """Component extrema on complete native nodes. No display interpolation or cell averaging."""
    if indices is not None:
        array = array[indices]
    def node(i):
        return int(i if indices is None else indices[i])
    columns = record["components"] or [record["name"]]
    return {name: dict(minimum=float(values.min()), maximum=float(values.max()),
                       min_node=node(values.argmin()), max_node=node(values.argmax()))
            for name, values in zip(columns, array.reshape(len(array), -1).T, strict=True)}


def release_settings(release):
    settings = release.model_dump(exclude_none=True)
    if inertia := settings.get("inertia"):
        require(settings["step"] <= .5 * inertia["relaxation_s"], "particle-relaxation-step")
    particle_budget(settings)
    if settings.get("mode") == "line":
        require(settings["first"] != settings["last"], "particle-release-segment")
    if settings.get("mode") == "region":
        require(all(start < end for start, end in zip(settings["first"], settings["last"], strict=True)),
                "particle-release-box")
    return settings


def particle_budget(settings):
    ratio = settings["duration"]/settings["step"]
    require(ratio <= 2000, "step-limit")
    if "mode" in settings:
        total = settings["count"] * settings["pulses"]
        require(total <= 64 and ratio <= 8192//total, "release-budget")


def stokes_motion(foam, sphere):
    from studio.core.particles import schiller_naumann_multiplier

    density, nu = foam.get("rho"), foam.get("nu")
    require(not foam.get("tank") and isinstance(density, (int, float)) and isinstance(nu, (int, float))
            and np.isfinite([density, nu]).all() and density > 0 and nu > 0, "stokes-fluid-source")
    diameter, solid_density = float(sphere.diameter_m), float(sphere.density_kg_m3)
    mu = density*nu
    tau = solid_density*diameter*diameter/(18*mu)
    acceleration = np.asarray(sphere.gravity_m_s2, dtype=float)*(1-density/solid_density)
    require(2e-9 <= tau <= 1e6 and np.isfinite(acceleration*tau).all(), "stokes-parameters")
    inertia = dict(relaxation_s=tau, acceleration_m_s2=acceleration.tolist(), initial_slip_m_s=sphere.initial_slip_m_s)
    if sphere.wall_restitution is not None:
        inertia["wall_restitution"] = sphere.wall_restitution
    terminal = acceleration*tau
    if sphere.drag_model == "schiller-naumann":
        factor = diameter/nu
        terminal_re = math.hypot(*terminal)*factor
        require(np.isfinite([factor, terminal_re, math.hypot(*sphere.initial_slip_m_s)*factor]).all()
                and factor > 0, "stokes-parameters")
        # Solve the still-fluid force balance along buoyancy. The high-Re branch is quadratic.
        if terminal_re >= 1000.*schiller_naumann_multiplier(1000.):
            terminal *= math.sqrt((24./.44)/terminal_re)
        else:
            lo, hi = 0., 1.
            for _ in range(56):
                trial = (lo+hi)/2
                if trial*schiller_naumann_multiplier(trial*terminal_re) < 1.:
                    lo = trial
                else:
                    hi = trial
            terminal *= (lo+hi)/2
    summary = dict(sphere.model_dump(exclude_none=True), fluid_density_kg_m3=density, dynamic_viscosity_Pa_s=mu,
                   kinematic_viscosity_m2_s=nu, terminal_slip_m_s=terminal.tolist())
    return inertia, summary


def trace(sol, model, release, cancel=lambda: False, *, stokes=None):
    from studio.core import particles
    from studio.core.study_runner import StudyCancelled
    scalars = {"pressure": "p"} if release.get("integrate_pressure") else {}
    field = particles.MeshField.from_solution(sol, scalars=scalars)
    start = (float(field.times[0]) if field.times is not None else 0.) + release.get("delay", 0)
    conditions = model.component.child("physics.spf").children

    def boundaries(kind):
        return tuple(sorted(i for bc in conditions if bc.enabled and bc.kind == kind and bc.meta.get("assignment")
                            for i in bc.selection.entities))

    mode = release.get("mode", "point")
    try:
        if mode != "point":
            geometry = (dict(boundaries=boundaries("spf.inlet")) if mode == "inlet"
                        else dict(point=release["first"], end=release["last"]))
            seed = particles.make_release(field, mode="boundary" if mode == "inlet" else mode, start=start,
                    count=release["count"], seed=release["seed"], distribution=release["distribution"],
                    duration=(release["pulses"]-1)*release["period"], frequency=1/release["period"], **geometry)
            require(len(seed.positions) == release["count"]*release["pulses"], "release-schedule")
        else:
            seed = particles.make_release(field, count=1, start=start, point=tuple(release[k] for k in "xyz"))
    except ValueError as exc:
        raise Error("invalid-injection") from exc
    inertia = release.get("inertia")
    # Only identified flow walls collect or reflect inertial tracks.
    # Keep unlabeled faces, ports and symmetry planes separate.
    exterior = {int(i) for i in field.boundary.cell_data["bnd"] if i > 0}
    ports = set().union(*(boundaries(kind) for kind in ("spf.inlet", "spf.outlet", "spf.open", "spf.symmetry")))
    walls = tuple(sorted(exterior - ports)) if inertia else ()
    restitution = inertia.get("wall_restitution") if inertia else None
    require(restitution is None or walls, "particle-rebound-walls")
    nonlinear_drag = stokes is not None and stokes.get("drag_model") == "schiller-naumann"
    reynolds_factor = stokes["diameter_m"]/stokes["kinematic_viscosity_m2_s"] if nonlinear_drag else None
    settings = particles.TrackingSettings(max_time=release["duration"], max_step=release["step"],
                                          max_steps=min(4096, 16384//len(seed.positions)),
                                          outlets=boundaries("spf.outlet"),
                                          walls=walls, wall_restitution=restitution,
                                          schiller_naumann_re_per_m_s=reynolds_factor,
                                          relaxation_s=inertia["relaxation_s"] if inertia else None,
                                          acceleration_m_s2=tuple(inertia.get("acceleration_m_s2", (0., 0., 0.)))
                                          if inertia else (0., 0., 0.),
                                          initial_slip_m_s=tuple(inertia["initial_slip_m_s"]) if inertia else (0., 0., 0.))
    result = particles.trace(field, seed, settings, cancel=cancel)
    if cancel() or any(p.status == "cancelled" for p in result.trajectories):
        raise StudyCancelled()

    def history(track):
        row = dict(summary=track.summary(), time_s=track.time.tolist(),
                   position_m=track.position.tolist(), velocity_m_s=track.velocity.tolist())
        if track.wall_rebounds:
            row["wall_rebounds"] = track.wall_rebounds
        if scalars:
            row["pressure_integral_Pa_s"] = track.integrals["pressure"].tolist()
        return row

    data = dict(version=1, association="particle", frame="Cartesian", release=release,
                method="linear drag RK3(2)" if inertia else "passive RK3(2)",
                rtd=result.statistics(), hydraulic=result.metadata["hydraulic_residence"])
    if stokes is not None:
        positions = np.concatenate([track.position for track in result.trajectories])
        times = np.concatenate([track.time for track in result.trajectories])
        velocity = np.concatenate([track.velocity for track in result.trajectories])
        fluid = field.sample(positions, times)
        valid = np.isfinite(fluid[:, :3]).all(axis=1)
        relative = np.linalg.norm(velocity[valid]-fluid[valid, :3], axis=1)
        factor = stokes["diameter_m"]/stokes["kinematic_viscosity_m2_s"]
        peak = float(relative.max()*factor) if len(relative) else None
        require(peak is None or np.isfinite(peak), "stokes-parameters")
        drag_name = "Schiller–Naumann" if nonlinear_drag else "Stokes"
        data.update(method=f"{drag_name} drag and buoyancy RK3(2)",
                    stokes=dict(stokes, peak_particle_reynolds=peak,
                                matched_samples=int(valid.sum()), total_samples=len(times)))
    if mode == "point":
        return dict(data, **history(result.trajectories[0]))
    return dict(data, tracks=[history(p) for p in result.trajectories],
                injection=seed.metadata, step_limit=settings.max_steps,
                pressure_statistics=result.statistics(integral="pressure") if scalars else None)


def particle_reference(result, blob, model, inertia=None):
    """Replay the archived injection on the same immutable velocity field."""
    original = result["trajectory"]
    release = dict(original["release"])
    require(model.studies()[0].meta.get("particle") == release, "particle-reference-unavailable")
    if inertia is None:
        require(release.get("inertia"), "particle-reference-unavailable")
        del release["inertia"]
    else:
        release["inertia"] = inertia.model_dump(exclude_none=True)
        release["step"] = min(release["step"], inertia.relaxation_s / 2)
        total = release.get("count", 1) * release.get("pulses", 1)
        require(1 <= total <= 64 and release["duration"]/release["step"] <= min(2000, 8192//total),
                "particle-reference-budget")
    with solution_archive(blob, result["source"]) as sol:
        require(not sol.moving and sol.sdim == 3, "particle-reference-unavailable")
        control = trace(sol, model, release)

    def injection(data):
        return [(track["time_s"][0], track["position_m"][0], track["summary"]["statistical_weight"])
                for track in data.get("tracks", [data])]

    # Refuse a comparison if the sampler, ordering or flux weights have changed.
    require(injection(original) == injection(control), "particle-reference-unavailable")
    return control


@contextmanager
def solution_archive(blob, source, *, heat_monitor=None, electric_domains=False, thermal_domains=False, beam_report=None):
    """Read bounded native output from an already sealed job."""
    from studio.core.results import Solution
    prefix = "work/std1/sol_0_0/"
    with zipfile.ZipFile(io.BytesIO(blob)) as archive, tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "results").mkdir()
        frames = [name for name in archive.namelist()
                  if re.fullmatch(prefix + r"results/case_t[0-9]+\.vtu", name)]
        timed = source.get("quantity", {}).get("study") in ("time", "freq")
        require(1 <= len(frames) <= (64 if timed else 1)
                and sum(archive.getinfo(f).file_size for f in frames) <= 128 << 20, "field-mismatch")
        matrix = prefix+"cmatrix.dat"
        if matrix in archive.namelist():
            require(archive.getinfo(matrix).file_size <= 65536, "scene-limit")
            (folder / "cmatrix.dat").write_bytes(archive.read(matrix))
        # Pair each native frame with its body-resolved values when present.
        # Keep the same file and aggregate limits as the primary VTU series.
        sides = [f.replace("/case_t", "/sides_t") for f in frames]
        sides = [f for f in sides if f in archive.namelist()]
        require(len(sides) in (0, len(frames))
                and sum(archive.getinfo(f).file_size for f in sides) <= 128 << 20, "field-mismatch")
        for scalar in ("scalars.dat", "scalars.dat.names"):
            key = prefix+"results/"+scalar
            if key in archive.namelist():
                require(archive.getinfo(key).file_size <= 4 << 20, "scene-limit")
                (folder/"results"/scalar).write_bytes(archive.read(key))
        if heat_monitor is not None:
            require(type(heat_monitor) is int and 1 <= heat_monitor <= 4, "missing-monitor")
            for suffix, limit in (("", 128 << 10), (".names", 8192)):
                name = f"heat-monitor-{heat_monitor}.dat" + suffix
                key = prefix + "results/" + name
                require(archive.namelist().count(key) == 1 and archive.getinfo(key).file_size <= limit, "missing-monitor")
                (folder/"results"/name).write_bytes(archive.read(key))
        moving = [prefix+"frames.npz"] if prefix+"frames.npz" in archive.namelist() else []
        for name in [prefix+"mesh.npz", prefix+"meta.json", *moving, *frames, *sides]:
            require(archive.getinfo(name).file_size <= 64 << 20, "scene-limit")
            (folder / name[len(prefix):]).write_bytes(archive.read(name))
        require(digest((folder / "mesh.npz").read_bytes()) == source["mesh_hash"], "mesh-mismatch")
        sol = Solution(tmp)
        snapshot = prefix + "model.json"
        if beam_report:
            require(archive.namelist().count(snapshot) == 1 and archive.getinfo(snapshot).file_size <= 8 << 20,
                    "beam-evidence")
            sol.beam_section_actions = beam.section_actions(sol, archive.read(snapshot), beam_report)
        if (set(sol.physics_kinds) == {"cd", "tds"} and snapshot in archive.namelist()
                and archive.getinfo(snapshot).file_size <= 8 << 20):
            sol.ion_drift = ion_flux.coefficients(archive.read(snapshot), sol)
        incident = prefix + "incident.json"
        if incident in archive.namelist():
            from .contracts import decode
            require(archive.getinfo(incident).file_size <= 1024, "field-mismatch")
            sol.incident_wave = decode(archive.read(incident))
        sif = prefix + "case.sif"
        if magnetic_force.supports(sol) and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20:
            deck = archive.read(sif).decode("utf-8", errors="replace")
            sol.magnetic_air, sol.magnetic_mu0 = magnetic_force.air_material(deck, sol.topo.bulk,
                                                                           material_constant, material_body)
        if is_harmonic_solid(sol) and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20:
            sol.harmonic_elastic_material = harmonic.isotropic_material(
                archive.read(sif).decode("utf-8", errors="replace"), material_constant, sol.sdim)
        if (sol.kind == "study.stationary" and sol.meta.get("physics") == ["plate"]
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            sol.plate_material = plate.material(
                archive.read(sif).decode("utf-8", errors="replace"), material_constant)
        if (sol.kind == "study.stationary" and sol.physics_kinds == ("shell",)
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            sol.shell_material = shell.material(
                archive.read(sif).decode("utf-8", errors="replace"), material_constant)
        fluid = flow_gradients.fluid_domain(sol)
        if (sol.kind in ("study.stationary", "study.time") and "spf" in sol.meta.get("physics", ())
                and sol.meta.get("backend") != "openfoam" and (len(sol.topo.bulk) == 1 or fluid is not None)
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            deck = archive.read(sif).decode("utf-8", errors="replace")
            sol.flow_density = material_constant(deck, "Density", domain=fluid)
            if set(sol.physics_kinds) == {"tds", "spf"}:
                lines = {line.strip() for line in deck.splitlines()}
                galerkin = ({'Procedure = "ModelPDE" "AdvDiffSolver"',
                             'Flux Coefficient = String "Diffusion Coefficient"',
                             'Convection Coefficient = Real 1.0'} <= lines and not sol.meta.get("axi")
                            and all(f"Convection Velocity {i} = Equals Velocity {i}" in lines
                                    for i in range(1, sol.sdim+1)))
                supg = {'Procedure = "AdvectionDiffusion" "AdvectionDiffusionSolver"',
                        'Flux Coefficient = String "Concentration Diffusivity"',
                        'Concentration Convection = String "Computed"',
                        'Convection Field Variable = String "Flow Solution"'} <= lines
                sol.computed_transport = (galerkin or supg) and {
                    'Variable = Concentration', 'Flux Variable = String "Concentration"',
                    'Procedure = "FluxSolver" "FluxSolver"', 'Calculate Flux = Logical True'} <= lines
            if set(sol.meta["physics"]) == {"ht", "spf"}:
                sol.computed_convection = ('Convection = String "Computed"' in deck
                    and 'Procedure = "HeatSolve" "HeatSolver"' in deck)
                sol.fluid_cp = material_constant(deck, "Heat Capacity", domain=fluid)
                if sol.computed_convection and len(sol.topo.bulk) == 1:
                    sol.viscosity_table = thermal.temperature_property_table(deck, "Viscosity")
        if (sol.kind == "study.stationary" and "solid" in sol.meta.get("physics", ())
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            deck = archive.read(sif).decode("utf-8", errors="replace")
            sol.small_strain_solver = ('Procedure = "StressSolve" "StressSolver"' in deck
                                       and "Large Deflection" not in deck and "ElasticSolver" not in deck)
            lines = {line.strip() for line in deck.splitlines()}
            sol.finite_volume_kinematics = (
                {'Procedure = "ElasticSolve" "ElasticSolver"', "Large Deflection = Logical True"} <= lines
                and "Plane Stress = Logical True" not in lines
            )
        closed_buoyancy = "pressure_reference_m" in sol.meta and getattr(sol, "computed_convection", False)
        if (thermal_domains and sol.kind == "study.stationary" and (sol.physics_kinds == ("ht",) or closed_buoyancy)
                and not sol.meta.get("thermal_contacts")
                and 1 <= len(sol.topo.bulk) <= thermal.MAX_BALANCE_DOMAINS
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            deck = archive.read(sif).decode("utf-8", errors="replace")
            convection = re.search(r"(?im)^\s*Convection\s*=", deck)
            radiation = re.search(r'(?im)^\s*Radiation\s*=\s*(?:String\s+)?"?Diffuse Gray', deck)
            if not radiation and (not convection or closed_buoyancy):
                sol.thermal_domain_coefficients = {
                    domain: thermal.conductivity_law(material_block(deck, domain), material_constant)
                    for domain in sol.topo.bulk
                }
        if (sol.kind in ("study.stationary", "study.time") and {"ec", "es"}.intersection(sol.meta.get("physics", ()))
                and sif in archive.namelist() and archive.getinfo(sif).file_size <= 4 << 20):
            deck = archive.read(sif).decode("utf-8", errors="replace")
            sol.electric_coefficient = electric.coefficient(deck, sol.physics_kinds, material_constant)
            if electric_domains and 2 <= len(sol.topo.bulk) <= electric.MAX_BALANCE_DOMAINS:
                sol.electric_domain_coefficients = {
                    domain: electric.coefficient(deck, sol.physics_kinds, material_constant, domain=domain)
                    for domain in sol.topo.bulk
                }
        if (sol.kind == "study.freq" and sol.meta.get("physics") == ["acpr"] and sif in archive.namelist()
                and archive.getinfo(sif).file_size <= 4 << 20):
            sol.acoustic_density = acoustic_density(archive.read(sif).decode("utf-8", errors="replace"))
        if sol.moving:
            sol.flux_boundaries = set(sol.meta["flux_boundaries"])
            require(sol.flux_boundaries and sol.flux_boundaries <= set(sol.topo.bnd), "field-mismatch")
        yield sol


def acoustic_density(deck):
    """Accept only one homogeneous, constant-density Helmholtz material."""
    return material_constant(deck, "Density")


def material_body(deck, domain):
    blocks = re.findall(r"(?ims)^[ \t]*Body[ \t]+\d+[ \t]*\r?$(.*?)^[ \t]*End[ \t]*\r?$", deck)
    owners = [body for body in blocks
              if re.search(rf"(?im)^[ \t]*Target Bodies\(1\)[ \t]*=[ \t]*{domain}[ \t]*\r?$", body)]
    return owners[0] if len(owners) == 1 else None


def material_block(deck, domain=None):
    number = r"\d+"
    if domain is not None:
        body = material_body(deck, domain)
        if body is None:
            return None
        refs = re.findall(r"(?im)^[ \t]*Material[ \t]*=[ \t]*(\d+)[ \t]*\r?$", body)
        if len(refs) != 1:
            return None
        number = refs[0]
    blocks = re.findall(rf"(?ims)^Material[ \t]+{number}[ \t]*\r?$.*?^End[ \t]*\r?$", deck)
    return blocks[0] if len(blocks) == 1 else None


def material_constant(deck, name, *, positive=True, domain=None):
    block = material_block(deck, domain)
    key = re.escape(name)
    if block is None or len(re.findall(rf"(?im)^[ \t]*{key}\b", block)) != 1:
        return None
    entries = re.findall(rf"(?im)^[ \t]*{key}[ \t]*=[ \t]*Real[ \t]+([0-9.eE+-]+)[ \t]*\r?$", block)
    if len(entries) != 1:
        return None
    try:
        value = float(entries[0])
    except ValueError:
        return None
    return value if np.isfinite(value) and (not positive or value > 0) else None


def acoustic_vectors(sol, frame):
    # Peak amplitudes, exp(+iωt). Use the same pressure recovery as ExteriorField,
    # differentiating in metres. No particle-velocity estimate across materials.
    density = getattr(sol, "acoustic_density", None)
    frequency = sol.frames[frame].value
    if (not density or sol.meta.get("physics") != ["acpr"] or sol.kind != "study.freq"
            or len(sol.topo.bulk) != 1 or not np.isfinite(frequency) or frequency <= 0):
        return {}
    wave = sol.arrays(frame).get("pressure wave")
    if wave is None or wave.ndim != 2 or wave.shape[1] < 2:
        return {}
    grid = sol.bulk_grid().copy()
    grid.points = np.asarray(sol.topo.nodes, dtype=float) * sol.scale
    grid.point_data["wave"] = np.ascontiguousarray(wave[:, :2], dtype=float)
    gradient = grid.compute_derivative(scalars="wave", gradient="grad").point_data["grad"]
    if gradient.shape != (len(wave), 6) or not np.isfinite(gradient).all():
        return {}
    if sol.meta.get("axi"):
        # The scalar pressure is independent of azimuth and smooth at r = 0.
        radius = grid.points[:, 0]
        gradient[:, [2, 5]] = 0.
        gradient[np.abs(radius) <= 32*np.spacing(np.max(np.abs(radius))), 0::3] = 0.
    v = 1j * (gradient[:, :3] + 1j * gradient[:, 3:]) / (2 * np.pi * frequency * density)
    intensity = 0.5 * (wave[:, 0] + 1j * wave[:, 1])[:, None] * v.conj()
    if not np.isfinite(v).all() or not np.isfinite(intensity).all():
        return {}
    axes = " · X radial, Y axial, no azimuthal velocity" if sol.meta.get("axi") else ""
    method = f"Recovered nodal pressure gradient, density {density:g} kg/m³" + axes
    return {"acoustic_velocity": (np.column_stack([v.real, v.imag]), method),
            "active_intensity": (intensity.real.copy(), method),
            "reactive_intensity": (intensity.imag.copy(), method)}


def harmonic_vector(grid, stem, count):
    keys = [stem + suffix for suffix in (" re", " im")]
    for key in keys:
        if key not in grid.point_data:
            return None
        part = grid.point_data[key]
        if part.shape != (count, 3) or part.dtype != np.float64 or not np.isfinite(part).all():
            return None
    return np.column_stack([grid.point_data[k] for k in keys])


def magnetic_phasor_layout(sol, stem):
    axes = " · X radial, Y axial, Z azimuthal" if sol.meta.get("axi") else ""
    return stem + " re, im" + axes


# Only descriptors and extrema are retained. The seal covers the full original
# job including the artifact digest. Callers verify it before consulting this
# cache. Sampling and plotting still re-read and validate the requested array.
_vector_catalogues = OrderedDict()
_vector_lock = Lock()


FLOW_LAYOUT = "Velocity gradient · Jacobian-weighted nodal recovery"


def gradient_layout(sol):
    return FLOW_LAYOUT + (" · cylindrical" if sol.meta.get("axi") else "")


def flow_labels(blob, balance):
    """Recover port names from the sealed solve, never the editable tree."""
    from studio.core.model import Model
    from .contracts import decode

    path = "work/std1/sol_0_0/model.json"
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if path not in archive.namelist() or archive.getinfo(path).file_size > 8 << 20:
            return
        snapshot = decode(archive.read(path))
    try:
        flow = Model.from_dict(snapshot).component.child("physics.spf")
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
        return  # older model schema without readable selections
    if not flow:
        return
    names = meridian.boundary_labels(flow)
    for row in balance["boundaries"]:
        row["label"] = names.get(row["boundary"])


def section_flow_catalogue(result, blob, seal):
    """Recover missed per-frame port balances without modifying a verified archive."""
    from .contracts import decode, encode

    source = result.get("source") or {}
    if source.get("quantity", {}).get("study") != "time":
        return {}
    frames = result["series"]
    eligible = {}
    for i, frame in enumerate(frames):
        records = meridian.port_inputs(frame.get("fields", ()))
        balance = frame.get("elmer_balance")
        if records and (not balance
                        or "concentration_c2" in records and "concentration_c2_sha256" not in balance.get("inputs", {})
                        or "temperature" in records and any("temperature_flow" not in row for row in balance["boundaries"])):
            eligible[i] = records
    if not eligible:
        return {}
    key = ("section-flow", seal)
    with _vector_lock:
        if key in _vector_catalogues:
            _vector_catalogues.move_to_end(key)
            return decode(_vector_catalogues[key])
    reports = {}
    with solution_archive(blob, source) as sol:
        basis = meridian.boundary_weights(sol) if "spf" in sol.meta.get("physics", ()) else None
        if basis:
            require(len(frames) == len(sol.frames), "field-mismatch")
            labels = None
            for i, records in eligible.items():
                origin = frames[i]["source"]
                identity = ("project", "revision", "run", "artifact", "mesh_hash")
                require(fixed_snapshot(origin) and all(origin[key] == source[key] for key in identity)
                        and origin["quantity"]["time_s"] == sol.frames[i].value, "field-mismatch")
                samples = {}
                for name, record in records.items():
                    actual, values = field_record(sol, name, record["component"], i, with_array=True)
                    require(actual == record and actual["mesh"] == origin["mesh_hash"], "field-mismatch")
                    samples[name] = values
                report = meridian.frame_balance(sol, basis, records, samples, getattr(sol, "flow_density", None), labels,
                                                heat_capacity=getattr(sol, "fluid_cp", None))
                if report:
                    if labels is None:
                        flow_labels(blob, report)
                        labels = {row["boundary"]: row["label"] for row in report["boundaries"] if row["label"]}
                    reports[str(i)] = report
    with _vector_lock:
        _vector_catalogues[key] = encode(reports)
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return reports


def joule_source_record(sol, base, report):
    values = sol.arrays(base["frame"])[ARRAY_NAMES[JOULE_SOURCE]]
    alias, unit, components = POINT[JOULE_SOURCE]
    record = dict(base, name=JOULE_SOURCE, alias=alias, components=components, unit=unit,
                  layout=ARRAY_NAMES[JOULE_SOURCE], hash=report["checksum"])
    validate(record, values, len(sol.topo.nodes))
    return record, values


def transport_records(sol, result):
    concentration = next((f for f in result["fields"] if f["name"] == "concentration"
                          and f["layout"] == "native" and len(f["regions"]) == 1), None)
    if concentration:
        for name, values in ion_flux.flow_vectors(sol, 0).items():
            alias, unit, components = POINT[name]
            record = dict(concentration, name=name, alias=alias, components=components, unit=unit,
                          layout=ion_flux.FLOW_LAYOUT, hash=digest(values.astype("<f8").tobytes()))
            validate(record, values, len(sol.topo.nodes))
            yield record, summary(values, record)
    temperature = next((f for f in result["fields"] if f["name"] == "temperature" and f["layout"] == "native"
                        and f["association"] == "point"), None)
    if temperature:
        for name, values in thermal.recover(sol).items():
            alias, unit, components = POINT[name]
            record = dict(temperature, name=name, alias=alias, components=components, unit=unit,
                          layout=thermal.layout(sol, name), hash=digest(values.astype("<f8").tobytes()))
            record = scope_thermal_field(sol, record)
            validate(record, values, len(sol.topo.nodes))
            yield record, summary(values, record, field_nodes(sol, record))
        if report := result.get("bulk_joule_heat"):
            record, values = joule_source_record(sol, temperature, report)
            yield record, summary(values, record)
    for name, (primary, physics, layout, alias, unit) in TRANSPORT.items():
        if name in ELECTRODE_CURRENTS and primary in sol.meta.get("var_domains", {}):
            base = next((f for f in result["fields"] if f["name"] == primary), None)
            if base and name not in result["statistics"] and layout in sol.arrays(0):
                record, values = field_record(sol, name, base["component"], with_array=True)
                require(record["mesh"] == base["mesh"], "field-mismatch")
                yield record, summary(values, record, field_nodes(sol, record))
            continue
        base = next((f for f in result["fields"] if f["name"] == primary and f["layout"] == "native"
                     and len(f["regions"]) == 1 and f["association"] == "point"), None)
        if (not base or len(sol.topo.bulk) != 1 or physics not in sol.meta.get("physics", ())
                or primary in sol.meta.get("var_domains", {}) or layout not in sol.arrays(0)):
            continue
        values = sol.arrays(0)[layout]
        if values.shape != (len(sol.topo.nodes), 3) or not np.isfinite(values).all():
            continue
        record = dict(base, name=name, alias=alias, components=XYZ, unit=unit, layout=layout,
                      hash=digest(values.astype("<f8").tobytes()))
        validate(record, values, len(sol.topo.nodes))
        yield record, summary(values, record)


def transport_catalogue(result, blob, seal):
    """Expose archived fluxes and eligible Nernst–Planck reconstructions."""
    from .contracts import decode, encode

    key = ("transport", seal)
    with _vector_lock:
        if key in _vector_catalogues:
            _vector_catalogues.move_to_end(key)
            return decode(_vector_catalogues[key]), None
    records = []
    with solution_archive(blob, result["source"], beam_report=result.get("beam")) as sol:
        records.extend(transport_records(sol, result))
        if result.get("beam"):
            base = next(f for f in result["fields"] if f["name"] == "beam_displacement")
            for name in beam.SECTION_FIELDS:
                record, values = field_record(sol, name, base["component"], with_array=True)
                records.append((record, summary(values, record)))
        deflection = next((f for f in result["fields"] if f["name"] == "deflection"), None)
        if deflection:
            for name, values in plate.recover(sol).items():
                alias, unit, components = POINT[name]
                record = dict(deflection, name=name, alias=alias, components=components, unit=unit,
                              layout=plate.LAYOUT, hash=digest(values.astype("<f8").tobytes()))
                validate(record, values, len(sol.topo.nodes))
                records.append((record, summary(values, record)))
        shell_displacement = next((f for f in result["fields"] if f["name"] == "shell_displacement"), None)
        if shell_displacement:
            for name, values in shell.recover(sol).items():
                alias, unit, components = POINT[name]
                record = dict(shell_displacement, name=name, alias=alias, components=components, unit=unit,
                              layout=shell.LAYOUT, hash=digest(values.astype("<f8").tobytes()))
                validate(record, values, len(sol.topo.nodes))
                records.append((record, summary(values, record)))
        displacement = next((f for f in result["fields"] if f["name"] == "displacement"), None)
        if displacement:
            for name, values in strain.recover(sol).items():
                alias, unit, components = POINT[name]
                record = dict(displacement, name=name, alias=alias, components=strain.components(sol) if components else [], unit=unit,
                              layout=strain.LAYOUT, hash=digest(values.astype("<f8").tobytes()))
                validate(record, values, len(sol.topo.nodes))
                records.append((record, summary(values, record)))
        potential = next((f for f in result["fields"] if f["name"] in ("potential", "terminal_potential")), None)
        if potential:
            for name, values in electric.recover(sol).items():
                alias, unit, components = POINT[name]
                record = dict(potential, name=name, alias=alias, components=components, unit=unit,
                              layout=electric.layout(sol, name), hash=digest(values.astype("<f8").tobytes()))
                validate(record, values, len(sol.topo.nodes))
                records.append((record, summary(values, record)))
        ions = ion_flux.recover(sol) if {"phil", "concentration"} <= {f["name"] for f in result["fields"]} else {}
        for name, values in ions.items():
            base = next(f for f in result["fields"] if f["name"] == "concentration")
            alias, unit, components = POINT[name]
            record = dict(base, name=name, alias=alias, components=components, unit=unit,
                          layout=ion_flux.LAYOUT, hash=digest(values.astype("<f8").tobytes()))
            validate(record, values, len(sol.topo.nodes))
            records.append((record, summary(values, record)))
    with _vector_lock:
        _vector_catalogues[key] = encode(records)
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return records, None


def electrical_catalogue(result, blob, seal):
    """Expose one-sided balances for a sealed multi-domain potential."""
    from .contracts import decode, encode

    source = result.get("source", {})
    if source.get("quantity", {}).get("study") != "stationary":
        return
    base = next((field for field in result.get("fields", ())
                 if field["name"] in ("potential", "terminal_potential")
                 and field["layout"] in ("native", "potential ConstraintMode1")
                 and field["dimension"] in (2, 3) and 2 <= len(field["regions"]) <= electric.MAX_BALANCE_DOMAINS), None)
    if base is None:
        return
    key = ("electric-balance", seal)
    with _vector_lock:
        if key in _vector_catalogues:
            _vector_catalogues.move_to_end(key)
            return decode(_vector_catalogues[key])
    with solution_archive(blob, source, electric_domains=True) as sol:
        actual, potential = field_record(sol, base["name"], base["component"], with_array=True)
        require(actual == base, "field-mismatch")
        balance = electric.domain_balance(sol, potential, getattr(sol, "electric_domain_coefficients", {}),
                                          contacts=result.get("electrical_contacts", ()))
        if balance:
            balance["potential"] = {"field": base["name"], "checksum": base["hash"], "mesh": base["mesh"]}
    with _vector_lock:
        _vector_catalogues[key] = encode(balance)
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return balance


def conduction_catalogue(result, blob, seal):
    """Expose independent conductive fluxes on shared faces of a sealed heat solution."""
    from .contracts import decode, encode

    source = result.get("source", {})
    if result.get("convergence") != "converged" or source.get("quantity", {}).get("field") != "T":
        return
    base = next((field for field in result.get("fields", ())
                 if field["name"] == "temperature" and field["dimension"] in (2, 3)
                 and 1 <= len(field["regions"]) <= thermal.MAX_BALANCE_DOMAINS), None)
    if base is None:
        return
    key = ("conduction-balance", seal)
    with _vector_lock:
        if key in _vector_catalogues:
            _vector_catalogues.move_to_end(key)
            return decode(_vector_catalogues[key])
    with solution_archive(blob, source, thermal_domains=True) as sol:
        actual, temperatures = field_record(sol, base["name"], base["component"], with_array=True)
        require(actual == base, "field-mismatch")
        balance = thermal.conduction_balance(sol, temperatures, getattr(sol, "thermal_domain_coefficients", {}))
        if balance:
            balance["temperature"] = {key: base[key] for key in ("name", "hash", "mesh")}
    with _vector_lock:
        _vector_catalogues[key] = encode(balance)
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return balance


def flow_catalogue(result, blob, seal):
    """Derive metadata from a sealed stationary velocity field once per archive."""
    from .contracts import decode, encode

    source = result.get("source", {})
    if source.get("quantity", {}).get("study") != "stationary":
        return [], None
    base = next((f for f in result.get("fields", ()) if f["name"] == "velocity"
                 and f["layout"] in ("native", FLUID_LAYOUT) and f["components"] == XYZ and len(f["regions"]) == 1), None)
    if not base:
        if result.get("beam") or result.get("bulk_joule_heat") or {"phil", "phis"} <= {f["name"] for f in result.get("fields", ())} or any(len(f["regions"]) == 1 and (
                (f["name"] in ("temperature", "phil", "potential", "terminal_potential", "displacement")
                 and f.get("layout") in ("native", "potential ConstraintMode1"))
                or (f["name"] == "deflection" and f.get("layout") == "Deflection 1")
                or f["name"] == "shell_normal_displacement")
               for f in result.get("fields", ())):
            return transport_catalogue(result, blob, seal)
        return [], None
    with _vector_lock:
        if seal in _vector_catalogues:
            _vector_catalogues.move_to_end(seal)
            return decode(_vector_catalogues[seal])
    records = []
    balance = None
    with solution_archive(blob, source) as sol:
        actual, velocity = field_record(sol, "velocity", base["component"], with_array=True)
        require(actual == base, "field-mismatch")
        fluid_label = FLUID_LAYOUT + " · " if is_fluid_field(base) else ""
        if "spf" in sol.meta.get("physics", ()):
            p = next((f for f in result["fields"] if f["name"] == "pressure"), None)
            if p:
                observed, pressure = field_record(sol, "pressure", base["component"], with_array=True)
                require(observed == p, "field-mismatch")
                for key, values in flow_gradients.pressure_fields(sol, velocity, pressure).items():
                    alias, unit, components = POINT[key]
                    record = dict(p, name=key, alias=alias, unit=unit, components=components,
                                  layout=fluid_label+flow_gradients.pressure_layout(sol), hash=digest(values.astype("<f8").tobytes()))
                    validate(record, values, len(velocity))
                    records.append((record, summary(values, record, field_nodes(sol, record))))
            if p and sol.sdim == 2 and (ports := meridian.port_inputs(result["fields"])):
                values = dict(velocity=velocity, pressure=pressure)
                for name in ports.keys() - values.keys():
                    actual, values[name] = field_record(sol, name, base["component"], with_array=True)
                    require(actual == ports[name], "field-mismatch")
                basis = meridian.boundary_weights(sol)
                if basis:
                    balance = meridian.frame_balance(sol, basis, ports, values, getattr(sol, "flow_density", None),
                                                     heat_capacity=getattr(sol, "fluid_cp", None))
                if balance:
                    flow_labels(blob, balance)
        records.extend(transport_records(sol, result))
        for key, values in flow_gradients.recover(sol, velocity).items():
            alias, unit, components = POINT[key]
            record = dict(base, name=key, alias=alias, unit=unit, layout=fluid_label+gradient_layout(sol), components=components,
                          hash=digest(values.astype("<f8").tobytes()))
            validate(record, values, len(velocity))
            records.append((record, summary(values, record, field_nodes(sol, record))))
    with _vector_lock:
        _vector_catalogues[seal] = encode([records, balance])
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return records, balance


def series_catalogue(result, blob, seal):
    import pyvista as pv
    from .contracts import decode, encode

    with _vector_lock:
        if seal in _vector_catalogues:
            _vector_catalogues.move_to_end(seal)
            return decode(_vector_catalogues[seal])
    frames = result["series"]
    extras = []
    with solution_archive(blob, result["source"]) as sol:
        joule = sol.kind == "study.time" and set(sol.meta.get("physics", ())) == {"ec", "ht"}
        heat = sol.kind == "study.time" and "ht" in sol.meta.get("physics", ())
        solute = sol.kind == "study.time" and set(sol.physics_kinds) == {"tds", "spf"}
        transient_solid = solid_motion.supported(sol)
        if sol.kind == "study.time" and not (heat or solute or transient_solid):
            return []
        require(len(sol.frames) == len(frames) and sol.kind in ("study.time", "study.freq"), "field-mismatch")
        acoustic = sol.meta.get("physics") == ["acpr"]
        harmonic_solid = is_harmonic_solid(sol)
        if not (heat or solute or acoustic or harmonic_solid or transient_solid) and (
                sol.sdim != 2 or set(sol.physics_kinds) not in HARMONIC_MAGNETICS):
            return []
        for index, entry in enumerate(frames):
            origin = ("concentration" if solute else "temperature" if heat else "acoustic_phasor" if acoustic else
                      "displacement_phasor" if harmonic_solid else "displacement" if transient_solid else "az_phasor")
            base = next((f for f in entry["fields"] if f["name"] == origin), None)
            if not base:
                return []
            path = Path(sol.frames[index].file)
            require(base["frame"] == index and base["native"] == digest(path.read_bytes())
                    and base["mesh"] == entry["source"]["mesh_hash"] == result["source"]["mesh_hash"],
                    "field-mismatch")
            grid = pv.read(path)
            require_native_order(grid.points, sol.topo.nodes, sol.scale)
            if heat or solute or transient_solid:
                require(base["axes"]["time_s"] == sol.frames[index].value, "field-mismatch")
                validate(base, sol.arrays(index)[origin], len(sol.topo.nodes))
                modules = (ion_flux,) if solute else (solid_motion,) if transient_solid else (electric, thermal) if joule else (thermal,)
                vectors = {key: (values, module.layout(sol, key)) for module in modules
                           for key, values in module.recover(sol, index).items()}
            elif acoustic:
                vectors = acoustic_vectors(sol, index)
                if vectors:
                    pressure = sol.arrays(index)["pressure wave"][:, :2]
                    validate(base, pressure, len(sol.topo.nodes))
                    require(base["axes"]["frequency_Hz"] == sol.frames[index].value, "field-mismatch")
            elif harmonic_solid:
                displacement = displacement_phasor(sol, index)
                validate(base, displacement, len(sol.topo.nodes))
                require(base["axes"]["frequency_Hz"] == sol.frames[index].value, "field-mismatch")
                vectors = harmonic_kinematics(displacement, sol.frames[index].value)
                stress = harmonic.recover_elastic_stress(sol, displacement)
                if stress is not None:
                    vectors[harmonic.PHASOR] = stress, harmonic.stress_layout(sol)
            else:
                potential = np.column_stack([sol.arrays(index)[key] for key in ("az re", "az im")])
                validate(base, potential, len(sol.topo.nodes))
                require(base["axes"]["frequency_Hz"] == sol.frames[index].value, "field-mismatch")
                vectors = {key: (harmonic_vector(grid, stem, len(sol.topo.nodes)), magnetic_phasor_layout(sol, stem))
                           for key, (_, stem, _) in EM_VECTORS.items()}
            records = []

            def add_projected(record, values):
                validate(record, values, len(sol.topo.nodes))
                indices = field_nodes(sol, record)
                projections = {}
                for name, column, derived in nodal_columns(record, values, sol.topo.nodes):
                    selected = column if indices is None else column[indices]
                    projections[name] = dict(derived=derived, hash=digest(column.astype("<f8").tobytes()),
                                             minimum=float(selected.min()), maximum=float(selected.max()))
                records.append((record, summary(values, record, indices), projections))

            if origin == "az_phasor":
                add_projected(base, potential)
                loss = next((f for f in entry["fields"] if f["name"] == "eddy_loss"), None)
                if loss:
                    require(all(loss[key] == base[key] for key in ("frame", "mesh", "native", "axes")),
                            "field-mismatch")
                    add_projected(loss, sol.evaluate("mf.Q_loss", index))
            for key, (values, layout) in vectors.items():
                if values is None:
                    continue
                alias, unit, components = POINT[key]
                record = dict(base, name=key, alias=alias, components=components, unit=unit,
                              layout=layout, hash=digest(values.astype("<f8").tobytes()))
                add_projected(scope_thermal_field(sol, record), values)
            if joule and (report := entry.get("bulk_joule_heat")):
                add_projected(*joule_source_record(sol, base, report))
            if sol.kind == "study.time" and "solid" in sol.physics_kinds:
                for record in entry["fields"]:
                    if record["name"] in ("stress", "displacement", *plasticity.QUANTITIES):
                        require(all(record[key] == base[key] for key in ("frame", "mesh", "native", "axes")),
                                "field-mismatch")
                        observed, values = field_record(sol, record["name"], record["component"], index, with_array=True)
                        require(observed == record, "field-mismatch")
                        add_projected(record, values)
            extras.append(records)
    packed = encode(extras)
    with _vector_lock:
        _vector_catalogues[seal] = packed
        if len(_vector_catalogues) > 8:
            _vector_catalogues.popitem(last=False)
    return decode(packed)


STRESS_MEASURES = ["von Mises stress", "Maximum principal stress", "Intermediate principal stress",
                   "Minimum principal stress", "Tresca equivalent stress", "Mean normal stress (tension positive)"]
PRINCIPAL_STRESSES = dict(zip(STRESS_MEASURES[1:4], (2, 1, 0), strict=True))
LEVELS = {"sound_level": "Sound pressure level", "scattered_level": "Scattered sound pressure level"}
PHASOR_SCALARS = ("az_phasor", "acoustic_phasor", "incident_phasor", "scattered_phasor")


def phasor_components(field):
    if field == harmonic.PHASOR:
        return strain.FULL
    if field in PHASOR_VECTORS:
        return XYZ
    if field in PHASOR_SCALARS:
        return [None]
    return []


def quantity_names(record):
    """Menu order is also the evaluation order. No field arrays are needed for discovery."""
    key, components = record["name"], record["components"]
    if key in LEVELS:
        return [LEVELS[key]]
    if key in plate.QUANTITIES and components:
        return plate.invariants(key) + components
    if key in shell.QUANTITIES and components:
        return shell.invariants(key) + components
    if key in strain.QUANTITIES and components:
        return strain.invariants(components) + components
    if key == "stress":
        return STRESS_MEASURES + components
    if key == harmonic.PHASOR:
        return [harmonic.PEAK, harmonic.RMS, *harmonic.AMPLITUDES, *components]
    if key in HARMONIC_KINEMATICS:
        return ["Peak vector norm", "Vector RMS", *(axis+" amplitude" for axis in XYZ), *components]
    if key in PHASOR_VECTORS:
        return ["Magnitude", *(axis+" amplitude" for axis in XYZ), *components]
    if components == XYZ or key in PHASOR_SCALARS:
        return ["Magnitude", *components]
    return components or [key]


def stress_tensor(xx, yy, zz, xy, yz, xz):
    return np.stack((xx, xy, xz, xy, yy, yz, xz, yz, zz), axis=-1).reshape(np.shape(xx) + (3, 3))


def principal_stress_axes(components):
    values, axes = np.linalg.eigh(stress_tensor(*components))
    separation = np.diff(values)
    closest = (separation[0], min(separation), separation[1])
    tolerance = 1e-8 * np.max(np.abs(values))
    result = []
    for direction, gap in zip(axes.T, closest, strict=True):
        if gap <= tolerance:
            result.append(None)
        else:
            # Axes are unsigned. Choose a stable representative for tables.
            sign = np.sign(direction[np.abs(direction).argmax()])
            result.append((sign * direction).tolist())
    return result


def nodal_columns(record, values, xyz):
    """Component and invariant arrays on the original nodes in field units."""
    require(len(values) and xyz.shape == (len(values), 3) and
            np.isfinite(xyz).all() and np.isfinite(values).all(), "field-mismatch")
    names = record["components"]
    require(values.shape == ((len(values), len(names)) if names else (len(values),)), "field-mismatch")
    columns = dict(zip(names, values.T, strict=True)) if names else {record["name"]: values}
    derived = {}
    if record["name"] in LEVELS:
        derived[LEVELS[record["name"]]] = columns.pop(record["name"])
    elif record["name"] in plate.QUANTITIES and names:
        derived = plate.invariants(record["name"], values)
    elif record["name"] in shell.QUANTITIES and names:
        derived = shell.invariants(record["name"], values)
    elif record["name"] in strain.QUANTITIES and names:
        derived = strain.invariants(names, values)
    elif record["name"] == "stress":
        if record["dimension"] == 2:
            require(names in (CYLINDRICAL_STRESS, POINT["stress"][2][:4]), "field-mismatch")
            xx, yy, zz, xy = values.T
            # Plane kinematics and torsion-free axisymmetry have two vanishing shear components.
            yz = xz = np.zeros_like(xx)
        else:
            require(record["dimension"] == 3 and names == POINT["stress"][2], "field-mismatch")
            xx, yy, zz, xy, yz, xz = values.T
        # Physical shear stresses in an orthonormal basis. Evaluate before taking spatial extrema.
        tensors = stress_tensor(xx, yy, zz, xy, yz, xz)
        principal = np.linalg.eigvalsh(tensors)
        derived["von Mises stress"] = np.sqrt(
            ((xx-yy)**2 + (yy-zz)**2 + (zz-xx)**2) / 2 + 3*(xy**2 + yz**2 + xz**2))
        derived["Maximum principal stress"] = principal[:, 2]
        derived["Intermediate principal stress"] = principal[:, 1]
        derived["Minimum principal stress"] = principal[:, 0]
        derived["Tresca equivalent stress"] = principal[:, 2] - principal[:, 0]
        derived["Mean normal stress (tension positive)"] = (xx + yy + zz) / 3
    elif record["name"] in PHASOR_SCALARS:
        derived["Magnitude"] = np.hypot(values[:, 0], values[:, 1])
    elif record["name"] == harmonic.PHASOR:
        derived = harmonic.stress_equivalents(values)
    elif record["name"] in PHASOR_VECTORS:
        if record["name"] in HARMONIC_KINEMATICS:
            derived["Peak vector norm"], derived["Vector RMS"] = harmonic.cycle_norm(values[:, :3], values[:, 3:])
        else:
            derived["Magnitude"] = np.hypot.reduce(values, axis=1)
        for i, axis in enumerate(XYZ):
            derived[axis+" amplitude"] = np.hypot(values[:, i], values[:, i+3])
    elif names == XYZ:
        derived["Magnitude"] = np.hypot.reduce(values, axis=1)

    quantities = {**derived, **columns}
    require(list(quantities) == quantity_names(record), "field-mismatch")
    for name, column in quantities.items():
        require(np.isfinite(column).all(), "field-mismatch")
        yield name, column, name in derived or record["name"] in thermal.QUANTITIES or record["name"] in plate.QUANTITIES or record["name"] in shell.QUANTITIES or record["name"] in strain.QUANTITIES or record["name"] in solid_motion.QUANTITIES or record["name"] in electric.QUANTITIES or record["name"] in ion_flux.QUANTITIES or record["name"] in flow_gradients.PRESSURES or record["name"] in flow_gradients.QUANTITIES or record["name"] in ACOUSTIC_VECTORS or record["name"] in HARMONIC_KINEMATICS or record["name"] in (*plasticity.QUANTITIES, harmonic.PHASOR, "electrolyte_heat")


def evaluated_source(source, record, name, column, derived):
    evaluation = dict(field=record["name"], checksum=record["hash"], name=name, derived=derived)
    return dict(source, evaluation=evaluation, field_hash=digest(column.astype("<f8").tobytes()),
                quantity=dict(source["quantity"], field="nodal", unit=record["unit"], selection=selection(record)))


def nodal_statistics(record, values, xyz, source=None, indices=None):
    """Report first occurrence on ties. Coordinates in metres."""
    spatial_stress = record["name"] == "stress" and record["dimension"] == 3 and record["coordinates"] == "Cartesian"
    axes_at = {}

    def point(column, index, name):
        hit = dict(node=int(index), value=float(column[index]), xyz_m=xyz[index].tolist())
        if spatial_stress and name in PRINCIPAL_STRESSES:
            if index not in axes_at:
                axes_at[index] = principal_stress_axes(values[index])
            hit["principal_axis"] = axes_at[index][PRINCIPAL_STRESSES[name]]
        return hit

    summary = {}
    for name, column, derived in nodal_columns(record, values, xyz):
        valid = column if indices is None else column[indices]
        lo, hi = valid.argmin(), valid.argmax()
        if indices is not None:
            lo, hi = indices[lo], indices[hi]
        summary[name] = dict(derived=derived, minimum=point(column, lo, name), maximum=point(column, hi, name))
        if source is not None:
            summary[name]["source"] = evaluated_source(source, record, name, column, derived)
    return summary


def frame_result(result, frame):
    series = result.get("series")
    if not series:
        require(frame is None, "unexpected-frame")
        return result
    require(frame is not None and 0 <= frame < len(series), "missing-frame")
    entry = series[frame]
    require(entry["source"]["quantity"]["frame"] == frame, "field-mismatch")
    return entry


@contextmanager
def verified_array(cmd, result, blob):
    result = frame_result(result, cmd.frame)
    record = next((r for r in result.get("fields", ()) if r["name"] == cmd.field), None)
    source = result["source"]
    require(record and record["hash"] == cmd.checksum and record["mesh"] == cmd.mesh == source["mesh_hash"]
            and source["run"] == cmd.run and source["project"] == cmd.project
            and source["artifact"] == cmd.artifact and source["revision"] == cmd.revision, "field-mismatch")
    with solution_archive(blob, source, beam_report=result.get("beam") if cmd.field in beam.SECTION_FIELDS else None) as sol:
        actual, array = field_record(sol, cmd.field, record["component"], frame=cmd.frame or 0, with_array=True)
        require(actual == record, "field-mismatch")
        yield sol, record, array, source


PLANAR_FLUX = frozenset(("temperature_gradient", *TRANSPORT, *ion_flux.QUANTITIES, *(k for k, (_, _, axes) in electric.QUANTITIES.items() if axes)))


def planar_flux(frame, component, name, dimension=2):
    if name not in PLANAR_FLUX:
        return
    return next((r for r in frame.get("fields", []) if r["name"] == name and r["dimension"] == dimension
                 and r["components"] == XYZ and r["component"] == component and r["unit"] == POINT[name][1]
                 and r["association"] == "point" and selection(r) == "all domains"), None)


def fixed_snapshot(source):
    quantity = source["quantity"]
    return quantity["study"] in ("stationary", "time") and quantity["configuration"] == "undeformed"


def volume_mesh_supported(topo, domain=None, *, hexahedra=False):
    element_types = ({4, 5} if hexahedra else {4}) if topo.order == 1 else {11}
    blocks = (topo.bulk.get(domain, ()) if domain is not None else
              [block for group in topo.bulk.values() for block in group])
    kinds = {kind for kind, _ in blocks}
    return (topo.sdim == 3 and len(kinds) == 1 and kinds <= element_types
            and sum(len(cells) for _, cells in blocks) <= 100000)


def volume_plot_supported(topo, source, fluid_domain=None):
    selection = "all domains" if fluid_domain is None else f"domain {fluid_domain}"
    return (fixed_snapshot(source) and source["quantity"]["selection"] == selection
            and volume_mesh_supported(topo, fluid_domain, hexahedra=True))


def velocity_background(name, dimension):
    return name in flow_gradients.QUANTITIES or name in flow_gradients.PRESSURES or name in ("velocity", "pressure") or (
        dimension in (2, 3) and name in ("temperature", "T", "concentration", "advective_rate", "heat_advection", *thermal.TEMPORAL))


def planar_velocity(frame, component, dimension=2, fluid_domain=None):
    layout = FLUID_LAYOUT if fluid_domain is not None else "native"
    return next((r for r in frame.get("fields", []) if r["name"] == "velocity" and
                 r["layout"] == layout and r["dimension"] == dimension and r["components"] == XYZ
                 and (fluid_domain is None or r["regions"] == [fluid_domain])
                 and r["unit"] == "m/s" and r["component"] == component), None)


def vector_overlay(query, result, blob, xyz):
    with verified_array(query, result, blob) as (sol, _, uvw, _):
        require(np.array_equal(xyz, sol.topo.nodes * sol.scale), "mesh-mismatch")
        if not sol.moving:
            if sol.sdim == 3 and not sol.meta.get("axi"):
                return uvw
            if sol.sdim == 2 and np.all(uvw[:, 2] == 0):
                return uvw[:, :2]


def selected_column(record, values, nodes, selection):
    for name, column, derived in nodal_columns(record, values, nodes):
        if name == selection.name and derived == selection.derived:
            return column
    require(False, "field-mismatch")


def projection(cmd, result, blob, selection):
    with verified_array(cmd, result, blob) as (sol, record, values, source):
        column = selected_column(record, values, sol.topo.nodes, selection)
        return sol.topo, column, evaluated_source(source, record, selection.name, column, selection.derived)


def affine_quadratic(grid, cells, ids, locations, valid, values, *, retry=False):
    """Re-evaluate a VTK hit in barycentric coordinates on affine P2 cells.

    VTK's iterative inverse can stop early even for an affine Tet10. Keep
    the original cell, reject extrapolation and leave curved geometry to VTK.
    """
    if not len(ids):
        return
    types = grid.celltypes[cells]
    for kind, dimension in ((22, 2), (24, 3)):
        chosen = types == kind
        if not chosen.any():
            continue
        selected = cells[chosen]
        samples = ids[chosen]
        size = 6 if dimension == 2 else 10
        offsets = grid.cell_offsets if hasattr(grid, "cell_offsets") else grid.offset
        nodes = grid.cell_connectivity[offsets[selected, None] + np.arange(size)]
        nodal = np.asarray(grid.point_data["quantity"])
        xyz = grid.points[nodes]
        corners = dimension + 1
        a, b = np.array([(0,1), (1,2), (2,0), (0,3), (1,3), (2,3)][:size-corners]).T
        edges = xyz[:, b] - xyz[:, a]
        residual = (xyz[:, corners:] - xyz[:, a]) - .5*edges
        straight = (np.linalg.norm(residual, axis=2) <= 1e-10*np.linalg.norm(edges, axis=2)).all(axis=1)
        for k in np.flatnonzero(straight):
            i = samples[k]
            if retry and valid[i]:
                continue
            basis = (xyz[k, 1:corners] - xyz[k, 0]).T
            delta = locations[i] - xyz[k, 0]
            local, _, rank, _ = np.linalg.lstsq(basis, delta, rcond=None)
            if rank != dimension or np.linalg.norm(basis @ local - delta) > 1e-10*np.linalg.norm(basis):
                valid[i] = False
                continue
            weights = np.r_[1 - local.sum(), local]
            if weights.min() < -1e-10:
                valid[i] = False
                continue
            shape = np.r_[weights*(2*weights - 1), 4*weights[a]*weights[b]]
            values[i] = shape @ nodal[nodes[k]]
            valid[i] = True


def recover_affine_hits(grid, locations, valid, values, tolerance):
    """Search nearby cell bounds after a missed or rejected P2 hit.

    Bounding boxes only produce candidates. A new sample must satisfy
    the original straight-cell coordinate and containment tests.
    """
    from vtkmodules.vtkCommonCore import vtkIdList
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator

    bounds = np.asarray(grid.bounds).reshape(3, 2)
    inside = ((locations >= bounds[:,0]-tolerance) & (locations <= bounds[:,1]+tolerance)).all(axis=1)
    missing = np.flatnonzero(inside & ~valid)
    if not len(missing) or not np.isin(grid.celltypes, (22, 24)).any():
        return
    locator = vtkStaticCellLocator()
    locator.SetDataSet(grid)
    locator.BuildLocator()
    hits = vtkIdList()
    cells, ids = [], []
    for i in missing:
        hits.Reset()
        region = (locations[i, :, None] + np.array([-tolerance, tolerance])).ravel()
        locator.FindCellsWithinBounds(region, hits)
        for k in range(hits.GetNumberOfIds()):
            cells.append(hits.GetId(k))
            ids.append(i)
            if len(cells) == 1024:
                affine_quadratic(grid, np.asarray(cells), np.asarray(ids), locations, valid, values, retry=True)
                cells.clear()
                ids.clear()
                if valid[i]:
                    break
    if cells:
        affine_quadratic(grid, np.asarray(cells), np.asarray(ids), locations, valid, values, retry=True)


def interpolation_grid(sol, column, regions=None):
    grid = sol.bulk_grid().copy()
    grid.point_data["quantity"] = column
    if regions is not None:
        grid = grid.extract_cells(np.flatnonzero(np.isin(grid.cell_data["dom"], regions)))
    grid.cell_data["sample_cell"] = np.arange(grid.n_cells)
    return grid


def interpolate_grid(grid, locations):
    import pyvista as pv

    # The default whole-grid tolerance can select an adjacent cell across a gap.
    tolerance = 64 * np.finfo(float).eps * max(abs(v) for v in grid.bounds)
    samples = pv.PolyData(locations).sample(grid, tolerance=tolerance)
    mask = np.asarray(samples.point_data["vtkValidPointMask"], dtype=bool)
    values = np.asarray(samples.point_data["quantity"])
    indices = np.asarray(samples.point_data["sample_cell"])
    affine_quadratic(grid, indices[mask], np.flatnonzero(mask), locations, mask, values)
    if not mask.all():
        recover_affine_hits(grid, locations, mask, values, tolerance)
    return values, mask & np.isfinite(values).reshape(len(mask), -1).all(axis=1)


def interpolate(sol, record, column, points):
    regions = None if selection(record) == "all domains" else record["regions"]
    return interpolate_grid(interpolation_grid(sol, column, regions), points/sol.scale)


def nodal_method(derived, field):
    if field in beam.SECTION_FIELDS:
        return (beam.SECTION_LAYOUT + ". Positive axial force is tension. The force and moment act on the clamp side. "
                "Section values between archived nodes use linear interpolation.")
    if field == "dynamic_viscosity":
        return "Dynamic viscosity evaluated at the archived nodal temperatures using the Elmer material table."
    if field in thermal.TEMPORAL:
        return (thermal.TEMPORAL[field] + ". Fixed mesh. Quadratic derivative through three adjacent saved "
                "outputs or a secant for two outputs. Check temporal resolution." +
                (" Advection uses the recovered nodal gradient." if field == "material_temperature_rate" else ""))
    if field in thermal.QUANTITIES:
        return ("Temperature gradient recovered at nodes with local Jacobian weighting. " +
                ("Points towards increasing temperature." if field == "temperature_gradient" else
                 "Positive along warming flow. This term excludes conduction and external sources."))
    if field in plate.QUANTITIES:
        return ("Isotropic Smitc bending from nodal rotation gradients. Tensor curvature sym(∇θ). "
                "Moment per width M = −∫zσ dz. Top at +h/2. Excludes transverse shear. "
                "Check convergence near clamps and corners.")
    if field in shell.QUANTITIES:
        return ("Flat isotropic shell recovery from archived displacement and director gradients. "
                "Membrane force per width is ∫σ dz. Bending moment per width is −∫zσ dz. "
                "Top is at +h/2. Values describe in-plane stress and resultants.")
    if field == strain.VOLUME_RATIO:
        return ("Signed local volume ratio J = det(I + H), with H recovered from the archived physical "
                "displacement on the reference mesh. Plane strain keeps the thickness stretch at one. "
                "Axisymmetry includes hoop stretch. J ≤ 0 indicates a singular or inverted recovered gradient.")
    if field in strain.QUANTITIES:
        measure = "Infinitesimal" if field == "small_strain" else "Green–Lagrange"
        return (measure+" total strain from the recovered displacement gradient on the reference mesh. "
                "Tensor shear components. Planar principal values use only the in-plane block.")
    if field in electric.QUANTITIES:
        return ("Elmer potential gradient recovered at mesh nodes with local Jacobian weighting. "
                "Interpolate nodal values on the original elements. Check mesh convergence at sharp edges.")
    if field in TRANSPORT:
        return ("Interpolated Elmer nodal flux projection. Signed components use the model axes. "
                "Local values are not conservative boundary reactions.")
    if field in ion_flux.QUANTITIES:
        return "Interpolated molar flux at mesh nodes. Check convergence before estimating a boundary rate."
    if field == "vorticity_theta":
        return FLOW_LAYOUT + ". Local azimuthal curl ∂uᵣ/∂Y − ∂uᵧ/∂r about +Y. Zero on the symmetry axis."
    if field in flow_gradients.PRESSURES:
        return ("Incompressible dynamic pressure ρ|u|²/2 evaluated at nodes with the archived constant density. "
                "Total pressure adds the saved static pressure and retains its reference.")
    if field in flow_gradients.QUANTITIES:
        return FLOW_LAYOUT + ". Invariants evaluated after gradient recovery. Interpolate on original elements."
    if field in SCATTERING:
        return "Plane wave at nodes, exp(+iωt). Scattered pressure is total minus incident. Interpolate nodal values on original elements."
    if field in ACOUSTIC_VECTORS:
        quantity = {"active_intensity": "Re(p v*)/2", "reactive_intensity": "Im(p v*)/2",
                    "acoustic_velocity": "v = i∇p/(ρω)"}[field]
        return f"{quantity} at nodes from recovered pressure gradients, exp(+iωt). Interpolate on original elements."
    if field in HARMONIC_KINEMATICS:
        return (HARMONIC_FORMULA[field] + " from archived displacement, exp(+iωt). "
                "Vector peak and RMS are evaluated across a harmonic cycle at each node, then interpolated.")
    if field in solid_motion.QUANTITIES:
        return ("Derivative of archived nodal displacement on the fixed mesh. The local polynomial uses up to "
                "five consecutive outputs and switches to a quadratic near both ends. Two outputs give a velocity secant. "
                "Confirm the result with finer time sampling.")
    if field == harmonic.PHASOR:
        return ("Small-strain elastic stress from archived displacement and isotropic moduli. "
                "Von Mises peak and RMS cover one harmonic cycle at each node. Damping affects displacement. "
                "Stress here excludes the viscous contribution. Check mesh convergence near load and constraint edges.")

    return ("Nodal invariant interpolated on original elements" if derived else
            "Nodal interpolation on original elements")


def series_axis(result, series):
    key, study, unit = ("time_s", "time", "s") if series == "time" else ("frequency_Hz", "freq", "Hz")
    rows = result.get("series", ())
    require(1 < len(rows) <= 64, "analysis-series-unavailable")
    axes = []
    for frame, result_frame in enumerate(rows):
        quantity = result_frame["source"]["quantity"]
        value = quantity.get(key)
        require(quantity["study"] == study and quantity["frame"] == frame and value is not None
                and np.isfinite(value) and (not axes or value > axes[-1]), "analysis-series-axis")
        axes.append(value)
    return axes, unit


def linear_statistics(coordinates, samples):
    """Integrate a linear interpolant, including its exact second moment."""
    x = np.asarray(coordinates, dtype=float)
    values = np.asarray(samples, dtype=float)
    if (len(x) < 2 or not np.isfinite(values).all() or not np.isfinite(x).all()
            or not (np.diff(x) > 0).all()):
        return None
    duration = x[-1] - x[0]
    # Scale before squaring. Centre each segment separately for the variance
    # so small oscillations are retained even on a large DC background.
    scale = float(np.abs(values).max()) or 1.
    y = values / scale
    weights = np.diff(x) / duration
    middle = (y[:-1] + y[1:]) / 2
    spread = np.diff(y)**2 / 12
    average = float(np.dot(weights, middle))
    variance = np.dot(weights, (middle - average)**2 + spread)
    rms = np.sqrt(np.dot(weights, middle**2 + spread))
    stats = dict(integral=float(average * scale * duration), mean=average * scale,
                 rms=float(rms * scale), standard_deviation=float(np.sqrt(variance) * scale))
    if all(np.isfinite(v) for v in stats.values()):
        return stats


def time_statistics(rows):
    times = [row["coordinate"] for row in rows]
    stats = linear_statistics(times, [row["value"] for row in rows])
    if stats:
        return dict(**stats, start_s=times[0], end_s=times[-1], method="Piecewise linear between saved times")


def sampled_path_coverage(samples, key="value"):
    """Measure sampled intervals whose two endpoints both have a value."""
    if len(samples) < 2:
        return None
    distances = np.asarray([row["distance_m"] for row in samples])
    length = float(distances[-1]-distances[0])
    if length <= 0:
        return None
    valid = np.asarray([row[key] is not None for row in samples])
    intervals = valid[:-1] & valid[1:]
    endpoints = np.flatnonzero(np.diff(np.r_[False, intervals, False])).reshape(-1, 2)
    ranges = distances[endpoints]
    covered = float((ranges[:, 1]-ranges[:, 0]).sum())
    return dict(length_m=length, sampled_m=covered, fraction=covered/length,
                ranges_m=ranges.tolist())


def line_statistics(samples, field, key="value"):
    """Statistics of the sampled curve, without inferring topology between samples."""
    if len(samples) < 2 or field in {"sound_level", "scattered_level", *MODES}:
        return None
    stats = linear_statistics([row["distance_m"] for row in samples], [row[key] for row in samples])
    if stats:
        # |linear interpolant| has an extra vertex at each sign change. Split
        # those segments into two triangles instead of joining the magnitudes.
        values = np.asarray([row[key] for row in samples], dtype=float)
        peak = int(np.abs(values).argmax())
        maximum = abs(float(values[peak]))
        scaled = values / (maximum or 1.)
        a, b = abs(scaled[:-1]), abs(scaled[1:])
        crossing = np.signbit(scaled[:-1]) != np.signbit(scaled[1:])
        mean = (a + b) / 2
        mask = crossing & (mean > 0)
        mean[mask] = (a[mask]**2 + b[mask]**2) / (4 * mean[mask])
        length = samples[-1]["distance_m"] - samples[0]["distance_m"]
        weights = np.diff([s["distance_m"] for s in samples]) / length
        return dict(**stats, length_m=length, mean_absolute=float(np.dot(weights, mean)) * maximum,
                    max_absolute=maximum, max_absolute_index=peak, max_absolute_m=samples[peak]["distance_m"],
                    method="Linear between profile samples. Refine spacing to resolve narrow features and gaps.")


def complex_reading(pair):
    """Peak phasor convention Re(U exp(+iωt)). Phase is undefined for zero amplitude."""
    real, imaginary = map(float, pair)
    amplitude = float(np.hypot(real, imaginary))
    require(np.isfinite(amplitude), "field-mismatch")
    return dict(real=real, imaginary=imaginary, amplitude=amplitude, rms=float(amplitude / np.sqrt(2.)),
                phase=float(np.degrees(np.arctan2(imaginary, real))) if amplitude else None)


def point_history(spec, result, blob):
    """Read each frame once for the whole set of physical locations, preserving individual gaps."""
    axes, axis_unit = series_axis(result, spec.history_axis)
    anchor = frame_result(result, spec.source.frame)
    origin = anchor["source"]
    descriptor = next(record for record in anchor["fields"] if record["name"] == spec.source.field)
    keys = ("alias", "unit", "association", "components", "layout", "coordinates", "regions", "component")
    points = [spec.start_m, *(spec.probes_m or [])]
    histories = [[] for _ in points]
    anchor_source = None
    with solution_archive(blob, origin) as sol:
        for frame, (coordinate, entry) in enumerate(zip(axes, result["series"], strict=True)):
            source = entry["source"]
            for key in ("project", "revision", "run", "artifact", "mesh_hash"):
                require(source[key] == origin[key], "field-mismatch")
            require(source["quantity"]["configuration"] == origin["quantity"]["configuration"], "field-mismatch")
            record = next((record for record in entry.get("fields", ()) if record["name"] == spec.source.field), None)
            batch = [dict(frame=frame, coordinate=coordinate, value=None, issue="Field not archived") for _ in points]
            if record:
                require(all(record.get(key) == descriptor.get(key) for key in keys), "field-mismatch")
                actual, array = field_record(sol, record["name"], record["component"], frame=frame, with_array=True)
                require(actual == record, "field-mismatch")
                column = selected_column(record, array, sol.topo.nodes, spec.source)
                if spec.phasor:
                    axis = phasor_components(record["name"]).index(spec.phasor_axis)
                    sampled = array[:, [axis, axis + array.shape[1] // 2]]
                else:
                    sampled = column
                values, valid = interpolate(sol, record, sampled, np.asarray(points))
                evaluated = evaluated_source(source, record, spec.source.name, column, spec.source.derived)
                if frame == spec.source.frame:
                    anchor_source = evaluated
                for index, row in enumerate(batch):
                    row.update(source=evaluated, issue=None if valid[index] else "Outside the field")
                    if valid[index] and spec.phasor:
                        row["complex"] = complex_reading(values[index])
                        row["value"] = row["complex"][spec.phasor]
                        if row["value"] is None:
                            row["issue"] = "Undefined phase at zero amplitude"
                    elif valid[index]:
                        row["value"] = float(values[index])
            for rows, row in zip(histories, batch, strict=True):
                rows.append(row)
    require(anchor_source is not None, "field-mismatch")

    def trace(rows):
        data = dict(samples=rows)
        if spec.history_axis == "time" and all(row["value"] is not None for row in rows):
            if statistics := time_statistics(rows):
                data["time_statistics"] = statistics
        return data

    report = dict(kind="series", source=anchor_source, axis=spec.history_axis, axis_unit=axis_unit,
                  method=nodal_method(spec.source.derived, spec.source.field), xyz_m=points[0], **trace(histories[0]))
    if spec.probes_m:
        report["probes"] = [dict(xyz_m=xyz, **trace(rows)) for xyz, rows in zip(points[1:], histories[1:], strict=True)]
    if spec.phasor:
        recovery = "Nodal v = i∇p/(ρω). " if spec.source.field == "acoustic_velocity" else ""
        if spec.source.field in HARMONIC_KINEMATICS:
            recovery = HARMONIC_FORMULA[spec.source.field] + " from archived displacement. "
        if spec.source.field == harmonic.PHASOR:
            recovery = "Recovered small-strain elastic stress (viscous contribution excluded). "
        report.update(phasor=spec.phasor, phasor_axis=spec.phasor_axis,
                      method=recovery + "Interpolate real and imaginary components before reduction. "
                             "Peak phasors Re(q exp(+iωt)), principal phase in degrees. "
                             "RMS = amplitude / √2.")
    if spec.probes_m and spec.history_axis == "time":
        for probe in report["probes"]:
            difference = []
            for ref, sample in zip(report["samples"], probe["samples"], strict=True):
                value = None
                if sample["value"] is not None and ref["value"] is not None:
                    value = sample["value"] - ref["value"]
                    require(np.isfinite(value), "nonfinite-value")
                difference.append(dict(frame=sample["frame"], coordinate=sample["coordinate"], value=value,
                                       issue=sample["issue"] or ref["issue"]))
            probe["difference"] = trace(difference)
    return report


def exterior_pressure(op, frame, targets):
    if not op.incident:
        return op.pressure(frame, targets)
    from .scattering import scattered_pressure
    return scattered_pressure(op, frame, targets)


def exterior_profile(sol, frame, model, observer, points):
    """Evaluate a sealed radiation surface, checking the original complex receiver."""
    from studio.core.acoustics import efc_operators
    op = efc_operators(model, sol).get(observer["tag"])
    require(op and sol.sdim == 3 and len(op.bc) == len(op.bnds) and
            all(condition[0] == "swr" for condition in op.bc.values()), "exterior-source-required")
    center = np.asarray(next(iter(op.bc.values()))[1])
    radius = np.max(np.linalg.norm(sol.topo.nodes * sol.scale - center, axis=1))
    require(np.all(np.linalg.norm(points - center, axis=1) > radius * (1 + 1e-6)), "exterior-point-required")
    require(bool(op.incident) == observer.get("scattered", False), "exterior-reference-mismatch")
    pressure = exterior_pressure(op, frame, np.vstack((observer["point_m"], points)))
    require(np.isfinite(pressure).all() and np.isclose(pressure[0], complex(*observer["pressure_Pa"]),
            rtol=1e-8, atol=1e-14), "exterior-reference-mismatch")
    return np.abs(pressure[1:])


def magnetic_elements(sol, record, point, spec):
    """Return native VTU cell samples at a probe, keeping both sides of an interface."""
    import pyvista as pv
    from vtkmodules.vtkCommonCore import reference

    grid = pv.read(sol.frames[record["frame"]].file)
    stem = EM_VECTORS[record["name"]][1]
    keys = (stem+" re e", stem+" im e")
    if "GeometryIds" not in grid.cell_data or any(key not in grid.cell_data for key in keys):
        return []
    ids = grid.cell_data["GeometryIds"]
    if ids.shape != (grid.n_cells,) or any(grid.cell_data[k].shape != (grid.n_cells, 3) for k in keys):
        return []
    xyz = point / sol.scale
    tol = max(grid.length * 1e-10, 1e-14)
    bounds = np.column_stack([xyz-tol, xyz+tol]).ravel()
    elements = []
    for index in sorted(grid.find_cells_within_bounds(bounds)):
        cell = grid.GetCell(index)
        if cell.GetCellDimension() != 2 or ids[index] not in sol.topo.bulk:
            continue
        dist = reference(0.)
        inside = cell.EvaluatePosition(xyz, [0.]*3, reference(0), [0.]*3, dist, [0.]*cell.GetNumberOfPoints())
        if inside != 1 or dist.get() > tol**2:
            continue
        elements.append(dict(cell=int(index), domain=int(ids[index])))
    if elements:
        indices = [item["cell"] for item in elements]
        values = np.column_stack([grid.cell_data[k][indices] for k in keys])
        selected = selected_column(record, values, grid.cell_centers().points[indices] * sol.scale, spec)
        for item, value in zip(elements, selected, strict=True):
            item["value"] = float(value)
    return elements


def arc_points(start, arc, angles):
    theta = np.deg2rad(angles)
    points = np.repeat(np.asarray(start, dtype=float)[None, :], len(angles), axis=0)
    u, v = (XYZ.index(axis) for axis in arc.plane)
    points[:, u] += arc.radius_m * np.cos(theta)
    points[:, v] += arc.radius_m * np.sin(theta)
    if angles[-1] - angles[0] == 360:
        points[-1] = points[0]
    require(np.max(np.abs(points)) <= 1e9, "analysis-arc")
    return points


def directivity_map(spec, result, blob, exterior):
    """Finite-radius angular samples, preserving amplitudes even at pressure nulls."""
    model, receiver = exterior
    settings, arc = spec.directivity, spec.arc
    angles = np.linspace(arc.start_deg, arc.stop_deg, spec.count)
    require(np.all(np.diff(angles) > 0), "analysis-arc")
    points = arc_points(spec.start_m, arc, angles)
    axis = settings.normalization == "axis"
    targets = np.vstack((points, arc_points(spec.start_m, arc, [settings.axis_deg]))) if axis else points
    anchor = frame_result(result, spec.source.frame)["source"]
    frequencies, _ = series_axis(result, "frequency")
    spectra = []
    with solution_archive(blob, anchor) as sol:
        for index, frequency in enumerate(frequencies):
            entry = frame_result(result, index)
            source = entry["source"]
            require(all(source[key] == anchor[key] for key in ("project", "revision", "run", "artifact", "mesh_hash")),
                    "field-mismatch")
            field = next((f for f in entry["fields"] if f["name"] == spec.source.field), None)
            require(field and field["axes"]["frequency_Hz"] == frequency and
                    field_record(sol, field["name"], field["component"], frame=index) == field, "field-mismatch")
            observer = next((r for r in entry.get("exterior", ()) if r["tag"] == receiver["tag"]), None)
            require(observer and observer["point_m"] == receiver["point_m"], "exterior-source-required")
            magnitude = exterior_profile(sol, index, model, observer, targets)
            pressure = magnitude[:spec.count]
            reference = None
            if settings.normalization != "pressure":
                reference = float(magnitude[-1] if axis else pressure.max())
            level = [float(20 * (np.log10(p) - np.log10(reference))) if reference and p else None for p in pressure]
            spectra.append(dict(frequency_Hz=frequency, frame=index, pressure_Pa=pressure.tolist(),
                                reference_Pa=reference, relative_dB=level, checksum=field["hash"]))
    basis = {"axis": f"relative to {settings.axis_deg:g}°", "peak": "relative to the sampled maximum",
             "pressure": "unscaled pressure amplitude in Pa"}[settings.normalization]
    signal = "Scattered pressure. " if receiver.get("scattered") else ""
    method = (f"{signal}Kirchhoff–Helmholtz integral on {receiver['tag']}, exp(+iωt). "
              f"{arc.plane.upper()} arc from +{arc.plane[0]} toward +{arc.plane[1]}, "
              f"centre {list(spec.start_m)} m, radius {arc.radius_m:g} m. Finite distance, {basis} at each frequency.")
    if settings.normalization != "pressure":
        method += " 20 log10(|p| / |p_ref|). Blank at zero amplitude or zero reference."
    return dict(kind="directivity", source=anchor, spectra=spectra, angles_deg=angles.tolist(),
                xyz_m=points.tolist(), settings=settings.model_dump(), method=method)


def polyline_points(start, via, end, count):
    """Keep all vertices and split the longest remaining sample interval."""
    vertices = np.asarray([start, *via, end], dtype=float)
    lengths = np.linalg.norm(np.diff(vertices, axis=0), axis=1)
    require(len(vertices) <= count and np.all(lengths > 0), "analysis-polyline")
    divisions = np.ones(len(lengths), dtype=int)
    for _ in range(count - len(vertices)):
        divisions[np.argmax(lengths / divisions)] += 1
    knots = np.r_[0., np.cumsum(lengths)]
    distance = np.concatenate([np.linspace(a, b, n, endpoint=False)
                               for a, b, n in zip(knots[:-1], knots[1:], divisions)] + [knots[-1:]])
    require(np.all(np.diff(distance) > 0), "analysis-polyline")
    points = np.column_stack([np.interp(distance, knots, row) for row in vertices.T])
    return distance, points, np.r_[0, np.cumsum(divisions)].tolist()


def parametric_points(origin, curve, count):
    """Evaluate dimensionless offsets in a chosen length unit, with no live model dependencies."""
    from studio.core import units
    from .modeling import bounded

    require(curve.minimum < curve.maximum and count >= 3, "analysis-curve")
    parameter = np.linspace(curve.minimum, curve.maximum, count)
    dimension = units.unit_dims("1")
    columns = []
    for axis in "xyz":
        expression = getattr(curve, axis).strip()
        try:
            bounded(expression)
            require(units.free_symbols(expression) <= {"s"}, "analysis-curve-expression", axis=axis)
            dim, _, warnings = units.expr_dims(expression, {"s": dimension})
            require(dim == dimension and not warnings, "analysis-curve-expression", axis=axis)
            with np.errstate(all="raise"):
                values = units.evaluate(expression, {"s": parameter})
                require(np.isrealobj(values), "analysis-curve-expression", axis=axis)
                columns.append(np.broadcast_to(np.asarray(values, dtype=float), parameter.shape))
        except (ArithmeticError, ValueError, TypeError, SyntaxError, RecursionError) as exc:
            raise Error("analysis-curve-expression", axis=axis) from exc
    scale = {"m": 1., "mm": .001, "um": 1e-6}[curve.unit]
    points = np.asarray(origin) + scale*np.column_stack(columns)
    require(np.isfinite(points).all() and np.max(abs(points)) <= 1e9, "analysis-curve")
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    require(np.all(np.diff(distance) > 0), "analysis-curve-spacing")
    return distance, points, parameter


def spatial_samples(cmd, result, blob, *, arc=None, via=None, curve=None, exterior=None, fixed=False):
    """Interpolate a sealed nodal quantity in its original finite elements."""
    start = np.asarray(cmd.start_m, dtype=float)
    if arc:
        angles = np.linspace(arc.start_deg, arc.stop_deg, cmd.count)
        distance = arc.radius_m * np.deg2rad(angles - arc.start_deg)
        points = arc_points(start, arc, angles)
        require(np.all(np.diff(distance) > 0), "analysis-arc")
    elif curve:
        distance, points, parameter = parametric_points(start, curve, cmd.count)
    elif via:
        distance, points, vertices = polyline_points(start, via, cmd.end_m, cmd.count)
    elif cmd.end_m is None:
        points = start[None, :]
        distance = np.zeros(1)
    else:
        delta = np.asarray(cmd.end_m, dtype=float) - start
        length = float(np.linalg.norm(delta))
        require(length > 0, "coincident-profile-endpoints")
        t = np.linspace(0, 1, cmd.count)
        points = start + t[:, None] * delta
        distance = length * t

    with verified_array(cmd, result, blob) as (sol, record, values, source):
        require(not fixed or not sol.moving, "analysis-profile-overlay-source")
        col = selected_column(record, values, sol.topo.nodes, cmd)
        if arc and arc.tangential:
            require(record["name"] == "velocity" and record["components"] == XYZ
                    and not sol.meta.get("axi") and (sol.sdim == 3 or arc.plane == "xy"),
                    "analysis-tangential-source")
            u, v = (XYZ.index(axis) for axis in arc.plane)
            components, valid = interpolate(sol, record, values[:, [u, v]], points)
            theta = np.deg2rad(angles)
            numeric = -np.sin(theta)*components[:, 0] + np.cos(theta)*components[:, 1]
            valid &= np.isfinite(numeric)
        elif exterior:
            numeric = exterior_profile(sol, cmd.frame, *exterior, points)
            valid = np.ones(len(points), dtype=bool)
        else:
            numeric, valid = interpolate(sol, record, col, points)
        rows = [dict(distance_m=float(d), xyz_m=p.tolist(), value=float(v) if ok else None)
                for d, p, v, ok in zip(distance, points, numeric, valid, strict=True)]
        profile = dict(source=evaluated_source(source, record, cmd.name, col, cmd.derived), samples=rows,
                       descriptor=record, method=nodal_method(cmd.derived, record["name"]), coordinates="Radius X and axial Y in metres" if sol.meta.get("axi") else "Cartesian metres")
        if len(points) == 1 and valid[0] and cmd.field in EM_VECTORS:
            elements = magnetic_elements(sol, record, start, cmd)
            if elements:
                profile["elements"] = elements
                profile["method"] += ". Element values are from each containing VTU cell before nodal averaging."
        if exterior:
            tag = exterior[1]["tag"]
            signal = "Scattered" if exterior[1].get("scattered") else "Exterior"
            profile["method"] = (f"{signal} pressure magnitude at {record['axes']['frequency_Hz']:g} Hz. "
                                 f"Kirchhoff–Helmholtz integral on {tag}, exp(+iωt), finite distance")
            quantity = "scattered_pressure_amplitude" if exterior[1].get("scattered") else "exterior_pressure_amplitude"
            profile["source"]["quantity"].update(field=quantity, selection=tag)
            profile["source"]["field_hash"] = digest(numeric.astype("<f8").tobytes())
        if arc:
            for row, angle in zip(rows, angles, strict=True):
                row["angle_deg"] = float(angle)
            profile["arc"] = arc.model_dump(exclude_none=True)
            if arc.tangential:
                profile["method"] += (". Velocity projected onto the tangent in the direction of increasing angle. "
                                      "The integral uses linear interpolation between samples. "
                                      "Increase angular resolution near walls and gaps.")
            profile["method"] += (f". {arc.plane.upper()} arc, centre {start.tolist()} m, radius {arc.radius_m} m. "
                                  f"Angle from +{arc.plane[0]} toward +{arc.plane[1]}. Distance along arc.")
        if curve:
            for row, s in zip(rows, parameter, strict=True):
                row["parameter"] = float(s)
            profile["curve"] = curve.model_dump()
            profile["method"] += (f". Offsets ({curve.x}, {curve.y}, {curve.z}) {curve.unit} from {start.tolist()} m. "
                                  "Uniform parameter steps. Distances and statistics follow sample chords. "
                                  "Refine to resolve curvature and gaps.")
        if via:
            profile["vertices"] = vertices
            profile["method"] += (f". Polyline with {len(via)+1} segments. Distances follow the path. "
                                  "Every vertex is included. Gaps are detected only at sample locations.")
        if coverage := sampled_path_coverage(rows):
            profile["sampled_coverage"] = coverage
        if stats := line_statistics(rows, cmd.field):
            profile["line_statistics"] = stats
        return profile


def shape_field(frame):
    """The displacement source is independent of the scalar used for coloring."""
    if frame.get("beam_translation_negligible") or frame.get("shell_translation_negligible"):
        return None
    for item in frame.get("fields", ()):
        if ((item["dimension"] in (2, 3) and item["name"] in ("displacement", "mode_shape", "displacement_phasor"))
                or (item["dimension"] == 2 and item["name"] in ("deflection", "plate_mode", "shell_displacement",
                                                               "shell_mode", "shell_displacement_phasor"))
                or (item["dimension"] == 1 and item["name"] in ("beam_displacement", "beam_mode", "beam_displacement_phasor"))):
            return item


def deformed_surface(cmd, result, blob, xyz, scale, phase_deg):
    """Project only display coordinates, using the sealed vector on the same mesh."""
    with verified_array(cmd, result, blob) as (sol, record, values, _):
        plate = record["name"] in ("deflection", "plate_mode")
        shell = record["name"] in ("shell_displacement", "shell_mode", "shell_displacement_phasor")
        section = sol.sdim == 2 and not plate and not shell
        beam = record["name"] in ("beam_displacement", "beam_mode", "beam_displacement_phasor")
        require(not sol.moving and sol.sdim == (1 if beam else 2 if plate or section or shell else 3) and len(xyz) == len(values),
                "deformation-unavailable")
        if plate:
            require(phase_deg == 0 and values.ndim == 1, "deformation-unavailable")
            values = np.column_stack((np.zeros((len(values), 2)), values))
        elif record["name"] in ("displacement_phasor", "beam_displacement_phasor", "shell_displacement_phasor"):
            # Re(U exp(i omega t)); the selected phase is a visualization parameter.
            phase = np.deg2rad(phase_deg)
            values = values[:, :3] * np.cos(phase) - values[:, 3:] * np.sin(phase)
        else:
            require(phase_deg == 0 and record["name"] in ("displacement", "mode_shape", "beam_displacement", "beam_mode", "shell_displacement", "shell_mode"),
                    "deformation-unavailable")
        require(np.array_equal(xyz, sol.topo.nodes * sol.scale), "mesh-mismatch")
        if section:
            require(np.all(values[:, 2] == 0), "deformation-unavailable")
        peak = float(np.hypot.reduce(values, axis=1).max())
        extent = float(np.ptp(xyz, axis=0).max())
        factor = (0.1 * extent / peak if peak else 0.) if scale == "auto" else scale
        require(np.isfinite(factor), "invalid-deformation")
        if section and sol.meta.get("axi") and scale == "auto":
            inward = (values[:, 0] < 0) & (xyz[:, 0] > 0)
            if np.any(inward):
                factor = min(factor, .95 * float(np.min(-xyz[inward, 0] / values[inward, 0])))
        points = xyz + factor * values
        if section and sol.meta.get("axi"):
            require(points[:, 0].min() >= -32*np.spacing(np.abs(xyz).max()), "negative-radius")
        require(np.isfinite(points).all(), "invalid-deformation")
        return points, factor


def sample_distribution(column, bins, threshold):
    """Equal-weight empirical distribution. No spatial quadrature or time averaging."""
    values = np.asarray(column, dtype=np.float64)
    require(values.ndim == 1 and len(values) and np.isfinite(values).all(), "field-mismatch")
    ordered = np.sort(values)
    lo, hi = float(ordered[0]), float(ordered[-1])
    total = len(values)
    scale = max(abs(lo), abs(hi)) or 1.
    scaled = values / scale
    mean = float(np.clip(scaled.mean(), -1., 1.) * scale)
    rms = float(min(1., np.sqrt(np.mean(scaled**2))) * scale)
    # Subtract the minimum before taking moments when the spread is small
    # compared with the offset. Opposite signs can overflow that subtraction.
    if lo >= 0 or hi <= 0:
        delta = values - lo
        span = hi - lo
        deviation = float(np.std(delta / span) * span) if span else 0.
        mean = lo + float(np.mean(delta / span) * span) if span else lo
    else:
        deviation = float(min(1., np.std(scaled)) * scale)
    # Endpoints are included exactly. Collapse unrepresentable repeated edges.
    fractions = np.arange(1, bins, dtype=float) / bins
    inside = lo + (hi - lo) * fractions if np.isfinite(hi - lo) else lo * (1 - fractions) + hi * fractions
    edges = np.unique(np.r_[lo, inside[(inside > lo) & (inside < hi)], hi])
    if len(edges) == 1:
        edges = np.array([lo, hi])
    splits = np.searchsorted(ordered, edges[1:-1], side="left")
    counts = np.diff(np.r_[0, splits, total])
    report = dict(count=total, minimum=lo, maximum=hi, mean=mean, rms=rms, deviation=deviation,
                  edges=edges.tolist(), counts=counts.tolist(),
                  quantiles=[float(ordered[(p * total + 99) // 100 - 1]) for p in (5, 50, 95)])
    if threshold is not None:
        below, through = (int(ordered.searchsorted(threshold, side=side)) for side in ("left", "right"))
        report.update(threshold=threshold, below=below, equal=through-below, above=total-through)
    return report


def distribution(spec, project, result, blob):
    address = PlotAddress(version=1, project=project, **spec.source.model_dump())
    with verified_array(address, result, blob) as (sol, record, array, source):
        column = selected_column(record, array, sol.topo.nodes, spec.source)
        if spec.weight == "spatial":
            from . import spatial_distribution

            require(sol.sdim in (2, 3) and fixed_snapshot(source),
                    "spatial-distribution-unavailable")
            allowed = set(record["regions"]) if selection(record) != "all domains" else set(sol.topo.bulk)
            domains = sorted(spec.domains or allowed)
            require(bool(domains) and len(set(domains)) == len(domains) and set(domains) <= allowed,
                    "spatial-distribution-domains")
            revolved = bool(sol.meta.get("axi"))
            report = spatial_distribution.report(sol.topo, column, domains, spec.bins, spec.threshold, revolved=revolved)
            method = ("Full-revolution volume weighting with 2πr on meridional triangles. " if revolved else
                      "Area weighting on planar triangles or volume weighting on tetrahedra. ")
            method += ("Thresholds and quantiles integrate the piecewise-linear nodal field. "
                       "Quadratic elements are divided at their midside nodes.")
        else:
            require(spec.domains is None, "spatial-distribution-domains")
            indices = field_nodes(sol, record)
            report = sample_distribution(column if indices is None else column[indices], spec.bins, spec.threshold)
            method = "Equal node weights, population standard deviation and nearest-rank percentiles."
        method += " Intervals include the lower limit and exclude the upper limit except in the last bin."
        if record["unit"] == "dB":
            report["rms"] = None
            method += " Statistics of decibel values only. The mean is not an energy average."
        if record.get("layout", "").startswith("OpenFOAM"):
            method += " Values reconstructed at nodes from finite-volume cells."
        return dict(kind="distribution", method=method, **report,
                    source=evaluated_source(source, record, spec.source.name, column, spec.source.derived))


def integration_geometry(sol, scope, xyz):
    """Describe the exact archived entity numbers in the current solution frame."""
    # Bound the cost of decorating the statistics response. Large selections
    # still work by number, even when a drawing would exceed the payload budget.
    if len(scope["domain"]) + len(scope["boundary"]) > 1024:
        return
    bounds = {"domain": {}, "boundary": {}}
    for level, groups in (("domain", sol.topo.bulk), ("boundary", sol.topo.bnd)):
        for entity in scope[level]:
            blocks = groups.get(entity, ())
            extrema = []
            for _, conn in blocks:
                if conn.size:
                    nodes = xyz[conn.ravel()]
                    extrema.extend((nodes.min(axis=0), nodes.max(axis=0)))
            if extrema:
                bounds[level][str(entity)] = [np.min(extrema, axis=0).tolist(), np.max(extrema, axis=0).tolist()]
    scope["bounds_m"] = bounds
    if sol.sdim != 2 or not scope["boundary"]:
        return
    paths = {}
    remaining = 4096
    for entity in scope["boundary"]:
        lines = []
        for kind, conn in sol.topo.bnd[entity]:
            # Gmsh line and quadratic line. Preserve the midpoint in local order.
            if kind not in (1, 8) or len(conn) > remaining:
                return
            remaining -= len(conn)
            order = [0, 1] if kind == 1 else [0, 2, 1]
            lines.extend(xyz[conn[:, order], :2].reshape(len(conn), 2 * len(order)).tolist())
        paths[str(entity)] = lines
    scope["edges_m"] = paths


def boundary_map(sol, scope, xyz):
    """Bounded display tessellation. The integral always uses the native cells."""
    if not scope or scope["dimension"] != 3 or not scope["boundary"]:
        return
    triangles, ids = [], []
    remaining = 24000
    splits = {2: [[0, 1, 2]], 9: [[0, 3, 5], [3, 1, 4], [4, 2, 5], [3, 4, 5]]}
    for entity in scope["boundary"]:
        for kind, cells in sol.topo.bnd[entity]:
            if kind not in splits or len(cells)*len(splits[kind]) > remaining:
                return
            faces = cells[:, splits[kind]].reshape(-1, 3)
            remaining -= len(faces)
            triangles.append(faces)
            ids.extend([entity]*len(faces))
    if not ids:
        return
    nodes, local = np.unique(np.vstack(triangles).ravel(), return_inverse=True)
    if len(nodes) > 16000:
        return
    return dict(points=xyz[nodes].tolist(), faces=np.column_stack((ids, local.reshape(-1, 3))).tolist())


def integration_scope(sol, record, xyz=None):
    # Restrict this operator to the displayed, dimensional finite-element
    # nodal field. Native CFD cell measures use the cell evaluation route.
    if (record["name"] in {"sound_level", "scattered_level", *MODES, *beam.SECTION_FIELDS}
            or record.get("layout", "").startswith("OpenFOAM")):
        return None
    restricted = selection(record) != "all domains"
    domains = record["regions"] if restricted else sol.topo.bulk
    boundaries = [] if restricted else sorted(int(n) for n in sol.topo.bnd if n > 0)
    if is_fluid_field(record) or record["layout"].startswith(ELECTRODE_CURRENT_LAYOUT):
        mask = sol._node_mask("domain", domains)
        boundaries = [int(i) for i, groups in sorted(sol.topo.bnd.items())
                      if i > 0 and all(mask[cells].all() for _, cells in groups)]
    scope = dict(domain=sorted(int(n) for n in domains if n > 0), boundary=boundaries,
                 axisymmetric=bool(sol.sdim == 2 and sol.meta.get("axi")), dimension=sol.sdim)
    if record["name"] == "flux_density" and getattr(sol, "magnetic_air", ()):
        scope["magnetic_domains"] = sorted(n for n in scope["domain"] if n not in sol.magnetic_air)
    if (record["name"] == "stress" and sol.sdim == 3 and len(domains) > 1 and
            sol.kind == "study.stationary" and not sol.moving and getattr(sol, "small_strain_solver", False)):
        scope["stress_domains"] = scope["domain"]
    if not sol.moving and len(sol.frames) > 1 and sol.kind in ("study.time", "study.freq"):
        scope["history_axis"] = "time" if sol.kind == "study.time" else "frequency"
    if xyz is not None:
        integration_geometry(sol, scope, xyz)
    return scope


def integration_symbols(records):
    """Map dimensional native scalars and vector components to stable formula names."""
    symbols = {}
    for field in records:
        if (field["association"] != "point" or field["unit"] in ("dB", "a.u.")
                or field.get("layout", "").startswith("OpenFOAM")):
            continue
        components = field["components"]
        if not components:
            symbols[field["name"]] = (field, None)
            continue
        for index, label in enumerate(components):
            component = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
            symbols[field["name"] + "_" + component] = (field, index)
    return symbols


def expression_column(expression, sol, entry, frame, spec, ids, used, xyz, record, primary, arrays=None):
    """Transform the selected nodes, keeping each verified input and its native hash."""
    values = {"value": primary[used], **{key: xyz[used, i] for i, key in enumerate("xyz")}}
    value_units = dict.fromkeys("xyz", "m")
    value_units["value"] = record["unit"]
    symbols = integration_symbols(entry["fields"])
    sources = {}
    if arrays is None:
        arrays = {}
    try:
        mentioned = units.free_symbols(expression)
        dependencies = sorted(mentioned - values.keys())
        require(len(dependencies) <= 8, "integration-expression", reason="Use at most eight additional quantities.")
        if "value" in mentioned:
            sources["value"] = record["hash"]
        for name in dependencies:
            require(name in symbols, "integration-expression", reason=f"Unknown archived quantity {name}.")
            field, index = symbols[name]
            scope = integration_scope(sol, field)
            require(scope and set(ids) <= set(scope[spec.level]), "integration-expression",
                    reason=f"{name} is unavailable across the selected entities.")
            field_name = field["name"]
            if field_name not in arrays:
                found, array = field_record(sol, field_name, field["component"], frame=frame, with_array=True)
                require(found == field, "field-mismatch")
                arrays[field_name] = array[used]
            array = arrays[field_name]
            values[name] = array if index is None else array[:, index]
            value_units[name] = field["unit"]
            sources[name] = field["hash"]
        dims = {key: units.unit_dims(value_units[key]) for key in mentioned}
        dim, _, issues = units.expr_dims(expression, dims, strict_sums=True)
        require(dim is not None and not issues, "integration-expression",
                reason="; ".join(issues) or "The expression has no known unit.")
        with np.errstate(all="ignore"):
            data = np.asarray(units.evaluate(expression, values, float_literals=True))
    except (units.ExprError, ArithmeticError, ValueError, TypeError) as exc:
        raise Error("integration-expression", reason=str(exc)) from exc
    require(data.shape in ((), (len(used),)) and np.isrealobj(data) and np.isfinite(data).all(),
            "integration-expression", reason="The expression must have a finite real value at every selected node.")
    column = np.zeros(len(xyz))
    column[used] = data
    unit = value_units.get(expression.strip()) or units.fmt_dim(dim)
    return column, dict(text=expression, unit=unit, inputs=sources,
                        value_hash=digest(column[used].astype("<f8").tobytes()))


def port_flux(xyz, groups, scalar, velocity, *, support=None):
    """Signed outward flux on a supporting plane of a fixed 3D mesh.

    Integrate the two interpolated fields with the projected Jacobian
    of each triangle, including curved P2 edges in the supporting plane.
    """
    if not groups or any(kind not in (2, 9) or not conn.size for kind, conn in groups):
        return
    # Use the largest facet for stability. Determine the outward direction
    # from the volume rather than assuming any particular face winding.
    best = 0.
    for _, cells in groups:
        p = xyz[cells[:, :3]]
        vectors = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        lengths = np.linalg.norm(vectors, axis=1)
        i = int(lengths.argmax())
        if lengths[i] > best:
            best = lengths[i]
            normal = vectors[i]/best
            origin = p[i, 0]
    if not best:
        return
    heights = (xyz-origin) @ normal
    tol = np.linalg.norm(np.ptp(xyz, axis=0))*1e-10
    selected = np.unique(np.concatenate([conn.ravel() for _, conn in groups]))
    if np.max(np.abs(heights[selected])) > tol:
        return
    if support is not None:
        if not support[selected].all():
            return
        heights = heights[support]
    if heights.min() >= -tol and heights.max() > tol:
        normal *= -1
    elif heights.max() > tol or heights.min() >= -tol:
        return
    axis = int(np.abs(normal).argmax())
    label = (("+" if normal[axis] > 0 else "-")+"XYZ"[axis] if np.linalg.norm(np.delete(normal,axis)) < 1e-12
             else "(" + ", ".join(f"{v:.8g}" for v in normal) + ")")
    total = moment = magnitude = 0.
    reference = float(scalar[selected[0]])
    speed = velocity @ normal
    for kind, cells in groups:
        weights, shape, grad = quadrature.face_rule(kind == 9)
        for start in range(0, len(cells), 4096):
            indices = cells[start:start+4096]
            points = xyz[indices]
            tangents = np.einsum("qnk,cnd->cqkd", grad, points - points[:, :1])
            jac = np.cross(tangents[:, :, 0], tangents[:, :, 1]) @ normal
            if (jac == 0).any() or np.any(np.signbit(jac) != np.signbit(jac[:, :1])):
                return
            rates = (speed[indices] @ shape.T)*weights*np.abs(jac)
            magnitude += np.abs(rates).sum()
            total += rates.sum()
            moment += (rates*((scalar[indices]-reference) @ shape.T)).sum()
    if not np.isfinite([total, moment, magnitude]).all():
        return
    mean = reference + moment/total if abs(total) > 1e-10*magnitude else None
    flux = reference*total + moment
    if not np.isfinite(flux):
        return
    return dict(normal=label, outward_m3_s=float(total), flux=float(flux),
                mixed=float(mean) if mean is not None and np.isfinite(mean) else None,
                bidirectional=bool(magnitude > abs(total)*(1+1e-8)))


def boundary_transport(sol, record, column, spec, result):
    units = {"temperature": "K", "concentration": "mol/m^3"}
    if (units.get(record["name"]) != record["unit"] or spec.source.derived
            or spec.level != "boundary" or not spec.entities or sol.sdim != 3 or sol.moving):
        return
    velocity = next((item for item in frame_result(result, spec.source.frame)["fields"]
                     if item["name"] == "velocity" and item["unit"] == "m/s"
                     and item["layout"] in ("native", FLUID_LAYOUT) and item["components"] == XYZ
                     and item["component"] == record["component"] and item["mesh"] == record["mesh"]
                     and item["native"] == record["native"]), None)
    if velocity is None:
        return
    actual, values = field_record(sol, "velocity", record["component"], frame=spec.source.frame or 0, with_array=True)
    require(velocity == actual, "field-mismatch")
    blocks = [block for entity in sorted(set(spec.entities)) for block in sol.topo.bnd.get(entity, ())]
    support = sol._node_mask("domain", actual["regions"]) if is_fluid_field(actual) else None
    port = port_flux(sol.topo.nodes * sol.scale, blocks, column, values, support=support)
    if port is not None:
        mixed, flux = port.pop("mixed"), port.pop("flux")
        if record["name"] == "concentration":
            return dict(port, velocity_hash=actual["hash"], mixed_mol_m3=mixed, advective_mol_s=flux)
        return dict(port, velocity_hash=actual["hash"], mixed_K=mixed)


def acoustic_flux(sol, record, xyz, faces, revolved):
    if (sol.kind != "study.freq" or sol.moving or bool(sol.meta.get("axi")) != revolved
            or len(sol.topo.bulk) != 1 or record["components"] != XYZ):
        return
    bulk = next(iter(sol.topo.bulk.values()))
    if sol.sdim == 2:
        return ("W" if revolved else "W/m"), lambda vectors: meridian.outward_flux(xyz, bulk, faces, vectors, revolved)
    if sol.sdim == 3:
        weights = quadrature.outward_weights(xyz, bulk, faces)
        if weights is not None:
            return "W", lambda vectors: float(np.einsum("ij,ij->", weights, vectors))


def normal_rate(sol, record, array, ids, revolved):
    if record["layout"].startswith(ELECTRODE_CURRENT_LAYOUT):
        faces = [group for entity in ids for group in sol.topo.bnd[entity]]
        domain, = record["regions"]
        xyz = sol.topo.nodes*sol.scale
        bulk = sol.topo.bulk[domain]
        if sol.sdim == 2:
            if bool(sol.meta.get("axi")) != revolved:
                return
            rate = meridian.outward_flux(xyz, bulk, faces, array, revolved)
            return dict(value=rate, unit="A" if revolved else "A/m") if rate is not None else None
        weights = quadrature.outward_weights(xyz, bulk, faces)
        if weights is not None:
            rate = float(np.sum(weights*array))
            if np.isfinite(rate):
                return dict(value=rate, unit="A")
        return
    if record["name"] in ("active_intensity", "reactive_intensity"):
        terms = acoustic_flux(sol, record, sol.topo.nodes*sol.scale,
                              [group for entity in ids for group in sol.topo.bnd[entity]], revolved)
        if terms:
            unit, evaluate = terms
            rate = evaluate(array)
            if rate is not None and np.isfinite(rate):
                return dict(value=rate, unit=unit)
        return
    units = {"electric_displacement": "C", "conduction_current": "A", "electrolyte_current": "A", "heat_flux": "W", "velocity": "m³/s",
             **dict.fromkeys(ion_flux.QUANTITIES, "mol/s")}
    transient = sol.kind == "study.time" and record["name"] in (*ion_flux.QUANTITIES, "velocity")
    scoped = is_fluid_field(record)
    if (record["name"] not in units or (sol.kind != "study.stationary" and not transient) or sol.moving
            or (len(sol.topo.bulk) != 1 and not scoped) or record["components"] != XYZ):
        return
    xyz = sol.topo.nodes*sol.scale
    edges = [group for entity in ids for group in sol.topo.bnd[entity]]
    unit = units[record["name"]]
    if sol.sdim == 2:
        if sol.meta.get("axi") and not revolved:
            return  # a meridional slice alone does not define a physical rate
        rate = meridian.outward_flux(xyz, next(iter(sol.topo.bulk.values())), edges, array, revolved)
        if not revolved:
            unit = {"m³/s": "m²/s", "mol/s": "mol/(m·s)"}.get(unit, unit+"/m")
    else:
        support = sol._node_mask("domain", record["regions"]) if scoped else None
        port = port_flux(xyz, edges, np.ones(len(array)), array, support=support)
        rate = port["flux"] if port else None
    if rate is not None:
        result = dict(value=rate, unit=unit)
        if record["name"] == "velocity" and getattr(sol, "flow_density", None):
            mass = rate*sol.flow_density
            if np.isfinite(mass):
                result.update(mass=mass, mass_unit="kg/s" if unit == "m³/s" else "kg/(m·s)",
                              density_kg_m3=sol.flow_density)
        return result


def integrate(spec, project, result, blob):
    """Integrate the archived nodal representation on the selected physical mesh."""
    address = PlotAddress(version=1, project=project, **spec.source.model_dump())
    with verified_array(address, result, blob) as (sol, record, array, source):
        scope = integration_scope(sol, record)
        require(scope and (not spec.revolved or scope["axisymmetric"]), "integration-source")
        available = scope[spec.level]
        ids = sorted(spec.entities) if spec.entities else available
        require(ids and set(ids) <= set(available), "integration-selection")
        if spec.stress_domain is not None:
            require(spec.stress_domain in scope.get("stress_domains", ()) and spec.level == "boundary"
                    and spec.entities and not spec.expression and not spec.history_axis and not spec.magnetic_force,
                    "traction-domain-side")
        original = selected_column(record, array, sol.topo.nodes, spec.source)
        if spec.magnetic_force:
            require(spec.revolved and spec.level == "domain" and spec.entities
                    and set(ids) <= set(scope.get("magnetic_domains", ())), "magnetic-force-scope")
            origin = evaluated_source(source, record, spec.source.name, original, spec.source.derived)
            return magnetic_force.axial_force(sol, ids, origin)
        column = original
        mesh = sol.topo.bnd if spec.level == "boundary" else sol.topo.bulk
        groups = [group for entity in ids for group in mesh[entity]]
        xyz = sol.topo.nodes*sol.scale
        if spec.expressions:
            require(not spec.history_axis or not sol.moving, "integration-series-source")
            scope_dimension = sol.sdim - int(spec.level == "boundary") + int(spec.revolved)
            measure_unit = {1: "m", 2: "m²", 3: "m³"}.get(scope_dimension)
            require(measure_unit is not None, "integration-unavailable")
            frame = spec.source.frame or 0
            used = np.unique(np.concatenate([cells.ravel() for _, cells in groups]))
            require(used.size, "integration-unavailable")
            weights = quadrature.nodal_weights(xyz, groups, spec.revolved)
            integrate_group = integrated_projection(sol, spec, ids, weights, int(used[0]))
            entry = frame_result(result, spec.source.frame)

            def evaluate_group(entry, frame, record, array, column):
                arrays = {record["name"]: array[used]}
                readings = []
                for text in spec.expressions:
                    data, expression = expression_column(text, sol, entry, frame, spec, ids, used, xyz, record, column, arrays)
                    total, measure = integrate_group(data)
                    require(np.isfinite(total) and np.isfinite(measure) and measure > 0 and np.isfinite(total/measure),
                            "integration-unavailable")
                    unit = expression["unit"]
                    readings.append(dict(expression=expression, integral=total, mean=total/measure,
                                         integral_unit=measure_unit if unit == "1" else f"({unit})·{measure_unit}"))
                return readings, measure

            readings, measure = evaluate_group(entry, frame, record, array, original)
            origin = evaluated_source(source, record, spec.source.name, original, spec.source.derived)
            method = ("Each expression is evaluated at the same selected nodes. "
                      + ("The group uses one set of Gauss quadrature weights in SI geometry." if weights is not None
                         else "VTK integrates the nodal fields in SI geometry."))
            if spec.revolved:
                method += " Includes the full 2πr measure."
            if spec.history_axis:
                return expression_group_history(spec, result, sol, record, original, array, origin,
                                                evaluate_group, readings, method, ids, measure, measure_unit)
            return dict(kind="integral", method=method, level=spec.level, entities=ids,
                        source=origin,
                        measure=measure, measure_unit=measure_unit, **readings[0], expression_results=readings)
        expression = None
        transformed = None
        if spec.expression:
            used = np.unique(np.concatenate([cells.ravel() for _, cells in groups]))
            require(used.size and spec.moment_origin_m is None, "integration-expression")

            def transformed(entry, frame, primary_record, primary_column):
                return expression_column(spec.expression, sol, entry, frame, spec, ids, used, xyz, primary_record, primary_column)

            column, expression = transformed(frame_result(result, spec.source.frame), spec.source.frame or 0, record, original)
        weights = None
        if spec.history_axis:
            require(scope.get("history_axis") == spec.history_axis, "integration-source")
            weights = quadrature.nodal_weights(xyz, groups, spec.revolved)
            node = next((int(cells[0, 0]) for _, cells in groups if len(cells)), None)
            require(node is not None, "integration-unavailable")
            integrate_frame = integrated_projection(sol, spec, ids, weights, node)
            total, size = integrate_frame(column)
            integrated = weights
        else:
            integrated = quadrature.integrate(xyz, groups, column, spec.revolved)
            total, size = integrated if integrated is not None else sol._integral(
                column, spec.level, ids, revolved=spec.revolved)
        require(np.isfinite(total) and np.isfinite(size) and size > 0 and np.isfinite(total / size),
                "integration-unavailable")
        dimension = sol.sdim - int(spec.level == "boundary") + int(spec.revolved)
        measure_unit = {1: "m", 2: "m²", 3: "m³"}[dimension]
        if spec.reduction == "outward":
            power = acoustic_flux(sol, record, xyz, groups, spec.revolved)
            require(power, "acoustic-flux-unavailable")
            power_unit, evaluate = power
            method = ("Outward acoustic power integrates the recovered intensity vector dotted with the native exterior normal. "
                      + ("Positive active power leaves the acoustic domain." if record["name"] == "active_intensity"
                         else "Reactive power is the imaginary component of complex acoustic power."))
            if spec.revolved:
                method += " The selected meridional edges are integrated over the full 2πr revolution."
            elif sol.sdim == 2:
                method += " Values are per metre of out-of-plane depth."
            return integration_history(spec, result, sol, record, original, source, integrate_frame, method, ids,
                                       size, measure_unit, power_unit, outward=evaluate, anchor_array=array)
        unit = expression["unit"] if expression else record["unit"]
        integral_unit = measure_unit if unit == "1" else f"({unit})·{measure_unit}"
        method = ("Gauss quadrature of the archived isoparametric field in SI geometry." if integrated is not None
                  else "VTK integration of the archived nodal field in SI geometry.")
        if expression:
            method = "The expression is evaluated at the selected nodes before spatial integration. " + method
            if spec.revolved:
                method += " Includes the full 2πr measure."
            if spec.history_axis:
                return integration_history(spec, result, sol, record, original, source, integrate_frame, method, ids,
                                           size, measure_unit, unit if spec.reduction == "mean" else integral_unit,
                                           transform=transformed, anchor_expression=expression, anchor_column=column)
            return dict(kind="integral", method=method, level=spec.level, entities=ids, expression=expression,
                        source=evaluated_source(source, record, spec.source.name, original, spec.source.derived),
                        measure=size, measure_unit=measure_unit, integral=total, mean=total/size,
                        integral_unit=integral_unit)
        if spec.source.derived:
            method += " Derived values are evaluated at nodes before integration."
        if record["name"] in ACOUSTIC_VECTORS:
            method += " Recovered from nodal pressure gradients."
            if unit == "W/m^2" and spec.level == "boundary":
                integral_unit = "W/m" if dimension == 1 else "W"
                method += (" The magnitude discards direction." if spec.source.name == "Magnitude" else
                           " Signed component along the selected axis. No projection onto outward normals.")
                if dimension == 1:
                    method += " Per metre of out-of-plane depth."
        if spec.revolved:
            method += (" Includes 2πr at quadrature points." if integrated is not None else " Nodal weights include 2πr.")
            if record["name"] == "velocity" and spec.level == "boundary":
                integral_unit = "m³/s"
                method += " Selected velocity quantity, without projection on the outward normal."
        if len(sol.topo.bulk) > 1:
            method += " Shared nodes retain the archived interface values."
        if spec.level == "domain" and record["name"] == "plate_bending_energy":
            integral_unit = "J"
        if spec.level == "domain" and record["name"] in ("electric_energy", "ohmic_loss", "eddy_loss",
                                                         "heat_advection", JOULE_SOURCE):
            integral_unit = "J" if record["name"] == "electric_energy" else "W"
            if dimension == 2:
                integral_unit += "/m"
        if record["name"] in (*TRANSPORT, "electric_displacement", "conduction_current"):
            method += " Nodal flux projection. Magnitudes discard direction." if spec.source.name == "Magnitude" else (
                " Signed component along the selected axis. No projection onto outward normals.")
            if spec.level == "boundary":
                integral_unit = {"heat_flux": "W", "electric_displacement": "C"}.get(record["name"], "A")
                if dimension == 1:
                    integral_unit += "/m"
                    method += " Per metre of out-of-plane depth."
        if spec.history_axis:
            return integration_history(spec, result, sol, record, column, source, integrate_frame,
                                       method, ids, size, measure_unit, unit if spec.reduction == "mean" else integral_unit)
        normal = normal_rate(sol, record, array, ids, spec.revolved) if spec.level == "boundary" else None
        if normal:
            method += (" The outward rate integrates the full nodal current against the normal leaving the selected phase."
                       if record["layout"].startswith(ELECTRODE_CURRENT_LAYOUT) else
                       " The separate outward rate integrates the complete nodal vector dotted with the exterior normal.")
            if record["name"] == "reactive_intensity":
                method += " Reactive power is the imaginary component of complex acoustic power."
            else:
                method += " Positive leaves the domain. This estimate can differ from a solver reaction."
            if spec.revolved:
                method += " Includes the full 2πr measure."
            elif sol.sdim == 2:
                method += " Rates are per metre of depth."
        load = None
        if spec.level == "boundary" and record["name"] == "stress":
            load = traction.resultant(sol, array, ids, spec.revolved, spec.moment_origin_m, domain=spec.stress_domain)
            if load:
                side = " on the selected side of domain "+str(spec.stress_domain) if spec.stress_domain else " over the exterior"
                method += (" Force integrates σ·n"+side+" using its outward normal. "
                           "Moment integrates (x−origin) × (σ·n). Recovered nodal stress gives an estimate "
                           "that can differ from solver reactions, particularly near constraints.")
                if spec.revolved:
                    method += " Full revolution about Y cancels the radial contributions."
                elif sol.sdim == 2:
                    method += " Per metre of thickness. Multiply both resultants by thickness in metres."
            else:
                method += (" No force estimate. Use a stationary small-strain solid with a single simplex "
                           "domain, exterior boundaries and full revolution for axial symmetry.")
        if spec.stress_domain is not None:
            require(load is not None, "traction-domain-side")
        require(load is not None or spec.moment_origin_m is None, "traction-unavailable")
        port = boundary_transport(sol, record, column, spec, result)
        if port and "advective_mol_s" in port:
            method += (" Signed outward advective molar flow integrates c times normal velocity on planar "
                       "triangular end faces. The signed mean divides by net volume flow. Diffusion and migration are excluded.")
        elif port:
            method += (" Outward flow and signed flux-weighted temperature integrate the native velocity and "
                       "temperature on planar triangular end faces. Equivalent to a mixed temperature "
                       "for one-way flow with constant density and heat capacity.")
        return dict(kind="integral", method=method, level=spec.level, entities=ids,
                    **({"port": port} if port else {}),
                    **({"resultant": load} if load else {}),
                    **({"outward": normal} if normal else {}),
                    source=evaluated_source(source, record, spec.source.name, column, spec.source.derived),
                    measure=size, measure_unit=measure_unit, integral=total, mean=total / size,
                    integral_unit=integral_unit)


def integrated_projection(sol, spec, ids, weights, anchor):
    if weights is None:
        return lambda column: sol._integral(column, spec.level, ids, revolved=spec.revolved)
    nodal, size = weights

    def evaluate(column):
        reference = column[anchor]
        return float(nodal @ (column-reference) + reference*size), size

    return evaluate


def integration_frames(spec, result, sol, anchor, anchor_values, anchor_array, origin, axes):
    identity = ("project", "revision", "run", "artifact", "mesh_hash")
    basis = ("alias", "unit", "association", "components", "layout", "coordinates", "regions", "component")
    for frame, (coordinate, entry) in enumerate(zip(axes, result["series"], strict=True)):
        source = entry["source"]
        require(all(source[k] == origin[k] for k in identity)
                and source["quantity"]["configuration"] == "undeformed", "field-mismatch")
        row = dict(frame=frame, coordinate=coordinate, value=None, issue="Field not archived")
        record = next((f for f in entry["fields"] if f["name"] == anchor["name"]), None)
        array = column = None
        if record is not None:
            require(all(record.get(k) == anchor.get(k) for k in basis), "field-mismatch")
            if frame == spec.source.frame:
                column = anchor_values
                array = anchor_array
            else:
                actual, array = field_record(sol, record["name"], record["component"], frame=frame, with_array=True)
                require(actual == record, "field-mismatch")
                column = selected_column(record, array, sol.topo.nodes, spec.source)
            row["source"] = evaluated_source(source, record, spec.source.name, column, spec.source.derived)
        yield row, entry, record, array, column


def expression_group_history(spec, result, sol, anchor, anchor_values, anchor_array, origin,
                             evaluate_group, anchor_readings, method, ids, measure, measure_unit):
    axes, axis_unit = series_axis(result, spec.history_axis)
    units = [reading["expression"]["unit"] for reading in anchor_readings]
    reduction = spec.reduction
    samples = []
    for row, entry, record, array, column in integration_frames(
            spec, result, sol, anchor, anchor_values, anchor_array, origin, axes):
        if record is not None:
            readings, size = ((anchor_readings, measure) if row["frame"] == spec.source.frame
                              else evaluate_group(entry, row["frame"], record, array, column))
            require([reading["expression"]["unit"] for reading in readings] == units
                    and np.isclose(size, measure, rtol=1e-10, atol=0), "field-mismatch")
            row.update(value=readings[0][reduction], issue=None, expression=readings[0]["expression"],
                       expression_results=readings)
        samples.append(row)
    summaries = [dict(text=reading["expression"]["text"], unit=reading["expression"]["unit"] if reduction == "mean"
                     else reading["integral_unit"]) for reading in anchor_readings]
    return dict(kind="series", source=origin, axis=spec.history_axis, axis_unit=axis_unit,
                integration=dict(level=spec.level, entities=ids, measure=measure, measure_unit=measure_unit,
                                 revolved=spec.revolved, reduction=reduction, unit=summaries[0]["unit"]),
                expression=anchor_readings[0]["expression"], expression_group=summaries,
                method=method + " The selection and its measure remain fixed over the archived outputs.", samples=samples)


def integration_history(spec, result, sol, anchor, anchor_values, origin, integrate_frame,
                        method, ids, measure, measure_unit, unit, *, transform=None, anchor_expression=None, anchor_column=None,
                        outward=None, anchor_array=None):
    axes, axis_unit = series_axis(result, spec.history_axis)
    samples = []
    for row, entry, record, array, column in integration_frames(
            spec, result, sol, anchor, anchor_values, anchor_array, origin, axes):
        if record is not None:
            frame = row["frame"]
            if transform:
                if frame == spec.source.frame:
                    column, expression = anchor_column, anchor_expression
                else:
                    column, expression = transform(entry, frame, record, column)
                require(expression["unit"] == anchor_expression["unit"], "field-mismatch")
                row["expression"] = expression
            if outward:
                value = outward(array)
            else:
                total, size = integrate_frame(column)
                require(np.isfinite(total) and np.isfinite(size) and np.isclose(size, measure, rtol=1e-10, atol=0),
                        "integration-unavailable")
                value = total/size if spec.reduction == "mean" else total
            require(value is not None and np.isfinite(value), "integration-unavailable")
            row.update(value=value, issue=None)
        samples.append(row)
    selected = samples[spec.source.frame]["source"]
    report = dict(kind="series", source=selected, axis=spec.history_axis, axis_unit=axis_unit,
                  integration=dict(level=spec.level, entities=ids, measure=measure, measure_unit=measure_unit,
                                   revolved=spec.revolved, reduction=spec.reduction, unit=unit),
                  method=method, samples=samples)
    if anchor_expression:
        report["expression"] = anchor_expression
    if spec.history_axis == "time" and (stats := time_statistics(samples)):
        report["time_statistics"] = stats
    return report


def diffusion_ports(sol, record, state):
    """Sum signed Dirichlet reactions once per port, including corner nodes."""
    from studio.core.model import selection_entities
    from . import domain, science

    if (sol.physics_kinds != ("tds",) or record["name"] != "concentration" or sol.meta.get("axi") or sol.moving or
            record["study"] != "study.stationary" or selection(record) != "all domains"):
        return
    model = domain.model_at(state)
    component = domain.resolve(model, state["ids"], record["component"])
    physics = component.child("physics.tds")
    if not physics or not physics.enabled or component.tag != sol.meta.get("comp"):
        return
    law = physics.child("tds.tp")
    if not law or law.get("mig") or law.get("usrc") != "user":
        return
    inputs = science.evaluate(model).get(law.tag, {})
    if any(inputs.get(key, {}).get("si") != 0 for key in ("ux", "uy", "uz")[:sol.sdim]):
        return
    loads = sol.arrays(0).get("concentration loads")
    if loads is None or loads.shape != (len(sol.topo.nodes),) or not np.isfinite(loads).all():
        return
    used = np.zeros(len(loads), dtype=bool)
    rows = []
    for node in physics.children:
        if not node.enabled:
            continue
        if node.kind not in {"tds.conc", "tds.init", "tds.tp", "tds.nf", "tds.sym"}:
            return
        if node.kind != "tds.conc" or node.selection is None:
            continue
        ids = sorted(set(selection_entities(node, sol.meta)))
        if not ids or not set(ids) <= sol.topo.bnd.keys():
            return
        indices = np.unique(np.concatenate([cells.ravel() for b in ids for _, cells in sol.topo.bnd[b]]))
        if not len(indices) or used[indices].any():
            return  # Shared nodal reactions cannot be split uniquely between ports.
        used[indices] = True
        outward = -float(loads[indices].sum())
        if not np.isfinite(outward):
            return
        rows.append(dict(boundaries=ids, outward=outward))
    if rows:
        return dict(unit="mol/(m·s)" if sol.sdim == 2 else "mol/s", rows=rows,
                    net=sum(r["outward"] for r in rows))


def samples(cmd, result, blob, *, diffusion_state=None):
    """Return exact node rows from native arrays. Never interpolate across cells."""
    with verified_array(cmd, result, blob) as (sol, record, array, source):
        indices = field_nodes(sol, record)
        if cmd.op == "nodal-statistics":
            xyz = sol.topo.nodes * sol.scale
            statistics = nodal_statistics(record, array, xyz, source, indices)
            extent = xyz if indices is None else xyz[indices]
            scope = integration_scope(sol, record, xyz)
            if scope:
                scope["expression_symbols"] = {name: field["unit"] for name, (field, _) in
                                               integration_symbols(frame_result(result, cmd.frame)["fields"]).items()}
            if cmd.boundary_map and scope:
                scope["surface"] = boundary_map(sol, scope, xyz)
            return dict(version=1, source=cmd.model_dump(), descriptor=record, total=len(array),
                        ports=diffusion_ports(sol, record, diffusion_state) if diffusion_state is not None else None,
                        bounds_m=[extent.min(axis=0).tolist(), extent.max(axis=0).tolist()],
                        quantities=list(statistics), statistics=statistics, integration=scope)
        end = cmd.start + cmd.count
        require(end <= len(array), "sample-range")
        if indices is not None:
            require(np.isin(np.arange(cmd.start, end), indices).all(), "outside-field-domain")
        xyz = sol.topo.nodes[cmd.start:end] * sol.scale
        rows = np.column_stack((xyz, array[cmd.start:end]))
        raw = rows.astype("<f8", copy=False).tobytes()
        return dict(version=1, source=cmd.model_dump(), descriptor=record, total=len(array),
                    columns=["x_m", "y_m", "z_m", *(record["components"] or [cmd.field])],
                    dtype="<f8", shape=list(rows.shape), hash=digest(raw),
                    binary=base64.b64encode(raw).decode("ascii"))
