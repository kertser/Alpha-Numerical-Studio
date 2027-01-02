"""Opt-in scientific authoring on an intact final CAD inventory."""
from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
import math
from itertools import combinations
from pathlib import Path
import re

import numpy as np

from studio.core import acoustics, optical_library, physics, quantity_units

from studio.core import builder, materials, units
from studio.core.contact_joule import resistance_table_name
from studio.core.geometry import (
    MESH_NEUTRAL_SELECTIONS, SHELL_PLANAR_SURFACES, SHELL_TRIANGULAR_SURFACES, cylindrical_shell_boundary_axis,
    shell_surface_kind,
)
from studio.core.meshing import structured_contact_mesh
from studio.core.model import node_type
from studio.core.physics import (
    ACOUSTIC_FREQUENCY_ONLY, ACOUSTIC_INVISCID_BOUNDARIES, cylinder_buckling_issues, maxwell_materials,
    plastic_materials, tds_consumed_by_conversion, tds_conversions,
)

from . import definitions, domain, modeling, formulations
from .contracts import Error, decode, digest, encode, require

MATERIAL = ("k", "rho", "Cp", "sigma")
TEMPERATURE_LAWS = {"k": ("W/(m*K)", "conductivity"), "Cp": ("J/(kg*K)", "heat-capacity"),
                    "sigma": ("S/m", "electrical-conductivity"), "mu": ("Pa*s", "dynamic-viscosity"),
                    "E": ("Pa", "youngs-modulus")}
TIME_TABLE_FIELDS = {
    ("acpr.pressure", "p0"): "Prescribed acoustic pressure",
    ("acpr.nacc", "an"): "Inward acoustic acceleration",
    ("acpr.pulse", "injection_derivative"): "Volume injection rate derivative",
    ("ht.source", "Q0"): "Volumetric heat source",
    ("ht.temperature", "T0"): "Prescribed temperature",
    ("ht.heatflux", "q0"): "Inward heat flux",
    ("ht.heatflux", "h"): "Heat transfer coefficient",
    ("ht.heatflux", "Text"): "External temperature",
    ("ht.radiation", "Tamb"): "Radiative ambient temperature",
    ("ht.radiation", "eps"): "Surface emissivity",
    ("ec.pot", "V0"): "Prescribed electric potential",
    ("ec.ncd", "Jn"): "Inward current density",
    ("tds.conc", "c0"): "Prescribed concentration",
    ("tds.flux", "N0"): "Inward molar flux",
    ("tds.reac", "R0"): "Volumetric molar source",
    ("pde.cfeq", "f"): "Volume source",
    ("pde.dir", "r"): "Prescribed scalar value",
    ("pde.flux", "g"): "Inward diffusive flux",
    ("pde.flux", "q"): "Boundary transfer coefficient",
    ("solid.disp", "ux"): "Prescribed X displacement",
    ("solid.disp", "uy"): "Prescribed Y displacement",
    ("solid.disp", "uz"): "Prescribed Z displacement",
    ("solid.bodyload", "Fx"): "X body force density",
    ("solid.bodyload", "Fy"): "Y body force density",
    ("solid.bodyload", "Fz"): "Z body force density",
    ("solid.bload", "Fx"): "X traction",
    ("solid.bload", "Fy"): "Y traction",
    ("solid.bload", "Fz"): "Z traction",
    ("solid.bload", "Ftx"): "X total force",
    ("solid.bload", "Fty"): "Y total force",
    ("solid.bload", "Ftz"): "Z total force",
    ("solid.bload", "p"): "Pressure",
    **{("beam.tip", prefix+axis.lower()): f"{axis} {label}"
       for prefix, label in (("F", "point force"), ("M", "point moment")) for axis in "XYZ"},
    **{("beam.line_load", "q"+axis.lower()): f"{axis} force per length" for axis in "XYZ"},
    ("shell.pressure", "p"): "Normal pressure",
    **{("shell.edge_load", "q"+axis.lower()): f"{axis} edge force per length" for axis in "XYZ"},
}
# These additional native properties may be captured in the project snapshot.
# They do not extend the active solver route or its required inputs.
ACOUSTIC_MATERIAL_FIELDS = ("c", "sound_damping", "sound_diffusivity")
SUPPLEMENTARY = ("E", "nu", "alpha", "eps", "epsr", "mur", "mu", *ACOUSTIC_MATERIAL_FIELDS)
COUPLINGS = ("mp.ech", "mp.jh", "mp.ih", "mp.te", "mp.nitf")
INDUCTION_INTERFACES = frozenset(("mf", "ht"))
PROPS = {"cd.er": (), "mp.ech": (), "mp.nitf": (), "mp.te": ("Tref",), "spf.inlet": ("U0",), "spf.outlet": ("p0",), "solid.fixed": (), "solid.bload": ("Fx", "Fy", "Fz"),
         "material": MATERIAL[:1] + materials.DIRECTIONAL_CONDUCTIVITY + MATERIAL[1:] + SUPPLEMENTARY,
         "ht.temperature": ("T0",), "ht.heatflux": ("h", "Text"),
         "ec.pot": ("V0",), "ec.ground": (), "ht.init": ("T0",), "ec.init": ("V0",),
         "mesh.size": ("hmax", "hmin", "hcurve", "hgrad"), "local.size": ("hmax",)}
DOMAIN = ("beam.line_load", "beam.segment_section", "shell.pressure", "shell.local_section", "acpr.src", "acpr.pulse", "cd.electrode", "ht.fluid", "cir.vsource", "cir.isource", "mf.ecd", "mf.coil", "plate.load", "cd.source", "tds.reac", "solid.damp", "solid.maxwell", "solid.plastic", "spf.gravity", "spf.vf", "es.scharge", "solid.bodyload", "solid.gravity", "solid.rotframe", "ht.source")
PDE_UNITS = {"c": "m^2/s", "a": "1/s", "f": "1/s", "da": "1", "bx": "m/s", "by": "m/s",
             "bz": "m/s", "g": "m/s", "q": "m/s", "r": "1", "u0": "1"}
REGION_VECTORS = ("position", "edge_u", "edge_v", "edge_w", "direction")
REGION_FIELDS = {f"{vector}_{axis}": (vector, axis) for vector in REGION_VECTORS for axis in "xyz"}
REGION = ("power", *(key for key, (vector, _) in REGION_FIELDS.items() if vector != "direction"))
PROPS.update({"optics.raysrc": ("scale",), "optics.regsrc": REGION, "optics.medium": ("n", "scattering", "g"), "optics.surfsrc": ("power",), "optics.finish": ("R",), "optics.detector": (),
              "beam.section": ("A", "I2", "I3", "J", "kappa", "nx", "ny", "nz"),
              "beam.segment_section": ("A", "I2", "I3", "J", "kappa"), "beam.fixed": (),
              "beam.tip": ("Fx", "Fy", "Fz", "Mx", "My", "Mz"), "beam.line_load": ("qx", "qy", "qz"),
              "shell.section": ("h",), "shell.local_section": ("h",), "shell.pressure": ("p",),
              "shell.symmetry": (), "shell.clamped": (), "shell.simple": (), "shell.diaphragm": (),
              "shell.edge_load": ("qx", "qy", "qz"),
              "cir.vsource": ("V0",), "cir.isource": ("I0",), "cir.resistor": ("R",),
              "mf.ecd": ("Jz",), "mf.coil": ("N", "I", "cross_section"), "mf.pot": ("A0",), "mf.pmc": (),
              "plate.lemm": ("h",), "plate.load": ("q",), "plate.simple": (), "plate.clamped": (),
              "plate.disp": ("w0",), "acpr.start": ("initial_pressure", "initial_pressure_rate"),
              "acpr.src": ("source_real", "source_imag"), "acpr.pulse": ("injection_derivative",),
              "acpr.pressure": ("p0",), "acpr.soft": (), "acpr.nacc": ("an",), "acpr.imp": ("Z", "Zimag"),
              "acpr.pwr": (), "acpr.swr": ("x0", "y0", "z0"), "acpr.efc": ("px", "py", "pz"), "cd.es": ("phis", "Eeq"), "cd.pot": ("phil0",), "cd.init": ("phil0",),
              "cd.ncd": ("in",), "cd.sym": (), "cd.source": ("Ql",),
              "pde.cfeq": ("c", "a", "f", "da", "bx", "by", "bz"), "pde.init": ("u0",),
              "pde.dir": ("r",), "pde.flux": ("g", "q"),
              "tds.tp": ("D", "ux", "uy", "uz"), "tds.init": ("c0",), "tds.conc": ("c0",),
              "tds.esc": ("nu", "nel"), "tds.sym": (), "tds.outflow": (), "tds.reac": ("k", "R0"), "tds.flux": ("N0",),
              "spf.init": ("ux", "uy", "uz", "p0"), "spf.wall": (), "spf.symmetry": (), "spf.open": (),
              "spf.gravity": ("gx", "gy", "gz"), "spf.vf": ("Fx", "Fy", "Fz"),
              "es.infinity": (), "es.pot": ("V0",), "es.ground": (), "es.init": ("V0",), "es.scd": ("rs",),
              "es.scharge": ("rv",), "es.terminal": ("V0",), "ec.ncd": ("Jn",),
              "solid.roller": (), "solid.symmetry": (), "solid.spring": ("k",), "solid.stop": ("gap",),
              "solid.damp": ("alpha", "beta"), "solid.maxwell": ("eta",),
              "solid.plastic": ("yield_stress", "hardening", "end_plastic_strain"),
              "solid.disp": ("ux",), "solid.bodyload": ("Fx", "Fy", "Fz"),
              "solid.gravity": ("gx", "gy", "gz"), "solid.rotframe": ("omega", "x0", "y0"),
              "ht.fluid": ("ux", "uy", "uz"), "ht.source": ("Q0",), "ht.radiation": ("eps", "Tamb"), "ht.enclosure": ("eps",), "ht.symmetry": ()})
# First entries preserve the original assignment command defaults.
KINETIC = PROPS["cd.es"] + ("i0", "aa", "ac", "T")
INCIDENT_DIRECTIONS = {"plane_"+s+axis: sign+axis for s, sign in (("p", "+"), ("n", "-")) for axis in "xyz"}
DETECTOR_DIRECTIONS = ("forward", "backward", "net")
DETECTOR_AXIS = ("axis_x", "axis_y", "axis_z")
VARIANTS = {
    "shell.symmetry": dict.fromkeys("xyz", ()),
    "shell.simple": {"slip": (), "normal": ()},
    "shell.diaphragm": {"free": (), "fixed": ()},
    "optics.medium": {"background": PROPS["optics.medium"],
                      "domain_override": ("n", "absorption", "scattering", "g")},
    "acpr.swr": {"radiating": PROPS["acpr.swr"],
                 **{key: (*PROPS["acpr.swr"], "p0") for key in INCIDENT_DIRECTIONS}},
    "optics.regsrc": {"isotropic": REGION, "collimated": ("power", *REGION_FIELDS),
                      "Lambertian": ("power", *REGION_FIELDS)},
    "optics.surfsrc": {"normal": ("power",), "exitance": ("exitance",),
                       "Lambertian": ("power", "cone_deg"), "isotropic": ("power", "cone_deg")},
    "optics.detector": {"escaped": (), "incident": (), "entered": (),
                        **dict.fromkeys(DETECTOR_DIRECTIONS, DETECTOR_AXIS)},
    "optics.finish": {"mirror": ("R",), "diffuse": ("R",), "absorber": (),
                      "coating": ("specular", "diffuse", "absorption"),
                      "absolute": ("specular", "diffuse", "absorption", "transmission")},
    "mf.coil": {"stranded": PROPS["mf.coil"], "massive": ("cross_section",)},
    "plate.disp": {axes: tuple(c+"0" for c in axes.split("_"))
                   for axes in ("w", "thx", "thy", "w_thx", "w_thy", "thx_thy", "w_thx_thy")},
    "cd.es": {"primary": PROPS["cd.es"], "linear": KINETIC, "bv": KINETIC,
              "lim": KINETIC + ("ilim",), "tafel_a": PROPS["cd.es"] + ("i0", "Aa"),
              "tafel_c": PROPS["cd.es"] + ("i0", "Ac")},
    "mp.ech": {"activation": (), "electrolyte": (), "stack": ()},
    "mp.nitf": {"forced": (), "conjugate": (), "boussinesq": ("Tref",)},
    "tds.tp": {"supg": PROPS["tds.tp"], "galerkin": PROPS["tds.tp"],
               "flow_supg": ("D",), "flow_galerkin": ("D",), "migration": ("D", "z", "Tm")},
    "tds.esc": {"faraday": PROPS["tds.esc"], "nernst": ("nel", "cb")},
    "tds.reac": {"general": PROPS["tds.reac"], "conversion": ("k",)},
    "pde.cfeq": {"background": PROPS["pde.cfeq"], "domain_override": PROPS["pde.cfeq"]},
    "tds.flux": {"general": ("N0",), "mt": ("kc", "cb")},
    "spf.inlet": {"normal": ("U0",), "field": ("ux", "uy", "uz"), "pressure": ("p0",),
                  "mass_rate": ("mass_rate",), "volume_rate": ("volume_rate",)},
    "spf.outlet": {"traction": ("p0",), "normal": ("p0",)},
    "spf.wall": {"noslip": (), "slip": (), "rough": ("Ks", "Cs")},
    "solid.bload": {"force": PROPS["solid.bload"], "total": ("Ftx", "Fty", "Ftz"), "pressure": ("p",)},
    "ht.heatflux": {"convective": PROPS["ht.heatflux"], "general": ("q0",)},
    "solid.disp": {axes: tuple("u"+axis for axis in axes) for axes in ("x","y","z","xy","xz","yz","xyz")},
}


VARIANTS["cd.er"] = {key: VARIANTS["cd.es"][key][1:] for key in ("tafel_a", "tafel_c", "bv", "linear", "lim")}
for prefix, target in (("current_", "Iset"), ("avg_", "iavg")):
    VARIANTS["cd.es"].update({prefix+key: (target, *VARIANTS["cd.es"][key])
                              for key in ("primary", "linear", "bv", "lim", "tafel_a", "tafel_c")})


PROPS.update({"cd.electrode": (), "cd.epot": ("phis0",), "cd.egnd": (), "cd.encd": ("in_s",),
              "cd.ies": KINETIC[1:]})
VARIANTS["cd.ies"] = {key: KINETIC[1:] + (("Rfilm",) if key.startswith("film_") else ())
                      for key in ("linear", "bv", "film_linear", "film_bv")}

MOTION_FIELDS = ("M", "nel", "rhom", "eff")
VARIANTS["cd.es"].update(moving_primary=(*PROPS["cd.es"], *MOTION_FIELDS),
                         moving_avg_primary=("iavg", *PROPS["cd.es"], *MOTION_FIELDS),
                         moving_avg_bv=("iavg", *KINETIC, *MOTION_FIELDS),
                         moving_pulse_primary=("iavg", "pulse_end", "i_after", *PROPS["cd.es"], *MOTION_FIELDS))
VARIANTS["cd.es"]["bv_conc"] = (*KINETIC, "CO", "CR")
VARIANTS["cd.es"]["expr"] = (*PROPS["cd.es"], "iexpr")
VARIANTS["cd.es"].update({"film_"+key: (*VARIANTS["cd.es"][key], "Rfilm") for key in ("primary", "linear", "bv")})


PROPS["mesh.mapped"] = ()
PROPS["mesh.distribution"] = ("n", "ratio")
VARIANTS["mesh.distribution"] = dict.fromkeys(("geometric", "reverse_geometric"), PROPS["mesh.distribution"])
PROPS["mesh.bl"] = ("n", "stretch", "adjust")
VARIANTS["mesh.bl"] = dict(auto=PROPS["mesh.bl"], manual=("n", "stretch", "h1"))
PROPS["dg.pnmv"] = ("vn",)
VARIANTS["dg.pnmv"] = dict(normal_speed=("vn",), flux_speed=("Vm",), mean_speed=())


def variant_of(node):
    if node.kind == "shell.symmetry":
        return node.get("axis")
    if node.kind == "acpr.swr":
        if node.get("incident", "none") != "plane":
            return "radiating"
        return next(key for key, direction in INCIDENT_DIRECTIONS.items() if direction == node.get("dir"))
    if node.kind == "mesh.distribution":
        return "reverse_geometric" if node.get("reverse") else "geometric"
    if node.kind == "mesh.bl":
        return node.get("first", "auto")
    if node.kind == "dg.pnmv":
        return node.meta["speed_law"]
    if node.kind == "optics.medium":
        return "domain_override" if node.meta.get("assignment") else "background"
    if node.kind == "optics.regsrc":
        return node.get("angular")
    if node.kind == "optics.surfsrc":
        return "exitance" if node.get("power_kind") == "exitance" else node.get("angular", "normal")
    if node.kind == "pde.cfeq":
        return node.get("scope", "background")
    if node.kind == "optics.finish":
        return node.get("finish")
    if node.kind == "optics.detector":
        return node.get("measurement")
    if node.kind == "cd.ies":
        return ("film_" if node.get("film_on") else "") + node.get("kin")
    if node.kind == "cd.er":
        return node.get("kin", "tafel_a")
    if node.kind == "cd.es":
        if node.get("moving"):
            if node.meta.get("pulse"):
                return "moving_pulse_primary"
            return "moving_avg_"+node.get("kin") if node.get("control") == "avg_current" else "moving_primary"
        if node.get("film_on"):
            return "film_"+node.get("kin")
        return {"current": "current_", "avg_current": "avg_"}.get(node.get("control"), "") + node.get("kin", "bv")
    if node.kind == "mp.ech":
        if node.get("solid_heat"):
            return "stack"
        return "activation" if node.get("bnd_heat", True) else "electrolyte"
    if node.kind == "mp.nitf":
        if node.meta.get("conjugate"):
            return "conjugate"
        return "boussinesq" if node.get("buoy") else "forced"
    if node.kind == "tds.tp":
        if node.get("mig"):
            return "migration"
        scheme = "supg" if node.parent.get("stab", False) and not tds_consumed_by_conversion(node.parent) else "galerkin"
        return ("flow_" if node.get("usrc") == "spf" else "") + scheme
    if node.kind == "spf.inlet" and node.get("type", "velocity") == "velocity":
        return node.get("spec", "normal")
    if node.kind == "spf.outlet":
        return "normal" if node.get("normal") else "traction"
    if node.kind == "spf.wall":
        return node.get("cond", "noslip")
    if node.kind == "solid.disp":
        return "".join(axis for axis in "xyz" if node.get("on"+axis))
    if node.kind in VARIANTS:
        return node.get("type")


INITIAL = ("acpr.start", "cd.init", "pde.init", "tds.init", "spf.init", "ht.init", "ec.init", "es.init")
BOUNDARY = ("cd.ies", "cd.epot", "cd.egnd", "cd.encd", "dg.pnmv", "optics.finish", "optics.surfsrc", "optics.detector", "mf.pot", "mf.pmc", "plate.clamped", "plate.simple", "plate.disp", "es.infinity", "acpr.swr", "acpr.efc", "acpr.pressure", "acpr.soft", "acpr.nacc", "acpr.imp", "acpr.pwr", "cd.pot", "cd.ncd", "cd.sym", "cd.es", "pde.dir", "pde.flux", "tds.esc", "tds.conc", "tds.flux", "tds.sym", "tds.outflow", "spf.wall", "spf.open", "spf.symmetry", "es.ground", "es.pot", "es.terminal", "es.scd", "ec.ncd", "solid.roller", "solid.symmetry", "solid.spring", "solid.disp", "ht.radiation", "ht.enclosure", "ht.symmetry",
            "spf.inlet", "spf.outlet", "solid.fixed", "solid.bload", "solid.stop", "beam.fixed", "beam.tip",
            "shell.symmetry", "shell.clamped", "shell.simple", "shell.diaphragm", "shell.edge_load",
            "ht.temperature", "ht.heatflux", "ec.pot", "ec.ground")
# Reviewed constant solid snapshots. A material with three numeric properties can
# also be a fluid or have zero conductivity. Do not infer eligibility from syntax.
SOLIDS = ("Copper", "Aluminum", "Structural steel", "Stainless steel 304", "Titanium beta-21S",
          "Titanium Ti-6Al-4V", "Brass", "Silver", "Gold", "Silicon", "Silica glass", "Concrete")
LIBRARY = {name: materials.LIBRARY[name][1] for name in SOLIDS}
ELECTROLYTES = {**LIBRARY, **{name: values for name, (category, values, _, _) in materials.LIBRARY.items()
                             if category == "Electrolytes"}}
MAGNETIC = {**LIBRARY, **{name: materials.LIBRARY[name][1] for name in ("Air", "Iron (soft magnetic)")}}
FLUIDS = {name: materials.LIBRARY[name][1] for name in ("Water, liquid", "Air", "Glycerol", "Engine oil")}
VERSION = "stationary-solid/1"


def material_presets(interfaces, conjugate=False):
    if not interfaces:
        return {**ELECTROLYTES, **MAGNETIC, **FLUIDS}
    if conjugate:
        return {**LIBRARY, **FLUIDS}
    if "spf" in interfaces or "acpr" in interfaces:
        return FLUIDS
    if "mf" in interfaces:
        return MAGNETIC
    return ELECTROLYTES if "cd" in interfaces else LIBRARY


DISPLAY = {"m": ["m", "mm", "cm", "um"], "K": ["K", "degC", "degF"], "V": ["V", "mV", "kV"],
           **{pressure: [symbol for _, symbol in quantity_units.CHOICES["Pa"]]
              for pressure in ("Pa", "N/m^2")}}
_LITERAL = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)(?:\s*\[(degC|degF|°C|°F)\])?")


def declared(text, unit):
    """Only plain literals inherit the declared field unit. Preserve symbolic input."""
    match = _LITERAL.fullmatch(text.strip())
    if not match or not unit:
        return text
    number, affine = match.groups()
    if affine:
        require(unit == "K", "dimension")
        # The native affine preprocessor otherwise applies minus after conversion.
        return format(units.to_si(float(number), affine), ".17g")+"[K]" if number.startswith("-") else text
    return number+"["+unit+"]"


def display_value(cmd):
    families = [*DISPLAY.values(), *([u for _, u in units] for units in quantity_units.CHOICES.values())]
    require(any(cmd.source_unit in options and cmd.target_unit in options for options in families),
            "dimension")
    try:
        return dict(expression=quantity_units.convert_literal(cmd.expression, cmd.source_unit, cmd.target_unit))
    except (ArithmeticError, ValueError) as exc:
        raise Error("range") from exc


@lru_cache(maxsize=16)
def index_curve(specification, bounds):
    """Sample a published built-in fit for display using the solver evaluator."""
    import numpy as np
    from studio.core.optics import spectral

    wavelength = np.linspace(*bounds, 241)
    index = spectral(decode(specification), wavelength, "Refractive index")
    return np.column_stack((wavelength, index)).tolist()


def catalogue(presets=None):
    presets = LIBRARY if presets is None else presets
    for grade in decode(files("studio.engineering").joinpath("grades.json").read_bytes()):
        source = "FreeCAD Standard · "+grade["author"]+" · "+grade["license"]+" · "+grade["blob"]
        if grade["source"]:
            source += " · Copper Development Association · "+grade["source"]
        yield dict(name=grade["name"], category=grade["category"], grade=grade["grade"],
                   aliases=grade["aliases"], conditions=grade["conditions"], citation=source,
                   note="Unverified SI constants. Check grade, temper and service conditions.",
                   properties={k: f"{v} {materials.MATPROPS[k][2]}" for k, v in grade["properties"].items()},
                   assignable=False)
    categories = {
        "Metals and alloys": (*SOLIDS[:9], "Iron (soft magnetic)"),
        "Polymers": ("Acrylic plastic", "Nylon", "Polyethylene (HDPE)", "PMMA", "Polycarbonate"),
        "Liquids": ("Water, liquid", "Engine oil", "Glycerol"),
        "Glasses and ceramics": ("Fused silica", "N-BK7", "Silica glass", "Sapphire (ordinary ray)"),
        "Semiconductors": ("Silicon",), "Gases": ("Air",), "Composites": ("FR4 (Circuit Board)", "Concrete"),
    }
    families = {name: group for group, names in categories.items() for name in names}
    for name, (category, values, _, note) in materials.LIBRARY.items():
        optics = optical_library.OPTICAL_LIBRARY.get(name, {})
        bounds = optics.get("range_nm")
        curve = index_curve(optics["n"], tuple(bounds)) if bounds else None
        yield dict(name=name, category=families.get(name, category if category == "Electrolytes" else "Other"), note=note,
                   properties={k: f"{v} {materials.MATPROPS[k][2]}" for k, v in values.items()
                               if k in materials.MATPROPS},
                   optical=optics.get("provenance"), dispersion=optics.get("n"), wavelength=bounds, indexCurve=curve,
                   assignable=name in presets)


def turbulent(comp):
    flow = comp.child("physics.spf") if comp else None
    return bool(flow and flow.get("turbulence_model") == "k_epsilon")


def foam_study(model):
    return bool(model.studies() and model.studies()[0].get("backend") == "openfoam")


def enclosure_nodes(comp):
    heat = comp.child("physics.ht") if comp else None
    return [node for node in heat.children if node.enabled and node.kind == "ht.enclosure"
            and node.meta.get("assignment")] if heat else []


def linear_mesh(comp):
    return bool(comp.get("sdim") in ("1D", "2Dsurf") or structured_contact_mesh(comp) or comp.child("physics.plate") or enclosure_nodes(comp)
                or comp.get("sdim") in ("2D", "2Daxi") and comp.child("physics.spf"))


def descriptor(kind, variant=None, *, planar=False, circuit=False, ke=False):
    level = "boundary" if kind in (*BOUNDARY, "mesh.bl") else "domain" if kind in ("material", "local.size", *DOMAIN) else None
    if kind == "mp.nitf" and variant == "conjugate":
        level = "domain"
    if kind in ("optics.medium", "pde.cfeq") and variant == "domain_override":
        level = "domain"
    if kind == "mesh.distribution":
        level = "boundary" if planar else "edge"
    nt = node_type("mesh.size" if kind == "local.size" else kind)
    fields = []
    options = VARIANTS.get(kind, {})
    if kind == "cd.es" and not planar:
        options = {key: keys for key, keys in options.items() if not key.startswith("moving_")}
    if kind == "mf.coil" and not circuit:
        options = {"stranded": options["stranded"]}
    if planar and kind == "solid.disp":
        options = {key: options[key] for key in ("x", "y", "xy")}
    if planar and kind == "solid.bload":
        options = {"force": ("Fx", "Fy"), "pressure": ("p",)}
    if planar and kind == "spf.inlet":
        options = {key: options[key] for key in ("normal", "field", "pressure")}
    require(variant is None or variant in options, "unsupported-variant")
    selected = variant or next(iter(options), None)
    keys = options.get(selected, PROPS[kind])
    if planar and kind == "tds.tp" and selected in ("supg", "galerkin"):
        keys = ("D", "ux", "uy")
    if planar and kind == "pde.cfeq":
        keys = ("c", "a", "f", "da", "bx", "by")
    if planar and kind == "ht.fluid":
        keys = ("ux", "uy")
    if planar and kind == "solid.bodyload":
        keys = ("Fx", "Fy")
    if planar and kind.startswith("spf."):
        keys = tuple(k for k in keys if k not in ("uz", "gz", "Fz"))
        if ke:
            if kind == "spf.init":
                keys += ("k0", "ep0")
            elif kind == "spf.inlet":
                keys += ("turb_I", "turb_L")
                if selected == "pressure":
                    keys += ("Uref",)
            elif kind == "spf.wall" and selected == "noslip":
                keys += ("delta_w",)
    for k in keys:
        if circuit and kind == "mf.coil" and k == "I":
            continue
        if kind == "material":
            label, _, unit = materials.MATPROPS[k][:3]
            default = ""
        elif kind == "optics.regsrc" and k in REGION_FIELDS:
            vector, axis = REGION_FIELDS[k]
            prop = nt.prop(vector)
            label = prop.label.rstrip(":")+" · "+axis
            unit = "1" if vector == "direction" else "m"
            default = prop.default.split()["xyz".index(axis)]+f"[{unit}]"
        elif kind == "optics.detector" and k in DETECTOR_AXIS:
            label, unit, default = f"Reference axis {k[-1].upper()}", "1", "1" if k == "axis_x" else "0"
        elif kind == "mesh.distribution":
            label, unit, default = (("Elements per edge:", "1", "10") if k == "n"
                                    else ("Last / first length:", "1", "1"))
        elif kind == "mesh.bl":
            label, unit, default = {
                "n": ("Number of layers", "1", "8"), "stretch": ("Growth factor", "1", "1.2"),
                "adjust": ("Thickness adjustment", "1", "1"), "h1": ("First layer thickness", "m", "0.2[mm]"),
            }[k]
        elif kind == "dg.pnmv":
            label, unit, default = (("Outward speed:", "m/s", "0[m/s]") if k == "vn" else
                                    ("Molar volume:", "m^3/mol", "7.1e-6[m^3/mol]"))
        elif kind == "tds.esc" and k == "cb":
            label, unit, default = "Reference concentration:", "mol/m^3", "1[mol/m^3]"
        else:
            prop = nt.prop(k)
            label, unit, default = prop.label, prop.unit, prop.default
            if kind == "acpr.swr" and k != "p0":
                label = "Sphere centre, "+k[0]+":"
            if planar and kind == "cd.es" and k == "Iset":
                label = "Current for 1 m depth:"
            if kind == "cd.es" and k == "iexpr":
                label, unit = "Current density i(eta)", "A/m^2"
            if kind == "cd.es" and selected.startswith(("current_", "avg_", "moving_avg_", "moving_pulse_")) and k == "phis":
                label = "Initial electrode potential:"
            if kind.startswith("pde."):
                unit = PDE_UNITS[k]
            if default == "-g_const":
                default = "-9.80665[m/s^2]"
            if unit == "LEN":
                unit = "m"
            if kind.endswith("size"):
                default = dict(hmax="3[mm]", hmin="2[mm]", hcurve="0.2", hgrad="1.5")[k]
            elif default and "[" not in default and unit:
                default += f"[{unit}]"
        fields.append(dict(key=k, label=label, unit=unit, initial=default, units=DISPLAY.get(unit, []),
                           dimension=units.fmt_dim(units.unit_dims(unit))))
    title = {"mesh.size": "Free tetrahedra · quadratic",
             "local.size": "Local size", "ec.init": "Initial potential", "es.init": "Initial potential", "ht.init": "Initial temperature"}
    group = None
    if kind == "dg.pnmv":
        group = "Transport of Diluted Species · moving mesh"
    elif kind in (*BOUNDARY, *INITIAL, *DOMAIN):
        interface = physics.PHYSICS[kind.split(".")[0]].name
        group = interface + (" · boundary conditions" if kind in BOUNDARY else
                             " · domain sources" if kind in DOMAIN else " · initial values")
    if kind.startswith("optics."):
        group = "Ray Optics · medium and surfaces"
    if kind.startswith("cir."):
        group = "Electrical Circuit · series loop"
    if kind == "cd.er":
        group = "Current Distribution · electrode reactions"
    if kind == "acpr.efc":
        group = "Pressure Acoustics · exterior evaluation"
    if kind == "ht.fluid":
        title[kind] = "Fluid · prescribed velocity"
        group = "Heat Transfer · domain equations"
    if kind == "pde.cfeq":
        group = "Coefficient Form PDE · domain equations"
    if kind == "tds.tp":
        group = "Transport of Diluted Species · domain equations"
    if kind == "plate.lemm":
        group = "Plate · material laws"
        title[kind] = "Linear Elastic Material · thickness"
    if kind == "solid.damp":
        title[kind] = "Rayleigh damping"
    if kind in ("solid.damp", "solid.maxwell", "solid.plastic"):
        group = "Solid Mechanics · material laws"
    result = dict(kind=kind, title=title.get(kind, nt.title), level=level, fields=fields, group=group)
    if options and variant is None and (kind != "mf.coil" or circuit):
        if kind == "mesh.distribution":
            labels = dict(geometric="Geometric · native direction", reverse_geometric="Geometric · reversed")
        elif kind == "mesh.bl":
            labels = dict(auto="Automatic first layer", manual="Specified first layer")
        elif kind == "acpr.swr":
            labels = {"radiating": "Outgoing waves only",
                      **{key: "Incident plane wave · "+direction.upper() for key, direction in INCIDENT_DIRECTIONS.items()}}
        elif kind == "dg.pnmv":
            labels = dict(normal_speed="Constant outward speed", flux_speed="Dissolution · −tds.ntflux × Vm",
                          mean_speed="Opposite edge · negative mean dissolution speed")
        elif kind in ("optics.surfsrc", "optics.regsrc"):
            labels = dict(nt.prop("angular").choices, exitance="Normal · radiant exitance")
        elif kind == "optics.medium":
            labels = dict(background="Background medium", domain_override="Selected domains")
        elif kind == "optics.finish":
            labels = dict(nt.prop("finish").choices)
        elif kind == "optics.detector":
            labels = dict(nt.prop("measurement").choices)
        elif kind == "cd.ies":
            labels = {key: dict(physics.CD_ER_KINETICS)[key.removeprefix("film_")] +
                      (" · resistive film" if key.startswith("film_") else "") for key in options}
        elif kind == "cd.er":
            labels = dict(physics.CD_ER_KINETICS)
        elif kind == "cd.es":
            kinetics = dict(physics.CD_KINETICS)
            motion = dict(moving_primary="Deforming electrode · primary", moving_avg_bv="Deforming · average current density · Butler–Volmer",
                          moving_avg_primary="Deforming · average current density · primary",
                          moving_pulse_primary="Deforming · pulsed current density · primary")
            labels = {key: motion[key] if key in motion else ("Total current" if key.startswith("current_") else "Average current density" if key.startswith("avg_") else "Potential") +
                      " · " + kinetics[key.removeprefix("current_").removeprefix("avg_").removeprefix("film_")] +
                      (" · resistive film" if key.startswith("film_") else "") for key in options}
        elif kind == "tds.esc":
            labels = dict(faraday="Faraday flux", nernst="Faraday flux · linearized Nernst feedback")
        elif kind == "mp.ech":
            labels = dict(activation="Electrolyte and electrode activation", electrolyte="Electrolyte only",
                          stack="Electrode, electrolyte and interface activation")
        elif kind == "mp.nitf":
            labels = dict(forced="Computed convection", conjugate="Conjugate heat transfer",
                          boussinesq="Boussinesq buoyancy · gravity " + ("−Y" if planar else "−Z"))
        elif kind == "pde.cfeq":
            labels = dict(nt.prop("scope").choices)
        elif kind == "tds.tp":
            labels = {"supg": "Streamline diffusion · SUPG", "galerkin": "Galerkin · ModelPDE",
                      "flow_supg": "Computed velocity · SUPG", "flow_galerkin": "Computed velocity · Galerkin",
                      "migration": "Nernst–Planck · electrolyte potential"}
        elif kind == "shell.symmetry":
            labels = {axis: "Normal to "+axis.upper() for axis in options}
        elif kind == "plate.disp":
            labels = {key: "Prescribe "+", ".join(key.replace("th", "θ").split("_")) for key in options}
        elif kind == "solid.disp":
            labels = {key: "Prescribe "+", ".join(key) for key in options}
        elif kind == "solid.bload":
            labels = dict(force="Surface traction", total="Total force", pressure="Normal pressure")
        elif kind == "ht.heatflux":
            labels = dict(convective="Convection", general="Inward heat flux")
        elif kind == "spf.outlet":
            labels = {"traction": "Pressure", "normal": "Pressure with normal flow"}
        elif kind == "spf.wall":
            labels = dict(nt.prop("cond").choices)
        else:
            labels = dict(nt.prop("type").choices)
            if kind == "spf.inlet":
                labels.update(nt.prop("spec").choices)
                labels.update(normal="Normal velocity", field="Cartesian velocity")
        choices = []
        for key in options:
            spec = descriptor(kind, key, planar=planar, circuit=circuit, ke=ke)
            choice = dict(key=key, label=labels[key], fields=spec["fields"])
            if kind in ("mp.nitf", "optics.medium", "pde.cfeq"):
                choice["level"] = spec["level"]
            choices.append(choice)
        result.update(variant=selected, variants=choices)
    return result


