"""Check the P1 workflow register against the R0 inventory. No runtime dependency."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import capability_ledger
from studio.core import builder, physics  # populate the native feature registry

# Primary review responsibility only. A command can have other cross-cutting obligations.
ACTIONS = """
D1 layout layout_regular layout_widescreen maximize reset_desktop
D2 minimize_ribbon next_window prev_window focus_tree focus_settings next_section prev_section
D3 filter_tree go_back go_forward
D4 delete disable duplicate enable move_down move_up redo rename undo
D5 prefs
D6 open recovery_files save save_as
D7 new add_comp
D8 about docs docs_folder help
G1 build_all build_selected geom_build geom_build2
G7 import import2
S2 sel_all sel_clear
V1 zoom_extents
B1 an funcs interp params params2 vars vars2
B2 cpl_average cpl_integration cpl_maximum cpl_minimum
B3 add_mat add_mat2 blank_mat
M1 mesh_build mesh_build2 mesh_size mesh_size2 mesh_sizen
M2 mesh_dist mesh_fquad mesh_ftet mesh_ftri mesh_mapped
M3 mesh_clear mesh_qual mesh_stats
M4 dg_ddom dg_pnmv
P1 add_phys add_phys2 phys_bnd phys_dom
P9 mp mp2
R1 add_study add_study2 steps
R2 sweep
R3 show_solver
R4 clear_sol compute compute2 stop
R5 export_case export_case2 open_case show_sif show_sif2
L3 add_pg pg1 pg2 pg3 pgp pg_plot r_def
L9 r_glob
L13 pg_snap
O1 optical_library
O3 opticopt
O5 optical_transport
O6 particle_tracing
O7 dose_analysis
F1 r_report
H1 run_script
H2 prefs2 solvers
H3 updates
"""

KINDS = """
D6 root
D7 component
G1 geometry
G2 geom.block geom.circle geom.cone geom.cylinder geom.ellipse geom.ellipsoid geom.paramcurve geom.polygon geom.rectangle geom.sphere geom.torus geom.tosolid
G3 geom.workplane geom.extrude geom.revolve
G4 geom.difference geom.intersection geom.union
G5 geom.array geom.copy geom.mirror geom.move geom.rotate geom.scale
G6 geom.chamfer2d geom.chamfer3d geom.fillet2d geom.fillet3d
G7 geom.import
G8 geom.finalize pair.identity
S2 geom.boxsel
B1 global definitions constants params variables func.analytic func.interp
B2 cpl.average cpl.integration cpl.maximum cpl.minimum
B3 material materials
B4 probe.domain probe.boundary probe.global probe.point
M1 mesh mesh.size
M2 mesh.bl mesh.distribution mesh.fquad mesh.ftet mesh.ftri mesh.mapped
M4 dg.ddom dg.pnmv
P9 multiphysics mp.jh mp.nitf mp.te
R1 study study.stationary study.time study.freq study.eigen
R2 study.sweep
R3 study.solver study.solvers
R6 study.explicit
L1 results results.datasets dset.solution
L2 dset.cutline dset.cutplane dset.cutpoint dset.grid2d dset.grid3d dset.mirror dset.paramcurve dset.parext dset.revolution
L3 pg2d pg3d plot.colorexpr plot.deform plot.selection
L4 plot.annotation plot.line plot.mesh plot.surface plot.volume
L5 plot.slice plot.multislice
L6 plot.contour plot.isosurface
L7 plot.arrow plot.streamline plot.radiation
L9 results.derived eval.avg eval.global eval.max eval.min eval.point eval.surfint eval.volint
L10 pg1d pgpolar plot.directivity plot.globalgraph plot.linegraph plot.pointgraph plot.polar plot.tablegraph
L11 results.tables table
L12 export.anim
L13 results.export export.data export.image export.vtu
O3 study.opticopt study.raytrace
O4 dset.optical raytrace.plot raytrace.report
O5 results.optical optical.detector optical.material optical.source optical.surface
O6 results.particles particle.outlet particle.wall
O7 results.dose
F1 export.report
"""

INTERFACES = """
P2 ht
P3 solid plate
P4 ec es mf cir
P5 cd
P6 spf
P7 acpr
P8 tds pde
O2 optics
"""

TOOLS = """
V1 zoom_in zoom_out zoom_box zoom_extents view_default view_xy view_yz view_zx perspective
S2 select_all clear_selection
V2 transparency wireframe scene_light axes grid legend
L13 snapshot
"""


def assign(spec):
    pairs = {}
    for line in spec.strip().splitlines():
        row, *keys = line.split()
        for key in keys:
            if key in pairs:
                raise ValueError(f"Duplicate assignment for {key}")
            pairs[key] = row
    return pairs


def exact(title, mapped, expected):
    if len(expected) != len(set(expected)):
        raise ValueError(f"Duplicate {title} in source")
    diff = set(mapped) ^ set(expected)
    if diff:
        raise ValueError(f"{title} requires review: {sorted(diff)}")


def controls(module, method, pos):
    tree = ast.parse((ROOT / "studio/ui" / module).read_text())
    return [ast.literal_eval(n.args[pos]) for n in ast.walk(tree) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr == method]


def register(catalog):
    rows = {}
    for line in (HERE / "PARITY.md").read_text().splitlines():
        if not re.match(r"^\| [A-Z]\d+ ", line):
            continue
        key, phase, current, proposed, gate, tests = (x.strip() for x in line.strip("|").split("|"))
        if key in rows or not all([current, proposed, gate, tests]) or phase not in "W2 W3 W4 W4R W5 W6".split():
            raise ValueError(line)
        refs = [f"tests/test_{t}.py" for t in tests.split()]
        for path in refs:
            if not (ROOT / path).is_file():
                raise ValueError(path)
        rows[key] = dict(target=phase, startingTests=refs)

    interfaces = assign(INTERFACES)
    exact("physics", interfaces, physics.PHYSICS)
    kinds = assign(KINDS)
    exact("couplings", [k for k in kinds if k.startswith("mp.")], physics.COUPLINGS)
    for key, definition in physics.COUPLINGS.items():
        rows[kinds[key]].setdefault("couplingInputs", {})[key] = list(definition["requires"])
    for key in catalog["registry"]:
        prefix = key.removeprefix("physics.").split(".")[0]
        if prefix in interfaces:
            kinds[key] = interfaces[prefix]
    actions = assign(ACTIONS)
    for key in catalog["actions"]:
        source = key.removeprefix("r_")
        if source in kinds and (source.startswith("geom.") or key.startswith("r_")):
            actions[key] = kinds[source]
    exact("nodes", kinds, catalog["registry"])
    exact("commands", actions, catalog["actions"])
    tools = assign(TOOLS)
    exact("graphics", tools, controls("graphics.py", "_tool", 0))
    docks = controls("main_window.py", "_dock", 1)
    exact("docks", "model_builder settings_window messages progress log table materials".split(), docks)
    features = {f: interfaces[f.split(".")[0]] for f in physics.FEATURES}
    ledger = capability_ledger.load_capabilities()
    backends = [{"interface": c["id"], "backend": b["name"], "status": b["status"],
                 "row": interfaces[c["id"]]} for c in ledger["capabilities"] for b in c["backends"]]
    for label, mapping in (("actions", actions), ("nodes", kinds), ("graphics", tools),
                           ("docks", dict.fromkeys(docks, "D1")), ("features", features)):
        for key, row in sorted(mapping.items()):
            rows[row].setdefault(label, []).append(key)
    for b in backends:
        if b["row"] not in rows:
            raise ValueError(b)
    return {"baseline": "bf00a80", "rows": rows, "ledger": backends}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, help="Compare an independently regenerated audit.py catalogue")
    parser.add_argument("--write", action="store_true", help="Regenerate the review index after inspecting changes")
    args = parser.parse_args()
    evidence = HERE / "evidence"
    catalog = json.loads((evidence / "catalog.json").read_text())
    if args.catalog and json.loads(args.catalog.read_text()) != catalog:
        raise SystemExit("Audit differs from R0. Review actions, properties, selectors and source sites.")
    result = register(catalog)
    path = evidence / "parity.json"
    if args.write:
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    elif result != json.loads(path.read_text()):
        raise SystemExit("Review changed workflow assignments, tests and ledger statuses.")
    print(len(result["rows"]), "workflows,", len(result["ledger"]), "ledger records")
    for key in ("actions", "nodes", "features", "graphics", "docks"):
        print(key, sum(len(row.get(key, [])) for row in result["rows"].values()))
