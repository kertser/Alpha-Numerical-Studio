"""Offline gallery and authored study recipes using the same transactions as Workbench."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tutorial:
    title: str
    physics: str
    study: str
    minutes: int
    objective: str
    expected: str
    steps: str
    image: str
    difficulty: str = "Introductory"


TUTORIALS = {
    "busbar": Tutorial(
        "Busbar heating", "Electric Currents and Heat Transfer", "Stationary", 15,
        "Inspect an electrical conductor with convective cooling and Joule heating.",
        "Compare the leg voltages and the copper temperature rise in the benchmark results.",
        "Review Materials and Physics. Run Solve. Open Temperature in Results. "
        "Use Editable copy in Projects to change the benchmark geometry.",
        "busbar",
    ),
    "wall": Tutorial(
        "Conducting wall", "Heat Transfer", "Stationary", 5,
        "Resolve the temperature between the two 310 K and 290 K end faces.",
        "Temperature is linear in X. The midpoint and volume mean are 300 K.",
        "Inspect both Temperature boundaries. Generate the mesh, Solve and open Temperature in Results. "
        "Probe the midpoint. Retain temperature boundaries on both ends for the linear comparison.",
        "wall",
    ),
    "capacitor": Tutorial(
        "Rectangular capacitor", "Electrostatics", "Stationary", 8,
        "Calculate voltage and capacitance with 1 V between two plates across a uniform dielectric.",
        "With a 40 mm gap, 100 mm² plate area and relative permittivity 4, "
        "the capacitance is approximately 0.08854 pF.",
        "Inspect the terminal and ground. Generate the mesh and Solve. Open Electric potential and "
        "the capacitance result. Retain the reference ground when editing the terminal.",
        "capacitor",
    ),
    "axial": Tutorial(
        "Axial traction", "Solid Mechanics", "Stationary", 8,
        "Apply 1 MPa traction along +X to a 100 mm² face of a 30 mm bar.",
        "The load is 100 N. With a 100 GPa modulus and zero Poisson ratio, "
        "expect 0.3 µm maximum displacement and 1 MPa axial stress.",
        "Inspect Fixed Support and Boundary Load. Change the traction to preview it, then Cancel. "
        "Generate the mesh and Solve. Open displacement and stress in Results.",
        "axial",
    ),
    "diffusion": Tutorial(
        "Species diffusion", "Chemical Species Transport", "Stationary", 8,
        "Diffuse a single species between faces held at 100 and 200 mol/m³.",
        "The midpoint concentration is 150 mol/m³ with zero advection and reaction.",
        "Inspect the two Concentration boundaries and the Transport Properties. Generate the mesh, "
        "Solve and probe Concentration. Keep concentrations on separate end faces.",
        "diffusion",
    ),
}


def author(service, key):
    """Populate an independent editable study and check its preflight."""
    from studio.engineering.contracts import require, uid

    def call(op, **fields):
        return service.execute(dict(version=1, project=service.project, op=op, **fields))

    def edit(op, **fields):
        base = call("snapshot")["revision"]
        request = dict(base=base, change=dict(op=op, **fields))
        preview = call("model-preview", **request)
        return call("model-commit", key=uid(), plan=preview["plan"], **request)["focus"]

    length = {"wall": .1, "capacitor": .04, "axial": .03, "diffusion": .04}[key]
    geom = edit("component", dimension="3D")
    edit("insert", parent=geom, kind="geom.block",
         fields={"w": f"{length}[m]", "d": "10[mm]", "h": "10[mm]"})
    build = call("construct", target=geom, base=call("snapshot")["revision"], attempt=uid())
    edit("prepare", build=build["build"])
    interface = {"wall": "ht", "capacitor": "es", "axial": "solid", "diffusion": "tds"}[key]
    edit("interface", kind=interface)
    edit("interface", kind="stationary")

    def ends(x):
        return [item["number"] for item in build["entities"]["boundary"]
                if max(abs(item["bounds"][i] - x) for i in (0, 3)) < 1e-9]

    left, right = ends(0), ends(length)
    require(len(left) == len(right) == 1, "tutorial-topology")

    def assign(kind, numbers, variant=None, **fields):
        return edit("assign", kind=kind, build=build["build"], numbers=numbers, fields=fields, variant=variant)

    if key == "wall":
        assign("material", [1], k="10", rho="1000", Cp="800")
        assign("ht.temperature", left, T0="310[K]")
        assign("ht.temperature", right, T0="290[K]")
    elif key == "capacitor":
        assign("material", [1], epsr="4")
        assign("es.terminal", left, V0="1[V]")
        assign("es.ground", right)
    elif key == "axial":
        assign("material", [1], E="100[GPa]", nu="0", rho="7800")
        assign("solid.fixed", left)
        assign("solid.bload", right, "force", Fx="1[MPa]", Fy="0", Fz="0")
    else:
        assign("tds.tp", [], D="1e-9[m^2/s]", ux="0", uy="0", uz="0")
        assign("tds.conc", left, c0="100[mol/m^3]")
        assign("tds.conc", right, c0="200[mol/m^3]")
    assign("mesh.size", [], hmax="4[mm]", hmin="2[mm]", hcurve="0.2")
    info = call("science", base=call("snapshot")["revision"])
    require(not info["diagnostics"], "tutorial-preflight", diagnostics=info["diagnostics"])