SOLID_ELECTRODE = ("cd.electrode", "cd.ies", "cd.egnd", "cd.encd", "cd.epot")
PLANAR_ONLY = ("plate", "mf")
PLANAR = ("ec", "es", "cd", "tds", "pde", "ht", "spf", "acpr", "solid", *PLANAR_ONLY)
PLANAR_SOLID = ("solid.rotframe", "solid.fixed", "solid.disp", "solid.bload", "solid.bodyload",
                "solid.symmetry", "solid.roller", "solid.damp", "solid.maxwell", "solid.plastic", "solid.stop")
SPHERICAL = ("acpr.efc", "acpr.swr", "es.infinity")


def planar_feature(kind):
    return kind not in (*SPHERICAL, "ht.enclosure") and (not kind.startswith("solid.") or kind in PLANAR_SOLID)


def has_import(model):
    return any(node.kind == "geom.import" for component in model.components()
               for node in component.child("geometry").walk())


def imported_elmer_study(model, scope):
    component = model.component
    studies = model.studies()
    imports = [node for node in component.child("geometry").walk() if node.kind == "geom.import"]
    if not (component.get("sdim") == "3D" and conforming_domains(scope)
            and all(node.get("file").endswith((".step", ".stp")) for node in imports)
            and len(studies) == 1 and studies[0].get("backend", "elmer") == "elmer"
            and not builder.study_sweep(studies[0])):
        return False
    interfaces = builder.physics_nodes(model)
    steps = builder.study_steps(studies[0])
    if len(steps) != 1:
        return False
    step, = steps
    kinds = {node.kind for node in interfaces}
    if kinds == {"physics.spf", "physics.ht"}:
        coupling = conjugate_heat(component)
        return (step.kind in ("study.stationary", "study.time") and bool(coupling and coupling.enabled)
                and not turbulent(component) and len(scope["entities"]["domain"]) > 1)
    if kinds == {"physics.cd", "physics.ht"}:
        coupling = component.child("multiphysics")
        heating = coupling and coupling.child("mp.ech")
        return (step.kind == "study.stationary" and len(scope["entities"]["domain"]) == 2
                and bool(heating and heating.enabled and heating.get("solid_heat")))
    if kinds in ({"physics.ec", "physics.ht"}, {"physics.solid", "physics.ht"}):
        if component.child("physics.ht").child("ht.fluid"):
            return False
        coupling = component.child("multiphysics")
        if "physics.ec" in kinds:
            joule = coupling and coupling.child("mp.jh")
            return step.kind in ("study.stationary", "study.time") and bool(joule and joule.enabled)
        expansion = coupling and coupling.child("mp.te")
        return (step.kind in ("study.stationary", "study.time") and bool(expansion and expansion.enabled)
                and not component.child("physics.solid").get("nlgeom"))
    if len(interfaces) != 1:
        return False
    physics, = interfaces
    if physics.kind == "physics.ht":
        return step.kind in ("study.stationary", "study.time") and not physics.child("ht.fluid")
    if physics.kind in ("physics.ec", "physics.es"):
        return step.kind == "study.stationary"
    if physics.kind == "physics.acpr":
        return step.kind == "study.freq"
    if physics.kind == "physics.cd":
        return step.kind == "study.stationary" and len(scope["entities"]["domain"]) == 2
    if physics.kind != "physics.solid" or physics.get("nlgeom"):
        return False
    if step.kind == "study.stationary":
        return True
    return step.kind in ("study.time", "study.freq") or (
        step.kind == "study.eigen" and step.get("analysis") == "modal")


def is_assembly(model):
    geom = model.component.child("geometry")
    return geom.child("geom.finalize").get("action") == "none"


def supported(model, *, allow_import=False):
    require(len(model.components()) == 1 and model.component.get("sdim") in ("1D", "2Dsurf", "2D", "2Daxi", "3D"),
            "single-component-required")
    geom = model.component.child("geometry")
    require(allow_import or not has_import(model), "import-meshing-unavailable")
    require(not any(n.kind in ("geom.chamfer3d", "geom.fillet3d") and n.get("edges")
                    or n.kind in modeling.BOOLEANS and n.get("keep") for n in geom.walk()), "unsupported-construction")
    mode = geom.child("geom.finalize").get("action")
    require(mode == "union" or mode == "none" and geom.child("geom.finalize").get("pairs", True), "unsupported-assembly")
    return geom


def qualified_assembly_pair(pair, groups, dimension, scale, clearance_m=0.):
    """Verify one complete facing rectangular boundary or coincident straight edge."""
    from studio.core.geometry import facing_cartesian_boundaries
    domains = groups["domain"]
    key, source, destination = pair
    require(len(source) == len(destination) == 1 and source != destination, "assembly-contact-geometry")
    first, second = (groups["boundary"][number-1] for number in (*source, *destination))
    require(len(first["up"]) == len(second["up"]) == 1 and first["up"] != second["up"], "assembly-contact-geometry")
    a, b = first["bounds"], second["bounds"]
    span = max(d["bounds"][i+3] - d["bounds"][i] for d in domains for i in range(dimension))
    tolerance = span * 1e-6
    lengths = [a[i+3] - a[i] for i in range(dimension)]
    d1, d2 = (domains[face["up"][0]-1]["bounds"] for face in (first, second))
    match = facing_cartesian_boundaries(a, b, d1, d2, dimension, tolerance)
    require(match is not None and (not clearance_m or dimension == 3 and len(domains) == 2), "assembly-contact-geometry")
    fixed, gap = match
    require(abs(gap*scale-clearance_m) <= tolerance*scale, "assembly-contact-geometry")
    tangential = [length for axis, length in enumerate(lengths) if axis != fixed]
    require(min(tangential) > 100*tolerance, "assembly-contact-geometry")
    measure = math.prod(length*scale for length in tangential)
    require(all(math.isclose(face["measure"], measure, rel_tol=4*tolerance/min(tangential)) for face in (first, second)),
            "assembly-contact-geometry")
    return [key, list(source), list(destination)]


def qualified_assembly_pairs(pairs, groups, dimension, scale, clearances=None):
    qualified = [qualified_assembly_pair(pair, groups, dimension, scale, (clearances or {}).get(pair[0], 0.))
                 for pair in pairs]
    faces = [face for _, source, destination in qualified for face in source + destination]
    require(qualified and len(faces) == len(set(faces)), "assembly-contact-geometry")
    return qualified


def assembly_pairs(scope):
    pairs = scope.get("assembly", [])
    # Earlier saved projects stored one pair directly.
    return [pairs] if pairs and isinstance(pairs[0], str) else pairs


def current(state, model):
    geom = supported(model, allow_import=True)
    scope = state.get("science")
    require(scope and scope["version"] == VERSION, "prepare-required")
    require(scope["source"]["component"] == state["ids"][model.component.tag] and
            scope["prefix"] == modeling.prefix(model, state["ids"], geom, len(geom.children)),
            "stale-geometry")
    return scope


def unchanged_entities(previous, groups, scene):
    """Map an intact connected solid even when another solid changed its numbering."""
    if (previous["source"]["project"] != scene["project"] or previous["kernel"] != scene["kernel"]
            or previous["source"]["component"] != scene["component"]):
        return {}
    levels = tuple(k for k in ("domain", "boundary", "edge", "point") if k in groups)

    def inventory(entities):
        unique, neighbors = {}, {}
        for index, level in enumerate(levels):
            for item in entities[level]:
                key = (level, item["number"])
                # Exclude only the ordinals. Preserve owners, absolute geometry,
                # relative signatures and measures. Never choose between twins.
                identity = (level, digest({k: v for k, v in item.items() if k not in ("number", "up", "down")}))
                unique[identity] = None if identity in unique else key
                neighbors[key] = []
                if index:
                    neighbors[key].extend((levels[index-1], i) for i in item["up"])
                if index+1 < len(levels):
                    neighbors[key].extend((levels[index+1], i) for i in item["down"])
        return unique, neighbors

    old, adjacent = inventory(previous["entities"])
    new, current = inventory(groups)
    mapping = {k: new[identity] for identity, k in old.items() if k and new.get(identity)}
    changed = adjacent.keys() - mapping.keys()
    for key, target in mapping.items():
        links = adjacent[key]
        if any(k not in mapping for k in links) or sorted(mapping[k] for k in links) != sorted(current[target]):
            changed.add(key)
    queue = list(changed)
    while queue:
        for neighbor in adjacent[queue.pop()]:
            if neighbor not in changed:
                queue.append(neighbor)
                changed.add(neighbor)
    return {k: target[1] for k, target in mapping.items() if k not in changed}


def replacement_preview(old, candidates, level):
    """Suggest pieces of a single box or exterior rectangle for manual inspection."""
    if level not in ("domain", "boundary"):
        return []
    bounds = old["bounds"]
    lengths = [bounds[i+3]-bounds[i] for i in range(3)]
    tol = max(lengths)*1e-9
    axes = [i for i, length in enumerate(lengths) if length > tol]
    if len(axes) != (3 if level == "domain" else 2) or level == "boundary" and len(old["up"]) != 1:
        return []

    def filled(item):
        b = item["bounds"]
        measure = math.prod(b[i+3]-b[i] for i in axes)
        return measure > 0 and math.isclose(measure, item["measure"], rel_tol=1e-8)

    if not filled(old):
        return []
    pieces = [item for item in candidates
              if (level == "domain" or len(item["up"]) == 1)
              and set(item["owners"]).intersection(old["owners"])
              and all(bounds[i]-tol <= item["bounds"][i] and item["bounds"][i+3] <= bounds[i+3]+tol
                      for i in range(3))]
    if (not all(map(filled, pieces))
            or not math.isclose(sum(item["measure"] for item in pieces), old["measure"], rel_tol=1e-8)):
        return []
    return [item["number"] for item in pieces]


def boundary_preview(previous, current, numbers, index=None):
    """Suggest one rigid translation of an exterior face set, never reassign it."""
    from collections import defaultdict

    if not numbers or not previous.get("edge") or not current.get("edge"):
        return None

    def geometry(f, origin):
        bounds = tuple(round(x-origin[i % 3], 12) for i, x in enumerate(f["bounds"]))
        return tuple(sorted(f["owners"])), bounds, round(f["measure"], 15)

    def adjacent(neighbor, edge):
        # A cut-out can slide within a stationary end cap. Distinguish an edge
        # on each bounding plane from one in the interior of that cap.
        side = tuple(abs(a-b) < 1e-12 for a, b in zip(neighbor["bounds"], edge["bounds"]))
        return geometry(neighbor, neighbor["bounds"][:3]), side

    def describe(items, face):
        origin = face["bounds"][:3]
        edges = [items["edge"][e-1] for e in face["down"]]
        # Preserve edge shape and the geometry of adjacent faces. In particular,
        # opposite sides of a thin receiver cannot be exchanged by translation.
        ring = sorted((geometry(edge, origin),
                       tuple(sorted(adjacent(items["boundary"][i-1], edge)
                                    for i in edge["up"] if i != face["number"]))) for edge in edges)
        return geometry(face, origin), tuple(ring)

    # Build once per prepare, even when several conditions share a face.
    if index is None:
        index = {}
    if "exterior" not in index:
        candidates = defaultdict(list)
        for face in current["boundary"]:
            if len(face["up"]) == 1 and face["owners"] and face["down"]:
                candidates[describe(current, face)].append(face)
        index["exterior"] = candidates
    shifts = None
    for number in numbers:
        old = previous["boundary"][number-1]
        if len(old["up"]) != 1 or not old["down"]:
            return None
        matches = defaultdict(list)
        for face in index["exterior"].get(describe(previous, old), ()):
            shift = tuple(round(a-b, 12) for a, b in zip(face["bounds"][:3], old["bounds"][:3]))
            matches[shift].append(face["number"])
        unique = {s: v for s, v in matches.items() if len(v) == 1}
        shifts = unique if shifts is None else {s: ids + unique[s] for s, ids in shifts.items() if s in unique}
        if not shifts:
            return None
    if len(shifts) != 1:
        return None
    shift, ids = next(iter(shifts.items()))
    return (sorted(ids), list(shift)) if len(set(ids)) == len(numbers) else None


def invalidate(node):
    previous = node.meta.pop("assignment")
    node.meta["review"] = dict(node.selection.to_dict(), named=previous.get("named"),
                               source=previous["source"])
    node.selection.entities = []
    node.selection.sig = {}


def selection_changed(state, model, name, scene=None):
    """Do not redirect committed conditions when a named selection is replaced."""
    scope = state.get("science")
    if not scope:
        return
    group = state["selections"].get(name)
    scope["named"].pop(name, None)
    target = None
    if (group and scene and group["level"] in scope["entities"]
            and scene["component"] == scope["source"]["component"]
            and scene["project"] == scope["source"]["project"]
            and scene["prefix"] == scope["prefix"]
            and scene["entities"][group["level"]] == scope["entities"][group["level"]]):
        target = dict(level=group["level"], numbers=[e["number"] for e in group["entities"]],
                      origin=digest(group))
        scope["named"][name] = target
    for n in model.component.walk():
        if n.meta.get("assignment", {}).get("named") != name:
            continue
        if not group:
            # Removing the name leaves the reviewed explicit snapshot in place.
            n.meta["assignment"]["named"] = None
        elif not target or target["level"] != n.selection.level or target["numbers"] != n.selection.entities:
            invalidate(n)


def named_origin(state, prefix, name, group):
    if feature := group.get("feature"):
        return digest([prefix, feature, group["level"], group["numbers"]])
    return digest(state["selections"].get(name))


def named_catalogue(state, model, scope):
    labels = {state["ids"][node.tag]: node.label for node in model.component.child("geometry").children}
    return {name: dict(group, label=labels.get(group.get("feature"), name))
            for name, group in scope["named"].items()
            if named_origin(state, scope["prefix"], name, group) == group["origin"]}


def prepare(state, model, scene):
    geom = supported(model, allow_import=True)
    ids = state["ids"]
    require(scene["final"] and scene["component"] == ids[model.component.tag]
            and scene["prefix"] == modeling.prefix(model, ids, geom, len(geom.children)), "final-build-required")
    groups = {level: scene["entities"][level] for level in ("domain", "boundary", "edge", "point") if level in scene["entities"]}
    require(len(encode(groups)) <= 512 << 10, "inventory-limit")
    # Same UUID owners and complete geometric/adjacency record are necessary for reuse.
    # Changed sets must be bound deliberately, even if the displayed ordinals remain.
    previous = state.get("science")
    assembly = is_assembly(model)
    clearances = {}
    if assembly or (previous and previous.get("assembly")):
        from types import SimpleNamespace
        from studio.core.geometry import sync_pairs

        pairs = []
        if assembly:
            candidates = [(p["key"], p["source"], p["destination"]) for p in scene.get("pairs", [])]
            clearances = {p["key"]: p["initial_clearance_m"] for p in scene.get("pairs", []) if p.get("initial_clearance_m")}
            pairs = qualified_assembly_pairs(candidates, groups, scene["dimension"], scene["scale"], clearances)
        sync_pairs(model, SimpleNamespace(pairs=pairs))
    topology = digest(groups)
    named = {}
    for name, results in scene["mappings"].items():
        group = state["selections"][name]
        level = group["level"]
        if level in groups and all("number" in r for r in results):
            named[name] = dict(level=level, numbers=[r["number"] for r in results], origin=digest(group))
    from studio.core.geometry import GEOMETRIC_SELECTIONS
    for feature in geom.children:
        if feature.kind not in GEOMETRIC_SELECTIONS or feature.tag not in scene["named"]:
            continue
        entry = scene["named"][feature.tag]
        level, numbers = entry["level"], entry["numbers"]
        name = "CAD set " + ids[feature.tag]
        if name in state["selections"] or level not in groups or not 0 < len(numbers) <= 512:
            continue
        group = dict(level=level, numbers=numbers, feature=ids[feature.tag])
        named[name] = dict(group, origin=named_origin(state, scene["prefix"], name, group))
    topology_changed = previous and (previous["inventory"] != topology or
                                     previous["source"]["project"] != scene["project"] or previous["kernel"] != scene["kernel"])
    if previous and (topology_changed or previous["named"] != named):
        unchanged = unchanged_entities(previous, groups, scene) if topology_changed else {}
        boundary_index = {}
        for n in model.component.walk():
            if not topology_changed:
                group = n.meta.get("assignment", {}).get("named")
                target = named.get(group)
                if group and (not target or target["level"] != n.selection.level
                              or sorted(target["numbers"]) != n.selection.entities):
                    invalidate(n)
                continue
            # Suggestions are never active assignments. Re-check them against
            # every intermediate topology, including renumbering and forks.
            review = n.meta.get("review")
            if review:
                review.pop("preview", None)
                review.pop("translation_m", None)
            if review and review.get("retained"):
                level = n.selection.level
                review["retained"] = sorted(unchanged[level, i] for i in review["retained"]
                                            if (level, i) in unchanged)
            if not n.meta.get("assignment"):
                continue
            group = n.meta["assignment"].get("named")
            target = named.get(group)
            level = n.selection.level
            numbers = sorted(unchanged[level, i] for i in n.selection.entities if (level, i) in unchanged)
            emission = n.meta.get("emitting_domain")
            rebased_emission = unchanged.get(("domain", emission)) if emission is not None else None
            if (not numbers or len(numbers) != len(n.selection.entities)
                    or emission is not None and rebased_emission is None
                    or group and (not target or target["level"] != level or sorted(target["numbers"]) != numbers)):
                preview, translation = [], None
                if (level in ("domain", "boundary") and previous["source"]["project"] == scene["project"]
                        and previous["source"]["component"] == scene["component"]
                        and previous["kernel"] == scene["kernel"] and model.component.get("sdim") == "3D"):
                    if len(n.selection.entities) == 1:
                        old = previous["entities"][level][n.selection.entities[0]-1]
                        preview = replacement_preview(old, groups[level], level)
                    if not preview and level == "boundary":
                        suggestion = boundary_preview(previous["entities"], groups, n.selection.entities, boundary_index)
                        if suggestion:
                            preview, translation = suggestion
                invalidate(n)
                if emission is not None:
                    if rebased_emission is None:
                        n.meta["review"]["emitting_domain"] = emission
                        n.meta.pop("emitting_domain", None)
                        n.props["medium"] = ""
                    else:
                        n.meta["emitting_domain"] = rebased_emission
                        n.props["medium"] = str(rebased_emission)
                if preview:
                    n.meta["review"]["preview"] = preview
                    if translation:
                        n.meta["review"]["translation_m"] = translation
                if numbers and len(numbers) < len(n.meta["review"]["entities"]):
                    n.meta["review"]["retained"] = numbers
                continue
            selected = [groups[level][i-1] for i in numbers]
            n.selection.entities = numbers
            n.selection.sig = {str(x["number"]): x["signature"] for x in selected}
            n.meta["assignment"].update(source=modeling.source(scene), membership=digest(selected))
            if rebased_emission is not None:
                n.meta["emitting_domain"] = rebased_emission
                n.props["medium"] = str(rebased_emission)
    state["science"] = dict(version=VERSION, source=modeling.source(scene), prefix=scene["prefix"],
                            entities=groups, inventory=topology, named=named, kernel=scene["kernel"])
    if assembly:
        state["science"]["assembly"] = pairs
        if clearances:
            state["science"]["mechanical_clearance_m"] = clearances
    return model.component


def sync_frequencies(model):
    step = model.studies()[0].child("study.freq")
    route = formulations.route(model)
    require(route in ("solid", "beam", "shell", "acpr", "mf") or induction_interfaces(model), "unsupported-combination")
    require(route != "solid" or not model.component.child("physics.solid").get("nlgeom"), "stationary-required")
    frequencies = step.meta.get("frequencies", ["500[Hz]"])
    env = modeling.parameters(model)
    hz = [definitions.scalar(declared(f, "Hz"), env, "Hz", "frequency")[0] for f in frequencies]
    require(all(f > 0 for f in hz) and len(set(hz)) == len(hz), "invalid-frequencies")
    step.props.update(funit="Hz", freqs=" ".join(format(f, ".17g") for f in hz))
    step.meta.update(frequencies=frequencies, hz=hz)


def sync_modes(model):
    step = model.studies()[0].child("study.eigen")
    route = formulations.route(model)
    require(route in ("solid", "plate", "beam", "shell", "acpr"), "unsupported-combination")
    if route in ("plate", "beam", "acpr"):
        require(step.get("analysis") == "modal", f"unloaded-{route}-required")
        if route == "acpr":
            require(model.component.get("sdim") in ("2D", "2Daxi", "3D"), "unsupported-acoustic-component")
    elif route == "shell":
        require(step.get("analysis") in ("modal", "buckling"), "unsupported-shell-analysis")
    else:
        require(not model.component.child("physics.solid").get("nlgeom"), "stationary-required")
        require(model.component.get("sdim") != "2Daxi" or step.get("analysis") == "modal", "unloaded-axisymmetric-required")
    shift = step.meta.get("shift", "0[Hz]")
    hz, _ = definitions.scalar(declared(shift, "Hz"), modeling.parameters(model), "Hz", "shift")
    require(hz >= 0, "negative-frequency")
    require(step.get("analysis") != "buckling" or hz == 0, "buckling-has-no-frequency")
    step.props.update(shift=format(hz, ".17g"))
    step.meta.update(shift=shift, frequency_Hz=hz)


def transient_pair(interfaces, dimension):
    interfaces = tuple(interfaces)
    if interfaces == ("tds", "tds"):
        return dimension in ("2D", "2Daxi", "3D")
    pair = set(interfaces)
    return pair in ({"ec", "ht"}, {"spf", "ht"}, {"spf", "tds"}, {"solid", "ht"})


def monitor_field(model, *, boundary_heat=False):
    if foam_study(model):
        return None
    component = model.component
    axial = component.get("sdim") == "2Daxi"
    active = {p.kind[8:] for p in builder.physics_nodes(model)}
    if active in ({"ht"}, {"ec", "ht"}, {"spf", "ht"}):
        if axial and not boundary_heat:
            mesh = component.child("mesh")
            if any(n.enabled and n.kind in ("mesh.mapped", "mesh.fquad", "mesh.bl") for n in mesh.children):
                return None
        return "temperature"
    if boundary_heat or axial:
        return None
    if active in ({"tds"}, {"spf", "tds"}) and not model.component.child("definitions").child("dg.pnmv"):
        species = dissolved_species(model)
        return "concentration" if len(species) == 1 and species[0].get("species", "c") == "c" else None
    if active == {"spf"} and model.component.get("sdim") == "3D":
        return "pressure"
    return None


def eligible_heat_monitors(model, scope):
    if monitor_field(model, boundary_heat=True) != "temperature" or not scope:
        return []
    exterior = {item["number"] for item in scope["entities"]["boundary"] if len(item["up"]) == 1}
    if model.component.get("sdim") == "2Daxi":
        exterior -= symmetry_axis_edges(scope)
    return [n for n in model.component.child("physics.ht").children
            if n.enabled and n.kind == "ht.temperature" and n.meta.get("assignment")
            and n.selection.entities and set(n.selection.entities) <= exterior]


def sync_times(model):
    """Resolve the authored interval on each model edit, including parameter changes."""
    step = model.studies()[0].child("study.time")
    interfaces = [p.kind for p in builder.physics_nodes(model)]
    dynamic = interfaces in (["physics.solid"], ["physics.beam"], ["physics.shell"])
    acoustic = interfaces == ["physics.acpr"] and model.component.get("sdim") in ("2D", "2Daxi", "3D")
    motion = interfaces == ["physics.cd"] or bool(model.component.child("definitions").child("dg.pnmv"))
    if not motion:
        step.meta.pop("motion", None)
    require(not motion or model.component.get("sdim") == "2D", "planar-component-required")
    require(acoustic or dynamic or motion or transient_pair((k[8:] for k in interfaces), model.component.get("sdim"))
            or interfaces in (["physics.mf", "physics.cir"], ["physics.ht"], ["physics.tds"], ["physics.pde"], ["physics.spf"]), "unsupported-combination")
    if "physics.solid" in interfaces:
        require(not model.component.child("physics.solid").get("nlgeom"), "stationary-required")
    default_interval = "0.1[ms]" if acoustic else "1e-5[s]" if dynamic else "0.1[s]"
    interval = step.meta.get("interval", default_interval)
    outputs = step.meta.get("outputs", 10)
    seconds, _ = definitions.scalar(declared(interval, "s"), modeling.parameters(model), "s", "interval")
    substeps = step.get("substeps", 1)
    require(seconds > 0 and 1 <= outputs <= 64 and outputs*substeps <= (600 if dynamic else 512), "time-range")
    if motion:
        require(outputs < 64 and outputs*substeps <= 128, "time-range")
        step.meta.setdefault("motion", dict(integrator="heun", cfl=.3))
    if dynamic:
        drive = step.meta.get("sine_frequency")
        hz = None
        if drive is not None:
            hz, _ = definitions.scalar(declared(drive, "Hz"), modeling.parameters(model), "Hz", "sine_frequency")
            require(hz > 0 and seconds*hz < .5, "undersampled-drive")
        step.meta["drive_Hz"] = hz
    step.props.update(tunit="s", times=" ".join(format(i*seconds, ".17g") for i in range(outputs+1)))
    step.meta.update(interval=interval, outputs=outputs, seconds=seconds)
    field = monitor_field(model)
    if field and step.meta.get("monitor_enabled", True):
        step.meta["domain_monitor"] = field
    else:
        step.meta.pop("domain_monitor", None)


def coupling_for(interfaces):
    return next((k for k in COUPLINGS if set(physics.COUPLINGS[k]["requires"]) == set(interfaces)), None)


def induction_interfaces(model):
    return {n.kind[8:] for n in builder.physics_nodes(model)} == INDUCTION_INTERFACES


def compatible(interfaces):
    return sorted(interfaces) == ["spf", "tds", "tds"] or (len(interfaces) == 2 and (
        set(interfaces) in ({"mf", "cir"}, {"spf", "tds"}, {"cd", "tds"}) or bool(coupling_for(interfaces))))


def dissolved_species(model):
    return [n for n in builder.physics_nodes(model) if n.kind == "physics.tds"]


def supports_species_conversion(model):
    if model.component.child("definitions").child("dg.pnmv"):
        return False
    interfaces = sorted(ph.kind for ph in builder.physics_nodes(model))
    return (interfaces == ["physics.tds", "physics.tds"] or
            interfaces == ["physics.spf", "physics.tds", "physics.tds"] and supports_shared_species_flow(model))


def supports_shared_species_flow(model):
    dimension = model.component.get("sdim")
    return dimension in ("2D", "2Daxi", "3D") and not (foam_study(model) or turbulent(model.component)
                                             or model.component.child("definitions").child("dg.pnmv"))


def can_add_second_species(model):
    if len(model.components()) != 1:
        return False
    studies = model.studies()
    dimension = model.component.get("sdim")
    active = sorted(n.kind for n in builder.physics_nodes(model))
    flow_pair = active == ["physics.spf", "physics.tds"] and supports_shared_species_flow(model)
    return (dimension in ("2D", "2Daxi", "3D")
            and (active == ["physics.tds"] or flow_pair)
            and not model.component.child("definitions").child("dg.pnmv")
            and (not studies or len(studies) == 1 and
                 bool(studies[0].child("study.stationary") or studies[0].child("study.time"))))


def species_owner(model, ids, ref, node=None):
    species = dissolved_species(model)
    require(species, "missing-interface")
    owner = domain.resolve(model, ids, ref) if ref else node.parent if node else None
    if owner is None and len(species) == 1:
        owner = species[0]
    require(owner in species and (not node or node.parent is owner), "species-interface-required")
    return owner


def material_keys(model):
    if model.component.child("physics.optics"):
        return ()
    route = formulations.route(model)
    interfaces = [n.kind[8:] for n in builder.physics_nodes(model)]
    if not interfaces:
        return ()
    if set(interfaces) == INDUCTION_INTERFACES:
        return MATERIAL[:3] + formulations.ROUTES["mf"].material
    if route:
        return formulations.ROUTES["spf" if "spf" in interfaces else route].material
    if "spf" in interfaces:
        mp = model.component.child("multiphysics")
        buoy = mp and mp.child("mp.nitf") and mp.child("mp.nitf").get("buoy")
        return MATERIAL[:3] + ("mu",) + (("alpha",) if buoy else ())
    if "solid" in interfaces:
        return MATERIAL[:3] + ("E", "nu", "alpha")
    return MATERIAL if {"ec", "cd"}.intersection(interfaces) else MATERIAL[:3]


def conjugate_heat(comp):
    mp = comp.child("multiphysics") if comp else None
    node = mp.child("mp.nitf") if mp else None
    return node if node and node.meta.get("conjugate") else None


AXISYMMETRIC = ("solid", "spf", "tds", "pde", "ec", "es", "mf", "ht", "cd", "acpr")
MIGRATION_EXCLUDED = (*SOLID_ELECTRODE, "cd.es", "cd.er", "cd.ncd", "cd.source", "dg.pnmv",
                      "tds.esc", "tds.reac", "tds.flux", "tds.outflow")


def section_migration(comp):
    if comp is None:
        return False
    return (comp.get("sdim") in ("2D", "2Daxi") and comp.child("physics.cd") is not None
            and comp.child("physics.tds") is not None)


AXIAL_EXCLUDED = ("solid.rotframe", "mf.coil")


# Interface pairs for planar and meridional sections.
# Only the indicated couplings are meaningful for each pair.
SECTION_PAIRS = {
    frozenset(("cd", "tds")): None,
    frozenset(("spf", "tds")): None,
    frozenset(("spf", "ht")): "mp.nitf",
    frozenset(("solid", "ht")): "mp.te",
    frozenset(("ec", "ht")): "mp.jh",
    frozenset(("cd", "ht")): "mp.ech",
    INDUCTION_INTERFACES: "mp.ih",
}


def add_interface(model, kind):
    active = [n.kind[8:] for n in builder.physics_nodes(model)]
    if active == ["tds", "tds"]:
        require(kind in ("stationary", "time") or (kind == "spf" and supports_shared_species_flow(model)),
                "independent-species-study-required")
    migration = (len(active) == 1 and set(active + [kind]) == {"cd", "tds"}
                 or set(active) == {"cd", "tds"} and kind == "stationary")
    if migration and model.component.get("sdim") != "3D":
        require(not any(n.kind in MIGRATION_EXCLUDED and n.meta.get("assignment")
                        for n in model.component.walk()), "migration-boundaries-required")
    pair = frozenset(active)
    dimension = model.component.get("sdim")
    coupled = (len(active) == 1 and pair.union([kind]) in SECTION_PAIRS or pair in SECTION_PAIRS
               and (kind == SECTION_PAIRS[pair]
                    or kind == ("freq" if pair == INDUCTION_INTERFACES else "stationary")
                    or kind == "time" and transient_pair(active, dimension)))
    if dimension == "2Dsurf":
        require(not active and kind == "shell" or active == ["shell"] and kind in ("stationary", "time", "freq", "eigen"),
                "unsupported-shell-interface")
    elif dimension == "1D":
        require(not active and kind == "beam" or active == ["beam"] and kind in ("stationary", "time", "freq", "eigen"),
                "unsupported-linear-interface")
    elif dimension == "2Daxi":
        require(coupled
                or (not active and kind in AXISYMMETRIC) or (active and kind == "stationary")
                or (active in (["acpr"], ["mf"], ["solid"]) and kind == "freq")
                or (active in (["solid"], ["acpr"]) and kind == "eigen")
                or (kind == "spf" and active == ["tds", "tds"])
                or (kind == "time" and (active in (["ht"], ["pde"], ["tds"], ["spf"], ["solid"], ["acpr"])
                                        or transient_pair(active, dimension))),
                "unsupported-axisymmetric-interface")
    elif dimension == "2D":
        require(coupled or (active in (["ec"], ["es"]) and kind == "stationary")
                or (kind in ("stationary", "time") and active in (["cd"], ["spf"]))
                or (kind == "cir" and active == ["mf"]) or (not active and kind in PLANAR)
                or (active in (["ht"], ["pde"], ["tds"], ["tds", "tds"], ["solid"]) and kind in ("stationary", "time"))
                or (kind == "freq" and active in (["mf"], ["solid"]))
                or (kind in ("freq", "time", "eigen") and active == ["acpr"])
                or (kind in ("freq", "time") and active == ["mf", "cir"])
                or (kind == "stationary" and active in (["spf"], ["solid"], ["plate"], ["mf"], ["mf", "cir"]))
                or (kind == "spf" and active == ["tds", "tds"])
                or (kind in ("stationary", "time") and set(active) == {"spf", "tds"})
                or (kind == "eigen" and active in (["plate"], ["solid"])), "unsupported-planar-interface")
    else:
        require(kind not in (*PLANAR_ONLY, "cir", "mp.ih"), "planar-component-required")
        require(kind not in ("beam", "shell"), "incompatible-dimension")
    if kind in INTERFACES and model.component.child("physics.ht") and model.component.child("physics.ht").child("ht.fluid"):
        raise Error("prescribed-heat-velocity")
    if kind == "raytrace":
        from . import optical
        require(active == ["optics"] and not model.studies(), "ray-optics-required")
        study = builder.add_study(model, kind)
        optical.configure(study.child("study.raytrace"), optical.OpticalParameters(
            packets=8000, batches=8, seed=1, threads=2, mesh_size=5,
            grid=[10, 10, 10], lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=0)]))
        return study
    require("optics" not in active and (kind != "optics" or not model.studies()), "separate-optical-study")
    if kind in ("stationary", "time", "eigen", "freq"):
        if kind == "time" and active == ["cd"]:
            require(model.component.get("sdim") == "2D", "planar-component-required")
        require(not model.studies(), "duplicate-study")
        require("acpr" not in active or kind in study_options(active, dimension),
                "frequency-study-required")
        require(pair != INDUCTION_INTERFACES or kind == "freq", "frequency-study-required")
        require(len(active) < 2 or active == ["mf", "cir"] or pair == INDUCTION_INTERFACES or kind == "stationary"
                or kind == "time" and transient_pair(active, model.component.get("sdim")), "stationary-required")
        study = builder.add_study(model, kind)
        if active == ["spf"]:
            from . import foam
            ph = model.component.child("physics.spf")
            dimension = model.component.get("sdim")
            ras = foam.turbulence_settings(ph)
            if ras or kind == "time" and dimension == "2D":
                require(kind in ("stationary", "time") and not turbulent(model.component) and not ph.get("stokes"),
                        "incompatible-flow-formulation")
                study.props["backend"] = "openfoam"
                study.meta["foam_options"] = dict(version=foam.default_version(dimension, ras))
        return study
    if kind in COUPLINGS:
        require(kind == coupling_for(active)
                and not model.component.child("multiphysics"), "incompatible-coupling")
        node = builder.add_coupling(model, kind)
        if kind in PROPS:
            node.meta["configured"] = True
        return node
    require(kind != "acpr" or not model.studies(), "frequency-study-required")
    require(not model.component.child("physics."+kind), "duplicate-interface")
    if active:
        if pair | {kind} == {"spf", "tds"}:
            require(not model.component.child("definitions").child("dg.pnmv"), "remove-prescribed-mesh-motion")
        if "spf" in active:
            from . import foam
            flow = model.component.child("physics.spf")
            study = model.studies()[0] if model.studies() else None
            require(not turbulent(model.component), "laminar-flow-required")
            require(not foam_study(model) and not foam.turbulence_settings(flow, study),
                    "openfoam-single-phase-required")
        require(compatible(active + [kind]), "unsupported-combination")
        if model.studies():
            study = model.studies()[0]
            if pair | {kind} == INDUCTION_INTERFACES:
                require(study.child("study.freq"), "frequency-study-required")
            else:
                require(study.child("study.stationary") or study.child("study.time")
                        and transient_pair([*active, kind], dimension), "stationary-required")
        require("solid" not in active or not model.component.child("physics.solid").get("nlgeom"),
                "small-strain-required")
    if kind == "cir":
        require(not model.component.child("physics.mf").child("mf.coil"), "remove-current-driven-coil-first")
    if kind == "plate" or kind == "spf" and model.component.get("sdim") in ("2D", "2Daxi"):
        mesh = model.component.child("mesh")
        if mesh.child("mesh.size"):
            mesh.props["order"] = "1"
    node = builder.add_physics(model, kind)
    if kind == "acpr":
        node.label = "Pressure Acoustics"
    return node


def configure_windows(state, model, scope, window):
    """Set up normal illumination across the opposed z faces as one undoable edit."""
    from . import optical
    from .contracts import Assignment, OpticalParameters

    entities = scope["entities"]
    require(len(entities["domain"]) == 1, "single-domain-required")
    bounds = entities["domain"][0]["bounds"]
    tol = (bounds[5] - bounds[2]) * 1e-8

    def face(z):
        matches = [item["number"] for item in entities["boundary"]
                   if all(abs(item["bounds"][i] - z) <= tol for i in (2, 5))]
        require(len(matches) == 1, "single-window-face-required")
        return matches

    def apply(kind, numbers, **fields):
        request = Assignment(op="assign", build=window.build, kind=kind, numbers=numbers, fields=fields)
        return assign(state, model, scope, request, None)

    apply("optics.medium", [], n=window.refractive_index, scattering="0[1/m]", g="0")
    entry, exit = (5, 2) if window.side == "upper" else (2, 5)
    other = "Lower" if window.side == "upper" else "Upper"
    apply("optics.surfsrc", face(bounds[entry]), power=window.power).label = window.side.capitalize() + " UV window"
    apply("optics.detector", face(bounds[exit])).label = other + " window detector"
    settings = OpticalParameters.model_validate(window.model_dump(include=set(OpticalParameters.model_fields)))
    optical.configure(model.studies()[0].child("study.raytrace"), settings)


def insert_interface(model, kind):
    if not model.components() and kind in INTERFACES:
        builder.add_component(model, "1D" if kind == "beam" else "2Dsurf" if kind == "shell"
                              else "2D" if kind in PLANAR_ONLY else "3D")
    require(len(model.components()) == 1 and model.component.get("sdim") in ("1D", "2Dsurf", "2D", "2Daxi", "3D"),
            "single-component-required")
    return add_interface(model, kind)


def interface_pairs(model, create):
    """Return addable ordered pairs using the same admission as the command."""
    if builder.physics_nodes(model) or model.studies():
        return []
    kinds = [item["kind"] for item in create if item["kind"] in INTERFACES]
    pairs = []
    snapshot = None
    for a, b in combinations(kinds, 2):
        if not compatible([a, b]):
            continue
        if snapshot is None:
            snapshot = model.to_dict()
        for first, second in ((a, b), (b, a)):
            candidate = type(model).from_dict(snapshot)
            try:
                insert_interface(candidate, first)
                insert_interface(candidate, second)
            except Error:
                continue
            pairs.append([first, second])
            break
    return pairs


def members(state, scope, change, level, variant=None):
    require(scope["source"]["build"] == change.build, "stale-topology")
    numbers = change.numbers
    if change.named is not None:
        group = scope["named"].get(change.named)
        require(not numbers and group and group["level"] == level and
                group["origin"] == named_origin(state, scope["prefix"], change.named, group), "stale-selection")
        numbers = group["numbers"]
    return scoped_members(scope, numbers, change.kind, level, variant, change.emitting_domain)


def detector_boundary_allowed(mode, owners):
    if mode == "incident":
        return owners in (1, 2)
    return owners == (2 if mode in DETECTOR_DIRECTIONS else 1)


def scoped_members(scope, numbers, kind, level, variant=None, emitting_domain=None):
    if not level:
        require(not numbers, "selection-locked")
        return []
    require(level in scope["entities"], "prepare-required")
    items = scope["entities"][level]
    require(numbers and len(set(numbers)) == len(numbers) and max(numbers) <= len(items), "missing-target")
    selected = [items[i-1] for i in sorted(numbers)]
    signatures = [digest(item["signature"][:7]) for item in items]
    for item in selected:
        require(item["owners"] and signatures.count(digest(item["signature"][:7])) == 1, "ambiguous-selection")
        if kind == "cd.ies":
            require(len(item["up"]) == 2, "internal-boundary-required")
        elif kind == "optics.detector":
            require(detector_boundary_allowed(variant, len(item["up"])), "optical-detector-boundary")
        elif kind == "optics.surfsrc" and emitting_domain is not None:
            require(emitting_domain in item["up"] and len(item["up"]) in (1, 2), "emitting-domain-not-adjacent")
        else:
            require(kind in ("local.size", "mesh.distribution") or level != "boundary" or len(item["up"]) == 1, "exterior-required")
    return selected


def kind_of(node):
    if node.kind == "mesh.size" and node.get("scope") in ("domain", "boundary", "edge", "point"):
        return "local.size"
    return node.kind


def material_snapshot(node):
    """Keep old assignments tied to the selected revision even after catalogue updates."""
    if "material_snapshot" in node.meta:
        return node.meta["material_snapshot"]
    prior = node.meta.get("source") or {}
    library = LIBRARY.get(prior.get("library"), {})
    if prior.get("digest") == digest(library):
        return library
    # Older projects saved the resolved values and the override keys. An
    # overwritten baseline from a superseded catalogue cannot be recovered.
    return {k: v for k, v in node.get("values").items() if k not in prior.get("overrides", [])}


def assign(state, model, scope, change, node):
    kind, fields = change.kind, change.fields
    if section_migration(model.component):
        require(kind not in MIGRATION_EXCLUDED and (kind != "tds.tp" or change.variant == "migration"),
                "migration-boundaries-required")
    require((kind == "cd.er") == bool(change.electrode), "electrode-required")
    require(kind.startswith("tds.") or not change.species_interface, "unsupported-species-interface")
    if (change.variant or "").startswith("moving_"):
        require(model.component.get("sdim") == "2D", "planar-component-required")
    if kind == "ht.fluid":
        require([n.kind for n in builder.physics_nodes(model)] == ["physics.ht"]
                and model.component.get("sdim") != "2Daxi", "prescribed-heat-velocity")
    require(not model.component.child("physics.optics") or kind.startswith("optics."), "unsupported-optical-input")
    require(change.emitting_domain is None or kind == "optics.surfsrc", "unsupported-emitting-domain")
    require(change.source_spectrum is None or kind in ("optics.surfsrc", "optics.regsrc"),
            "unsupported-source-spectrum")
    require(change.coating is None or (kind == "optics.finish" and change.variant == "coating"),
            "unsupported-coating")
    require((kind == "optics.raysrc") == (change.rays is not None), "ray-table-required")
    if model.component.get("sdim") == "2Dsurf":
        require(kind in ("material", "mesh.size", "shell.section", "shell.local_section", "shell.pressure", "shell.symmetry", "shell.clamped",
                         "shell.simple", "shell.diaphragm", "shell.edge_load") and not change.algorithm,
                "unsupported-shell-feature")
    if model.component.get("sdim") == "1D":
        require(kind in ("material", "mesh.size", "beam.section", "beam.segment_section",
                         "beam.fixed", "beam.tip", "beam.line_load") and not change.algorithm,
                "unsupported-linear-feature")
    if model.component.get("sdim") == "2Daxi":
        require(kind not in AXIAL_EXCLUDED, "unsupported-axisymmetric-feature")
    if model.component.get("sdim") in ("2D", "2Daxi"):
        require(planar_feature(kind) and not change.algorithm and change.target_level != "edge", "unsupported-planar-feature")
    variant = change.variant or (variant_of(node) if node and kind in (
        "optics.medium", "optics.detector", "pde.cfeq", "shell.symmetry", "shell.simple", "shell.diaphragm") else None)
    spec = descriptor(kind, variant, planar=model.component.get("sdim") in ("2D", "2Daxi"), circuit=bool(model.component.child("physics.cir")), ke=turbulent(model.component))
    require(kind == "local.size" or change.target_level is None, "unsupported-level")
    require(kind == "mesh.size" or change.algorithm is None, "unsupported-algorithm")
    if structured_contact_mesh(model.component):
        require(kind not in ("local.size", "mesh.distribution") and not change.algorithm, "structured-contact-mesh")
    if kind == "local.size":
        spec["level"] = change.target_level or (node.get("scope") if node else "domain")
    if kind == "mesh.size" and "hgrad" not in fields:
        fields = dict(fields, hgrad=node.get("hgrad", "1.5") if node else "1.5")
    medium_loss = change.medium_loss
    medium_scattering = change.medium_scattering
    if change.index_card:
        if "medium_loss" not in change.model_fields_set:
            medium_loss = change.index_card.medium_loss
        if "medium_scattering" not in change.model_fields_set:
            medium_scattering = change.index_card.medium_scattering
    if kind == "optics.medium" and medium_loss is not None and "absorption" not in fields:
        fields = dict(fields, absorption=node.get("absorption", "0") if node else "0")
    if kind == "optics.medium" and medium_scattering is not None and "scattering" not in fields:
        fields = dict(fields, scattering=node.get("scattering", "0") if node else "0")
    if kind == "acpr.imp":
        for key in ("Z", "Zimag") if change.acoustic_impedance else ("Zimag",):
            if key not in fields:
                default = next(p["initial"] for p in spec["fields"] if p["key"] == key)
                fields = dict(fields, **{key: node.get(key, default) if node else default})
    selected = members(state, scope, change, spec["level"], variant)
    if kind == "shell.symmetry":
        axis = variant or (variant_of(node) if node else "x")
        require(len(selected) == 1 and shell_symmetry_edge(scope, selected[0], axis), "shell-symmetry-plane")
    if kind == "shell.simple":
        require(all(simple_shell_axis(model.component, edge) is not None for edge in selected), "shell-simple-edge")
    if kind == "shell.diaphragm":
        require(shell_surface_kind(model.component.child("geometry")) == "geom.shellCylinder"
                and len(selected) == 1 and cylindrical_shell_boundary_axis(selected[0]["bounds"]) == 2,
                "shell-diaphragm-end")
    if kind == "solid.stop":
        require(len(selected) == 1 and rigid_stop_frame(scope, selected[0], model.component.get("sdim")),
                "rigid-stop-face")
    if kind == "ht.enclosure":
        require(all(len(face["up"]) == 1 for face in selected), "radiation-exterior-faces")
        model.component.child("mesh").props["order"] = "1"
    if model.component.get("sdim") == "2Daxi" and kind.startswith("acpr.") and spec["level"] == "boundary":
        require(not ({item["number"] for item in selected} & symmetry_axis_edges(scope)), "acoustic-axis-regularity")
    if model.component.get("sdim") == "2Daxi" and kind in ("mf.pot", "mf.pmc"):
        require(not (set(item["number"] for item in selected) & magnetic_axis_exclusions(scope, kind)),
                "magnetic-axis-regularity")
    if model.component.get("sdim") == "2Daxi" and kind in SOLID_ELECTRODE and spec["level"] == "boundary":
        require(not ({item["number"] for item in selected} & symmetry_axis_edges(scope)), "electrode-axis-area")
    if change.variant == "conjugate":
        require(kind == "mp.nitf" and len(selected) == 1 and len(scope["entities"]["domain"]) > 1,
                "conjugate-fluid-domain")
    require(not node or kind_of(node) == kind, "unsupported-kind")
    require(kind in ("material", "optics.medium") or change.library is None, "unsupported-library")
    require(kind == "material" or change.conductivity_mode is None, "unsupported-conductivity-mode")
    require(kind == "material" or "conductivity_orientation" not in change.model_fields_set,
            "unsupported-conductivity-orientation")
    require(kind == "optics.medium" or change.volume_phase is None, "unsupported-phase")
    require(medium_loss is None or (kind == "optics.medium" and variant == "domain_override"),
            "unsupported-medium-loss")
    require(kind == "optics.medium" or medium_scattering is None, "unsupported-medium-scattering")
    require(kind == "acpr.imp" or change.acoustic_impedance is None, "unsupported-impedance-table")
    if change.index_card is not None:
        require(kind == "optics.medium" and change.library is None and change.index_card.index_nm,
                "invalid-optical-index")
    if change.custom is not None:
        require(kind == "material" and change.library is None
                and change.custom.name.strip() and change.custom.citation.strip(), "invalid-material-origin")
    keys = {p["key"] for p in spec["fields"]}
    if kind == "optics.medium" and (change.library is not None or change.index_card is not None):
        keys.remove("n")
    require(set(fields) <= keys and (kind == "material" or set(fields) == keys),
            "unsupported-field")
    fields = {p["key"]: declared(fields[p["key"]], p["unit"]) for p in spec["fields"] if p["key"] in fields}
    comp = model.component
    if kind == "tds.esc":
        require(comp.child("physics.cd"), "electrolyte-interface-required")
    if kind == "material":
        interfaces = [physics.kind[8:] for physics in builder.physics_nodes(model)]
        flow = "spf" in interfaces
        require(not interfaces or flow or "mu" not in fields, "unsupported-field", field="mu")
        presets = material_presets(interfaces, bool(conjugate_heat(comp)))
        name = change.library
        same = node is not None and name and node.meta.get("source", {}).get("library") == name
        require(name is None or same or name in presets, "unsupported-library")
        targets = {item["number"] for item in selected}
        for other in comp.child("materials").children:
            if other is not node and other.meta.get("assignment"):
                overlap = targets.intersection(other.selection.entities)
                require(not overlap, "material-overlap", domains=sorted(overlap), material=other.label)
        node = node or model.create("material", comp.child("materials"))
        source = material_snapshot(node) if same else presets.get(name, {})
        node.meta["material_snapshot"] = dict(source)
        conjugate = conjugate_heat(comp)
        fluid_material = flow and (not conjugate or bool(targets.intersection(conjugate.selection.entities)))
        node.label = name or ("Custom · "+change.custom.name if change.custom else "Custom fluid" if fluid_material else "Custom material")
        node.props.update(values={**source, **fields}, libname=name or "")
        if change.conductivity_mode:
            node.meta["conductivity_mode"] = change.conductivity_mode
        elif not same:
            node.meta.pop("conductivity_mode", None)
        if "conductivity_orientation" in change.model_fields_set:
            orientation = change.conductivity_orientation
            if orientation and any(orientation.model_dump().values()):
                require(comp.get("sdim") == "3D" or
                        (comp.get("sdim") == "2D" and not (orientation.x_deg or orientation.y_deg)),
                        "unsupported-conductivity-orientation")
                node.meta["conductivity_orientation"] = orientation.model_dump()
            else:
                node.meta.pop("conductivity_orientation", None)
        node.meta["source"] = dict(library=name, digest=digest(source), overrides=sorted(fields))
        if change.custom is not None:
            node.meta["source"].update(custom=change.custom.model_dump(), digest=digest(fields))
    elif kind == "mesh.mapped":
        mesh = comp.child("mesh")
        require(mapped_supported(comp, scope), "mapped-domain-required")
        require(not mesh.child("mesh.bl"), "remove-boundary-layers")
        require(not any(kind_of(ch) == "local.size" for ch in mesh.children), "remove-local-sizes")
        require(not mesh.child(kind) or node is mesh.child(kind), "already-mapped")
        if mesh.child("mesh.ftri"):
            mesh.remove(mesh.child("mesh.ftri"))
        mesh.props.update(sequence="user", order="2")
        node = node or model.create(kind, mesh)
    elif kind == "mesh.distribution":
        require(not foam_study(model), "gmsh-required")
        mesh = comp.child("mesh")
        require(not any(n.kind == kind and n is not node and set(n.selection.entities).intersection(
            item["number"] for item in selected) for n in mesh.children), "overlapping-distribution")
        node = node or model.create(kind, mesh)
        node.meta["count_expression"] = fields["n"]
        node.props.update(ratio=fields["ratio"], reverse=change.variant == "reverse_geometric")
    elif kind == "mesh.bl":
        mesh = comp.child("mesh")
        require(boundary_layers_supported(model, scope), "boundary-layers-require-planar-gmsh")
        require(not mesh.child(kind) or node is mesh.child(kind), "existing-boundary-layers")
        node = node or model.create(kind, mesh)
        node.props.update(first=variant or "auto", **fields)
    elif kind.endswith("size"):
        mesh = comp.child("mesh")
        if kind == "mesh.size":
            node = node or next((n for n in mesh.children if kind_of(n) == kind), None)
            mesh.props.update(sequence="user", order="1" if linear_mesh(comp) else "2")
            if change.algorithm is not None:
                mesh.props["algo3"] = change.algorithm
        node = node or model.create("mesh.size", mesh, index=0 if kind == "mesh.size" else None)
        node.props.update(mode="custom", scope=spec["level"] if selected else "entire", **fields)
        require(kind != "local.size" or not mesh.child("mesh.mapped"), "mapped-use-distribution")
        family = {"2D": "mesh.ftri", "2Daxi": "mesh.ftri", "3D": "mesh.ftet"}.get(comp.get("sdim"))
        if family and not mesh.child(family) and not mesh.child("mesh.mapped"):
            model.create(family, mesh)
    elif kind == "dg.pnmv":
        require(comp.get("sdim") == "2D" and [p.kind for p in builder.physics_nodes(model)] == ["physics.tds"]
                and model.studies() and model.studies()[0].child("study.time"), "planar-species-time-required")
        node = node or model.create(kind, comp.child("definitions"))
        node.meta["speed_law"] = change.variant or "normal_speed"
        node.props.pop("Vm", None)
        node.props.update(vn="0")
        node.props.update(fields)
    elif kind == "cd.er":
        parent = domain.resolve(model, state["ids"], change.electrode)
        require(parent.kind == "cd.es" and parent.meta.get("assignment")
                and parent.get("kin") != "primary" and (node is None or node.parent is parent),
                "kinetic-electrode-required")
        node = node or model.create("cd.er", parent)
        node.props.update(kin=change.variant or "tafel_a", **fields)
    elif kind in ("mp.te", "mp.nitf", "mp.ech"):
        parent = comp.child("multiphysics")
        require(parent and parent.child(kind), "missing-coupling")
        node = parent.child(kind)
        if kind == "mp.ech":
            require(change.variant, "missing-variant")
            node.props.update(bnd_heat=change.variant in ("activation", "stack"), solid_heat=change.variant == "stack")
        if kind == "mp.nitf":
            require(change.variant, "missing-variant")
            node.props["buoy"] = change.variant == "boussinesq"
            if change.variant == "conjugate":
                node.meta["conjugate"] = True
            elif node.meta.pop("conjugate", False):
                node.meta.pop("assignment", None)
                node.meta.pop("review", None)
                node.selection.all = True
                node.selection.entities = []
                node.selection.sig = {}
        node.props.update(fields)
    else:
        ph = (species_owner(model, state["ids"], change.species_interface, node)
              if kind.startswith("tds.") else comp.child("physics."+kind.split(".")[0]))
        require(ph, "missing-interface")
        if kind == "tds.reac" and variant == "conversion":
            require(supports_species_conversion(model) and ph.get("species") == "c2", "species-conversion-requires-pair")
        if kind == "optics.medium":
            scope_kind = variant or "background"
            require(not node or variant_of(node) == scope_kind, "optical-medium-scope")
            if scope_kind == "background":
                node = ph.child(kind)
            else:
                numbers = {item["number"] for item in selected}
                require(not any(other is not node and other.kind == kind and other.meta.get("assignment")
                                and numbers.intersection(other.selection.entities) for other in ph.children),
                        "optical-medium-overlap")
                node = node or builder.add_feature(model, ph, kind)
        elif kind == "pde.cfeq":
            scope_kind = variant or "background"
            require(not node or variant_of(node) == scope_kind, "pde-coefficient-scope")
            node = ph.child(kind) if scope_kind == "background" else node or builder.add_feature(model, ph, kind)
        elif kind == "acpr.start":
            node = ph.child(kind) or builder.add_feature(model, ph, kind)
            node.selection.all = True
        elif kind in INITIAL or kind in ("beam.section", "shell.section", "plate.lemm", "tds.tp"):
            node = ph.child(kind)
        else:
            node = node or builder.add_feature(model, ph, kind)
        node.props.update(fields)
        if kind in ("spf.init", "spf.inlet", "spf.wall") and comp.get("sdim") in ("2D", "2Daxi"):
            node.meta["ke_inputs"] = turbulent(comp)
        if kind == "optics.medium":
            from . import optical
            optical.set_index(node, change.library, change.index_card)
            optical.set_phase(node, change.volume_phase)
            optical.set_medium_loss(node, medium_loss)
            if medium_scattering is not None or "medium_scattering" in change.model_fields_set:
                optical.set_medium_scattering(node, medium_scattering)
        if kind == "optics.raysrc":
            from . import optical
            optical.set_table(node, change.rays)
        if kind == "acpr.imp" and "acoustic_impedance" in change.model_fields_set:
            if table := change.acoustic_impedance:
                require(table.citation.strip(), "invalid-impedance-table")
                try:
                    acoustics.impedance_samples(table.samples_hz, [row[0] for row in table.samples_hz])
                except ValueError as exc:
                    raise Error("invalid-impedance-table", reason=str(exc)) from exc
                node.meta["acoustic_impedance"] = table.model_dump()
            else:
                node.meta.pop("acoustic_impedance", None)
        if kind in ("optics.surfsrc", "optics.regsrc") and "source_spectrum" in change.model_fields_set:
            from . import optical
            optical.set_source_spectrum(node, change.source_spectrum)
        if kind in VARIANTS and kind != "optics.medium":
            choice = variant or next(iter(VARIANTS[kind]))
            if kind == "acpr.swr":
                if choice == "radiating":
                    node.props.update(incident="none", dir="+z", p0="1[Pa]")
                else:
                    node.props.update(incident="plane", dir=INCIDENT_DIRECTIONS[choice])
            elif kind == "optics.regsrc":
                node.props["angular"] = choice
                node.meta["vectors"] = {k:node.props.pop(k) for k in fields if k in REGION_FIELDS}
            elif kind == "optics.surfsrc":
                node.props.update(angular="normal" if choice=="exitance" else choice,
                                  power_kind="exitance" if choice=="exitance" else "total")
                node.meta.pop("emitting_domain", None)
                node.props["medium"] = ""
                if change.emitting_domain is not None:
                    node.meta["emitting_domain"] = change.emitting_domain
                    node.props["medium"] = str(change.emitting_domain)
            elif kind == "optics.detector":
                node.props["measurement"] = choice
            elif kind == "optics.finish":
                from . import optical
                node.props["finish"] = choice
                optical.set_coating(node, change.coating)
            elif kind == "cd.ies":
                node.props.update(kin=choice.removeprefix("film_"), film_on=choice.startswith("film_"))
            elif kind == "cd.es":
                require(not node.child("cd.er") or not choice.endswith("primary"), "remove-competing-reactions")
                node.meta["pulse"] = choice == "moving_pulse_primary"
                node.props.update(moving=choice.startswith("moving_"),
                                  kin=choice.removeprefix("moving_").removeprefix("pulse_").removeprefix("current_").removeprefix("avg_").removeprefix("film_"), film_on=choice.startswith("film_"),
                                  control="current" if choice.startswith("current_") else "avg_current" if choice.startswith(("avg_", "moving_avg_", "moving_pulse_")) else "potential")
            elif kind == "tds.tp":
                if change.variant or not node.meta.get("configured"):
                    computed = choice.startswith("flow_")
                    require(not computed or comp.child("physics.spf"), "flow-interface-required")
                    migration = choice == "migration"
                    require(not migration or comp.child("physics.cd"), "electrolyte-interface-required")
                    node.props.update(usrc="spf" if computed else "user", mig=migration)
                    if migration:
                        node.props.update(ux="0", uy="0", uz="0")
                    ph.props["stab"] = choice.endswith("supg")
            elif kind == "pde.cfeq":
                node.props["scope"] = choice
            elif kind == "spf.inlet":
                if choice in ("normal", "field"):
                    node.props.update(type="velocity", spec=choice)
                else:
                    node.props["type"] = choice
            elif kind == "spf.outlet":
                node.props["normal"] = choice == "normal"
            elif kind == "spf.wall":
                node.props["cond"] = choice
            elif kind == "shell.symmetry":
                node.props["axis"] = choice
            elif kind == "plate.disp":
                node.props.update(type=choice, **{"on"+axis: axis in choice.split("_") for axis in ("w","thx","thy")})
            elif kind == "solid.disp":
                node.props.update({"on"+axis: axis in choice for axis in "xyz"})
            else:
                node.props["type"] = choice
    if "inlet_turbulence" in change.model_fields_set:
        from . import foam

        override = change.inlet_turbulence
        require(kind == "spf.inlet", "inlet-settings-required")
        if override is None:
            node.meta.pop("inlet_turbulence", None)
        else:
            study = model.studies()[0] if foam_study(model) else None
            turbulence = foam.turbulence_settings(comp.child("physics.spf"), study)
            require(turbulence, "openfoam-rans-required")
            spalart = turbulence["closure"] == "spalart_allmaras"
            require(spalart == (override.method == "modified_viscosity_ratio"), "inlet-turbulence-model-mismatch")
            if spalart:
                require(override.viscosity_ratio is not None and override.viscosity_ratio <= 1000
                        and override.intensity is None and override.k is None and override.dissipation is None
                        and override.length_m is None and override.speed_m_s is None
                        and override.length_source == "inherit", "invalid-inlet-turbulence")
            elif override.method in ("intensity", "viscosity_ratio"):
                require(override.k is None and override.dissipation is None, "invalid-inlet-turbulence")
                pressure = node.get("type") == "pressure"
                require(override.speed_m_s is None or pressure, "pressure-inlet-required")
                if override.method == "intensity":
                    require(override.viscosity_ratio is None, "invalid-inlet-turbulence")
                    require((override.length_source != "manual" or override.length_m is not None)
                            and (override.length_source != "hydraulic" or override.length_m is None),
                            "invalid-turbulence-length")
                else:
                    require(override.viscosity_ratio is not None and override.length_m is None
                            and override.length_source == "inherit", "invalid-inlet-turbulence")
                    require(not pressure or override.speed_m_s is not None, "turbulence-reference-speed-required")
            else:
                require(override.k is not None and override.dissipation is not None
                        and override.intensity is None and override.length_m is None
                        and override.speed_m_s is None and override.length_source == "inherit"
                        and override.viscosity_ratio is None,
                        "invalid-inlet-turbulence")
            node.meta["inlet_turbulence"] = override.model_dump(exclude_none=True)
    if change.repair_named is not None:
        name = change.repair_named
        group = state["selections"].get(name)
        require(selected and change.node and change.named is None and group
                and node.meta.get("review", {}).get("named") == name
                and group["level"] == spec["level"] and group["source"]["component"] == scope["source"]["component"],
                "stale-selection")
        state["selections"][name] = dict(source=scope["source"], level=spec["level"], entities=selected)
        require(len(encode(state["selections"]).encode()) <= 512 << 10, "selection-limit")
        selection_changed(state, model, name, dict(scope["source"], prefix=scope["prefix"], entities=scope["entities"]))
    if selected:
        sel = node.selection
        if kind in ("local.size", "mesh.distribution"):
            sel.level = spec["level"]
        require(sel.level == spec["level"] and (not node.type.selection_locked or
                kind in ("spf.wall", "optics.medium", "pde.cfeq") and not node.meta.get("default")), "selection-locked")
        bind_selection(node, scope, selected, change.repair_named or change.named)
    node.meta["configured"] = True
    return node


def bind_selection(node, scope, selected, named=None):
    node.selection.all = False
    node.selection.entities = [item["number"] for item in selected]
    node.selection.sig = {str(item["number"]): item["signature"] for item in selected}
    node.meta.pop("review", None)
    node.meta["assignment"] = dict(source=scope["source"], named=named, membership=digest(selected))


def stationary_coupling(model):
    """Effective outer Elmer controls, distinct from each solver's inner loop."""
    if not model.studies() or foam_study(model):
        return None
    step = model.studies()[0].child("study.stationary")
    comp = model.component
    if not step or comp.child("physics.tds") or turbulent(comp):
        return None
    stack = any(n.kind == "cd.ies" and n.meta.get("assignment") for n in comp.walk())
    if not stack and not any(n.enabled and n.kind in COUPLINGS for n in comp.walk()):
        return None
    minimum = 60 if stack else 2
    coupling = comp.child("multiphysics")
    heating = coupling and coupling.child("mp.ech")
    if stack and heating and heating.enabled and heating.get("solid_heat") and not step.meta.get("coupling_set"):
        return dict(minimum=minimum, iterations=120, tolerance=1e-9, relaxation=.35)
    return dict(minimum=minimum, iterations=max(minimum, int(step.get("coupling", 30))),
                tolerance=float(step.get("coupling_tol", "1e-6")) if not stack or step.meta.get("coupling_set") else 1e-9,
                relaxation=float(step.get("coupling_relax", "1")))


def physics_lifecycle(model, node):
    """Describe deletion of an interface and its explicit study dependencies."""
    interfaces = builder.physics_nodes(model)
    if len(model.components()) != 1 or len(model.studies()) > 1:
        return None
    study = next(iter(model.studies()), None)
    saved_step = study and study.child("study.stationary")
    mp = model.component.child("multiphysics")
    coupling = coupling_for([n.kind[8:] for n in interfaces])
    transport = {n.kind for n in interfaces} == {"physics.spf", "physics.tds"}
    species_pair = len(dissolved_species(model)) == 2
    if len(interfaces) > 1 and not (transport or species_pair) and (not coupling or study and not saved_step
                                and not (coupling in ("mp.jh", "mp.nitf") and study.child("study.time"))
                                and not (coupling == "mp.ih" and study.child("study.freq"))):
        return None
    if mp and (not coupling or [n.kind for n in mp.children] != [coupling]):
        return None
    if node.kind in COUPLINGS and mp and node in mp.children:
        effects = ["Retain both physics interfaces and their assignments."]
        if saved_step:
            effects.append("Clear coupled solver settings in the stationary study.")
        effects.append("Add the coupling again before solving these interfaces.")
        return dict(enabled=node.enabled, effects=effects)
    if node not in interfaces:
        return None
    children = len(node.children)
    effects = [f"Remove {children} child settings and assignments with the interface."] if children else []
    if mp:
        effects.append(f"Remove {mp.children[0].label} and its coupled solver settings.")
    survivors = [n.label for n in interfaces if n is not node]
    for survivor in survivors:
        effects.append(f"Retain {survivor} and its assignments.")
    if species_pair and node.kind == "physics.tds" and node.get("species", "c") == "c":
        effects.append("Use c for the remaining species in future studies. Saved solutions keep their original fields.")
        if any(reaction.get("type") == "conversion" for ph in interfaces if ph is not node
               for reaction in ph.children if reaction.kind == "tds.reac"):
            effects.append("Remove the conversion that consumes the first species.")
    if transport and node.kind == "physics.spf" and any(
            ph.child("tds.tp").get("usrc") == "spf" for ph in dissolved_species(model)):
        effects.append("Keep diffusivity. Set a prescribed velocity in each affected Transport Properties editor.")
    if study and study.child("study.time") and (transport or species_pair or coupling == "mp.nitf"
                                               or coupling == "mp.jh" and node.kind == "physics.ec"):
        effects.append("Keep the time schedule and solver settings for the remaining physics.")
        if node.kind == "physics.spf" and study.meta.get("particle"):
            effects.append("Clear particle release settings.")
    elif study and not saved_step:
        effects.append(f"Remove {study.label} and its physics-specific study settings.")
    elif saved_step:
        effects.append(f"Keep the stationary step in {study.label} and clear solver settings for this interface.")
    if saved_step and node.kind == "physics.spf" and (foam_study(model) or study.meta.get("particle")):
        effects.append("Clear OpenFOAM and particle release settings from the stationary study.")
    return dict(effects=effects, enabled=node.enabled)


def clear_coupling_controls(step):
    if step:
        for prop in step.type.props:
            if prop.key in ("coupling", "coupling_tol", "coupling_relax"):
                step.props[prop.key] = prop.default
        step.meta.pop("coupling_set", None)


def remove_coupling(model, node):
    require(not node.meta.get("default"), "protected-node")
    require(physics_lifecycle(model, node) is not None, "resolve-physics-dependencies")
    for study in model.studies():
        clear_coupling_controls(study.child("study.stationary"))
    model.component.remove(node.parent)
    return model.component


def remove_physics(model, node, *, projected=False):
    require(physics_lifecycle(model, node) is not None, "resolve-physics-dependencies")
    component = model.component
    mp = component.child("multiphysics")
    paired = len(builder.physics_nodes(model)) > 1
    species_pair = len(dissolved_species(model)) == 2
    if model.studies():
        study = model.studies()[0]
        step = study.child("study.stationary")
        if paired and study.child("study.time") and (species_pair or node.kind == "physics.ec" or component.child("physics.spf")):
            step = study.child("study.time")
        if step is None:
            study.parent.remove(study)
        else:
            step.props.get("physics", {}).pop(node.tag, None)
            if paired and step.kind == "study.stationary":
                clear_coupling_controls(step)
            solvers = study.child("study.solvers")
            if solvers:
                for cfg in list(solvers.children):
                    if cfg.get("physics") == node.tag:
                        solvers.remove(cfg)
            if node.kind == "physics.spf":
                study.props["backend"] = "elmer"
                for key in ("foam_options", "block_size_m", "particle"):
                    study.meta.pop(key, None)
    if mp:
        component.remove(mp)
    if node.kind == "physics.spf":
        for ph in dissolved_species(model):
            law = ph.child("tds.tp")
            if law.get("usrc") == "spf":
                law.props.update(usrc="user", ux="0", uy="0", uz="0")
                law.meta.pop("configured", None)
    has_enclosure = node.kind == "physics.ht" and bool(enclosure_nodes(component))
    component.remove(node)
    if has_enclosure and not linear_mesh(component):
        component.child("mesh").props["order"] = "2"
    if not projected and node.kind == "physics.tds" and node.get("species", "c") == "c":
        if survivor := component.child("physics.tds"):
            for reaction in list(survivor.children):
                if reaction.kind == "tds.reac" and reaction.get("type") == "conversion":
                    survivor.remove(reaction)
            survivor.props["species"] = "c"
    return component


def independent_physics(model, omitted):
    """Return the surviving interface only when this study and mesh can run it alone."""
    interfaces = builder.physics_nodes(model)
    if (len(interfaces) != 2 or len(model.studies()) != 1 or foam_study(model)
            or not physics_lifecycle(model, omitted)):
        return None
    active = next(ph for ph in interfaces if ph is not omitted)
    if not active.enabled:
        return None
    if model.studies()[0].child("study.time"):
        dimension = model.component.get("sdim")
        if "time" not in study_options([active.kind[8:]], dimension) or (
                active.kind == "physics.spf" and dimension == "2D"):
            return None
    if active.kind == "physics.tds" and (active.child("tds.tp").get("usrc") == "spf"
                                         or tds_conversions(active)):
        return None
    if omitted.kind == "physics.spf" and linear_mesh(model.component):
        return None
    if omitted.kind == "physics.ht" and conjugate_heat(model.component):
        return None
    dependent = {"physics.ec": "sigma", "physics.spf": "mu"}.get(active.kind)
    if dependent and any(
            re.fullmatch(r"\s*[A-Za-z]\w*\(\s*T\s*\)\s*", str(m.get("values", {}).get(dependent, "")))
            for m in model.component.child("materials").children):
        return None
    return active


def solve_model(model):
    """Project a disabled member out of the worker copy only. Keep the authored graph intact."""
    from copy import deepcopy

    off = next((ph for ph in builder.physics_nodes(model) if not ph.enabled), None)
    if not off or not independent_physics(model, off):
        return model
    projected = deepcopy(model)
    dependent = {"physics.ec": "sigma", "physics.spf": "mu"}.get(off.kind)
    if dependent:
        for material in projected.component.child("materials").children:
            values = material.props.get("values", {})
            if not re.fullmatch(r"\s*[A-Za-z]\w*\(\s*T\s*\)\s*", str(values.get(dependent, ""))):
                continue
            del values[dependent]
            overrides = material.meta.get("source", {}).get("overrides", [])
            if dependent in overrides:
                overrides.remove(dependent)
    remove_physics(projected, projected.by_tag(off.tag), projected=True)
    if not projected.studies():
        return model
    if projected.studies()[0].child("study.time"):
        sync_times(projected)
    return projected


def solve_scope(model, projected, ids):
    if projected is model:
        return None
    retained = builder.physics_nodes(projected)[0]
    removed = next(n for n in builder.physics_nodes(model) if not n.enabled)
    mp = model.component.child("multiphysics")
    return dict(active=retained.label, active_id=ids[retained.tag], disabled=removed.label,
                node=ids[removed.tag], interface=removed.kind[8:], coupling=mp.children[0].label if mp and mp.children else None)


def configure_flow(model, change):
    require(model.components() and model.component.child("physics.spf"), "flow-interface-required")
    from . import foam
    from ..core.physics import flow_title
    ph = model.component.child("physics.spf")
    studies = model.studies()
    require(len(studies) <= 1, "ambiguous-flow-study")
    study = studies[0] if studies else None
    dimension = model.component.get("sdim")
    ras = change.turbulence.model_dump(exclude_unset=True) if change.turbulence else None
    require((change.formulation == "rans") == bool(ras), "invalid-flow-formulation")
    if ras:
        require(dimension in ("2D", "3D") and formulations.route(model) == "spf",
                "openfoam-single-phase-required")
        spalart = ras["closure"] == "spalart_allmaras"
        require(spalart or ras.get("modified_viscosity_ratio") is None, "invalid-flow-formulation")
        require(dimension != "3D" or spalart or ras.get("length_m") is not None or ras.get("length_rule") == "hydraulic",
                "spatial-turbulence-length-required")
        if study:
            require(study.child("study.stationary") or study.child("study.time"), "flow-study-required")
            version = foam.study_version(study) if foam_study(model) else foam.default_version(dimension, ras)
            require(version == "14" or not foam.requires_foundation14(dimension, ras),
                    "turbulence-model-requires-foundation-14")
            study.props["backend"] = "openfoam"
            options = study.meta.setdefault("foam_options", {})
            options["version"] = version
            options.pop("turbulence", None)
        ph.meta["foam_turbulence"] = ras
    else:
        if change.formulation == "k_epsilon":
            require(dimension == "2D", "planar-component-required")
            require(formulations.route(model) == "spf", "laminar-flow-required")
        if foam_study(model) and change.formulation != "laminar":
            require(not (study.child("study.time") and dimension == "2D"), "transient-openfoam-required")
            study.props["backend"] = "elmer"
            study.meta.pop("foam_options", None)
            study.meta.pop("block_size_m", None)
        if study:
            study.meta.get("foam_options", {}).pop("turbulence", None)
        ph.meta.pop("foam_turbulence", None)
    ph.props["turbulence_model"] = "k_epsilon" if change.formulation == "k_epsilon" else "laminar"
    ph.props["stokes"] = change.formulation == "stokes"
    if ph.label in ("Single-Phase Flow", "Laminar Flow", "Stokes Flow", "Turbulent Flow"):
        ph.label = flow_title(ph)
    return ph


_STEP_INPUTS = {
    "stationary": (("coupling", "coupling_tol", "coupling_relax"), ("coupling_set",)),
    "time": (("substeps", "bdf", "coupling"),
             ("interval", "outputs", "sine_frequency", "monitor_enabled", "heat_monitors", "initial_temperature_run")),
    "freq": ((), ("frequencies",)),
    "eigen": (("analysis", "neig"), ("shift",)),
}


def study_alternatives(model, scope):
    """A reversible Elmer step change must not change backend or drop a sweep."""
    if len(model.studies()) != 1 or foam_study(model):
        return []
    study, comp = model.studies()[0], model.component
    steps = builder.study_steps(study)
    if len(steps) != 1 or study.get("backend", "elmer") != "elmer":
        return []
    current = steps[0].kind.removeprefix("study.")
    dimension = comp.get("sdim")
    active = [ph.kind[8:] for ph in builder.physics_nodes(model)]
    finite = "solid" in active and comp.child("physics.solid").get("nlgeom")
    options = study_options(active, dimension, finite)
    if active in (["beam"], ["shell"], ["acpr"]) or active == ["solid"] and "freq" in options:
        if active == ["solid"] and scope and not conforming_domains(scope):
            options = ["stationary"]
        return [dict(kind=target, **({"blocked": "Clear the parameter sweep to switch study type."}
                                    if study.meta.get("sweep", {}).get("axes") else {}))
                for target in options if target != current]
    if current not in ("stationary", "time") or "time" not in options:
        return []
    if ("cd" in active or "cir" in active or comp.child("definitions").child("dg.pnmv")
            or "spf" in active and (turbulent(comp)
                                    or dimension == "2D" and not {"tds", "ht"}.intersection(active)
                                    and current == "stationary")):
        return []
    target = "stationary" if current == "time" else "time"
    option = dict(kind=target)
    if study.meta.get("sweep", {}).get("axes"):
        option["blocked"] = "Clear the parameter sweep to switch to Time Dependent."
    return [option]


def change_study(state, model, change):
    require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
    require(any(option["kind"] == change.kind and "blocked" not in option
                for option in study_alternatives(model, state.get("science"))), "incompatible-study")
    study = model.studies()[0]
    old, = builder.study_steps(study)
    previous = old.kind.removeprefix("study.")
    # Keep only authored controls. Recompute solver times and the active physics
    # table from current parameters and interfaces, including after model edits.
    inactive = study.meta.setdefault("inactive_steps", {})
    if legacy := study.meta.pop("inactive_step", None):
        inactive.setdefault(legacy["kind"], legacy)
    saved = inactive.pop(change.kind, {})
    signature = sorted(p.tag for p in builder.physics_nodes(model))
    props, meta = _STEP_INPUTS[previous]
    inactive[previous] = dict(interfaces=signature,
        props={k: old.props[k] for k in props if k in old.props},
        meta={k: old.meta[k] for k in meta if k in old.meta})
    study.remove(old)
    step = builder.add_step(model, study, change.kind)
    if saved.get("interfaces") == signature:
        props, meta = _STEP_INPUTS[change.kind]
        step.props.update({k: v for k, v in saved["props"].items() if k in props})
        step.meta.update({k: v for k, v in saved["meta"].items() if k in meta})
    return study


def apply(state, model, change, lookup):
    if change.op == "change-study":
        return change_study(state, model, change)
    if change.op == "configure-sweep":
        from . import sweeps
        return sweeps.configure(state, model, change)
    if change.op == "wizard":
        require(not model.studies() and not list(builder.physics_nodes(model)), "existing-study-or-physics")
        prepare(state, model, lookup(change.build))
        if change.physics == "joule":
            add_interface(model, "ec")
        add_interface(model, "ht")
        if change.physics == "joule":
            add_interface(model, "mp.jh")
        if change.stationary:
            add_interface(model, "stationary")
        return model.component.child("materials")
    if change.op == "guided-model":
        require(not model.studies() and not builder.physics_nodes(model), "existing-study-or-physics")
        options = guided_options(change.dimension)
        choice = next((item for item in options if item["interfaces"] == change.interfaces), None)
        require(choice and (change.study is None or change.study in choice["studies"]), "incompatible-guided-model")
        if model.components():
            require(len(model.components()) == 1 and model.component.get("sdim") == change.dimension,
                    "incompatible-dimension")
        else:
            require(not change.build, "missing-component")
            builder.add_component(model, change.dimension)
        if change.build:
            prepare(state, model, lookup(change.build))
        for kind in change.interfaces:
            insert_interface(model, kind)
        if coupling := choice["coupling"]:
            add_interface(model, coupling)
        if change.study:
            add_interface(model, change.study)
        return model.component.child("materials" if change.build and change.interfaces else "geometry")
    if change.op == "prepare":
        return prepare(state, model, lookup(change.build))
    if change.op == "interface":
        if change.second_species:
            require(change.kind == "tds" and not change.also and not change.flow and can_add_second_species(model),
                    "independent-species-study-required")
            first, = dissolved_species(model)
            second = builder.add_physics(model, "tds")
            if model.component.child("physics.spf"):
                second.child("tds.tp").props["usrc"] = "spf"
            if second.label == first.label:
                second.label = model.new_label(node_type("physics.tds").title, model.component)
            return second
        if change.also:
            require(change.kind in INTERFACES and change.also in INTERFACES
                    and not builder.physics_nodes(model) and not model.studies()
                    and compatible([change.kind, change.also]), "unsupported-combination")
        require(change.flow is None or change.kind == "spf" and change.also is None,
                "flow-interface-required")
        node = insert_interface(model, change.kind)
        if change.flow:
            configure_flow(model, change.flow)
        return insert_interface(model, change.also) if change.also else node
    if change.op == "add-ray-analysis":
        scope = current(state, model)
        require(model.component.get("sdim") == "3D" and formulations.route(model) == "spf",
                "ray-analysis-requires-3d-flow")
        for node in (*builder.physics_nodes(model), *model.studies()):
            node.parent.remove(node)
        if coupling := model.component.child("multiphysics"):
            coupling.parent.remove(coupling)
        insert_interface(model, "optics")
        study = insert_interface(model, "raytrace")
        if change.window:
            configure_windows(state, model, scope, change.window)
        return study
    if change.op == "configure-optics":
        from . import optical
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        step = model.studies()[0].child("study.raytrace")
        require(step is not None, "ray-optics-required")
        optical.configure(step, change)
        if change.search:
            from .optical_search import validate_search
            validate_search(model, state["ids"], change.search)
        return step
    if change.op == "configure-frequency":
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        step = model.studies()[0].child("study.freq")
        require(step is not None, "frequency-study-required")
        step.meta["frequencies"] = change.frequencies
        return step
    if change.op == "configure-eigen":
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        step = model.studies()[0].child("study.eigen")
        require(step is not None, "eigen-study-required")
        step.meta["shift"] = change.shift
        step.props.update(neig=change.modes, analysis=change.analysis)
        return step
    if change.op in ("configure-time", "configure-motion", "configure-dynamics"):
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        step = model.studies()[0].child("study.time")
        require(step is not None, "time-study-required")
        step.meta.update(interval=change.interval, outputs=change.outputs)
        route = formulations.route(model)
        dynamic = route in ("solid", "beam", "shell")
        require(dynamic == (change.op == "configure-dynamics"), "unsupported-combination")
        if change.op == "configure-time" and change.monitor is not None:
            require(monitor_field(solve_model(model)), "monitor-unavailable")
            step.meta["monitor_enabled"] = change.monitor
        if change.op == "configure-time" and foam_study(model):
            from .foam import free_surface
            require(not free_surface(model.studies()[0]) or change.bdf == "1", "free-surface-time-method")
        if change.op == "configure-time" and "initial_temperature_run" in change.model_fields_set:
            from . import temperature_restart
            if change.initial_temperature_run:
                require(temperature_restart.supported(model), "initial-temperature-unavailable")
                step.meta["initial_temperature_run"] = change.initial_temperature_run
            else:
                step.meta.pop("initial_temperature_run", None)
        if change.op == "configure-time" and change.heat_monitors is not None:
            if change.heat_monitors:
                choices = {state["ids"][n.tag]: n.tag for n in eligible_heat_monitors(solve_model(model), current(state, model))}
                require(len(set(change.heat_monitors)) == len(change.heat_monitors)
                        and set(change.heat_monitors) <= choices.keys(), "heat-monitor-selection")
                step.meta["heat_monitors"] = [choices[n] for n in change.heat_monitors]
            else:
                step.meta.pop("heat_monitors", None)
        step.props["substeps"] = change.substeps
        motion = "motion" in step.meta
        solid = model.component.child("physics.solid")
        require(motion == (change.op == "configure-motion"), "unsupported-combination")
        if motion:
            step.meta["motion"] = dict(integrator=change.integrator, cfl=change.cfl)
        elif dynamic:
            require(route == "solid" or change.sine_frequency is None, f"{route}-drive-table-required")
            step.meta["sine_frequency"] = change.sine_frequency
        elif not (solid and solid.enabled and maxwell_materials(solid)):
            step.props["bdf"] = change.bdf
        return step
    if change.op == "configure-solid":
        require(model.components() and model.component.child("physics.solid") and (
            formulations.route(model) == "solid" or model.component.get("sdim") == "2D"), "solid-interface-required")
        ph = model.component.child("physics.solid")
        dimension = model.component.get("sdim")
        choices = {
            "2D": ("plane-strain", "plane-stress", "finite-plane-strain", "finite-plane-stress"),
            "2Daxi": ("axisymmetric", "finite-axisymmetric"),
            "3D": ("small-strain", "finite-deformation"),
        }
        mode = change.kinematics
        require(mode in choices[dimension], "unsupported-kinematics")
        finite = mode.startswith("finite-")
        if finite:
            require(formulations.route(model) == "solid", "small-strain-required")
            require(not model.studies() or model.studies()[0].child("study.stationary"), "stationary-required")
        if change.finite_material is not None:
            require(finite, "finite-kinematics-required")
            require(mode != "finite-plane-stress" or change.finite_material != "neo-hookean",
                    "neo-hookean-plane-stress-unavailable")
            ph.props["finite_material"] = change.finite_material
        elif mode == "finite-plane-stress":
            ph.props["finite_material"] = "saint-venant-kirchhoff"
        if dimension == "2D":
            ph.props["plane"] = mode.removeprefix("finite-").removeprefix("plane-")
        ph.props["nlgeom"] = finite
        return ph
    if change.op == "flow-backend":
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        study = model.studies()[0]
        timed_flow = study.child("study.time")
        dimension = model.component.get("sdim")
        require(dimension in ("2D", "3D") and formulations.route(model) == "spf"
                and (study.child("study.stationary") or timed_flow), "flow-study-required")
        from . import foam
        ph = model.component.child("physics.spf")
        if change.backend == "openfoam":
            ras = (change.turbulence.model_dump(exclude_unset=True) if change.turbulence else None) if (
                "turbulence" in change.model_fields_set) else foam.turbulence_settings(ph, study)
            require(not ras or ras["closure"] == "spalart_allmaras" or ras.get("modified_viscosity_ratio") is None,
                    "invalid-flow-formulation")
            if dimension == "2D" or change.distribution:
                require(not model.component.child("mesh").child("mesh.distribution"), "remove-gmsh-distribution")
                require(not model.component.child("mesh").child("mesh.bl"), "remove-boundary-layers")
            if dimension == "3D":
                require(ras is None or ras["closure"] == "spalart_allmaras"
                        or ras.get("length_m") is not None or ras.get("length_rule") == "hydraulic",
                        "spatial-turbulence-length-required")
            require(change.cell_size_m is None or change.distribution is None, "choose-one-block-sizing")
            if change.distribution:
                grid = change.distribution
                require((dimension == "3D") == (grid.nz is not None)
                        and (grid.nz is not None or grid.expansion_z is None), "block-distribution-dimension")
                require(grid.nx*grid.ny*(grid.nz or 1) <= 100000, "block-mesh-limit")
                require(grid.expansion_y == 1 or (grid.ny >= 4 and grid.ny % 2 == 0), "even-y-distribution-required")
                require(grid.expansion_z in (None, 1) or (grid.nz >= 4 and grid.nz % 2 == 0),
                        "even-z-distribution-required")
            require(not ph.get("stokes") and (not turbulent(model.component) or ras),
                    "incompatible-flow-formulation")
            if change.version:
                version = change.version
            elif study.get("backend") == "openfoam":
                version = foam.study_version(study)
            else:
                version = foam.default_version(dimension, ras)
            tank = (change.free_surface.model_dump() if change.free_surface else None) if (
                "free_surface" in change.model_fields_set) else foam.free_surface(study)
            if tank:
                require(timed_flow and not ras and version == "14", "free-surface-foundation")
                require(change.numerics is None or (change.numerics.nonorthogonal == 0 and
                        change.numerics.outer_correctors in (None, 1)), "free-surface-corrections")
                timed_flow.props["bdf"] = "1"
            require(version == "14" or not foam.requires_foundation14(dimension, ras),
                    "turbulence-model-requires-foundation-14")
            if settings := change.numerics:
                unused = ((settings.residual_tolerance, settings.iterations, settings.relaxation) if timed_flow
                          else (settings.pressure_correctors, settings.outer_correctors))
                require(not any(value is not None for value in unused), "incompatible-flow-numerics")
            study.meta["block_size_m"] = change.cell_size_m
            options = change.model_dump(exclude={"op", "study", "backend", "turbulence"})
            if change.distribution:
                options["distribution"] = change.distribution.model_dump(exclude_none=True)
            if tank:
                options["free_surface"] = tank
            else:
                options.pop("free_surface", None)
            if ras or "foam_turbulence" in ph.meta or "turbulence" in change.model_fields_set:
                ph.meta["foam_turbulence"] = ras
            if ras:
                ph.props.update(turbulence_model="laminar", stokes=False)
            if "numerics" not in change.model_fields_set:
                options["numerics"] = study.meta.get("foam_options", {}).get("numerics")
            study.meta["foam_options"] = dict(options, version=version)
        else:
            require(not timed_flow or dimension == "3D", "transient-openfoam-required")
            require(not foam.turbulence_settings(ph, study), "select-elmer-flow-formulation-first")
            require(change.cell_size_m is None and change.turbulence is None and change.distribution is None
                    and change.version is None and change.processes is None and change.numerics is None
                    and change.free_surface is None,
                    "unsupported-openfoam-settings")
            study.meta.pop("foam_options", None)
            study.meta.pop("block_size_m", None)
        study.props["backend"] = change.backend
        return study
    if change.op == "configure-flow":
        return configure_flow(model, change)
    if change.op == "remove-input":
        target = domain.resolve(model, state["ids"], change.node)
        if target.kind.startswith("physics."):
            return remove_physics(model, target)
        if target.kind in COUPLINGS:
            return remove_coupling(model, target)
    scope = current(state, model)
    ref = getattr(change, "node", None)
    node = domain.resolve(model, state["ids"], ref) if ref else None
    if change.op == "configure-trace":
        from .fields import release_settings

        require(model.component.get("sdim") == "3D", "unsupported-planar-feature")
        require(model.component.child("physics.spf") and model.studies(), "flow-study-required")
        study = model.studies()[0]
        if change.release:
            require(not conjugate_heat(model.component), "conjugate-no-particles")
            study.meta["particle"] = release_settings(change.release)
        else:
            study.meta.pop("particle", None)
        return study
    if change.op == "configure-coupling":
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        controls = stationary_coupling(model)
        require(controls is not None, "stationary-coupling-required")
        require(change.iterations >= controls["minimum"], "coupling-iteration-minimum", minimum=controls["minimum"])
        step = model.studies()[0].child("study.stationary")
        step.props.update(coupling=change.iterations, coupling_tol=str(change.tolerance),
                          coupling_relax=str(change.relaxation))
        step.meta["coupling_set"] = True
        return step
    if change.op == "configure-solver":
        require(model.studies() and state["ids"][model.studies()[0].tag] == change.study, "missing-study")
        study = model.studies()[0]
        require(not foam_study(model), "elmer-flow-required")
        require(not study.child("study.freq"), "fixed-harmonic-solver")
        require(not study.child("study.eigen"), "fixed-eigensolver")
        require(change.interface == "tds" or not change.species_interface, "unsupported-species-interface")
        ph = (species_owner(model, state["ids"], change.species_interface) if change.interface == "tds"
              else model.component.child("physics."+change.interface))
        require(ph is not None, "missing-interface")
        configs = builder.ensure_solver_configs(model, study)
        cfg = next(n for n in configs.children if n.get("physics") == ph.tag)
        cfg.props.update(lin=change.linear, iter=change.method, tol=str(change.tolerance),
                         maxit=change.iterations, nl_tol=str(change.nonlinear), nl_maxit=change.limit)
        if change.load_increments is not None:
            require(change.interface == "solid" and ph.get("nlgeom") and study.child("study.stationary")
                    and formulations.route(model) == "solid", "finite-stationary-study-required")
            cfg.meta["load_increments"] = change.load_increments
        return cfg
    if change.op == "define":
        return definitions.define(model, node, change)
    if change.op == "remove-input":
        require(not node.meta.get("default"), "protected-node")
        require(node.kind in (*BOUNDARY, *DOMAIN, "cd.er", "cir.resistor", "optics.medium", "optics.raysrc", "optics.regsrc", "pde.cfeq", "material", *definitions.KINDS)
                or kind_of(node) in ("local.size", "mesh.distribution", "mesh.mapped", "mesh.bl"), "protected-node")
        parent = node.parent
        parent.remove(node)
        if node.kind == "ht.enclosure" and not linear_mesh(model.component):
            model.component.child("mesh").props["order"] = "2"
        if node.kind == "mesh.mapped" and parent.child("mesh.size"):
            model.create("mesh.ftri", parent)
        return parent
    return assign(state, model, scope, change, node)


def expressions(node):
    if node.kind == "material":
        return {k: node.get("values")[k] for k in node.meta["source"]["overrides"]}
    kind = kind_of(node)
    if kind == "mesh.distribution":
        return dict(n=node.meta["count_expression"], ratio=node.get("ratio"))
    if kind == "optics.medium" and node.meta.get("dispersion"):
        return {k: node.get(k) for k in VARIANTS[kind][variant_of(node)] if k != "n"}
    if kind == "optics.regsrc":
        return dict(power=node.get("power"), **node.meta.get("vectors", {}))
    if kind == "mf.coil" and node.ancestor("component").child("physics.cir"):
        return {k: node.get(k) for k in VARIANTS[kind][variant_of(node)] if k != "I"}
    if kind in PROPS and kind.startswith("spf.") and node.ancestor("component").get("sdim") in ("2D", "2Daxi"):
        spec = descriptor(kind, variant_of(node), planar=True, ke=turbulent(node.ancestor("component")) and node.meta.get("ke_inputs"))
        return {p["key"]: node.get(p["key"]) for p in spec["fields"] if node.get(p["key"])}
    if kind in ("solid.bload", "solid.bodyload", "ht.fluid", "pde.cfeq", "tds.tp") and node.ancestor("component").get("sdim") in ("2D", "2Daxi"):
        return {p["key"]: node.get(p["key"]) for p in descriptor(kind, variant_of(node), planar=True)["fields"]}
    return {k: node.get(k) for k in VARIANTS.get(kind, {}).get(variant_of(node), PROPS.get(kind, ()))}


def kinetic_expression(model, env, expr):
    """Validate a law without replacing it by a constant on the private worker."""
    values, dims, funcs = env
    require("eta" not in values and "eta" not in funcs, "reserved-name", field="eta")
    calls = set(re.findall(r"\b([A-Za-z]\w*)\s*\(", expr)) & funcs.keys()
    if calls:
        # Keep expansion bounded when the solver inlines a table for each Newton term.
        require(len(calls) == 1 and expr.strip() == next(iter(calls))+"(eta)", "polarization-call")
        fn = next(n for n in model.global_defs.children if n.get("fname") in calls)
        if fn.kind == "func.interp":
            require(len(fn.get("table")) <= 32, "polarization-table-limit")
    trial = ({**values, "eta": 0.}, {**dims, "eta": (units.unit_dims("V"), False)}, funcs)
    definitions.scalar(expr, trial, "A/m^2", "iexpr")
    symbols = units.free_symbols(expr)
    require("eta" in symbols, "overpotential-required")
    return dict(unit="A/m^2", variable="eta", dependencies=sorted(symbols | calls))


def temperature_table(model, expression, key):
    call = re.fullmatch(r"\s*([A-Za-z]\w*)\(\s*T\s*\)\s*", expression)
    if not call:
        return None
    unit, name = TEMPERATURE_LAWS[key]
    if key == "sigma":
        require({n.kind for n in builder.physics_nodes(model)} == {"physics.ht", "physics.ec"}
                or induction_interfaces(model),
                "electrical-conductivity-needs-heat", field=key)
    if key == "mu":
        require({n.kind for n in builder.physics_nodes(model)} == {"physics.ht", "physics.spf"}
                and not foam_study(model) and not turbulent(model.component),
                "dynamic-viscosity-needs-elmer-heat", field=key)
    table = next((node for node in model.global_defs.children
                  if node.kind == "func.interp" and node.enabled and node.get("fname") == call[1]), None)
    require(table is not None, name+"-temperature-table", field=key)
    xs, ys, dx, dy = definitions.points(table, modeling.parameters(model))
    require(dx == units.unit_dims("K") and dy == units.unit_dims(unit), "dimension", field=key, expected=unit)
    require(xs[0] > 0 and min(ys) > 0, "nonpositive", field=key)
    law = dict(unit=unit, variable="T", interval_K=[xs[0], xs[-1]], dependencies=[call[1]])
    if key in ("Cp", "E"):
        law["samples"] = [[temperature, value] for temperature, value in zip(xs, ys, strict=True)]
    return law


def contact_resistance_table(model, expression):
    name = resistance_table_name(expression)
    if not name:
        return None
    key, unit = "electrical_resistance", "ohm*m^2"
    table = next((node for node in model.global_defs.children
                  if node.kind == "func.interp" and node.enabled and node.get("fname") == name), None)
    require(table is not None, "contact-resistance-temperature-table", field=key)
    temperatures, resistances, dx, dy = definitions.points(table, modeling.parameters(model))
    require(dx == units.unit_dims("K") and dy == units.unit_dims(unit), "dimension", field=key, expected=unit)
    require(temperatures[0] > 0 and min(resistances) > 0, "nonpositive", field=key)
    return dict(unit=unit, variable="T", interval_K=[temperatures[0], temperatures[-1]],
                dependencies=[name], samples=[[t, r] for t, r in zip(temperatures, resistances, strict=True)])


def time_table(model, expression, kind, key, unit, env):
    call = re.fullmatch(r"\s*([A-Za-z]\w*)\(\s*t\s*\)\s*", expression)
    if not call or "t" in env[0]:
        return None
    table = next((node for node in model.global_defs.children
                  if node.kind == "func.interp" and node.enabled and node.get("fname") == call[1]), None)
    category = {"ht": "thermal", "ec": "electrical", "tds": "species",
                "pde": "pde", "solid": "structural", "beam": "structural", "acpr": "acoustic",
                "shell": "shell-edge-load" if kind == "shell.edge_load" else "shell-pressure"}[kind.split(".", 1)[0]]
    require(table is not None, category+"-time-table", field=key)
    times, values, dx, dy = definitions.points(table, modeling.parameters(model))
    require(dx == units.unit_dims("s") and dy == units.unit_dims(unit), "dimension", field=key, expected=unit)
    if kind == "ht.temperature" or (kind, key) in (("ht.heatflux", "h"), ("ht.heatflux", "Text"), ("ht.radiation", "Tamb")):
        require(min(values) > 0, "nonpositive", field=key)
    if kind == "ht.radiation" and key == "eps":
        require(0 <= min(values) <= max(values) <= 1, "range", field=key)
    if kind == "tds.conc":
        require(min(values) >= 0, "negative-concentration", field=key)
    if (kind, key) == ("pde.flux", "q"):
        require(min(values) >= 0, "range", field=key)
    return dict(unit=unit, variable="t", samples=[[time, value] for time, value in zip(times, values, strict=True)],
                dependencies=[call[1]])


def time_tables(interface, facts):
    return [(node, key, law) for node in interface.children if node.enabled
            for key, law in facts.get(node.tag, {}).items() if law.get("variable") == "t"]


def pde_coefficient_domains(interface, domains):
    return {domain_id: node for node in interface.children if node.kind == "pde.cfeq" and node.enabled
            for domain_id in node.selection.resolve(domains)}


def pde_time_tables(interface, facts, domains):
    coefficients = pde_coefficient_domains(interface, domains)
    schedules = []
    for node, key, law in time_tables(interface, facts):
        if node.kind == "pde.cfeq":
            entities = sorted(domain_id for domain_id, equation in coefficients.items() if equation is node)
        else:
            entities = list(node.selection.entities)
        if entities:
            schedules.append((node, key, law, entities))
    return schedules


def check_time_coverage(tables, end, category, issue):
    for node, key, law in tables:
        interval = law["samples"]
        if end is None:
            issue(f"{node.label} uses a time table. Select a time-dependent study.",
                  category+"-time-study", node=node, field=key)
        elif interval[0][0] > 0 or interval[-1][0] < end - 8*math.ulp(end):
            issue(f"{node.label} needs a table that covers 0 to {end:g} s.",
                  category+"-time-coverage", node=node, field=key)


def evaluate(model):
    env, facts = definitions.inspect(model)
    dimension = model.component.get("sdim")
    for n in model.component.walk():
        if n.kind == "pair.identity" and (law := contact_resistance_table(model, n.get("electrical_resistance", "0"))):
            facts.setdefault(n.tag, {})["electrical_resistance"] = law
        if not n.meta.get("configured"):
            continue
        kind = kind_of(n)
        values = {}
        for p in descriptor(kind, variant_of(n), planar=model.component.get("sdim") in ("2D", "2Daxi"), circuit=bool(model.component.child("physics.cir")), ke=turbulent(model.component))["fields"]:
            k = p["key"]
            if k not in expressions(n):
                continue
            expr = expressions(n)[k]
            if kind == "material" and k in TEMPERATURE_LAWS and (law := temperature_table(model, expr, k)):
                values[k] = law
                continue
            if (kind, k) in TIME_TABLE_FIELDS and (law := time_table(model, expr, kind, k, p["unit"], env)):
                values[k] = law
                continue
            if kind == "acpr.start":
                symbols = units.free_symbols(expr)
                coordinates = (symbols-env[0].keys()).intersection("xyz" if dimension == "3D" else "xy")
                length = (units.unit_dims("m"), False)
                sample = ({**env[0], **dict.fromkeys(coordinates, 0.)},
                          {**env[1], **dict.fromkeys(coordinates, length)}, *env[2:])
                value, _ = definitions.scalar(expr, sample, p["unit"], k)
                values[k] = dict(unit=p["unit"], dependencies=sorted(symbols),
                                 **(dict(coordinates=sorted(coordinates)) if coordinates else dict(si=value)))
                continue
            if (kind, k) == ("ec.pot", "V0"):
                spatial_joule = (dimension in ("2D", "2Daxi", "3D") and is_assembly(model)
                                 and {ph.kind for ph in builder.physics_nodes(model)} == {"physics.ec", "physics.ht"})
                if dimension == "2D" or spatial_joule:
                    from studio.core.contact_joule import voltage_program

                    program = voltage_program(expr, spatial=True) if spatial_joule and dimension != "2Daxi" else None
                    multiplier = program[2] if program else None
                    symbols = units.free_symbols(multiplier or expr)
                    coordinates = (symbols-env[0].keys()).intersection("xyz" if dimension == "3D" else "xy")
                    if coordinates or multiplier is not None:
                        length = (units.unit_dims("m"), False)
                        sample = ({**env[0], **dict.fromkeys(coordinates, 0.)},
                                  {**env[1], **dict.fromkeys(coordinates, length)}, *env[2:])
                        if multiplier is None:
                            definitions.scalar(expr, sample, "V", k)
                            values[k] = dict(unit="V", coordinates=sorted(coordinates), dependencies=sorted(symbols))
                        else:
                            law = time_table(model, f"{program[1]}(t)", kind, k, p["unit"], env)
                            require(law is not None, "electrical-time-table", field=k)
                            definitions.scalar(multiplier, sample, "1", k)
                            values[k] = dict(law, coordinates=sorted(coordinates), spatial_multiplier=multiplier)
                        continue
            # The native mesh size evaluator has global parameter scope only.
            if kind == "cd.es" and k in ("CO", "CR") and model.component.child("physics.tds") and re.search(r"\bc\b", expr):
                require("c" not in env[0], "reserved-name", field="c")
                trial = ({**env[0], "c": 1.}, {**env[1], "c": (units.unit_dims("mol/m^3"), False)})
                val, _ = definitions.scalar(expr, trial, "1", k)
                require(val > 0 and re.fullmatch(r"c\s*/\s*(?:[a-zA-Z]\w*|[0-9.eE+-]+\[mol/m\^3\])", expr.strip()),
                        "concentration-ratio-required", field=k)
                values[k] = dict(unit="1", variable="c", dependencies=sorted(units.free_symbols(expr)))
                continue
            if kind == "cd.es" and k == "iexpr":
                values[k] = kinetic_expression(model, env, expr)
                continue
            context = modeling.parameters(model) if kind.endswith("size") or kind in ("mesh.distribution", "mesh.bl") else env
            val, _ = definitions.scalar(expr, context, p["unit"], k)
            if kind == "mesh.distribution":
                if k == "n":
                    require(val.is_integer() and 2 <= val <= 1000, "distribution-count")
                else:
                    require(.01 <= val <= 100, "distribution-ratio")
            elif kind == "mesh.bl":
                if k == "n":
                    require(val.is_integer() and 1 <= val <= 64, "boundary-layer-count", field=k)
                elif k == "stretch":
                    require(val >= 1, "range", field=k)
                else:
                    require(val > 0, "nonpositive", field=k)
            elif kind.startswith("pde."):
                if k == "c":
                    require(val > 0, "range", field=k)
                if k in ("a", "da", "q"):
                    require(val >= 0, "range", field=k)
            elif kind == "solid.damp" or (kind, k) in {("tds.init", "c0"), ("tds.conc", "c0"),
                                                       ("tds.reac", "k"), ("tds.flux", "cb")}:
                if kind == "tds.reac" and variant_of(n) == "conversion":
                    require(val > 0, "nonpositive", field=k)
                else:
                    require(val >= 0, "range", field=k)
            elif kind == "solid.maxwell":
                require(val > 0, "nonpositive", field=k)
            elif kind == "solid.plastic":
                require(val >= 0 if k == "hardening" else val > 0, "range", field=k)
            elif kind == "solid.stop":
                require(val >= 0, "range", field=k)
            elif kind in ("acpr.src", "acpr.pulse"):
                pass  # signed monopole excitation
            elif kind == "acpr.swr" and k == "p0":
                require(val > 0, "nonpositive", field=k)
            elif kind == "tds.tp" and k == "z":
                require(val != 0 and float(val).is_integer(), "invalid-charge-number", field=k)
            elif kind == "tds.esc" and k == "nu":
                require(val != 0, "zero-stoichiometry")
            elif kind == "cd.es" and k == "eff":
                require(0 <= val <= 1, "range", field=k)
            elif kind in ("cd.es", "tds.esc") and k == "nel":
                require(val > 0 and float(val).is_integer(), "invalid-electron-count")
            elif kind in ("beam.tip", "beam.line_load", "shell.pressure", "shell.edge_load") or kind == "beam.section" and k in ("nx", "ny", "nz"):
                pass  # Signed global components.
            elif kind == "spf.wall" and k in ("Ks", "Cs"):
                require(val >= 0 if k == "Ks" else .5 <= val <= 1., "range", field=k)
            elif k == "nu":
                require(-1 < val < .5, "range", field=k)
            elif k == "eps":
                require(0 <= val <= 1 and (kind != "ht.enclosure" or val > 0), "range", field=k)
            elif kind == "material" and k in ("sigma", "sound_damping", "sound_diffusivity"):
                require(val >= 0, "range", field=k)
            elif (kind == "optics.regsrc" and k in REGION_FIELDS) or (kind == "optics.detector" and k in DETECTOR_AXIS):
                pass  # signed Cartesian components
            elif kind == "optics.finish":
                require(0 <= val <= 1, "range", field=k)
            elif kind == "optics.surfsrc" and k == "cone_deg":
                require(0 < val <= 90, "range", field=k)
            elif kind == "optics.medium" and k in ("scattering", "absorption"):
                require(val >= 0, "range", field=k)
            elif kind == "optics.medium" and k == "g":
                require(-1 < val < 1, "range", field=k)
                require(not n.meta.get("volume_phase") or val == 0, "phase-requires-zero-g")
            elif kind == "acpr.imp":
                require(k != "Z" or val >= 0, "negative-acoustic-resistance", field=k)
            elif kind == "mf.coil" and k == "N":
                require(val != 0 and float(val).is_integer(), "invalid-turn-count")
            elif k not in ("vn", "I0", "Jz", "I", "A0", "w0", "thx0", "thy0", "q", "px", "py", "pz", "z0", "an", "iavg", "i_after", "Iset", "phis", "phis0", "in_s", "Eeq", "phil0", "Ql", "in", "N0", "R0", "V0", "alpha", "Fx", "Fy", "Fz", "p0", "Ftx", "Fty", "Ftz", "p",
                            "ux", "uy", "uz", "gx", "gy", "gz", "omega", "x0", "y0", "q0", "Q0", "Jn", "rs", "rv"):
                require(val > 0, "nonpositive", field=k)
            values[k] = dict(si=val, unit=p["unit"], dependencies=sorted(units.free_symbols(expr)))
        if kind == "mesh.size":
            require(1.01 <= values["hgrad"]["si"] <= 10, "growth-range")
            require(values["hmin"]["si"] <= values["hmax"]["si"], "size-range")
        if kind == "acpr.imp" and not n.meta.get("acoustic_impedance"):
            require(any(value["si"] != 0 for value in values.values()), "zero-acoustic-impedance")
        if kind == "optics.regsrc" and variant_of(n) != "isotropic":
            require(any(values["direction_"+axis]["si"] for axis in "xyz"), "zero-optical-direction")
        if kind == "optics.detector" and variant_of(n) in DETECTOR_DIRECTIONS:
            require(any(values[key]["si"] for key in DETECTOR_AXIS), "zero-detector-axis")
        if kind == "optics.finish" and variant_of(n) in ("coating", "absolute"):
            total = sum(v["si"] for v in values.values())
            require(total <= 1+1e-12 and (variant_of(n) != "absolute" or abs(total-1) <= 1e-12),
                    "invalid-surface-partition")
            if n.meta.get("coating"):
                from . import optical
                optical.check_coating(n, total)
        facts[n.tag] = values
    return facts


def bind_constants(model, facts):
    """Resolve approved constant calls on the private worker model, after identity verification."""
    names = {f["name"] for f in facts.values() if f.get("kind") in ("func.analytic", "func.interp")}
    timed = model.studies()[0].child("study.time")
    if controls := stationary_coupling(model):
        step = model.studies()[0].child("study.stationary")
        step.props.update(coupling=controls["iterations"], coupling_tol=str(controls["tolerance"]),
                          coupling_relax=str(controls["relaxation"]))
    drive = timed.meta.get("drive_Hz") if timed else None
    if timed and "motion" in timed.meta:
        motion = timed.meta["motion"]
        defs = model.component.child("definitions")
        movers = [n for n in defs.children if n.kind == "dg.pnmv"]
        for n in movers:
            if variant_of(n) == "normal_speed":
                n.props["vn"] = str(facts[n.tag]["vn"]["si"])
            elif variant_of(n) == "flux_speed":
                n.props["vn"] = f"-tds.ntflux*{facts[n.tag]['Vm']['si']!r}"
            else:
                source, = [f for f in movers if variant_of(f) == "flux_speed"]
                ave = model.create("cpl.average", defs, level="boundary")
                ave.selection.level, ave.selection.all = "boundary", False
                ave.selection.entities = list(source.selection.entities)
                n.props["vn"] = f"{ave.tag}(tds.ntflux*{facts[source.tag]['Vm']['si']!r})"
        model.create("dg.ddom", model.component.child("definitions"), integrator=motion["integrator"],
                     cfl=str(motion["cfl"]), remesh=False)
    # The legacy solver dispatch distinguishes a literal zero reaction
    # coefficient from a first-order term before resolving units.
    for n in model.component.walk():
        if n.kind == "material" and model.component.child("physics.acpr"):
            for key in ACOUSTIC_MATERIAL_FIELDS:
                if key in facts.get(n.tag, {}):
                    n.props["values"][key] = format(facts[n.tag][key]["si"], ".17g")
        if n.kind == "cd.es" and n.get("control") in ("current", "avg_current"):
            for key in ("iavg" if n.get("control") == "avg_current" else "Iset", "phis"):
                n.props[key] = format(facts[n.tag][key]["si"], ".17g")
            if n.meta.get("pulse"):
                switch, after = (facts[n.tag][k]["si"] for k in ("pulse_end", "i_after"))
                n.props["iavg"] = f"({n.get('iavg')})*(t<{switch!r})+({after!r})*(t>={switch!r})"
        if n.kind.startswith("spf.") and n.meta.get("configured") and turbulent(model.component):
            for key in expressions(n):
                n.props[key] = format(facts[n.tag][key]["si"], ".17g")
        if (n.kind.startswith("pde.") or n.kind in ("acpr.swr", "acpr.src")) and n.meta.get("configured"):
            for key in expressions(n):
                if "si" in (value := facts[n.tag][key]):
                    n.props[key] = format(value["si"], ".17g")
        if n.kind == "tds.esc" and n.meta.get("assignment"):
            surface = paired_surface(model.component, n)
            require(surface is not None, "missing-electrode")
            n.props.update(es=surface.tag, nel=str(facts[n.tag]["nel"]["si"]))
            if variant_of(n) == "nernst":
                n.props["nu"] = "1"
                cb = facts[n.tag]["cb"]["si"]
                values = facts[surface.tag]
                slope = physics.R_CONST * values["T"]["si"] / (facts[n.tag]["nel"]["si"] * physics.F_CONST)
                surface.props["Eeq"] = f'({values["Eeq"]["si"]!r}[V])+({slope!r}[V])*(c/({cb!r}[mol/m^3])-1)'
            else:
                n.props["nu"] = str(facts[n.tag]["nu"]["si"])
            model.studies()[0].child("study.stationary").props.update(coupling=100, coupling_tol=1e-11)
        if n.kind == "tds.reac" and n.meta.get("assignment"):
            n.props["k"] = format(facts[n.tag]["k"]["si"], ".17g")
    if not names and not drive:
        return
    for n in model.component.walk():
        if n.kind == "variables":
            row = n.get("table")[0]
            if names.intersection(re.findall(r"\b(\w+)\s*\(", row["expr"])):
                row["expr"] = format(facts[n.tag]["si"], ".17g")
        elif n.meta.get("configured") and not kind_of(n).endswith("size"):
            for key, expr in expressions(n).items():
                if key == "iexpr" or facts[n.tag][key].get("variable") in ("T", "t"):
                    continue
                if drive and n.kind == "solid.bload":
                    amplitude = facts[n.tag][key]["si"]
                    n.props[key] = f"({amplitude:.17g})*sin(2*pi*{drive:.17g}[Hz]*t)"
                elif names.intersection(re.findall(r"\b(\w+)\s*\(", expr)):
                    dest = n.props["values"] if n.kind == "material" else n.props
                    dest[key] = format(facts[n.tag][key]["si"], ".17g")


def mapped_supported(comp, scope):
    edges = scope["entities"]["boundary"]
    interfaces = {n.kind for n in comp.children if n.kind.startswith("physics.")}
    return (comp.get("sdim") in ("2D", "2Daxi")
            and interfaces in ({"physics.cd"}, {"physics.tds"}, {"physics.es"}, {"physics.ec"}, {"physics.ht"}, {"physics.ht", "physics.ec"})
            and len(scope["entities"]["domain"]) == 1 and len(edges) == 4
            and len(scope["entities"]["point"]) == 4 and all(len(set(e["down"])) == 2 for e in edges))


def boundary_layers_supported(model, scope):
    component = model.component
    mesh = component.child("mesh")
    return (component.get("sdim") in ("2D", "2Daxi") and mesh.get("mesher") == "gmsh"
            and not mesh.child("mesh.mapped") and not mesh.child("mesh.fquad") and not foam_study(model)
            and len(scope["entities"]["domain"]) == 1)


def mapped_counts(comp, scope):
    require(mapped_supported(comp, scope), "mapped-domain-required")
    edges = scope["entities"]["boundary"]
    counts = {number: n.get("n") for n in comp.child("mesh").children if n.kind == "mesh.distribution"
              for number in n.selection.entities}
    require(set(counts) == {e["number"] for e in edges}, "mapped-missing-counts")
    for edge in edges:
        opposite = [e for e in edges if set(edge["down"]).isdisjoint(e["down"])]
        require(len(opposite) == 1 and counts[edge["number"]] == counts[opposite[0]["number"]],
                "mapped-opposite-counts")
    nx, ny = sorted(counts.values())[::2]
    require((2*nx+1)*(2*ny+1) <= 250000, "mapped-node-limit")
    return nx*ny


def mesh_geometry_prefix(state, model, scope):
    geometry = model.component.child("geometry")
    if any(n.kind in MESH_NEUTRAL_SELECTIONS for n in geometry.children):
        return modeling.prefix(model, state["ids"], geometry, len(geometry.children), mesh_geometry=True)
    return scope["prefix"]


def mesh_key(state, model):
    scope = current(state, model)
    mesh = model.component.child("mesh")
    if mesh.child("mesh.bl"):
        require(boundary_layers_supported(model, scope), "boundary-layers-require-planar-gmsh")
    if mesh.child("mesh.mapped"):
        mapped_counts(model.component, scope)
    else:
        require(any(kind_of(n) == "mesh.size" for n in mesh.children), "missing-mesh-settings")
    require(mesh.get("order") == ("1" if linear_mesh(model.component) else "2") and mesh.get("mesher") == "gmsh", "unsupported-mesh")
    require(not any(n.meta.get("review") for n in mesh.children), "reassignment-required")
    geometry = model.component.child("geometry")
    parts = [scope["inventory"], mesh_geometry_prefix(state, model, scope), scope["kernel"], mesh.to_dict()]
    # A parameter used only in sizing may leave the CAD prefix unchanged.
    geom_rows = modeling.construction_rows(model, (n for n in geometry.walk() if n.kind not in MESH_NEUTRAL_SELECTIONS))
    mesh_rows = modeling.construction_rows(model, mesh.walk())
    if mesh_rows != geom_rows:
        parts.append(mesh_rows)
    return digest(parts)


def connected_domains(scope, pairs=(), enclosure=()):
    """Join domains across interfaces, contact pairs or the same radiation enclosure."""
    graph = {item["number"]: set() for item in scope["entities"]["domain"]}
    faces = scope["entities"]["boundary"]
    for face in faces:
        for region in face["up"]:
            graph[region].update(face["up"])
    for _, source, destination in pairs:
        a, b = (faces[side[0]-1]["up"][0] for side in (source, destination))
        graph[a].add(b)
        graph[b].add(a)
    for domain in enclosure:
        graph[domain].update(enclosure)
    remaining = set(graph)
    while remaining:
        pending = {min(remaining)}
        group = set()
        while pending:
            region = pending.pop()
            group.add(region)
            pending.update(graph[region] - group)
        remaining.difference_update(group)
        yield group


def conforming_domains(scope):
    return (not scope.get("assembly") and len(tuple(connected_domains(scope))) == 1
            and all(len(face["up"]) <= 2 for face in scope["entities"]["boundary"]))


def paired_surface(comp, flux):
    surfaces = [n for n in comp.child("physics.cd").children
                if n.kind == "cd.es" and n.meta.get("assignment")
                and set(n.selection.entities) == set(flux.selection.entities)]
    return surfaces[0] if len(surfaces) == 1 else None


def negative_radius(bounds):
    # Boolean fragments on the axis can have round-off at the scale of the bounding box.
    return bounds[0] < -32*math.ulp(max(map(abs, bounds)))


def symmetry_axis_edges(scope):
    edges = scope["entities"]["boundary"]
    tolerance = 32 * math.ulp(max((abs(edge["bounds"][3]) for edge in edges), default=0.))
    return {edge["number"] for edge in edges if max(abs(edge["bounds"][i]) for i in (0, 3)) <= tolerance}


def rigid_stop_frame(scope, face, sdim):
    from studio.core.sif import flow_axis

    if len(face["up"]) != 1:
        return None
    domain = scope["entities"]["domain"][face["up"][0]-1]
    frame = flow_axis(face["bounds"], domain["bounds"], 3 if sdim == "3D" else 2)
    return frame if frame and (sdim != "2Daxi" or frame[0] == 1) else None


def rigid_stop_faces(scope, solid, sdim):
    faces = scope["entities"]["boundary"]
    for feature in solid.children:
        if feature.kind != "solid.stop" or not feature.enabled or not feature.meta.get("assignment"):
            continue
        if len(feature.selection.entities) == 1:
            face, = feature.selection.entities
            yield feature, face, rigid_stop_frame(scope, faces[face-1], sdim)


def shares_normal_constraint(scope, face, axis, solid, sdim):
    boundaries = scope["entities"]["boundary"]
    edges = scope["entities"].get("edge", ())

    def points(number):
        children = boundaries[number-1]["down"]
        return {p for child in children for p in edges[child-1]["down"]} if sdim == "3D" else set(children)

    stop_points = points(face)
    return any(stop_points.intersection(points(other)) for condition in solid.children
               if condition.enabled and condition.meta.get("assignment") and
               (condition.kind == "solid.fixed" or condition.kind == "solid.disp" and condition.get("on"+"xyz"[axis]))
               for other in condition.selection.entities)


def restrained_planar_body(solid, scope, domain):
    rows = []
    faces = scope["entities"]["boundary"]
    points = scope["entities"]["point"]
    for condition in solid.children:
        if not condition.enabled or not condition.meta.get("assignment") or condition.kind not in ("solid.fixed", "solid.disp"):
            continue
        axes = "xy" if condition.kind == "solid.fixed" else variant_of(condition)
        for face in condition.selection.entities:
            if faces[face-1]["up"] != [domain]:
                continue
            for number in faces[face-1]["down"]:
                x, y = points[number-1]["bounds"][:2]
                if "x" in axes:
                    rows.append((1., 0., -y))
                if "y" in axes:
                    rows.append((0., 1., x))
    return len(rows) >= 3 and np.linalg.matrix_rank(rows) == 3


def magnetic_axis_exclusions(scope, kind):
    if kind == "mf.pmc":
        return symmetry_axis_edges(scope)
    edges = scope["entities"]["boundary"]
    tolerance = 32 * math.ulp(max((abs(edge["bounds"][3]) for edge in edges), default=0.))
    return {edge["number"] for edge in edges if abs(edge["bounds"][0]) <= tolerance}


def assignment_group(kind):
    """Explicit conditions in a group compete at the same level and entity."""
    if kind in ("local.size", "mesh.distribution", "mesh.bl", "acpr.efc"):
        return None
    return kind if kind in ("beam.segment_section", "shell.local_section", "shell.edge_load", "solid.damp", "solid.maxwell", "solid.plastic", "ht.fluid") else kind.split(".")[0]


def shell_symmetry_edge(scope, item, axis):
    index = "xyz".index(axis)
    bounds = scope["entities"]["domain"][0]["bounds"]
    extent = max(high-low for low, high in zip(bounds[:3], bounds[3:], strict=True))
    return max(abs(item["bounds"][i]) for i in (index, index+3)) <= 1e-7*extent


def simple_shell_axis(component, edge):
    from studio.core.sif import cartesian_face

    if shell_surface_kind(component.child("geometry")) in SHELL_PLANAR_SURFACES:
        return cartesian_face(edge["bounds"], 2)


def straight_beam_endpoints(scope):
    vertices = scope["entities"]["boundary"]
    ends = [vertex for vertex in vertices if len(vertex["up"]) == 1]
    if len(ends) != 2 or (len(scope["entities"]["domain"]) > 1 and not conforming_domains(scope)):
        return []
    origin, tip = np.asarray([vertex["bounds"][:3] for vertex in ends])
    tangent = tip-origin
    length = np.linalg.norm(tangent)
    points = np.asarray([vertex["bounds"][:3] for vertex in vertices])-origin
    if length and np.max(np.linalg.norm(np.cross(points, tangent/length), axis=1)) <= 1e-9*length:
        return ends
    return []


def sufficient_3d_constraints(solid, entities, domain=None):
    """Check that the Cartesian constraints remove the six rigid body modes."""
    from studio.core.sif import cartesian_face

    axes = np.eye(3)
    points, normals = [], []
    for condition in solid.children:
        if not condition.enabled or not condition.meta.get("assignment"):
            continue
        faces = [entities["boundary"][i-1] for i in condition.selection.entities]
        if domain is not None:
            faces = [face for face in faces if face["up"] == [domain]]
        if not faces:
            continue
        if condition.kind == "solid.fixed" or condition.kind == "solid.disp" and variant_of(condition) == "xyz":
            return True
        if condition.kind not in ("solid.disp", "solid.roller", "solid.symmetry"):
            continue
        for face in faces:
            if condition.kind == "solid.disp":
                directions = ["xyz".index(axis) for axis in variant_of(condition)]
            else:
                normal = cartesian_face(face["bounds"])
                directions = [] if normal is None else [normal]
            vertices = {point for edge in face["down"] for point in entities["edge"][edge-1]["down"]}
            for vertex in vertices:
                for direction in directions:
                    points.append(entities["point"][vertex-1]["bounds"][:3])
                    normals.append(axes[direction])
    if len(points) < 6:
        return False
    xyz = np.asarray(points)
    extent = np.ptp(xyz, axis=0).max()
    if extent == 0:
        return False
    xyz = (xyz-xyz[0])/extent
    modes = np.column_stack((normals, np.cross(xyz, normals)))
    return np.linalg.matrix_rank(modes, tol=1e-9) == 6


def issues(state, model, refs=None):
    model = solve_model(model)
    scope = current(state, model)
    comp = model.component
    problems = []
    study = next(iter(model.studies()), None)
    modal = study and study.child("study.eigen")
    harmonic = study and study.child("study.freq")
    transient = study and study.child("study.time")

    def issue(text, code, *, node=None, field=None, command=None, selection=None):
        if refs is not None:
            ids = state["ids"]
            refs[str(len(problems))] = dict(code=code, severity="error", component=ids[comp.tag],
                                          study=ids[study.tag] if study else None,
                                          node=ids[node.tag] if node else None,
                                          field=field, command=command, selection=selection)
        problems.append(text)

    physics = builder.physics_nodes(model)
    if not foam_study(model):
        for interface in physics:
            for wall in interface.children:
                if wall.kind == "spf.wall" and wall.enabled and wall.get("cond") == "rough":
                    issue("Use an OpenFOAM Foundation RANS study for sand-grain wall roughness.",
                          "rough-wall-rans-required", node=wall)
    if study and (time := study.child("study.time")) and time.meta.get("heat_monitors"):
        choices = {n.tag for n in eligible_heat_monitors(model, scope)}
        if not set(time.meta["heat_monitors"]) <= choices:
            issue("Review the boundary heat monitor selections in Study.", "heat-monitor-selection", node=study)
    contacts = ()
    mechanical_assembly = False
    resistive_heating = False
    if saved_pairs := assembly_pairs(scope):
        from types import SimpleNamespace
        from studio.core.geometry import active_pairs

        kinds = {ph.kind for ph in physics}
        stationary = study and study.child("study.stationary")
        heat = comp.child("physics.ht")
        solid_heat = heat and not heat.child("ht.fluid")
        heat_assembly = kinds == {"physics.ht"} and solid_heat and (stationary or transient)
        electrical_assembly = kinds == {"physics.ec"} and stationary
        multiphysics = comp.child("multiphysics")
        joule = multiphysics and multiphysics.enabled and multiphysics.child("mp.jh")
        joule_assembly = kinds == {"physics.ht", "physics.ec"} and solid_heat and (stationary or transient) and joule and joule.enabled
        solid = comp.child("physics.solid")
        sdim = comp.get("sdim")
        mechanical_assembly = (kinds == {"physics.solid"} and stationary and sdim in ("2D", "3D")
                               and not solid.get("nlgeom") and len(scope["entities"]["domain"]) == 2)
        if not mechanical_assembly and scope.get("mechanical_clearance_m"):
            issue("Use stationary linear Solid Mechanics for a pair with an initial clearance.",
                  "mechanical-clearance-study", node=study)
            return problems
        if not (heat_assembly or electrical_assembly or joule_assembly or mechanical_assembly):
            issue("Use heat conduction, stationary electric currents, Joule heating or stationary elasticity for a paired assembly.",
                  "unsupported-assembly", node=study)
            return problems
        contacts = active_pairs(model, SimpleNamespace(pairs=saved_pairs))
        parameters = model.parameters()
        if not mechanical_assembly:
            for tag, _, _ in contacts:
                pair = model.by_tag(tag)
                if pair and pair.get("tangential_contact") in ("sticking", "coulomb"):
                    issue("Use stationary linear Solid Mechanics for sticking contact.",
                          "sticking-contact-study", node=pair, field="tangential_contact")
                elif pair and units.evaluate(pair.get("sliding_friction", "0"), parameters) > 0:
                    issue("Use stationary linear Solid Mechanics for steady sliding contact.",
                          "sliding-contact-study", node=pair, field="sliding_friction")
        if mechanical_assembly:
            from studio.core.sif import SifError, cartesian_face, contact_sliding

            if len(contacts) != 1 or any(len(source) != 1 or len(destination) != 1 for _, source, destination in contacts):
                issue("Enable one complete matching contact pair between the two solids.",
                      "structural-contact-pair", node=study)
            if sdim == "3D":
                shapes = [n for n in comp.child("geometry").children if n.enabled and n.kind != "geom.finalize"]
                if len(shapes) != 2 or any(n.kind != "geom.block" for n in shapes):
                    issue("Build the spatial contact from two Cartesian blocks with no additional construction features.",
                          "spatial-contact-blocks", node=solid)
                if int(study.get("np", 1) or 1) != 1:
                    issue("Use one Elmer process for spatial mortar contact.", "spatial-contact-serial", node=study)
            restrained = (all(sufficient_3d_constraints(solid, scope["entities"], i) for i in (1, 2)) if sdim == "3D"
                          else all(restrained_planar_body(solid, scope, i) for i in (1, 2)))
            if not restrained:
                issue("Restrain each solid against rigid motion with fixed or component displacement conditions.",
                      "structural-contact-restraints", node=solid)
            for tag, source, destination in contacts:
                for number in source + destination:
                    face = scope["entities"]["boundary"][number-1]
                    axis = cartesian_face(face["bounds"], 3 if sdim == "3D" else 2)
                    if axis is None or shares_normal_constraint(scope, number, axis, solid, sdim):
                        issue(("Use Cartesian contact faces and keep normal motion free along their perimeters."
                               if sdim == "3D" else
                               "Use Cartesian contact edges and keep their normal displacement free at the end points."),
                              "structural-contact-normal", node=model.by_tag(tag))
                pair = model.by_tag(tag)
                if pair and pair.get("tangential_contact") in ("sticking", "coulomb"):
                    if int(study.get("np", 1) or 1) != 1 and sdim == "2D":
                        issue("Use one Elmer process for sticking contact.", "sticking-contact-serial", node=study)
                    if pair.get("tangential_contact") == "coulomb" and not units.evaluate(
                            pair.get("sliding_friction", "0"), parameters) > 0.:
                        issue("Set a positive friction coefficient for automatic Coulomb contact.",
                              "coulomb-friction-coefficient", node=pair, field="sliding_friction")
                elif pair and units.evaluate(pair.get("sliding_friction", "0"), parameters) > 0:
                    if int(study.get("np", 1) or 1) != 1 and sdim == "2D":
                        issue("Use one Elmer process for steady sliding contact.", "sliding-contact-serial", node=study)
                    dimension = 3 if sdim == "3D" else 2
                    face = scope["entities"]["boundary"][source[0]-1] if len(source) == 1 else None
                    axis = cartesian_face(face["bounds"], dimension) if face else None
                    try:
                        contact_sliding(pair, parameters, dimension, axis)
                    except SifError as error:
                        issue(str(error), "sliding-contact-direction", node=pair, field="slide_y")
        from studio.core.sif import cartesian_face

        for tag, source, destination in contacts:
            pair = model.by_tag(tag)
            if pair is None or "physics.ec" not in kinds:
                continue
            resistance = pair.get("electrical_resistance", "0")
            law = contact_resistance_table(model, resistance)
            serial = int(study.get("np", 1) or 1) == 1
            if law and not (joule_assembly and serial and (stationary or transient and sdim == "2D")):
                issue("Use stationary or planar Time Dependent Joule Heating with one Elmer process.",
                      "contact-resistance-temperature-study", node=pair, field="electrical_resistance")
            if law and transient and units.evaluate(pair.get("rth", "0"), parameters) > 0.:
                issue("Use continuous thermal contact with transient temperature-dependent joint resistance.",
                      "contact-resistance-thermal-continuity", node=pair, field="rth")
            if joule_assembly and (law or units.evaluate(resistance, parameters) > 0):
                faces = scope["entities"]["boundary"]
                face_dimension = 3 if sdim == "3D" else 2
                if (sdim not in ("2D", "2Daxi", "3D") or not serial
                        or len(source) != 1 or len(destination) != 1 or any(
                            cartesian_face(faces[number-1]["bounds"], face_dimension) is None
                            for number in source + destination)):
                    issue("Use matching Cartesian boundaries and a serial Elmer study.",
                          "joule-resistive-contact", node=pair, field="electrical_resistance")
                else:
                    resistive_heating = True
        contact_faces = {face for _, source, destination in contacts for face in source + destination}
        for ph in physics:
            for node in ph.children:
                if (node.enabled and node.kind in BOUNDARY and node.meta.get("assignment") and
                        contact_faces.intersection(node.selection.entities)):
                    issue("Remove the separate boundary condition from the paired contact face.",
                          "assembly-contact-condition", node=node)
    mp = comp.child("multiphysics")
    disabled = [node for node in (*physics, *(mp.children if mp else ())) if not node.enabled]
    if disabled:
        for node in disabled:
            issue(f"Enable {node.label} before solving.", "disabled-physics", node=node, command="enable")
        return problems

    if has_import(model) and not (comp.get("sdim") == "3D" and
                                  (foam_study(model) or comp.child("physics.optics") or imported_elmer_study(model, scope))):
        issue("For conforming 3D STEP solids, use Elmer heat conduction, stationary linear elasticity, "
              "stationary electric currents or electrostatics, and stationary or transient thermal expansion or Joule heating. "
              "Connected linear elastic solids also support time-dependent, unloaded modal and frequency-domain studies. "
              "For conjugate heat transfer, select one laminar or Stokes fluid domain under Nonisothermal Flow. "
              "Ray Tracing and 3D OpenFOAM Foundation also support CAD imports.",
              "import-meshing-requires-supported-study", node=study, field="solver")

    if comp.get("sdim") == "2Daxi" and any(negative_radius(d["bounds"]) for d in scope["entities"]["domain"]):
        problems.append("Radius cannot be negative. Move the entire geometry to X ≥ 0.")
    if comp.child("physics.optics"):
        from . import optical
        for n in comp.walk():
            if n.meta.get("review"):
                issue(f"Reassign {n.label} after geometry change", "assignment-review",
                      node=n, field="selection", selection=n.meta["review"])
            if n.meta.get("assignment"):
                sel = n.selection
                items = scope["entities"][sel.level]
                require(n.meta["assignment"]["membership"] == digest([items[i-1] for i in sel.entities]), "stale-selection")
        return problems + list(optical.issues(model, next(iter(model.studies()), None), scope, state["ids"]))
    h, e = comp.child("physics.ht"), comp.child("physics.ec")
    route = formulations.route(model)
    induction = induction_interfaces(model)
    if induction:
        if not mp:
            problems.append("Add Induction Heating to supply eddy-current loss to Heat Transfer.")
        if (not harmonic or len(scope["entities"]["domain"]) != 1 or scope.get("assembly")
                or comp.get("sdim") not in ("2D", "2Daxi")):
            problems.append("Use one connected conducting section in a Frequency Domain study.")
    heating = h and comp.child("physics.cd")
    if heating and not comp.child("multiphysics"):
        problems.append("Add Electrochemical Heating to couple current distribution to heat transfer.")
    expansion = h and comp.child("physics.solid")
    if expansion and not comp.child("multiphysics"):
        problems.append("Add Thermal Expansion to couple temperature to Solid Mechanics")
    flow = comp.child("physics.spf")
    conjugate = conjugate_heat(comp)
    fluid = set(conjugate.selection.entities) if conjugate and conjugate.meta.get("assignment") else set()
    if flow and h and not comp.child("multiphysics"):
        problems.append("Add Nonisothermal Flow to convect heat with the computed velocity")
    if conjugate:
        if not fluid:
            issue("Select the fluid domain under Nonisothermal Flow.", "conjugate-fluid-domain",
                  node=conjugate, field="selection")
        if (len(scope["entities"]["domain"]) < 2 or len(list(connected_domains(scope))) != 1
                or any(len(face["up"]) > 2 for face in scope["entities"]["boundary"])):
            problems.append("Join the fluid and solid domains at conforming shared faces.")
        if not study or not (study.child("study.stationary") or study.child("study.time")) or foam_study(model) or turbulent(comp):
            problems.append("Use a stationary or time-dependent Elmer study with laminar or Stokes flow.")
        if study and study.meta.get("particle"):
            problems.append("Remove the particle release. This study restricts velocity to the fluid domain.")
    elif route != "mf" and not mechanical_assembly and (route or expansion or flow or heating) and len(scope["entities"]["domain"]) != 1:
        if (route == "cd" or heating) and len(scope["entities"]["domain"]) == 2:
            if not any(n.kind == "cd.electrode" and n.meta.get("assignment") for n in comp.walk()):
                problems.append("Assign one domain as the solid Electrode.")
        elif route in ("es", "ec"):
            electrical_pairs = contacts if route == "ec" else ()
            if (any(len(b["up"]) > 2 for b in scope["entities"]["boundary"])
                    or len(list(connected_domains(scope, electrical_pairs))) != 1):
                problems.append("Join electrical domains at shared or paired boundaries." if route == "ec"
                                else "Join electrical domains along shared faces or edges with continuous potential.")
            if any(n.kind == "es.infinity" and n.meta.get("assignment") for n in comp.walk()):
                problems.append("Use a single dielectric domain for a spherical infinity boundary.")
        elif route == "acpr" or (route == "spf" and foam_study(model)):
            if not conforming_domains(scope):
                problems.append("Join the fluid domains at conforming shared boundaries.")
        elif route == "pde":
            if not conforming_domains(scope):
                problems.append("Join the PDE domains at conforming shared boundaries.")
        elif ((route == "solid" or expansion) and comp.get("sdim") == "3D"
                and not comp.child("physics.solid").get("nlgeom")
                and study and (study.child("study.stationary") or transient or route == "solid"
                               and (harmonic or modal and modal.get("analysis") == "modal"))):
            if not conforming_domains(scope):
                problems.append("Use a connected solid with shared faces between domains.")
        elif route not in ("beam", "shell"):
            problems.append("This formulation requires one domain")
    enclosure = enclosure_nodes(comp)
    if enclosure and (len(physics) != 1 or comp.get("sdim") != "3D" or not study
                      or not (study.child("study.stationary") or transient) or h.child("ht.fluid") or scope.get("assembly")):
        issue("Use a stationary or time-dependent 3D Elmer heat-conduction study for a closed radiation enclosure.",
              "radiation-enclosure-study", node=enclosure[0])
    if h and model.studies() and any(n.kind in ("ht.radiation", "ht.enclosure") and n.meta.get("assignment") for n in h.children):
        configs = model.studies()[0].child("study.solvers")
        if configs and any(c.get("physics") == h.tag and c.get("nl_maxit") == 1 for c in configs.children):
            problems.append("Surface radiation needs nonlinear iterations. Set the heat solver limit to automatic or at least two.")
    if h and study:
        configs = study.child("study.solvers")
        env, _ = definitions.inspect(model)
        heat_step = study.child("study.time")
        end = heat_step.meta["seconds"] * heat_step.meta["outputs"] if heat_step else None
        heat_facts = evaluate(model)
        check_time_coverage(time_tables(h, heat_facts), end, "thermal", issue)
        prescribed = [(n, {d for b in n.selection.entities for d in scope["entities"]["boundary"][b-1]["up"]})
                      for n in h.children if n.enabled and n.kind == "ht.temperature" and n.meta.get("assignment")]
        initial = h.child("ht.init")
        if (study.child("study.time") or induction) and initial and initial.enabled:
            prescribed.append((initial, {item["number"] for item in scope["entities"]["domain"]}))
        for material in comp.child("materials").children:
            if not material.enabled or not material.meta.get("assignment"):
                continue
            for key, (_, name) in TEMPERATURE_LAWS.items():
                law = temperature_table(model, material.get("values").get(key, ""), key)
                if not law or key == "E" and not expansion:
                    continue
                if key == "sigma" and resistive_heating and transient and sdim != "2D":
                    issue("Use a stationary or planar Time Dependent study for temperature-dependent conductivity at a resistive contact.",
                          "contact-conductivity-feedback-study", node=material, field=key)
                label = "Young’s modulus" if key == "E" else name.replace("-", " ")
                if key not in ("mu", "E") and configs and any(c.get("physics") == h.tag and c.get("nl_maxit") == 1 for c in configs.children):
                    issue(f"Temperature-dependent {label} needs nonlinear iterations.",
                          name+"-needs-nonlinear-iterations", node=study, field="solver")
                lo, hi = law["interval_K"]
                initial_feedback = ([(initial, {item["number"] for item in scope["entities"]["domain"]})]
                                    if key == "sigma" and resistive_heating and not transient and initial and initial.enabled
                                    else [])
                for node, regions in prescribed + initial_feedback:
                    if regions.intersection(material.selection.entities):
                        temperature = heat_facts.get(node.tag, {}).get("T0", {})
                        if temperature.get("variable") == "t":
                            samples = temperature["samples"]
                            # Only values reached during this study must match the material interval.
                            time = end if end is not None else 0.
                            knots = [0., time, *(t for t, _ in samples if 0 < t < time)]
                            xs, ys = zip(*samples)
                            values = np.interp(knots, xs, ys)
                            minimum, maximum = values.min(), values.max()
                        else:
                            temp, _ = definitions.scalar(node.get("T0"), env, "K", "T0")
                            minimum = maximum = temp
                        if not lo <= minimum <= maximum <= hi:
                            issue(f"{material.label} {label} covers {lo:g}–{hi:g} K.",
                                  name+"-outside-table", node=node, field="T0")
    if not h and not route:
        issue("Add heat transfer in solids", "missing-physics", command="add-physics-picker")
    if e and h and not comp.child("multiphysics"):
        problems.append("Add Joule heating to couple currents to heat")
    if not model.studies():
        issue("Create a frequency-domain study" if route == "acpr" else "Create a stationary study",
              "missing-study", command="add-freq" if route == "acpr" else "add-stationary")
    elif foam_study(model) and flow and len(model.studies()) == 1:
        from . import foam
        problems.extend(foam.issues(model, scope))
        if ras := foam.turbulence_settings(flow, study):
            for inlet in flow.children:
                override = inlet.meta.get("inlet_turbulence", {})
                if not inlet.enabled or inlet.kind != "spf.inlet" or not override:
                    continue
                spalart = ras["closure"] == "spalart_allmaras"
                if spalart != (override.get("method") == "modified_viscosity_ratio"):
                    issue(f"Update the turbulence specification in {inlet.label} for the selected closure.",
                          "inlet-turbulence-model-mismatch", node=inlet, field="inlet-turbulence-specification")
                elif (inlet.get("type") == "pressure" and override.get("method") == "viscosity_ratio"
                      and override.get("speed_m_s") is None):
                    issue(f"Enter a turbulence reference speed in {inlet.label}.", "turbulence-reference-speed-required",
                          node=inlet, field="inlet-reference-speed")
    elif len(model.studies()) != 1 or model.studies()[0].get("backend") != "elmer" or [
            n.kind for n in model.studies()[0].children] not in (["study.freq"], ["study.freq", "study.solvers"], ["study.eigen"], ["study.eigen", "study.solvers"], ["study.stationary"], ["study.stationary", "study.solvers"], ["study.time"], ["study.time", "study.solvers"]):
        problems.append("Incompatible study or backend")
    assigned, seen = {}, {}
    kinds = set()
    constrained = {k: set() for k in INTERFACES}
    for n in comp.walk():
        if n.meta.get("review"):
            issue(f"Reassign {n.label} after geometry change", "assignment-review",
                  node=n, field="selection", selection=n.meta["review"])
        if not n.meta.get("assignment"):
            continue
        sel = n.selection
        items = scope["entities"][sel.level]
        require(n.meta["assignment"]["membership"] == digest([items[i-1] for i in sel.entities]),
                "stale-selection")
        if conjugate and fluid and n.kind.startswith("spf."):
            excluded = [i for i in sel.entities if
                        (i not in fluid if sel.level == "domain" else
                         not fluid.intersection(items[i-1]["up"]))]
            if excluded:
                issue(f"{n.label} must act on the fluid domain.", "outside-fluid-domain", node=n,
                      field="selection", selection=dict(level=sel.level, entities=excluded))
        if kind_of(n) in ("local.size", "mesh.distribution", "mesh.bl"):
            continue  # Combined by the native Gmsh minimum field.
        kinds.add(n.kind)
        group = assignment_group(n.kind)
        if not group:
            continue  # Observation surfaces do not impose a boundary condition.
        for number in sel.entities:
            key = (group, number, sel.level, n.parent.tag if group == "tds" else None)
            if key in seen:
                issue(f"Conflict on {sel.level} {number} between {seen[key].label} and {n.label}",
                      "assignment-conflict", node=n, field="selection",
                      selection=dict(level=sel.level, entities=[number]))
            seen[key] = n
            if n.kind == "material":
                assigned[number] = n
            elif n.kind in BOUNDARY and n.kind not in ("ec.ncd", "es.scd", "dg.pnmv", "shell.edge_load") and (not n.kind.startswith("ht.") or n.kind == "ht.temperature"
                                         or n.kind == "ht.heatflux" and variant_of(n) == "convective"
                                         or n.kind == "ht.radiation" and evaluate(model)[n.tag]["eps"].get("si", 0) > 0):
                constrained[key[0]].update(items[number-1]["up"])
    required = material_keys(model)
    electrical = "sigma" in required and (e or comp.child("physics.cd") or induction)
    material_facts = evaluate(model) if electrical else {}
    for item in scope["entities"]["domain"]:
        i = item["number"]
        node = assigned.get(i)
        values = node.get("values") if node else {}
        directional = "k" in required and h and materials.directional_conductivity(node)
        axes = materials.DIRECTIONAL_CONDUCTIVITY[:2] if comp.get("sdim") == "2D" else materials.DIRECTIONAL_CONDUCTIVITY
        needs = tuple(k for k in required if k != "k") + axes if directional else required
        if directional and (comp.get("sdim") == "2Daxi" or ("ht.fluid", i, "domain") in seen or
                            conjugate and i in fluid):
            issue(f"Domain {i} needs isotropic conductivity for its current heat-transfer formulation.",
                  "unsupported-directional-conductivity", node=node, field=materials.DIRECTIONAL_CONDUCTIVITY[0],
                  selection=dict(level="domain", entities=[i]))
        if directional and comp.get("sdim") == "2D" and any(
                node.meta.get("conductivity_orientation", {}).get(f"{axis}_deg", 0) for axis in "xy"):
            issue(f"Domain {i} requires rotation about Z for its planar conductivity.",
                  "unsupported-conductivity-orientation", node=node, field=materials.DIRECTIONAL_CONDUCTIVITY[0],
                  selection=dict(level="domain", entities=[i]))
        missing = [k for k in needs if not values.get(k) and
                   not (conjugate and k == "mu" and i not in fluid)]
        if missing:
            issue(f"Domain {i} needs {', '.join(missing)}", "missing-material-property", node=node,
                  field=missing[0], command=None if node else "library",
                  selection=dict(level="domain", entities=[i]))
        if "E" in required and values.get("E") and temperature_table(model, values["E"], "E"):
            elastic = comp.child("physics.solid")
            coupling = mp and mp.enabled and mp.child("mp.te")
            step = study and (study.child("study.time") or study.child("study.stationary"))
            selected = step.get("physics", {}) if step else {}
            if (comp.get("sdim") != "3D" or {ph.kind for ph in physics} != {"physics.ht", "physics.solid"}
                    or not (elastic and expansion and coupling and coupling.enabled and step)
                    or not (selected.get(h.tag, True) and selected.get(elastic.tag, True))
                    or elastic.get("nlgeom") or any(feature.enabled and feature.kind in
                        ("solid.damp", "solid.plastic", "solid.maxwell") for feature in elastic.children)):
                issue("Use a 3D linear thermoelastic study with Heat Transfer and Solid Mechanics active for tabulated Young’s modulus.",
                      "youngs-modulus-needs-thermal-expansion", node=node, field="E")
        if electrical and values.get("sigma"):
            conductivity = material_facts.get(node.tag, {}).get("sigma")
            if conductivity and conductivity.get("variable") == "T":
                continue  # temperature_table verified every knot of the piecewise linear law.
            if (conductivity["si"] if conductivity else float(values["sigma"])) <= 0:
                issue(f"Domain {i} requires positive electrical conductivity", "nonpositive",
                      node=node, field="sigma", selection=dict(level="domain", entities=[i]))
    radiating_domains = {domain for node in enclosure for face in node.selection.entities
                         for domain in scope["entities"]["boundary"][face-1]["up"]}
    for group in connected_domains(scope, contacts, radiating_domains):
        if h and not transient and group.isdisjoint(constrained["ht"]):
            problems.append(f"Set temperature, convective cooling or radiation with positive emissivity on connected domains {sorted(group)}")
        if e and group.isdisjoint(constrained["ec"]):
            problems.append(f"Set an electrical reference on connected domains {sorted(group)}")
    if route == "solid" or expansion:
        solid = comp.child("physics.solid")
        time = study.child("study.time") if study else None
        facts = evaluate(model)
        tables = time_tables(solid, facts)
        end = time.meta["seconds"] * time.meta["outputs"] if time else None
        check_time_coverage(tables, end, "structural", issue)
        if tables and time and time.meta.get("sine_frequency"):
            issue("Clear the study's sine frequency to apply the boundary load time table.",
                  "structural-time-excitation", node=study, field="sine_frequency")
        if "solid.damp" in kinds and not (harmonic or transient):
            problems.append("Rayleigh damping requires a time-dependent or frequency-domain study.")
        if maxwell := maxwell_materials(solid):
            if not time or solid.get("nlgeom") or len(scope["entities"]["domain"]) != 1 or has_import(model):
                issue("Use one solid with small strains in a time-dependent study.",
                      "maxwell-study", node=maxwell[0])
            if kinds.intersection(("solid.damp", "solid.roller", "solid.symmetry")) or time and time.meta.get("sine_frequency"):
                issue("Use fixed or component displacement restraints and mechanical loads for Maxwell viscoelasticity.",
                      "maxwell-constraints", node=maxwell[0])
        if plastic := plastic_materials(solid):
            if (not time or expansion or solid.get("nlgeom") or len(scope["entities"]["domain"]) != 1
                    or (comp.get("sdim") == "2D" and solid.get("plane") == "stress")
                    or has_import(model) or comp.child("mesh").child("mesh.mapped")
                    or any(n.kind == "mesh.bl" and n.enabled for n in comp.child("mesh").children)):
                issue("Use one small-strain solid in 3D, plane strain or axisymmetry with a Time Dependent study.",
                      "plastic-study", node=plastic[0])
            if kinds.intersection(("solid.maxwell", "solid.damp", "solid.roller", "solid.symmetry", "solid.spring")):
                issue("Use fixed or component displacement restraints and mechanical loads with J2 Plasticity.",
                      "plastic-constraints", node=plastic[0])
        if "solid.stop" in kinds:
            stops = list(rigid_stop_faces(scope, solid, comp.get("sdim")))
            if (len(stops) != 1 or not study or not study.child("study.stationary") or expansion
                    or solid.get("nlgeom") or len(scope["entities"]["domain"]) != 1 or scope.get("assembly")
                    or kinds.intersection(("solid.roller", "solid.symmetry"))):
                problems.append("Use one rigid stop on a stationary small-strain solid with component restraints.")
            for stop, face, frame in stops:
                if frame is None:
                    issue("Select an exterior face at a Cartesian extreme or an axial end in axisymmetry.",
                          "rigid-stop-face", node=stop, field="selection")
                elif shares_normal_constraint(scope, face, frame[0], solid, comp.get("sdim")):
                    issue("Keep the normal displacement free at the stop, including shared edge and corner nodes.",
                          "rigid-stop-restraint", node=stop, field="selection")
        axis_symmetry = False
        if comp.get("sdim") == "2Daxi" and (harmonic or transient or modal):
            edges = symmetry_axis_edges(scope)
            axis_symmetry = all(set(n.selection.entities) <= edges for n in solid.children
                                if n.kind == "solid.symmetry" and n.enabled and n.meta.get("assignment"))
        if harmonic or transient:
            excitation = {"solid.bload", "solid.bodyload", "solid.disp"} if transient else {"solid.bload"}
            allowed = {"solid.damp", "solid.fixed"} | excitation
            if transient and maxwell:
                allowed.add("solid.maxwell")
            if transient and plastic:
                allowed.add("solid.plastic")
            if axis_symmetry:
                allowed.add("solid.symmetry")
            if expansion:
                if {kind for kind in kinds if kind.startswith("solid.")} - allowed:
                    problems.append("Use fixed supports, prescribed displacement or mechanical loads with optional Rayleigh damping for transient thermal expansion.")
            elif not excitation.intersection(kinds) or kinds - allowed - {"material"}:
                problems.append("Use prescribed displacement, boundary loads or body force with fixed supports and optional Rayleigh damping."
                                if transient else
                                "Use fixed constraints and boundary loads with optional Rayleigh damping for dynamic response.")
        if comp.get("sdim") == "2Daxi":
            # A full solid of revolution permits only axial rigid translation.
            # Every edge on the axis additionally needs radial regularity.
            from studio.core.sif import cartesian_face
            edges = scope["entities"]["boundary"]
            radius = max((edge["bounds"][3] for edge in edges), default=0.)
            on_axis = {edge["number"] for edge in edges
                       if max(abs(edge["bounds"][i]) for i in (0,3)) <= 32*math.ulp(radius)}
            restrained = False
            for condition in comp.child("physics.solid").children:
                if not condition.meta.get("assignment"):
                    continue
                for number in condition.selection.entities:
                    bounds = edges[number-1]["bounds"]
                    if condition.kind == "solid.fixed":
                        restrained = True
                        on_axis.discard(number)
                    elif condition.kind in ("solid.roller", "solid.symmetry"):
                        normal = cartesian_face(bounds, 2)
                        if normal == 1:
                            restrained = True
                        if normal == 0:
                            on_axis.discard(number)
                    elif condition.kind == "solid.disp":
                        axes = variant_of(condition)
                        restrained |= "y" in axes
                        if "x" in axes and bounds[0] <= 32*math.ulp(radius):
                            if evaluate(model)[condition.tag]["ux"]["si"] == 0:
                                on_axis.discard(number)
                            else:
                                problems.append(f"Nonzero radial displacement on edge {number} conflicts with the axis.")
            if not restrained:
                problems.append("Constrain axial displacement Y on an edge to prevent rigid translation.")
            for number in sorted(on_axis):
                problems.append(f"Set zero radial displacement or Symmetry on edge {number} at radius zero.")
        elif comp.get("sdim") == "2D" and "solid.fixed" not in kinds:
            # A prescribed x displacement over an edge spanning y fixes rotation,
            # as does a prescribed y displacement on an edge spanning x.
            axes = set()
            locked = False
            for condition in comp.child("physics.solid").children:
                if not condition.meta.get("assignment"):
                    continue
                if condition.kind in ("solid.roller", "solid.symmetry"):
                    for face in condition.selection.entities:
                        b = scope["entities"]["boundary"][face-1]["bounds"]
                        for i, axis in enumerate(("x", "y")):
                            span = b[4-i] - b[1-i]
                            if span > 0 and abs(b[i+3]-b[i]) <= span*1e-10:
                                axes.add(axis)
                                locked = True
                if condition.kind != "solid.disp":
                    continue
                for axis in variant_of(condition):
                    axes.add(axis)
                    i = 1 if axis == "x" else 0
                    for face in condition.selection.entities:
                        edge = scope["entities"]["boundary"][face-1]
                        points = [scope["entities"]["point"][j-1]["bounds"] for j in edge["down"]]
                        locations = {(p[i]+p[i+3])/2 for p in points}
                        locked |= len(locations) > 1 or variant_of(condition) == "xy"
            if axes != {"x", "y"} or not locked:
                problems.append("Fix an edge or prescribe x and y displacements that also prevent rotation.")
        elif comp.get("sdim") == "3D" and not sufficient_3d_constraints(solid, scope["entities"]):
            problems.append("Set a fixed constraint or constrain translations and rotations with prescribed displacements.")
        if modal:
            if modal.get("analysis") == "modal":
                supports = {"material", "solid.fixed"}
                if axis_symmetry:
                    supports.add("solid.symmetry")
                if kinds - supports:
                    problems.append("Use fixed supports and zero external loads for unloaded modes."
                                    if comp.get("sdim") == "2Daxi" else
                                    "Unloaded modes support fixed faces only. Remove loads or choose a loaded analysis.")
            else:
                if kinds - {"material", "solid.fixed", "solid.bload"}:
                    problems.append("Use fixed faces and boundary loads for this analysis.")
                if not any(value.get("si", 0) for n in comp.walk() if n.kind == "solid.bload" and n.meta.get("assignment")
                           for value in facts[n.tag].values()):
                    problems.append("Apply a nonzero boundary load for prestress or buckling.")
        elif not expansion and not kinds.intersection(("solid.bload", "solid.disp", *DOMAIN)):
            problems.append("Set a structural load or prescribed displacement")
    elif route == "mf" or induction:
        if induction and (h.child("ht.fluid") or kinds.intersection(("ht.source", "ht.heatflux", "ht.radiation",
                                                                     "ht.enclosure")) or "ht.temperature" not in kinds):
            problems.append("Use prescribed temperatures and insulated thermal edges for the induction heat balance.")
        if comp.get("sdim") == "2Daxi":
            for condition in comp.child("physics.mf").children:
                if (condition.enabled and condition.meta.get("assignment") and condition.kind in ("mf.pot", "mf.pmc")
                        and magnetic_axis_exclusions(scope, condition.kind).intersection(condition.selection.entities)):
                    issue(f"Move {condition.label} away from the symmetry axis. The azimuthal potential is zero at X = 0.",
                          "magnetic-axis-regularity", node=condition, field="selection")
        if comp.child("physics.cir"):
            sources = [n for n in comp.walk() if n.kind in ("cir.vsource", "cir.isource") and n.meta.get("assignment")]
            coils = [n for n in comp.walk() if n.kind == "mf.coil" and n.meta.get("assignment")]
            if len(sources) != 1:
                problems.append("Add exactly one voltage or current source to the series loop.")
            if len(coils) != 1 or len(coils[0].selection.entities) != 1:
                problems.append("Assign one coil to a single conducting domain.")
            elif sources and sources[0].selection.entities != coils[0].selection.entities:
                problems.append("Assign the circuit source to the coil domain.")
            if len(coils) == 1 and len(coils[0].selection.entities) == 1:
                if coils[0].get("type") == "massive":
                    if harmonic or transient or "cir.isource" in kinds:
                        problems.append("Use a stationary voltage source for a massive conductor.")
                    area = scope["entities"]["domain"][coils[0].selection.entities[0]-1]["measure"]
                    if not math.isclose(area, evaluate(model)[coils[0].tag]["cross_section"]["si"], rel_tol=1e-6):
                        problems.append("Match the massive conductor cross section to its domain area.")
                material = assigned.get(coils[0].selection.entities[0])
                if material and material.get("values").get("sigma"):
                    override = evaluate(model)[material.tag].get("sigma")
                    sigma = override["si"] if override else units.evaluate(str(material.get("values")["sigma"]), {})
                    if sigma <= 0:
                        problems.append("Set positive conductivity on the coil domain.")
            if "mf.ecd" in kinds or "mf.pot" in kinds:
                problems.append("Remove external excitation for a circuit-driven coil.")
        if harmonic and not comp.child("physics.cir") and kinds.intersection(("mf.ecd", "mf.coil")):
            problems.append("Use prescribed magnetic potential for harmonic excitation. Current sources require a stationary study.")
        if not kinds.intersection(("mf.ecd", "mf.coil", "mf.pot")):
            problems.append("Set external current density, a stranded coil or magnetic potential.")
        natural = {b for n in comp.walk() if n.kind == "mf.pmc" and n.meta.get("assignment")
                   for b in n.selection.entities}
        for group in connected_domains(scope):
            if not any(len(item["up"]) == 1 and item["up"][0] in group and item["number"] not in natural
                       for item in scope["entities"]["boundary"]):
                problems.append("Keep magnetic insulation or a prescribed magnetic potential on each connected region.")
    elif route == "shell":
        shell = comp.child("physics.shell")
        domains, edges = (scope["entities"][level] for level in ("domain", "boundary"))
        geometry = comp.child("geometry")
        surface = shell_surface_kind(geometry)
        planar_shell = surface in SHELL_PLANAR_SURFACES
        buckling = bool(modal and modal.get("analysis") == "buckling")
        cylinder_buckling = buckling and surface == "geom.shellCylinder"
        joined_faces = surface == "geom.union" and len(domains) > 1 and conforming_domains(scope)
        if (surface is None or len(domains) != 1 and not joined_faces
                or surface not in SHELL_TRIANGULAR_SURFACES and len(edges) != 4):
            problems.append("Build a flat face, a connected union of flat faces or a quarter-cylinder.")
        else:
            section = shell.child("shell.section")
            if not section.meta.get("configured"):
                issue("Set the thickness in Elastic Shell Section.", "shell-thickness-required", node=section, field="h")
            local_sections = [n for n in shell.children if n.enabled and n.kind == "shell.local_section" and n.meta.get("assignment")]
            if (joined_faces or local_sections) and not planar_shell:
                issue("Use a flat shell for joined faces and local sections.",
                      "shell-local-section-study", node=local_sections[0] if local_sections else shell)
            normals = set()
            simple_supports = [n for n in shell.children if n.enabled and n.kind == "shell.simple" and n.meta.get("assignment")]
            for n in simple_supports:
                directions = {simple_shell_axis(comp, edges[b-1]) for b in n.selection.entities}
                if None in directions:
                    issue("Use Cartesian edges of a flat shell for a simple support.", "shell-simple-edge", node=n,
                          field="selection")
                if variant_of(n) == "normal":
                    normals.update(directions)
            if surface == "geom.shellCylinder":
                if section.meta.get("configured"):
                    thickness = evaluate(model)[section.tag]["h"]["si"]
                    arc = next((edge for edge in edges if shell_symmetry_edge(scope, edge, "z")), None)
                    if arc is None or thickness >= .2*arc["measure"]/math.pi:
                        issue("Use a shell thickness smaller than one tenth of the mid-surface radius.",
                              "shell-thickness-range", node=section, field="h")
                conditions = [n for n in shell.children if n.enabled and n.kind == "shell.symmetry" and n.meta.get("assignment")]
                axes = sorted(n.get("axis") for n in conditions)
                if not cylinder_buckling and (axes != list("xyz") or not all(
                    shell_symmetry_edge(scope, edges[n.selection.entities[0]-1], n.get("axis")) for n in conditions
                )):
                    problems.append("Set one shell symmetry on each of the X = 0, Y = 0 and Z = 0 boundaries.")
            elif not normals.issuperset((0, 1)) and not any(
                    n.kind == "shell.clamped" and n.enabled and n.meta.get("assignment") for n in shell.children):
                issue("Clamp an edge, or restrain in-plane normal displacement at two orthogonal simple supports.",
                      "shell-restraint-required" if simple_supports else "shell-clamp-required",
                      node=shell, command="input-shell.simple" if simple_supports else "input-shell.clamped")
        if modal and not buckling and kinds.intersection(("shell.pressure", "shell.edge_load")):
            issue("Remove shell loads to solve unloaded modes.", "shell-modes-unloaded", node=shell)
        if "shell.diaphragm" in kinds and not cylinder_buckling:
            issue("Use Shell End Diaphragm in a quarter-cylinder buckling study.", "shell-diaphragm-study", node=shell)
        if cylinder_buckling:
            edge_axes = {edge["number"]: cylindrical_shell_boundary_axis(edge["bounds"]) for edge in edges}
            loads = evaluate(model)
            for message, code, node, field in cylinder_buckling_issues(
                shell, edge_axes, lambda n: n.selection.entities, lambda n, key: loads[n.tag][key].get("si")
            ):
                issue(message, code, node=node, field=field)
        elif buckling:
            edge_loads = [n for n in shell.children if n.enabled and n.kind == "shell.edge_load" and n.meta.get("assignment")]
            if not planar_shell or kinds.intersection(("shell.pressure", "shell.symmetry")):
                issue("Use a flat shell with clamped or simply supported edges and in-plane reference loads.",
                      "shell-buckling-scope", node=shell)
            loads = evaluate(model)
            if not any(any(loads[n.tag][key].get("si") for key in ("qx", "qy")) for n in edge_loads):
                issue("Apply a nonzero in-plane Shell Edge Load for buckling.", "shell-buckling-load", node=shell)
            for node in edge_loads:
                if loads[node.tag]["qz"].get("si") != 0:
                    issue("Set the transverse component to zero for shell buckling.", "shell-buckling-plane", node=node, field="qz")
        if "shell.edge_load" in kinds and not (planar_shell or cylinder_buckling):
            issue("Use Shell Edge Load on a flat mid-surface or in quarter-cylinder buckling.",
                  "shell-edge-load-study", node=shell)
        if not modal and not kinds.intersection(("shell.pressure", "shell.edge_load")):
            problems.append("Apply Normal Pressure or a Shell Edge Load on a flat surface.")
        if (harmonic or transient or modal) and int(study.get("np", 1) or 1) != 1:
            issue("Use one solver process for shell dynamics.", "shell-dynamics-serial", node=study)
        end = transient.meta["seconds"] * transient.meta["outputs"] if transient else None
        schedules = time_tables(shell, evaluate(model))
        for feature, category in (("shell.pressure", "shell-pressure"), ("shell.edge_load", "shell-edge-load")):
            check_time_coverage([law for law in schedules if law[0].kind == feature], end, category, issue)
    elif route == "beam":
        beam = comp.child("physics.beam")
        ends = straight_beam_endpoints(scope)
        section = beam.child("beam.section")
        if not ends:
            problems.append("Build one straight beam from connected collinear segments with two endpoints.")
        elif not section.meta.get("configured"):
            issue("Set area, moments of area, torsional constant and orientation in Elastic Beam Section.",
                  "beam-section-required", node=section)
        else:
            tangent = np.subtract(ends[1]["bounds"][:3], ends[0]["bounds"][:3])
            values = evaluate(model)[section.tag]
            reference = np.array([values["n"+axis]["si"] for axis in "xyz"])
            if np.linalg.norm(np.cross(tangent, reference)) <= 1e-8*np.linalg.norm(tangent)*np.linalg.norm(reference):
                issue("Choose an axis 2 reference direction with a component across the beam.",
                      "beam-axis-parallel", node=section, field="ny")
        active = [n for n in beam.children if n.enabled and n.meta.get("assignment")]
        fixed = [i for n in active if n.kind == "beam.fixed" for i in n.selection.entities]
        loaded = [i for n in active if n.kind == "beam.tip" for i in n.selection.entities]
        distributed = [n for n in active if n.kind == "beam.line_load" and n.selection.entities]
        assigned = set()
        for node in distributed:
            domains = set(node.selection.entities)
            if domains & assigned:
                issue("Assign each loaded segment to one Distributed Line Load. Combine force components in that feature.",
                      "beam-line-load-overlap", node=node, field="selection")
            assigned.update(domains)
        outer = {vertex["number"] for vertex in ends}
        if len(fixed) != 1 or ends and not set(fixed) <= outer:
            problems.append("Select exactly one endpoint in Fixed End.")
        if len(loaded) > 1 or set(loaded).intersection(fixed) or ends and not set(loaded) <= outer:
            problems.append("Apply the force and moment at the endpoint opposite the clamp.")
        if modal and any(n.kind in ("beam.tip", "beam.line_load") for n in active):
            problems.append("Remove or deactivate the point and line loads for unloaded beam modes.")
        if (harmonic or transient) and int(study.get("np", 1) or 1) != 1:
            issue("Use one solver process for beam dynamics.", "beam-dynamics-serial", node=study)
        end = transient.meta["seconds"] * transient.meta["outputs"] if transient else None
        check_time_coverage(time_tables(beam, evaluate(model)), end, "structural", issue)
    elif route == "plate":
        plate = comp.child("physics.plate")
        if not plate.child("plate.lemm").meta.get("configured"):
            problems.append("Set plate thickness in Linear Elastic Material.")
        if modal and kinds.intersection(("plate.load", "plate.disp")):
            problems.append("Use an unloaded plate with clamped or simply supported edges for eigenfrequencies.")
        if not modal and not kinds.intersection(("plate.load", "plate.disp")):
            problems.append("Apply a plate load or prescribed deflection or rotation.")
        if "plate.clamped" not in kinds and not all(
                any(n.kind == "plate.simple" and n.meta.get("assignment") and edge["number"] in n.selection.entities
                    for n in plate.children) for edge in scope["entities"]["boundary"]):
            problems.append("Clamp an edge or simply support the entire plate perimeter.")
    elif route == "acpr":
        acoustic = comp.child("physics.acpr")
        if model.studies() and not (harmonic or transient or modal):
            problems.append("Use Frequency Domain, Time Dependent or Eigenfrequency for Pressure Acoustics.")
        excited = [n for n in acoustic.children if n.enabled and n.meta.get("assignment")]
        initial = acoustic.child("acpr.start")
        volume_sources = [n for n in excited if n.kind == "acpr.pulse"]
        if initial and initial.enabled and not transient:
            issue("Select a Time Dependent study for Initial Pressure and Rate.",
                  "acoustic-initial-time-study", node=initial)
        annular = comp.get("sdim") == "2Daxi"
        reaches_axis = annular and any(domain["bounds"][0] <= 0. for domain in scope["entities"]["domain"])
        if modal:
            if int(study.get("np", 1) or 1) != 1:
                issue("Use one solver process for acoustic cavity eigenfrequencies.",
                      "acoustic-modal-serial", node=study)
            if reaches_axis:
                issue("Use a positive inner radius for meridional acoustic eigenfrequencies.",
                      "acoustic-modal-annulus", node=study)
            for node in excited:
                if node.kind != "acpr.soft":
                    issue(f"Disable {node.label} for unloaded acoustic cavity modes.",
                          "acoustic-modal-unloaded", node=node)
        if transient:
            from studio.core.sif import cartesian_face

            if reaches_axis:
                issue("Use a positive inner radius for transient meridional pressure waves.",
                      "acoustic-transient-annulus", node=study)
            for node in excited:
                if node.kind in ACOUSTIC_FREQUENCY_ONLY:
                    issue(f"{node.label} requires a Frequency Domain study.",
                          "acoustic-frequency-feature", node=node)
                if annular and node.kind == "acpr.pwr" and any(
                    cartesian_face(scope["entities"]["boundary"][side-1]["bounds"], 2) != 1
                    for side in node.selection.entities
                ):
                    issue("Use Plane Wave Radiation on an axial end of the annular meridian.",
                          "acoustic-annular-radiation-end", node=node, field="selection")
        elif not modal:
            for node in volume_sources:
                issue("Select a Time Dependent study for a transient monopole source.",
                      "acoustic-volume-source-time-study", node=node)
        facts = evaluate(model)
        end = transient.meta["seconds"] * transient.meta["outputs"] if transient else None
        check_time_coverage(time_tables(acoustic, facts), end, "acoustic", issue)
        if transient:
            resistances = [node for node in excited if node.kind == "acpr.imp"]
            if resistances:
                fluid_materials = {domain: material for domain, material in assigned.items() if material.enabled}
                parameters = model.parameters()
                boundaries = {row["number"]: row for row in scope["entities"]["boundary"]}
                for node in resistances:
                    values = facts.get(node.tag, {})
                    if node.meta.get("acoustic_impedance"):
                        issue("Choose Constant impedance for a time-dependent termination.",
                              "acoustic-impedance-constant", node=node, field="Z")
                        continue
                    if values.get("Zimag", {}).get("si", 0) != 0:
                        issue("Set specific reactance to zero for a time-dependent termination.",
                              "acoustic-impedance-resistive", node=node, field="Zimag")
                        continue
                    resistance = values.get("Z", {}).get("si")
                    up = [boundaries[side]["up"] for side in node.selection.resolve(boundaries)]
                    if any(len(adjacent) != 1 for adjacent in up):
                        issue("Select exterior boundaries for the acoustic termination.",
                              "acoustic-impedance-exterior", node=node, field="selection")
                        continue
                    for adjacent in up:
                        material = fluid_materials.get(adjacent[0])
                        if material is None or resistance is None:
                            continue
                        properties = material.get("values") or {}
                        try:
                            density, speed = (float(units.evaluate(properties[key], parameters)) for key in ("rho", "c"))
                        except (KeyError, ValueError, TypeError):
                            continue
                        try:
                            acoustics.transient_impedance_ratio(resistance, density, speed)
                        except ValueError as exc:
                            issue(str(exc), "acoustic-impedance-range", node=node, field="Z")
                            break
        viscous = False
        for material in comp.child("materials").children:
            if not material.enabled:
                continue
            values = facts.get(material.tag, {})
            if modal and any(values.get(key, {}).get("si", 0) > 0 for key in ("sound_damping", "sound_diffusivity")):
                issue("Acoustic cavity modes require a lossless fluid.",
                      "acoustic-modal-lossless", node=material, field="sound_damping" if
                      values.get("sound_damping", {}).get("si", 0) else "sound_diffusivity")
            if transient and values.get("sound_damping", {}).get("si", 0) != 0:
                issue("Set harmonic sound damping to zero for the transient wave equation.",
                      "acoustic-transient-lossless", node=material, field="sound_damping")
            if values.get("sound_diffusivity", {}).get("si", 0) > 0:
                viscous = True
                if harmonic:
                    issue("Set viscous acoustic diffusivity to zero for the Helmholtz equation.",
                          "acoustic-viscous-time-study", node=material, field="sound_diffusivity")
        if transient and viscous:
            for boundary in excited:
                if boundary.kind in ACOUSTIC_INVISCID_BOUNDARIES:
                    issue("Use pressure, hard or soft boundaries with viscous acoustic diffusivity.",
                          "acoustic-viscous-boundary", node=boundary)
        sources = [n for n in excited if n.kind == "acpr.src"]
        surfaces = [n for n in excited if n.selection.level == "boundary"]
        if comp.get("sdim") == "2Daxi":
            axis = symmetry_axis_edges(scope)
            for surface in surfaces:
                if axis.intersection(surface.selection.entities):
                    issue(f"Move {surface.label} off the symmetry axis. The pressure has zero radial gradient at X = 0.",
                          "acoustic-axis-regularity", node=surface, field="selection")
        if harmonic:
            for n in surfaces:
                if table := n.meta.get("acoustic_impedance"):
                    try:
                        acoustics.impedance_samples(table["samples_hz"], harmonic.meta["hz"])
                    except ValueError as exc:
                        issue(f"{n.label}. {exc}", "impedance-frequency-range", node=n)
        waves = [n for n in surfaces if n.kind == "acpr.swr"]
        observers = [n for n in surfaces if n.kind == "acpr.efc"]
        if len(scope["entities"]["domain"]) > 1 and (waves or observers):
            problems.append("Use one acoustic domain for spherical radiation and exterior pressure results.")
        if len(observers) > 32:
            problems.append("Use at most 32 exterior observation points per study.")
        if waves or observers:
            if any(n.enabled and facts.get(n.tag, {}).get("sound_damping", {}).get("si", 0) > 0
                   for n in comp.child("materials").children):
                problems.append("Spherical radiation and exterior pressure evaluation require a lossless fluid.")
            for n in observers:
                wave = next((w for w in waves if w.selection.entities == n.selection.entities), None)
                if not wave:
                    problems.append(f"{n.label} needs the full Spherical Wave Radiation surface.")
                    continue
                centre = [facts[wave.tag][k]["si"] for k in ("x0", "y0", "z0")]
                point = [facts[n.tag][k]["si"] for k in ("px", "py", "pz")]
                radius = max(abs(scope["entities"]["boundary"][b-1]["bounds"][j] - centre[j%3])
                             for b in wave.selection.entities for j in range(6))
                if math.dist(centre, point) <= radius:
                    problems.append(f"Move {n.label} outside the radiation sphere.")
        incident = [wave for wave in waves if wave.get("incident") == "plane"]
        if incident:
            if len(waves) != 1 or len(scope["entities"]["domain"]) != 1:
                problems.append("Use a single acoustic domain and one closed outer sphere for plane-wave scattering.")
        elif not modal and not kinds.intersection(("acpr.pressure", "acpr.nacc")) and not (
                transient and initial and initial.enabled):
            if transient:
                laws = [facts[node.tag]["injection_derivative"] for node in volume_sources]
                active = any(law.get("si") or any(value for _, value in law.get("samples", ())) for law in laws)
                if not active:
                    if volume_sources:
                        issue("Set a nonzero volume injection rate derivative.", "zero-transient-acoustic-source",
                              node=volume_sources[0], field="injection_derivative")
                    else:
                        problems.append("Set an initial pressure or rate, add a transient monopole source, prescribe pressure or use normal acceleration.")
            elif not any(value["si"] != 0 for source in sources for value in facts[source.tag].values()):
                if sources:
                    issue("Set a nonzero real or imaginary volume injection.", "zero-acoustic-source",
                          node=sources[0], field="source_real")
                else:
                    problems.append("Add a monopole domain source, prescribe a pressure or normal acceleration, "
                                    "or specify an incident plane wave.")
    elif route == "cd" or heating:
        if kinds.intersection(SOLID_ELECTRODE):
            electrodes = [n for n in comp.walk() if n.kind == "cd.electrode" and n.meta.get("assignment")]
            dimension = comp.get("sdim")
            boundary_label = "face" if dimension == "3D" else "edge"
            if (len(scope["entities"]["domain"]) != 2
                    or not (study and study.child("study.stationary"))
                    or comp.child("physics.tds") or kinds.intersection(("cd.es", "cd.source"))):
                problems.append("Use stationary Current Distribution with two domains and no external electrode surface or volume source.")
            if dimension == "2Daxi":
                axis = symmetry_axis_edges(scope)
                for node in comp.walk():
                    if (node.kind in SOLID_ELECTRODE and node.enabled and node.meta.get("assignment")
                            and node.selection.level == "boundary" and axis.intersection(node.selection.entities)):
                        issue(f"Move {node.label} to an edge with positive revolved area.", "electrode-axis-area",
                              node=node, field="selection")
            if heating and (couplings := comp.child("multiphysics")) and (heat := couplings.child("mp.ech")):
                stack_heat = heat.get("solid_heat", False)
                interfaces = [n for n in comp.walk() if n.kind == "cd.ies" and n.enabled and n.meta.get("assignment")]
                if dimension == "3D" and not stack_heat:
                    problems.append("Select Electrode, electrolyte and interface activation for the 3D heated stack.")
                if not stack_heat and heat.get("bnd_heat", True):
                    problems.append("Select electrolyte heating only or enable the full stack including interface activation.")
                if "cd.encd" in kinds or any(n.get("film_on") for n in interfaces):
                    problems.append("Use a solid voltage or ground and an interface without a film for stack heating.")
                if stack_heat and (comp.child("physics.cd").get("dist") == "primary"
                                   or any(n.get("kin") not in ("linear", "bv") for n in interfaces)):
                    problems.append("Use secondary Current Distribution and linear or Butler–Volmer interface kinetics for full stack heating.")
            if len(electrodes) != 1 or len(electrodes[0].selection.entities) != 1:
                problems.append("Select exactly one solid electrode domain.")
            else:
                solid_domain = electrodes[0].selection.entities[0]
                boundaries = scope["entities"]["boundary"]
                shared = {b["number"] for b in boundaries if len(b["up"]) == 2}
                assigned = {i for n in comp.walk() if n.kind == "cd.ies" and n.meta.get("assignment")
                            for i in n.selection.entities}
                if not shared or shared != assigned:
                    problems.append(f"Assign Internal Electrode Surface to all shared {boundary_label}s of the electrode and electrolyte.")
                for n in comp.walk():
                    if n.kind in ("cd.epot", "cd.egnd", "cd.encd", "cd.pot", "cd.ncd", "cd.sym") and n.meta.get("assignment"):
                        metal = n.kind in ("cd.epot", "cd.egnd", "cd.encd")
                        if any((solid_domain in boundaries[i-1]["up"]) != metal for i in n.selection.entities):
                            problems.append(f"Move {n.label} to an exterior {boundary_label} of the {'electrode' if metal else 'electrolyte'}.")
            if not kinds.intersection(("cd.epot", "cd.egnd", "cd.encd")):
                problems.append("Apply a potential, ground or current density to the solid electrode.")
        if not kinds.intersection(("cd.pot", "cd.es")):
            problems.append("Set an electrolyte potential or a potential-controlled electrode.")
        surfaces = [n for n in comp.walk() if n.kind == "cd.es" and n.meta.get("assignment")]
        controls = [n for n in surfaces if n.get("control") in ("current", "avg_current")]
        if transient:
            for n in controls:
                if n.meta.get("pulse"):
                    index = evaluate(model)[n.tag]["pulse_end"]["si"]/transient.meta["seconds"]
                    if transient.meta["motion"]["integrator"] != "euler" or not (
                            0 < round(index) < transient.meta["outputs"] and math.isclose(index, round(index), rel_tol=1e-12)):
                        problems.append("Use explicit Euler and place the current switch on an interior output time.")
        if any(n.child("cd.er") for n in surfaces) and comp.child("physics.tds"):
            problems.append("Remove side reactions before coupling species flux to electrode current.")
        if any(n.get("film_on") for n in surfaces) and (heating or comp.child("physics.tds")):
            problems.append("Use resistive films with standalone current distribution only.")
        moving = [s for s in surfaces if s.get("moving")]
        if moving and not transient:
            problems.append("Add a time-dependent study for electrode motion.")
        if transient:
            if not moving or len(moving) != len(surfaces) or "cd.pot" not in kinds:
                problems.append("Use deforming electrodes and a fixed electrolyte potential for mesh motion.")
            if comp.get("sdim") != "2D" or kinds.intersection(("cd.ncd", "cd.source")):
                problems.append("Use a planar electrolyte without other current sources for electrode motion.")
        if controls and heating:
            problems.append("Use potential-controlled electrodes for electrochemical heating.")
        if heating and comp.child("multiphysics"):
            heat = comp.child("multiphysics").child("mp.ech")
            if heat and heat.get("solid_heat", False) and not kinds.intersection(SOLID_ELECTRODE):
                problems.append("Assign a solid Electrode and Internal Electrode Surface for full stack heating.")
        if heating and "ht.source" in kinds:
            problems.append("Remove the competing volumetric source before adding electrochemical heating.")
        if heating and comp.child("multiphysics") and comp.child("multiphysics").child("mp.ech").get("bnd_heat", True):
            electrodes = {i for n in surfaces if n.get("kin") != "primary" for i in n.selection.entities}
            if any(electrodes.intersection(n.selection.entities) for n in h.children
                   if n.kind in ("ht.heatflux", "ht.radiation", "ht.symmetry") and n.meta.get("assignment")):
                problems.append("Remove the overlapping thermal condition or select electrolyte heating only.")
        if len(controls) > 1:
            problems.append("Use current control on one electrode only.")
        for n in controls:
            if "phis_"+n.tag in model.parameters():
                problems.append(f"Rename parameter phis_{n.tag} reserved for the solved potential.")
            if "cd.pot" not in kinds and len(surfaces) == len(controls):
                problems.append("Set a counter electrode potential for current control.")
            target = evaluate(model)[n.tag]["iavg" if n.get("control") == "avg_current" else "Iset"]["si"]
            if n.get("kin") == "tafel_a" and target <= 0 or n.get("kin") == "tafel_c" and target >= 0:
                problems.append("Use positive anodic or negative cathodic current for Tafel kinetics.")
        if "cd.es" in kinds and "cd.pot" not in kinds:
            if len(surfaces) < 2 and "cd.ncd" not in kinds:
                problems.append("Set a counter electrode, electrolyte potential or current density.")
    elif route == "pde":
        equations = [node for node in comp.child("physics.pde").children if node.kind == "pde.cfeq" and node.enabled]
        default = next((node for node in equations if variant_of(node) == "background"), None)
        if not default or not default.meta.get("configured"):
            problems.append("Set the default coefficients in Coefficient Form PDE.")
        values = evaluate(model)
        domains = [row["number"] for row in scope["entities"]["domain"]]
        tables = pde_time_tables(comp.child("physics.pde"), values, domains)
        end = transient.meta["seconds"] * transient.meta["outputs"] if transient else None
        check_time_coverage([(node, key, law) for node, key, law, _ in tables], end, "pde", issue)
        if transient:
            for node in equations:
                if node.tag in values and values[node.tag]["da"]["si"] <= 0:
                    issue("Set a positive time derivative coefficient for a transient study.",
                          "pde-transient-coefficient", node=node, field="da")
        if not transient and "pde.dir" not in kinds:
            problems.append("Set a Dirichlet value on at least one face.")
    species = dissolved_species(model)
    if len(species) == 2:
        facts = evaluate(model)
        time = study.child("study.time") if study else None
        end = time.meta["seconds"] * time.meta["outputs"] if time else None
        scheme = "flow_supg" if flow else "supg"
        conversions = [node for ph in species for node in tds_conversions(ph)]
        if conversions and (not supports_species_conversion(model) or len(conversions) != 1):
            issue("Use one conversion on a fixed mesh with two dissolved species and prescribed velocity or Elmer laminar or Stokes flow.",
                  "species-conversion-scope", node=conversions[0])
        if flow and not supports_shared_species_flow(model):
            issue("Use Elmer laminar or Stokes flow on a fixed mesh to transport both species.",
                  "independent-species-flow", node=flow)
        for ph in species:
            transport = ph.child("tds.tp")
            active_inputs = [n for n in ph.children if n.enabled and n.meta.get("assignment")]
            unsupported = next((n for n in active_inputs if n.kind not in ("tds.conc", "tds.flux", "tds.sym", "tds.reac")
                                or n.kind == "tds.flux" and variant_of(n) != "general"
                                or n.kind == "tds.reac" and variant_of(n) != "conversion" and facts[n.tag]["k"]["si"]), None)
            if unsupported:
                issue(f"{ph.label} supports prescribed concentration, inward flux, symmetry and a source with zero reaction rate constant.",
                      "independent-species-input", node=unsupported)
            if conversions and ph is conversions[0].parent and any(
                    n.kind == "tds.reac" and n is not conversions[0] for n in active_inputs):
                issue("Keep one reaction on the receiving species while conversion is active.",
                      "species-conversion-source-conflict", node=conversions[0])
            expected = scheme.removesuffix("supg") + "galerkin" if tds_consumed_by_conversion(ph) else scheme
            if not transport.meta.get("configured") or variant_of(transport) != expected:
                velocity = "the computed flow" if flow else "a prescribed velocity"
                issue(f"Set the diffusivity and {velocity} for {ph.label}.",
                      "independent-species-diffusion", node=transport, field="D")
            if not time and not any(n.kind == "tds.conc" for n in active_inputs):
                issue(f"Prescribe an exterior concentration for {ph.label}.",
                      "independent-species-reference", node=ph)
            check_time_coverage(time_tables(ph, facts), end, "species", issue)
    elif species:
        ph = comp.child("physics.tds")
        if not ph.child("tds.tp").meta.get("configured"):
            problems.append("Set diffusivity, signed charge and absolute temperature in Transport Properties."
                            if section_migration(comp) else "Set the diffusion coefficient and velocity in Transport Properties.")
        if comp.child("physics.cd") and "tds.esc" in kinds:
            transport = ph.child("tds.tp")
            inputs = evaluate(model).get(transport.tag, {})
            if not inputs or variant_of(transport) != "galerkin" or any(
                    inputs[key]["si"] for key in ("ux", "uy", "uz")):
                problems.append("For electrode diffusion choose Galerkin with zero velocity and no migration.")
            if kinds.intersection(("tds.reac", "tds.flux", "tds.outflow", "cd.ncd", "cd.source")):
                problems.append("Use only electrode flux and fixed bulk concentration for electrode diffusion.")
            if "cd.pot" not in kinds:
                problems.append("Set a reference electrolyte potential for electrode diffusion.")
            for surface in comp.child("physics.cd").children:
                if surface.kind == "cd.es" and variant_of(surface) == "bv_conc" and not any(
                        n.kind == "tds.esc" and n.meta.get("assignment") and paired_surface(comp, n) is surface
                        for n in ph.children):
                    problems.append("Assign a matching Faraday flux to the concentration-dependent electrode.")
            for flux in (n for n in ph.children if n.kind == "tds.esc" and n.meta.get("assignment")):
                surface = paired_surface(comp, flux)
                if surface and variant_of(surface) == "bv_conc" and variant_of(flux) == "nernst":
                    problems.append("Choose Faraday flux for concentration-dependent Butler–Volmer kinetics.")
                if not surface or variant_of(surface) not in ("linear", "bv", "bv_conc"):
                    problems.append(f"{flux.label} requires a matching potential-controlled linear or Butler–Volmer electrode.")
        elif comp.child("physics.cd"):
            if not ph.child("tds.tp").get("mig") and not section_migration(comp):
                problems.append("Choose Nernst–Planck in Transport Properties or add Electrode Surface Coupling.")
            if section_migration(comp) and ph.child("tds.tp").meta.get("configured") and not ph.child("tds.tp").get("mig"):
                problems.append("Switch Transport Properties to Nernst–Planck migration.")
            if kinds.intersection(("cd.es", "cd.ncd", "tds.flux", "tds.outflow", "tds.reac")):
                problems.append("Migration supports prescribed electrolyte potentials and concentrations only.")
            def faces(kind):
                return {b for n in comp.walk() if n.kind == kind and n.meta.get("assignment") for b in n.selection.entities}
            if faces("cd.pot") != faces("tds.conc"):
                problems.append("Prescribe concentration on the same edges as electrolyte potential."
                                if section_migration(comp) else "Prescribe concentration on the same faces as electrolyte potential.")
        if flow and ph.child("tds.tp").get("usrc") != "spf":
            problems.append("Choose computed velocity in Transport Properties to couple Laminar Flow.")
        movers = [n for n in comp.child("definitions").children if n.kind == "dg.pnmv"]
        if movers:
            sources = [f for f in movers if variant_of(f) == "flux_speed"]
            if any(variant_of(f) == "mean_speed" for f in movers) and len(sources) != 1:
                problems.append("Use one dissolution selection to drive the opposite edge.")
            prescribed = {i for n in ph.children if n.kind == "tds.conc" for i in n.selection.entities}
            if not prescribed or any(set(f.selection.entities) - prescribed for f in sources):
                problems.append("Prescribe concentration on each dissolving edge for the stationary flux solve.")
            if any(n.kind == "tds.init" and n.meta.get("configured") for n in ph.children):
                problems.append("Remove initial values for quasi-static mesh motion.")
        if not transient and "tds.conc" not in kinds:
            problems.append("Set a concentration on an exterior face.")
        facts = evaluate(model)
        if tables := time_tables(ph, facts):
            time = study.child("study.time") if study else None
            end = time.meta["seconds"] * time.meta["outputs"] if time else None
            check_time_coverage(tables, end, "species", issue)
            for node, key, _ in tables:
                if not time:
                    continue
                if time.meta.get("motion"):
                    issue(f"{node.label} requires a fixed mesh for a species time table.", "species-time-geometry", node=node, field=key)
                if comp.child("physics.cd"):
                    issue(f"{node.label} uses a species time table outside the supported electrochemical coupling.",
                          "species-time-coupling", node=node, field=key)
        if ph.get("stab") and any(facts[n.tag]["k"]["si"] for n in ph.children
                                  if n.kind == "tds.reac" and n.meta.get("assignment")):
            problems.append("Choose Galerkin in Transport Properties for a first-order reaction.")
    elif route == "es":
        if "es.infinity" in kinds:
            outer = [n for n in comp.walk() if n.kind == "es.infinity" and n.meta.get("assignment")]
            if len(outer) != 1 or "es.ground" in kinds:
                problems.append("Select the complete outer sphere as one infinity boundary without a separate ground.")
            else:
                boxes = [scope["entities"]["boundary"][b-1]["bounds"] for b in outer[0].selection.entities]
                extent = [max(box[i+3] for box in boxes) for i in range(3)]
                extent += [-min(box[i] for box in boxes) for i in range(3)]
                if min(extent) <= 0 or min(extent) < .999*max(extent):
                    problems.append("Electric Infinity requires an outer sphere centered at the origin.")
        elif "es.ground" not in kinds:
            problems.append("Set a ground face")
        if not kinds.intersection(("es.pot", "es.scd", "es.scharge", "es.terminal")):
            problems.append("Set a potential, charge or capacitance terminal")
        if "es.terminal" in kinds:
            terminals = [n for n in comp.walk() if n.kind == "es.terminal" and n.meta.get("assignment")]
            if len(terminals) != 1 or kinds.intersection(("es.pot", "es.scd", "es.scharge")):
                problems.append("Use one capacitance terminal against ground or infinity without other excitation")
            elif evaluate(model)[terminals[0].tag]["V0"]["si"] != 1:
                problems.append("Set the capacitance terminal to 1 V")
    if flow:
        if transient and comp.get("sdim") == "2D" and not foam_study(model) and not species and not h:
            issue("Select OpenFOAM for standalone planar transient flow or switch Study to Stationary.",
                  "transient-openfoam-required", node=study)
        from studio.core.sif import flow_axis
        conditions = [n for n in comp.child("physics.spf").children if n.meta.get("assignment")]
        if turbulent(comp):
            if not flow.child("spf.init").meta.get("ke_inputs"):
                problems.append("Set initial k and epsilon under Initial Values.")
            assigned_edges = {i for n in conditions for i in n.selection.entities}
            if set(range(1, len(scope["entities"]["boundary"])+1)) - assigned_edges:
                problems.append("Assign the remaining edges explicitly. Wall functions need a wall distance.")
            for n in conditions:
                keys = descriptor(n.kind, variant_of(n), planar=True, ke=True)["fields"]
                if any(p["key"] not in expressions(n) for p in keys):
                    problems.append(f"Set turbulence inputs on {n.label}.")
        if comp.get("sdim") == "2Daxi":
            edges = scope["entities"]["boundary"]
            radius = max((e["bounds"][3] for e in edges), default=0.)
            for edge in edges:
                x0, x1 = edge["bounds"][0], edge["bounds"][3]
                if max(abs(x0), abs(x1)) <= 32*math.ulp(radius):
                    applied = [n for n in conditions if edge["number"] in n.selection.entities]
                    if not applied or any(n.kind != "spf.symmetry" for n in applied):
                        problems.append(f"Assign Symmetry to edge {edge['number']} at radius zero.")
        if any(n.kind == "spf.symmetry" or n.kind == "spf.wall" and variant_of(n) == "slip" for n in conditions):
            for n in conditions:
                inlet = n.kind == "spf.inlet" and variant_of(n) in ("normal", "volume_rate", "mass_rate")
                if not (inlet or n.kind == "spf.symmetry" or n.kind == "spf.wall" and variant_of(n) == "slip"
                        or n.kind == "spf.outlet" and variant_of(n) == "normal"):
                    continue
                for number in n.selection.entities:
                    face = scope["entities"]["boundary"][number-1]
                    domain = scope["entities"]["domain"][face["up"][0]-1] if inlet else None
                    if flow_axis(face["bounds"], domain["bounds"] if domain else None, 3 if comp.get("sdim") == "3D" else 2) is None:
                        problems.append(f"Face {number}: slip or symmetry needs axis-aligned normals and exterior-end inlets")
        buoyancy = variant_of(comp.child("multiphysics").child("mp.nitf")) == "boussinesq" if comp.child("multiphysics") else False
        if buoyancy and "spf.gravity" in kinds:
            direction = "−Z" if comp.get("sdim") == "3D" else "−Y"
            problems.append(f"Remove explicit gravity when using Boussinesq buoyancy with gravity along {direction}.")
        from .foam import free_surface
        tank = free_surface(study)
        if not (buoyancy or tank) and not kinds.intersection(("spf.inlet", "spf.gravity", "spf.vf")):
            problems.append("Set an inlet or a domain force")
        closed_buoyancy = buoyancy and "spf.inlet" not in kinds
        if not (closed_buoyancy or tank) and not kinds.intersection(("spf.outlet", "spf.open")):
            problems.append("Set an outlet or open boundary")
        release = model.studies()[0].meta.get("particle") if model.studies() else None
        if release:
            if release.get("mode") == "inlet" and "spf.inlet" not in kinds:
                problems.append("Assign at least one inlet for the selected particle release.")
            last_pulse = release.get("delay", 0) + (release.get("pulses", 1)-1)*release.get("period", 0)
            if transient and transient.meta["outputs"] > 1 and last_pulse >= (transient.meta["outputs"]-1)*transient.meta["seconds"]:
                issue("Save velocity frames beyond the final injection pulse.", "particle-release-time",
                      node=study, field="particle-release")
        if transient and model.studies()[0].meta.get("particle") and transient.meta["outputs"] < 2:
            problems.append("Save at least two velocity frames for particle tracing.")
        if model.studies() and model.studies()[0].meta.get("particle") and "spf.outlet" not in kinds:
            problems.append("Particle tracing requires a designated outlet")
    if e:
        end = transient.meta["seconds"] * transient.meta["outputs"] if transient else None
        laws = time_tables(e, material_facts)
        check_time_coverage(laws, end, "electrical", issue)
        if transient and resistive_heating and laws:
            from studio.core.contact_joule import (
                independent_voltage_samples, independent_voltage_tables, mixed_drive_programs,
                prescribed_drives, scheduled_drive, voltage_pair,
            )

            def constant_input(node, key, _):
                return material_facts.get(node.tag, {}).get(key, {}).get("si")

            try:
                mixed = mixed_drive_programs(e, constant_input) if sdim in ("2D", "3D") else None
                independent = None
                if sdim in ("2D", "3D"):
                    independent = [row["table"] for row in mixed] if mixed else independent_voltage_tables(e, constant_input)
                if independent:
                    tables = {law["dependencies"][0]: law["samples"] for _, _, law in laws}
                    independent_voltage_samples(independent, tables, end)
                else:
                    if any(node.kind == "ec.ground" for node in prescribed_drives(e)):
                        scheduled_drive(e, constant_input, spatial=sdim in ("2D", "3D"))
                    elif sdim not in ("2D", "3D") or not voltage_pair(e, constant_input):
                        raise ValueError("Set an electrical ground and scheduled drive, or two prescribed terminal potentials on a Cartesian joint.")
            except ValueError as error:
                node, key, _ = laws[0]
                issue(str(error), "contact-joule-time-drive", node=node, field=key)
        elif "ec.ground" not in kinds or not kinds.intersection(("ec.pot", "ec.ncd")):
            problems.append("Set ground and a potential or normal current density")
    return problems


# The roadmap augments native discovery. Non-admitted rows never supply an action.
# Default conditions are owned by their interface. Only explicit assignments override them.
NATURAL = {
    "acpr.hard": "Rigid wall with zero normal acceleration on unassigned faces.",
    "cd.ins": "Zero normal current on unassigned exterior boundaries of the electrolyte or solid electrode.",
    "pde.zf": "Zero normal diffusive flux outside explicit boundary conditions.",
    "tds.nf": "Zero normal diffusive flux on exterior faces without an explicit condition.",
    "solid.free": "Zero applied traction outside fixed and loaded faces.",
    "spf.wall": "Stationary no-slip wall outside inlet and outlet faces.",
    "ht.insulation": "Zero normal heat flux outside prescribed temperature and cooling faces.",
    "es.zc": "Zero normal electric displacement on other exterior faces.",
    "ec.ins": "Zero normal current on exterior boundaries without an imposed potential, ground or normal current density.",
}
CONSTITUTIVE = {
    "acpr.pam": "Helmholtz pressure waves use density, sound speed and optional sound damping from the assigned fluid.",
    "cd.elyte": "Charge conservation uses the assigned conductivity on domains outside the solid electrode selection.",
    "solid.lemm": "Isotropic small-strain elasticity uses Young’s modulus and Poisson’s ratio from each domain material.",
    "spf.fp": "Incompressible laminar flow uses density and dynamic viscosity from the domain material.",
    "ht.solid": "Solid conduction uses the thermal conductivity of each domain material.",
    "es.ccm": "Charge conservation uses the relative permittivity of the domain material.",
    "ec.cc": "Current conservation uses the electrical conductivity of each domain material.",
}
DEFAULTS = {
    "acpr.init": "Each frequency solves for complex pressure directly. No time-domain initial pressure is applied.",
    "mf.al": "Linear isotropic media use relative permeability and conductivity from each domain material.",
    "mf.init": "Transient circuits start with zero vector potential. Stationary and frequency-domain solves impose no initial condition.",
    "mf.mi": "Unassigned exterior edges have zero out-of-plane magnetic vector potential.",
    "plate.free": "Edges without imposed constraints are free to deflect and rotate.",
    **NATURAL, **CONSTITUTIVE,
    "solid.init": "Zero initial displacement in all three directions. The stationary study solves equilibrium without a displacement history.",
}

INTERFACES = ("ht", *formulations.ROUTES, "cir", "optics")
ROADMAP = (
    ("Particle Tracking", "Particle trajectories", "Study settings", "Add Single-Phase Flow, then configure passive or inertial particle releases in the study."),
    ("Fluid Flow", "OpenFOAM turbulence", "Study settings", "Create a 2D Single-Phase Flow study. Under Stationary choose OpenFOAM k-epsilon or k-omega SST."),
    ("Fluid Flow", "Free-surface tank", "Study settings", "For time-dependent laminar flow, select Tank · free surface in Configure solver. Use a rectangular section or block. A pressure outlet can open the top to atmosphere."),
    ("Fluid Flow", "Open-channel flow", "Planned", "Inlet and outlet conditions with a free surface."),
    ("Geomechanics", "Porous media mechanics", "Planned", "Deformation and pore pressure."),
    ("Structural Mechanics", "Prescribed motion in transient studies", "Planned", "Time-dependent motion of boundary supports."),
    ("Structural Mechanics", "Inelastic material laws", "Planned", "Plasticity and irreversible deformation."),
    ("Structural Mechanics", "Contact", "Planned", "Separation, sliding and friction between surfaces."),
    ("Structural Mechanics", "Fracture Mechanics", "Planned", "Crack-tip fields and propagation criteria."),
    ("Optics and Radiation", "Radiative transfer", "Planned", "Absorption, scattering and energy exchange."),
)


def feature_index(interface, planar=False, *, axial=False):
    """Search the same editor titles and formulation choices exposed by assign."""
    for key in PROPS:
        if planar and not planar_feature(key):
            continue
        if key.startswith(interface+".") or key == interface:
            spec = descriptor(key, planar=(planar or axial) and not (axial and key == "cd.es"))
            yield dict(kind=key, title=spec["title"],
                       options=list(dict.fromkeys(v["label"] for v in spec.get("variants", []))))


def interface_dimensions(kind):
    if kind == "beam":
        return ["1D"]
    if kind == "shell":
        return ["Shell surface"]
    dimensions = []
    if kind in PLANAR or kind == "cir":
        dimensions.append("2D")
    if kind in AXISYMMETRIC:
        dimensions.append("2D axisymmetric")
    if kind not in (*PLANAR_ONLY, "cir"):
        dimensions.append("3D")
    return dimensions


GUIDED_DIMENSIONS = {"3D": "3D", "2D": "2D planar", "2Daxi": "2D axisymmetric", "1D": "1D beam", "2Dsurf": "Shell surface"}
STUDY_TITLES = {"stationary": "Stationary study", "time": "Time Dependent", "freq": "Frequency Domain",
                "eigen": "Eigenfrequency", "raytrace": "Ray Tracing"}


def study_options(interfaces, dimension, finite=False):
    interfaces = tuple(interfaces)
    if dimension == "1D":
        return ["stationary", "time", "freq", "eigen"] if interfaces == ("beam",) else []
    if dimension == "2Dsurf":
        return ["stationary", "time", "freq", "eigen"] if interfaces == ("shell",) else []
    if interfaces == ("tds", "tds") and not transient_pair(interfaces, dimension):
        return []
    active = frozenset(interfaces)
    if active == {"optics"}:
        return ["raytrace"]
    if active == {"acpr"}:
        return ["freq", "time", "eigen"]
    if active == INDUCTION_INTERFACES:
        return ["freq"]
    options = ["stationary"]
    if (transient_pair(interfaces, dimension) and not finite or active in ({"ht"}, {"pde"}, {"tds"}, {"mf", "cir"}, {"spf"})
            or active == {"cd"} and dimension == "2D"
            or active == {"solid"} and not finite):
        options.append("time")
    if active == {"mf"} or (dimension != "2Daxi" and active == {"mf", "cir"}) or (active == {"solid"} and not finite):
        options.append("freq")
    if active == {"plate"} or active == {"solid"} and not finite:
        options.append("eigen")
    return options


@lru_cache(maxsize=len(GUIDED_DIMENSIONS))
def guided_options(dimension):
    # The same admission functions used by Add Physics decide which routes
    # appear. Test both orders for a coupling with required prerequisites.
    require(dimension in GUIDED_DIMENSIONS, "incompatible-dimension")
    options = [dict(interfaces=[], studies=[], coupling=None)]
    groups = [(kind,) for kind in INTERFACES]
    groups += [pair for pair in combinations(INTERFACES, 2) if compatible(pair)]
    for group in groups:
        orders = (group, group[::-1]) if len(group) > 1 else (group,)
        for order in orders:
            model = builder.new_model(dimension, study=None)
            try:
                for kind in order:
                    insert_interface(model, kind)
                coupling = coupling_for(group)
                if coupling:
                    add_interface(model, coupling)
            except Error:
                continue
            options.append(dict(interfaces=list(order), studies=study_options(group, dimension), coupling=coupling))
            break
    return options


def physics_catalogue(available=tuple(k for k in INTERFACES if k != "cir"), *, active=(), planar=False, axial=False):
    categories = {"AC/DC": "Electrical and Electromagnetic Fields", "Optics": "Optics and Radiation",
                  "Mathematics": "Mathematical Models and PDEs"}
    for kind, entry in physics.PHYSICS.items():
        # The established Joule route has its own qualification and domain scope.
        route = None if kind == "ec" and "ht" in active else formulations.ROUTES.get(kind)
        pair = set(active) | {kind}
        shared_species = kind in ("spf", "tds") and pair == {"spf", "tds"}
        convection = kind in ("spf", "ht") and pair == {"spf", "ht"}
        yield dict(kind=kind, category=categories.get(entry.category, entry.category),
                   title="Pressure Acoustics" if kind == "acpr" else entry.name,
                   dimensions=interface_dimensions(kind) if kind in INTERFACES else entry.dims,
                   studies=["raytrace"] if kind == "optics" else ["stationary", "freq", "time"] if kind == "cir" or kind == "mf" and "cir" in active else ["stationary", "freq"] if kind == "mf" else ["stationary","eigen"] if kind == "plate" else study_options(("acpr",), "2Daxi" if axial else "3D") if kind == "acpr" else ["stationary", "time"] if shared_species or convection else ["stationary"] if kind in available and len(set(active) | {kind}) > 1 else
                   ["stationary", "time"] if kind in ("ht", "tds", "pde", "spf") or planar and kind=="cd" else ["stationary", "eigen", "freq", "time"] if kind == "solid" else ["stationary"] if kind in INTERFACES else entry.studies,
                   backend="Native CPU" if kind == "optics" else
                   "Elmer / OpenFOAM Foundation" if kind == "spf" and not (shared_species or convection)
                   else "Elmer" if kind in INTERFACES else None,
                   features=list(feature_index(kind, planar)) if kind in INTERFACES else [],
                   material=list(route.material) if route else [],
                   formulation=("Laminar, Stokes or RANS k-epsilon" if planar and kind == "spf"
                                else route.formulation if route else None),
                   description=("Laminar or Stokes flow transports heat in a stationary or time-dependent Elmer study." if kind == "spf" and convection else
                                "Laminar or Stokes flow supplies velocity for dissolved species in a stationary or time-dependent Elmer study." if kind == "spf" and shared_species else
                                "Stationary planar flow with Elmer or OpenFOAM. Standalone planar transient flow uses OpenFOAM Foundation." if kind == "spf" and planar else
                                "Incompressible 3D flow on single-domain tetrahedral CAD meshes. Foundation 13 and 14 support laminar flow. Use Foundation 14 for 3D RANS." if kind == "spf" else
                                "One homogeneous 3D domain. Surface, region or ray table sources, spectral bands, thin films, detectors and static exposure." if kind=="optics" else "Series loop with one stranded coil or a massive conductor under DC voltage. Sources use zero phase in frequency studies. Add Magnetic Fields first, then Electrical Circuit before assigning the coil." if kind == "cir" else "Plane strain or plane stress. Time-dependent response uses fixed supports and in-plane traction or pressure." if planar and kind == "solid"
                                else "Harmonic Helmholtz waves, transient propagation and unloaded cavity modes." if kind == "acpr"
                                else route.restriction if route else entry.description), admitted=kind in available,
                   status="Experimental" if (route or kind in ("cir", "optics")) and kind in available else "Available" if kind in available else "Incompatible" if kind in INTERFACES else "Legacy / migration required")
    for key in COUPLINGS:
        needs = physics.COUPLINGS[key]["requires"]
        admitted = key == coupling_for(active)
        compatible = all(k in available for k in needs)
        description = node_type(key).description
        if not admitted and compatible:
            missing = [physics.PHYSICS[k].name for k in needs if k not in active]
            description += " Add " + " and ".join(missing) + " first."
        yield dict(kind=key, category="Multiphysics Couplings",
                   title="Joule heating" if key == "mp.jh" else node_type(key).title,
                   backend="Elmer", studies=study_options(needs, "2D" if planar else "3D"),
                   dimensions=["2D", "2D axisymmetric"] if key == "mp.ih" else
                   ["2D", "2D axisymmetric", "3D"] if key in SECTION_PAIRS.values() else ["3D"],
                   description="Laminar or Stokes flow transports heat in one fluid domain. Choose conjugate heat transfer or buoyancy along −Y."
                   if (planar or axial) and key == "mp.nitf" else description,
                   features=list(feature_index(key, planar)), admitted=admitted,
                   status=("Available" if key == "mp.jh" else "Experimental") if admitted else
                          "Requires interfaces" if compatible else "Incompatible")
    for category, title, status, description in ROADMAP:
        yield dict(kind="", category=category, title=title, description=description, dimensions=[],
                   admitted=False, status=status)


def output_schedule(model):
    """Describe the saved outputs of the committed backend step."""
    studies = model.studies()
    if not studies:
        return None
    study = studies[0]
    if step := study.child("study.time"):
        interval = step.meta["seconds"]
        count = step.meta["outputs"]
        first = 0 if "motion" in step.meta else 1
        substeps = step.get("substeps", 1)
        schedule = dict(kind="time", coordinates=[interval*i for i in range(first, count+1)],
                        interval_s=interval, requested_step_s=interval/substeps, adaptive=first == 0)
        if field := step.meta.get("domain_monitor"):
            require(field == monitor_field(model), "monitor-unavailable")
            unit = {"temperature": "K", "concentration": "mol/m^3", "pressure": "Pa"}[field]
            dimension = model.component.get("sdim")
            schedule["monitor"] = dict(field=field, unit=unit, count=count*substeps, interval_s=interval/substeps,
                                       measure="area" if dimension == "2D" else "volume",
                                       **({"revolved": True} if dimension == "2Daxi" else {}))
        if step.meta.get("heat_monitors") and monitor_field(model, boundary_heat=True) == "temperature":
            from studio.core.sif import heat_monitor_faces

            selected = heat_monitor_faces(model, step)
            dimension = model.component.get("sdim")
            schedule["heat_monitors"] = [dict(item, index=index, count=count*substeps, interval_s=interval/substeps,
                                              unit="W/m" if dimension == "2D" else "W",
                                              **({"revolved": True} if dimension == "2Daxi" else {}))
                                         for index, item in enumerate(selected, 1)]
        return schedule
    if step := study.child("study.freq"):
        return dict(kind="frequency", coordinates=step.meta["hz"])
    if step := study.child("study.eigen"):
        return dict(kind="modes", count=step.get("neig"), analysis=step.get("analysis"))
    if study.child("study.raytrace"):
        return dict(kind="rays")
    if study.child("study.stationary"):
        return dict(kind="stationary", count=1)
    return None


def inspect(state, model, db, revision):
    from . import jobs
    ids = state["ids"]
    runs = [dict(row) for row in db.execute(
        "SELECT run,rev,op,status,"
        "CASE WHEN json_valid(intent) THEN json_extract(intent,'$.requested') END AS requested,"
        "CASE WHEN json_valid(intent) THEN json_extract(intent,'$.foam') END AS foam,"
        "CASE WHEN json_valid(intent) THEN json_extract(intent,'$.op') END AS operation "
        "FROM jobs ORDER BY rowid DESC"
    )]
    view = dict(symbols=modeling.expression_symbols(),
                version=VERSION, ready=False, runs=runs, diagnostics=[], mesh=None, mesh_issue=None,
                capabilities=decode(files("studio.engineering").joinpath("ledger.json").read_bytes()))
    comp = model.component if model.components() else None
    species = dissolved_species(model)
    if len(species) == 2:
        view["species"] = [dict(node=ids[ph.tag], label=modeling.displayed_label(ph), symbol=ph.get("species", "c"),
                                transport=variant_of(ph.child("tds.tp"))) for ph in species]
    view["add_second_species"] = can_add_second_species(model)
    from . import sweeps
    if sweeps.supported(model):
        study = model.studies()[0]
        config = study.meta.get("sweep", dict(mode="paired", axes=[]))
        view["sweep"] = dict(config, cases=sweeps.cases(config), queue=sweeps.queue_state(db),
                             transient=bool(study.child("study.time")), harmonic=bool(study.child("study.freq")))
        case_runs = {r["run"]: r for r in db.execute(
            "SELECT run,json_extract(intent,'$.sweep') AS sweep,"
            "CASE WHEN status='completed' THEN json_extract(result,'$.convergence') END AS convergence,"
            "status='failed' AND json_type(result,'$.repair')='object' AS repairable "
            "FROM jobs WHERE json_type(intent,'$.sweep')='object'"
        )}
        for row in runs:
            case = case_runs.get(row["run"])
            if case:
                row.update(sweep=decode(case["sweep"]), convergence=case["convergence"], repairable=bool(case["repairable"]))
    projected = solve_model(model) if comp else model
    if projected is not model:
        view["solve_scope"] = solve_scope(model, projected, ids)
    elif comp and all(ph.enabled for ph in builder.physics_nodes(model)):
        view["independent"] = [dict(node=ids[ph.tag], active=other.label, disabled=ph.label)
                               for ph in builder.physics_nodes(model) if (other := independent_physics(model, ph))]
    physics_nodes = builder.physics_nodes(model) if comp else []
    interfaces = [n.kind[8:] for n in physics_nodes]
    mp = comp.child("multiphysics") if comp else None
    view["physics_lifecycle"] = {
        ids[node.tag]: actions for node in (*physics_nodes, *(mp.children if mp else ()))
        if (actions := physics_lifecycle(model, node)) is not None
    }
    if not interfaces and not model.studies() and len(model.components()) <= 1:
        view["guided"] = [dict(dimension=d, title=label, options=guided_options(d))
                          for d, label in GUIDED_DIMENSIONS.items() if not comp or comp.get("sdim") == d]
    route = formulations.route(model) if comp else None
    if interfaces == ["optics"]:
        route = "optics"
        if model.studies():
            from .optical_search import design_options
            view["optical"] = model.studies()[0].child("study.raytrace").meta["optical"]
            view["optical_design"] = design_options(model, ids)
    axial = comp and comp.get("sdim") == "2Daxi"
    planar = comp and comp.get("sdim") in ("2D", "2Daxi")
    if comp and comp.get("sdim") in ("1D", "2Dsurf"):
        available = ("beam",) if comp.get("sdim") == "1D" else ("shell",)
    else:
        available = AXISYMMETRIC if axial else PLANAR if planar else tuple(
            k for k in INTERFACES if k != "cir" and (not comp or k not in (*PLANAR_ONLY, "beam", "shell")))
    timed = model.studies()[0].child("study.time") if model.studies() else None
    modal = model.studies()[0].child("study.eigen") if model.studies() else None
    harmonic = model.studies()[0].child("study.freq") if model.studies() else None
    if harmonic:
        view["frequency"] = harmonic.meta["frequencies"]
    if modal:
        view["eigen"] = dict(analysis=modal.get("analysis"), modes=modal.get("neig"), shift=modal.meta["shift"])
    if timed:
        view["time"] = dict(interval=timed.meta["interval"], outputs=timed.meta["outputs"],
                            seconds=timed.meta["seconds"], substeps=timed.get("substeps"), bdf=timed.get("bdf"))
        if (solid := projected.component.child("physics.solid")) and maxwell_materials(solid):
            view["time"].update(maxwell=True, bdf="1")
        if field := monitor_field(projected):
            view["time"]["monitor_field"] = field
        if monitor_field(projected, boundary_heat=True) == "temperature":
            selected = timed.meta.get("heat_monitors", [])
            choices = eligible_heat_monitors(projected, state.get("science"))
            view["time"]["heat_monitors"] = [dict(node=ids[n.tag], label=n.label, selected=n.tag in selected)
                                              for n in choices]
            valid = {n.tag for n in choices}
            view["time"]["heat_monitor_repair"] = any(tag not in valid for tag in selected)
        if "motion" in timed.meta:
            view["time"].pop("bdf")
            view["time"].update(timed.meta["motion"])
        if route in ("solid", "beam", "shell", "acpr"):
            view["time"].pop("bdf")
        if route == "solid":
            view["time"]["sine_frequency"] = timed.meta.get("sine_frequency")
    if model.studies():
        view["study"] = ids[model.studies()[0].tag]
        view["output_schedule"] = output_schedule(projected)
        options = study_alternatives(model, state.get("science"))
        available = {option["kind"] for option in study_alternatives(projected, state.get("science"))}
        options = [option for option in options if option["kind"] in available]
        if options:
            view["study_alternatives"] = options
        if len(options) == 1 and options[0]["kind"] in ("stationary", "time"):
            view["study_alternative"] = options[0]
    if "spf" in interfaces:
        from . import foam
        ph = comp.child("physics.spf")
        ras = foam.turbulence_settings(ph, model.studies()[0] if foam_study(model) else None)
        view["flow"] = "rans" if ras else "k_epsilon" if turbulent(comp) else "stokes" if ph.get("stokes") else "laminar"
        if ras:
            view["flow_turbulence"] = ras
        if foam_study(model):
            study = model.studies()[0]
            options = study.meta.get("foam_options", dict(cell_size_m=study.meta.get("block_size_m")))
            view["foam"] = dict(options, version=foam.study_version(study),
                                processes=foam.study_processes(study), turbulence=ras)
    if "spf" in interfaces and comp.get("sdim") in ("2D", "3D"):
        from . import foam
        view["foam_versions"] = foam.choices()
        version = foam.default_version(comp.get("sdim"), ras)
        if version in view["foam_versions"]:
            view["foam_default"] = version
    finite = route == "solid" and comp.child("physics.solid").get("nlgeom")
    if finite:
        view["finite_material"] = comp.child("physics.solid").get("finite_material", "saint-venant-kirchhoff")
    if "solid" in interfaces and (route == "solid" or planar and not axial):
        if axial:
            view["kinematics"] = "finite-axisymmetric" if finite else "axisymmetric"
        elif planar:
            view["kinematics"] = ("finite-" if finite else "") + "plane-" + comp.child("physics.solid").get("plane", "strain")
        else:
            view["kinematics"] = "finite-deformation" if finite else "small-strain"
    if interfaces:
        available = tuple(interfaces)
        if not axial and interfaces == ["mf"] and not harmonic and not comp.child("physics.mf").child("mf.coil"):
            available += ("cir",)
        if planar and interfaces in (["cd"], ["tds"]) and not timed and not any(
                n.kind in MIGRATION_EXCLUDED and n.meta.get("assignment") for n in comp.walk()):
            available += ("tds",) if interfaces == ["cd"] else ("cd",)
        if planar and interfaces in (["spf"], ["tds"]) and not timed and not turbulent(comp):
            available += ("tds", "ht") if interfaces == ["spf"] else ("spf",)
        if planar and timed and interfaces == ["tds"] and supports_shared_species_flow(model):
            available += ("spf",)
        if timed and interfaces == ["ht"] and not comp.child("physics.ht").child("ht.fluid"):
            available += ("ec", "spf", "solid")
        if timed and interfaces == ["solid"] and not finite:
            available += ("ht",)
        if timed and interfaces == ["spf"] and not (turbulent(comp) or foam_study(model)):
            available += ("ht", "tds")
        if (timed or axial) and interfaces == ["tds"] and not planar and supports_shared_species_flow(model):
            available += ("spf",)
        if (timed or planar or axial) and interfaces == ["tds", "tds"] and supports_shared_species_flow(model):
            available += ("spf",)
        if planar and interfaces in (["ht"], ["cd"], ["ec"], ["solid"]) and not timed:
            if interfaces != ["ht"]:
                available += ("ht",)
            elif not comp.child("physics.ht").child("ht.fluid"):
                available += ("ec", "cd", "spf", "solid")
        if not (planar or finite or harmonic or timed or modal or comp.child("physics.ht") and comp.child("physics.ht").child("ht.fluid")):
            available += tuple(k for k in INTERFACES if k not in interfaces and compatible(interfaces + [k]))
    if view.get("flow") == "rans" or foam_study(model):
        available = tuple(k for k in available if k in interfaces)
    conjugate = conjugate_heat(comp)
    fluid = set(conjugate.selection.entities) if conjugate and conjugate.meta.get("assignment") else set()
    if fluid:
        view["fluid_domains"] = sorted(fluid)
    presets = material_presets(interfaces, bool(conjugate))
    view.update(material_fields=descriptor("material")["fields"], catalogue=list(catalogue(presets)), physics=list(physics_catalogue(available, active=interfaces, planar=planar, axial=axial)), formulations=formulations.registry(planar), route=route,
                particle=model.studies()[0].meta.get("particle") if model.studies() else None)
    if len(species) == 2:
        restriction = ("Two independent species use the same computed velocity in one domain. Each has its own diffusivity and boundary conditions."
                       if "spf" in interfaces else
                       "Two independent species in one domain, each with its own diffusivity, prescribed velocity and boundary conditions.")
        view["formulations"]["tds"].update(formulation="Advection–diffusion · SUPG", restriction=restriction)
        shared_flow = "spf" in interfaces
        if shared_flow and planar:
            view["formulations"]["tds"]["element"] = "triangle3"
        for entry in view["physics"]:
            if entry["kind"] == "tds":
                entry.update(backend="Elmer", studies=["stationary", "time"], dimensions=["2D", "2Daxi", "3D"],
                             formulation="Advection–diffusion · SUPG", description=restriction)
            elif entry["kind"] == "spf" and shared_flow:
                entry.update(backend="Elmer", studies=["stationary", "time"], dimensions=["2D", "2Daxi", "3D"],
                             description="Laminar or Stokes flow advects both species through the same domain.")
    prescribed_allowed = not axial and (not interfaces or interfaces == ["ht"])
    if not prescribed_allowed:
        for entry in view["physics"]:
            if entry["kind"] == "ht":
                entry["features"] = [f for f in entry["features"] if f["kind"] != "ht.fluid"]
    initial_acoustic = projected.component.child("physics.acpr").child("acpr.start") if route == "acpr" else None
    authored_acoustic_initial = timed and initial_acoustic and initial_acoustic.enabled
    if timed and route == "acpr":
        resistive = any(n.enabled and n.kind == "acpr.imp" and n.meta.get("assignment")
                        for n in projected.component.child("physics.acpr").children)
        if authored_acoustic_initial:
            view["time"]["acoustic_initial"] = True
        acoustic = view["formulations"]["acpr"]
        acoustic.update(formulation="Annular pressure waves · WaveSolver" if axial else "Transient pressure waves · WaveSolver", study="time",
            fields=["transient_acoustic_pressure", *(["acoustic_pressure_rate"] if authored_acoustic_initial or resistive else [])],
            initial="Authored pressure and pressure rate" if authored_acoustic_initial else "Zero pressure and zero pressure rate",
            boundaries=[feature for feature in acoustic["boundaries"] if feature not in ACOUSTIC_FREQUENCY_ONLY],
            restriction="Cartesian fluids. Viscous diffusivity uses pressure, hard or soft walls. Lossless fluids also support normal acceleration, plane wave radiation and constant resistive impedance.")
    if modal and route == "acpr":
        view["formulations"]["acpr"].update(formulation="Lossless acoustic cavity modes", study="eigen",
            fields=["acoustic_mode"], initial="Homogeneous acoustic eigenproblem", boundaries=["acpr.soft"],
            restriction="Cartesian cavity with hard or pressure-release walls. A closed hard cavity includes its constant-pressure mode.")
    for entry in view["physics"]:
        if entry["kind"] == "acpr":
            if modal:
                entry["features"] = [feature for feature in entry["features"] if feature["kind"] == "acpr.soft"]
            else:
                excluded = ACOUSTIC_FREQUENCY_ONLY if timed else {"acpr.start", "acpr.pulse"}
                entry["features"] = [feature for feature in entry["features"] if feature["kind"] not in excluded]
    if axial:
        for key in set(AXISYMMETRIC).intersection(view["formulations"]):
            view["formulations"][key].update(dimension=2, element="triangle6",
                                             restriction="Single axisymmetric domain. X is radius, Y is axial position.")
        view["formulations"]["solid"].update(formulation="Axisymmetric linear elasticity",
            restriction="One isotropic solid. X is radius, Y axial. Constrain Y and set radial displacement to zero at X = 0.")
        view["formulations"]["spf"].update(element="triangle3",
            formulation="Axisymmetric laminar or Stokes flow",
            study="time" if timed else "stationary", evidence="experiments/p3d/test_meridian.py",
            initial="Authored radial and axial velocities and pressure" if timed else "stationary defaults",
            restriction="Stationary or time dependent. Single fluid without swirl. X is radius and Y axial. Assign Symmetry at X = 0.")
        cell = ("Stationary electrolyte with optional solid electrode. X is radius and Y is axial position. "
                "Electrode currents include the full revolution.")
        view["formulations"]["cd"].update(restriction=cell)
        for key in ("ec", "es"):
            view["formulations"][key]["restriction"] = formulations.ROUTES[key].restriction + " X is radius."
        label = "Axisymmetric magnetic fields · azimuthal vector potential"
        mf_restriction = ("X is radius and Y is axial. Leave magnetic insulation at X = 0. "
                          "In Frequency Domain, prescribe the real azimuthal potential on an edge off the axis.")
        view["formulations"]["mf"].update(formulation=label, restriction=mf_restriction)
        if timed or modal:
            geometry = "The fluid meridian must have positive inner radius. X is radius and Y is axial. "
            if timed:
                acoustic = geometry + "Radiation for axial plane waves is available on axial ends of a lossless fluid."
                formulation = "Annular pressure waves · WaveSolver"
            else:
                acoustic = geometry + "Use hard or pressure-release walls. A closed cavity includes its uniform mode."
                formulation = "Lossless annular cavity modes"
            view["formulations"]["acpr"].update(formulation=formulation, restriction=acoustic)
        else:
            acoustic = ("Axisymmetric pressure waves without azimuthal variation. X is radius and Y is axial. "
                        "Leave the axis at X = 0 free for regularity. Power integrates over a full revolution.")
            view["formulations"]["acpr"].update(formulation="Axisymmetric Helmholtz pressure waves", restriction=acoustic)
        for entry in view["physics"]:
            if entry["kind"] == "acpr":
                entry.update(formulation=view["formulations"]["acpr"]["formulation"], description=acoustic)
            elif entry["kind"] == "mf":
                entry.update(studies=["stationary", "freq"], formulation=label, description=mf_restriction,
                             features=[f for f in entry["features"] if f["kind"] not in AXIAL_EXCLUDED])
            elif entry["kind"] == "ht":
                entry["description"] = "Solid conduction with revolved volume averages. X is radius, Y is axial position."
            elif entry["kind"] == "cd":
                entry.update(studies=["stationary"], description=cell, features=list(feature_index("cd", axial=True)))
            elif entry["kind"] == "tds" and len(species) == 1:
                entry["description"] = "Advection, diffusion and reactions in a meridional section. X is radius, Y axial position."
            elif entry["kind"] == "pde":
                entry["description"] = "Scalar equation on a meridional section. βx is radial and βy axial."
            elif entry["kind"] == "solid":
                entry.update(studies=["stationary", "time"], formulation="Axisymmetric linear elasticity",
                             description=view["formulations"]["solid"]["restriction"])
            elif entry["kind"] == "spf":
                entry.update(studies=["stationary", "time"], backend="Elmer", formulation="Axisymmetric laminar or Stokes flow",
                             description=view["formulations"]["spf"]["restriction"])
            elif entry["kind"] in AXISYMMETRIC:
                entry["description"] = "Stationary axisymmetric model. X is radius and Y is axial position."
    if section_migration(comp):
        rule = "Stationary Nernst–Planck migration. Assign concentration and potential to the same edges. Other edges are insulating."
        for entry in view["physics"]:
            if entry["kind"] in ("cd", "tds"):
                entry.update(backend="Elmer", studies=["stationary"], description=rule)
                view["formulations"][entry["kind"]].update(restriction=rule)
    if (planar or axial) and set(interfaces) == {"ht", "spf"}:
        for entry in view["physics"]:
            if entry["kind"] in ("spf", "ht", "mp.nitf"):
                entry.update(studies=["stationary", "time"])
                if entry["kind"] == "spf":
                    entry.update(backend="Elmer", formulation="Axisymmetric laminar or Stokes flow" if axial else "Laminar or Stokes flow",
                                 description="Computed convection in one fluid domain with optional conduction through adjacent solids.")
    if len(interfaces) == 2 and set(interfaces) == {"spf", "tds"}:
        rule = "One species advected by laminar or Stokes flow. Choose computed velocity in Transport Properties."
        if planar:
            view["formulations"]["tds"].update(element="triangle3", restriction=rule)
        for entry in view["physics"]:
            if entry["kind"] in ("spf", "tds"):
                entry.update(backend="Elmer", studies=["stationary", "time"], description=rule)
    if not planar and set(interfaces) == {"spf", "ht"}:
        for entry in view["physics"]:
            if entry["kind"] in ("spf", "ht", "mp.nitf"):
                entry.update(backend="Elmer", studies=["stationary", "time"])
                if entry["kind"] == "spf":
                    entry.update(description="Computed heat convection with laminar or Stokes flow.")
    if set(interfaces) == {"solid", "ht"}:
        for entry in view["physics"]:
            if entry["kind"] in ("solid", "ht", "mp.te"):
                entry.update(studies=["stationary", "time"])
                if entry["kind"] == "mp.te":
                    entry.update(description="Heat Transfer supplies the temperature before each small-strain mechanical step.")
    if set(interfaces) == {"ec", "ht"}:
        for entry in view["physics"]:
            if entry["kind"] in ("ec", "ht", "mp.jh"):
                entry.update(studies=["stationary", "time"])
                if entry["kind"] == "mp.jh":
                    entry.update(description="DC conduction supplies Joule heat. Time Dependent recomputes the potential at each thermal step.")
    if set(interfaces) == INDUCTION_INTERFACES:
        for entry in view["physics"]:
            if entry["kind"] in ("mf", "ht", "mp.ih"):
                entry.update(studies=["freq"])
    create = [dict(kind=k, title=node_type("physics."+k).title) for k in available if k not in interfaces]
    if coupling_for(interfaces) and not comp.child("multiphysics"):
        key = coupling_for(interfaces)
        create.append(dict(kind=key, title="Joule heating" if key == "mp.jh" else node_type(key).title))
    if comp and not model.studies() and (interfaces or not planar):
        create.extend(dict(kind=kind, title=STUDY_TITLES[kind])
                      for kind in study_options(interfaces, comp.get("sdim"), finite))
    if not comp:
        for option in create:
            dimension = {"beam": "1D", "shell": "shell surface"}.get(
                option["kind"], "2D" if option["kind"] in PLANAR_ONLY else "3D")
            option["title"] += f" · new {dimension} component"
    elif len(model.components()) != 1 or comp.get("sdim") not in ("1D", "2Dsurf", "2D", "2Daxi", "3D"):
        create = []
    view.update(interfaces=create, interfacePairs=interface_pairs(model, create), rows=[], assignments=[], defaults={
        ids[n.tag]: dict(label=modeling.displayed_label(n), description=(
            "Domains with a prescribed fluid velocity include convective heat transport. Remaining domains use solid conduction."
            if n.kind == "ht.solid" and comp.child("physics.ht").child("ht.fluid") else
            "The azimuthal vector potential stays zero on the symmetry axis and on other exterior edges without an explicit condition."
            if axial and n.kind == "mf.mi" else
            "Eigenfrequency solves the unforced cavity modes."
            if modal and n.kind == "acpr.init" else
            "The study applies the authored Initial Pressure and Rate."
            if authored_acoustic_initial and n.kind == "acpr.init" else
            "The transient wave equation starts with zero pressure and pressure rate."
            if timed and n.kind == "acpr.init" else
            "The transient wave equation uses density, sound speed and optional viscous acoustic diffusivity."
            if timed and n.kind == "acpr.pam" else
            "Explicitly assign all edges. No-slip walls use Reichardt wall functions and require the wall distance."
            if turbulent(comp) and n.kind == "spf.wall" else
            "RANS k-epsilon uses the fluid density and dynamic viscosity with the standard turbulent viscosity model."
            if turbulent(comp) and n.kind == "spf.fp" else
            "All domains conduct heat. Nonisothermal Flow supplies convection only on the selected fluid domain."
            if n.kind == "ht.solid" and conjugate else
            "Thermal conductivity, density and heat capacity come from the fluid material. Nonisothermal Flow supplies the velocity."
            if n.kind == "ht.solid" and "spf" in interfaces else
            "Compressible neo-Hookean elasticity uses the assigned Young’s modulus and Poisson’s ratio."
            if n.kind == "solid.lemm" and view.get("finite_material") == "neo-hookean" else
            "Saint Venant–Kirchhoff elasticity uses Green–Lagrange strain with the assigned Young’s modulus and Poisson’s ratio."
            if finite and n.kind == "solid.lemm" else DEFAULTS[n.kind]),
                         material=n.kind in CONSTITUTIVE, boundary=n.kind in NATURAL)
        for n in model.root.walk() if n.kind in DEFAULTS and n.meta.get("default")
    })
    try:
        scope = current(state, model)
    except Error as exc:
        view["diagnostics"].append(exc.code)
        return view
    if fluid:
        view["fluid_boundaries"] = [face["number"] for face in scope["entities"]["boundary"]
                                    if len(face["up"]) == 1 and fluid.intersection(face["up"])]
    if "optics" in interfaces:
        view["optical_faces"] = {str(face["number"]): face["up"] for face in scope["entities"]["boundary"]}
    key = None
    try:
        key = mesh_key(state, model)
    except Error as exc:
        view["mesh_issue"] = exc.code
    if key:
        for row in db.execute("SELECT run,intent FROM jobs WHERE op='mesh' AND status='completed' ORDER BY rowid DESC"):
            if decode(row["intent"]).get("mesh_key") == key:
                view["mesh"] = row["run"]
                if timed and view["time"].get("monitor_field"):
                    nodes = db.execute("SELECT json_extract(result, '$.mesh.nodes') FROM jobs WHERE run=?",
                                       (row["run"],)).fetchone()[0]
                    if nodes:
                        view["time"]["nodes"] = nodes
                break
    elmer_installation = None
    try:
        if foam_study(model):
            from . import foam
            version = view["foam"]["version"]
            checked = db.execute("""SELECT run FROM jobs WHERE op='mesh' AND status='completed' AND rev=?
                AND json_extract(intent, '$.foam_mesh_only') = 1 ORDER BY rowid DESC LIMIT 1""", (revision,)).fetchone()
            view.update(mesh=checked["run"] if checked else None, mesh_issue=None)
            inst, label = foam.installation(version)
            view["solver"] = dict(solver="openfoam", profile=label, version=version, openmp_threads=1,
                                  binary=digest(Path(inst.bashrc).read_bytes()))
        elif route == "optics":
            from . import optical
            view["solver"] = dict(optical.profile(), openmp_threads=view.get("optical", {}).get("threads", 2))
            view["mesh_issue"] = "Ray Tracing builds an independent optical mesh."
        else:
            elmer_installation, view["solver"] = jobs.binding()
    except (Error, OSError, RuntimeError):
        view["solver"] = None
    coupling = coupling_for(interfaces) if comp.child("multiphysics") else None
    # Axisymmetric electrodes share fixed-surface controls and total-current
    # units with 3D. Moving electrodes are planar only.
    specs = [descriptor(k, planar=planar and not (axial and k == "cd.es"), circuit="cir" in interfaces, ke=turbulent(comp)) for k in PROPS
             if (k == coupling or k.split(".")[0] in (*interfaces, "mesh", "local", "material"))
             and (k != "tds.esc" or "cd" in interfaces)
             and (k != "acpr.start" or timed or initial_acoustic)
             and (k != "acpr.pulse" or timed or projected.component.child("physics.acpr").child("acpr.pulse"))]
    if section_migration(comp):
        specs = [item for item in specs if item["kind"] not in MIGRATION_EXCLUDED]
    if not mapped_supported(comp, scope) and not comp.child("mesh").child("mesh.mapped"):
        specs = [item for item in specs if item["kind"] != "mesh.mapped"]
    if comp.child("mesh").child("mesh.mapped"):
        specs = [item for item in specs if item["kind"] != "local.size"]
        for key in set(interfaces).intersection(view["formulations"]):
            view["formulations"][key]["element"] = "quadrilateral9"
    if foam_study(model):
        specs = [item for item in specs if item["kind"] != "mesh.distribution"]
    if not boundary_layers_supported(model, scope):
        specs = [item for item in specs if item["kind"] != "mesh.bl"]
    if planar and not axial and interfaces == ["tds"] and timed:
        specs.append(descriptor("dg.pnmv", planar=True))
    if route == "optics":
        specs = [item for item in specs if item["kind"].startswith("optics.")]
        view["indices"] = {name: dict(provenance=item["provenance"], wavelength=item["range_nm"])
                           for name, item in optical_library.OPTICAL_LIBRARY.items()}
    if not prescribed_allowed:
        specs = [item for item in specs if item["kind"] != "ht.fluid"]
    if interfaces != ["ht"] or planar or harmonic or comp.child("physics.ht").child("ht.fluid"):
        specs = [item for item in specs if item["kind"] != "ht.enclosure"]
    if axial:
        specs = [item for item in specs if item["kind"] not in AXIAL_EXCLUDED]
        for item in specs:
            if item["kind"] == "mf.ecd":
                item["fields"][0]["label"] = "Azimuthal current density"
            elif item["kind"] == "mf.pot":
                item["fields"][0].update(label="Azimuthal magnetic vector potential", symbol="A_φ")
    if enclosure_nodes(comp):
        next(item for item in specs if item["kind"] == "mesh.size")["title"] = "Free tetrahedra · linear"
    if structured_contact_mesh(comp):
        view["structured_contact"] = True
        specs = [item for item in specs if item["kind"] not in ("local.size", "mesh.distribution")]
        next(item for item in specs if item["kind"] == "mesh.size")["title"] = "Mapped contact mesh · linear bricks"
        view["formulations"]["solid"]["element"] = "hexahedron8"
    if comp.get("sdim") in ("1D", "2Dsurf"):
        specs = [item for item in specs if item["kind"] not in ("local.size", "mesh.distribution")]
        mesh_title = "Line mesh · linear"
        if comp.get("sdim") == "2Dsurf":
            surface = shell_surface_kind(comp.child("geometry"))
            if surface == "geom.shellCylinder":
                specs = [item for item in specs if item["kind"] not in ("shell.simple", "shell.local_section")]
            else:
                specs = [item for item in specs if item["kind"] != "shell.diaphragm"]
            triangles = surface in SHELL_TRIANGULAR_SURFACES
            mesh_title = "Free shell mesh · linear triangles" if triangles else "Mapped shell mesh · linear quadrilaterals"
            if triangles and "shell" in view["formulations"]:
                view["formulations"]["shell"]["element"] = "triangle3"
        next(item for item in specs if item["kind"] == "mesh.size")["title"] = mesh_title
    if planar:
        specs = [item for item in specs if planar_feature(item["kind"])]
        next(item for item in specs if item["kind"] == "mesh.size")["title"] = (
            "Global size" if comp.child("mesh").child("mesh.mapped") else
            "Free triangles · linear" if linear_mesh(comp) else "Free triangles · quadratic")
    for item in specs:
        if item.get("level") or item["kind"] == "local.size":
            item["assignment_group"] = assignment_group(item["kind"])
        if item["kind"] == "tds.reac" and not supports_species_conversion(model):
            item.pop("variants", None)
        if item["kind"] == "tds.tp":
            item["variants"] = [v for v in item["variants"]
                                if ("spf" in interfaces or not v["key"].startswith("flow_"))
                                and ("cd" in interfaces or v["key"] != "migration")
                                and (not section_migration(comp) or v["key"] == "migration")]
            if section_migration(comp):
                item.update(variant="migration", fields=item["variants"][0]["fields"])
            if len(species) == 2:
                scheme = "flow_supg" if "spf" in interfaces else "supg"
                selected, = (v for v in item["variants"] if v["key"] == scheme)
                effective = {scheme, *(variant_of(ph.child("tds.tp")) for ph in species
                                       if tds_consumed_by_conversion(ph))}
                item.update(variant=scheme, fields=selected["fields"],
                            variants=[v for v in item["variants"] if v["key"] in effective])
        if item["kind"] == "material" and interfaces:
            item["fields"] = [p for p in item["fields"] if ("spf" in interfaces or p["key"] != "mu")
                              and ("acpr" in interfaces or p["key"] not in ACOUSTIC_MATERIAL_FIELDS)]
    facts = evaluate(model)
    exterior = [e["number"] for e in scope["entities"]["boundary"] if len(e["up"]) == 1]
    rows = []
    for n in model.root.walk():
        if n.kind not in (*definitions.KINDS, *PROPS, *COUPLINGS, "physics.ht", "physics.ec", "physics.spf", "physics.solid", "physics.es", "physics.tds", "physics.pde", "physics.cd", "physics.acpr", "physics.plate", "physics.beam", "physics.shell", "physics.mf", "physics.cir", "physics.optics", "study.raytrace",
                          *DEFAULTS, "study.stationary", "study.time", "study.eigen", "study.freq"):
            continue
        assignment = n.meta.get("assignment")
        effective = None
        if n.kind in NATURAL and n.meta.get("default"):
            explicit = {i for bc in n.parent.children if bc.kind in BOUNDARY and bc.kind != "acpr.efc" and bc.meta.get("assignment")
                        for i in bc.selection.entities}
            available = ([face["number"] for face in scope["entities"]["boundary"]
                          if fluid.intersection(face["up"])] if n.kind == "spf.wall" and fluid else exterior)
            effective = [i for i in available if i not in explicit]
        if n.kind == "func.interp" and n.tag in facts:
            xs, ys, _, _ = definitions.points(n, modeling.parameters(model))
            facts[n.tag]["knots"] = dict(x=list(xs), y=list(ys), x_unit=facts[n.tag]["argument"],
                                          y_unit=facts[n.tag]["unit"])
        rows.append(dict(node=ids[n.tag], electrode=ids[n.parent.tag] if n.kind == "cd.er" else None,
                         species_interface=ids[n.parent.tag] if n.kind.startswith("tds.") else None,
                         effective=effective, kind=kind_of(n), label=modeling.displayed_label(n), default=bool(n.meta.get("default")),
                         selection=n.selection.to_dict() if n.selection else None,
                         assignment=assignment, review=n.meta.get("review"),
                         repairable=bool(n.meta.get("review", {}).get("named") in state["selections"]
                                         and state["selections"][n.meta["review"]["named"]]["level"] == n.selection.level),
                         source=n.meta.get("source"), rays=n.meta.get("rays"), coating=n.meta.get("coating"),
                         inlet_turbulence=n.meta.get("inlet_turbulence"),
                         dispersion=n.meta.get("dispersion"), volume_phase=n.meta.get("volume_phase"),
                         medium_loss=n.meta.get("medium_loss"), medium_scattering=n.meta.get("medium_scattering"),
                         acoustic_impedance=n.meta.get("acoustic_impedance"),
                         conductivity_mode=n.meta.get("conductivity_mode"),
                         conductivity_orientation=n.meta.get("conductivity_orientation"),
                         source_spectrum=n.meta.get("source_spectrum"),
                         emitting_domain=n.meta.get("emitting_domain"),
                         snapshot=material_snapshot(n) if n.kind == "material" else None,
                         variant=variant_of(n), fields=expressions(n), values=n.get("values") if n.kind == "material" else None,
                         evaluated=facts.get(n.tag), removable=not n.meta.get("default") and n.kind in (*BOUNDARY, *DOMAIN, "cd.er", "cir.resistor", "optics.medium", "optics.raysrc", "optics.regsrc", "pde.cfeq", "material", *definitions.KINDS,
                                                                        *COUPLINGS) or kind_of(n) in ("local.size", "mesh.distribution", "mesh.mapped", "mesh.bl")))
    configs = model.studies()[0].child("study.solvers") if model.studies() else None
    view["coupling"] = stationary_coupling(projected)
    view["settings"] = []
    for ph in ([] if modal or harmonic else builder.physics_nodes(projected)):
        if ph.kind in ("physics.cir", "physics.optics"):
            continue
        cfg = next((c for c in configs.children if c.get("physics") == ph.tag), None) if configs else None
        settings = cfg.props if cfg else {}
        continuation = (dict(load_increments=int(cfg.meta.get("load_increments", 1)) if cfg else 1)
                        if ph.kind == "physics.solid" and finite and not timed else {})
        view["settings"].append(dict(**continuation, node=ids[cfg.tag] if cfg else None, interface=ph.kind[8:], title=ph.label,
                                     **({"species_interface": ids[ph.tag]} if ph.kind == "physics.tds" else {}),
                                     linear=settings.get("lin","auto"), method=settings.get("iter","BiCGStabl"),
                                     tolerance=float(settings.get("tol",1e-10)), iterations=int(settings.get("maxit",1000)),
                                     nonlinear=float(settings.get("nl_tol",1e-7)), limit=int(settings.get("nl_maxit",0))))
    bounds = [item["bounds"] for item in scope["entities"]["domain"]]
    extent = max(max(b[i+3] for b in bounds) - min(b[i] for b in bounds) for i in range(3))
    issue_refs = {}
    diagnostics = issues(state, projected, issue_refs)
    solid = projected.component.child("physics.solid")
    if solid and (plastic := plastic_materials(solid)) and elmer_installation:
        from studio.core.elmer import capabilities

        if not capabilities(elmer_installation)["j2_plasticity"]:
            issue_refs[str(len(diagnostics))] = dict(code="plastic-umat-unavailable", severity="error",
                node=ids[plastic[0].tag], study=view.get("study"), component=ids[comp.tag], field="solver")
            diagnostics.append("Select an Elmer installation with the J2 plastic routine in UMATLib.")
    if timed and (view.get("mesh") or timed.meta.get("initial_temperature_run")):
        from . import temperature_restart
        selected = timed.meta.get("initial_temperature_run")
        supported = temperature_restart.supported(model)
        if supported or selected:
            mesh_hash = (db.execute("SELECT json_extract(result,'$.artifact') FROM jobs WHERE run=?",
                                    (view["mesh"],)).fetchone()[0] if view.get("mesh") else None)
            geometry_key = temperature_restart.geometry_key(state, model, scope)
            choices = temperature_restart.choices(db, mesh_hash, geometry_key) if supported else []
            view["initial_temperature"] = dict(run=selected, choices=choices)
            if selected and not any(choice["run"] == selected for choice in choices):
                issue_refs[str(len(diagnostics))] = dict(code="initial-temperature-source", severity="error",
                    node=ids[timed.tag], study=view["study"], component=ids[comp.tag], field="initial-temperature-run")
                diagnostics.append("Choose a stationary temperature solution on this geometry, or use Initial Values.")
    if view.get("foam") and not view.get("solver"):
        view["mesh_issue"] = "Check the study’s OpenFOAM Foundation installation in Solver Manager."
    elif view.get("foam") and diagnostics:
        view["mesh_issue"] = diagnostics[0]
    view.update(ready=True, extent=extent, inventory=scope["inventory"], topology=scope["source"]["topology"], component=ids[comp.tag], build=scope["source"]["build"],
                named=named_catalogue(state, model, scope),
                domains=[e["number"] for e in scope["entities"]["domain"]],
                targets={k: [e["number"] for e in rows_] for k, rows_ in scope["entities"].items()},
                algorithm=comp.child("mesh").get("algo3", "1"), exterior=exterior,
                interfaces=create, assignments=specs, rows=rows, diagnostics=diagnostics, issue_refs=issue_refs,
                required=list(material_keys(projected)),
                materials=presets, study=ids[model.studies()[0].tag] if model.studies() else None)
    return view
