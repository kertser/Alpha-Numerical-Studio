"""Probe two identity hazards and contextual discovery on disposable R0 objects."""
from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from studio.core import project, units, helpmap, model, diagnostics
from studio.core.geometry import GeometryResult, build_geometry
from capability_ledger import load_capabilities


def probe():
    m, work = project.load(str(ROOT / "docs/modules/ROOT/attachments/busbar.esm"))
    try:
        geo = build_geometry(m, display=False)
        node = next(n for n in m.root.walk() if n.kind == "ec.pot")
        nt = model.REGISTRY[node.kind]
        prop = nt.prop("V0")
        ec = next(p for p in load_capabilities()["capabilities"] if p["id"] == "ec")
        b = node.selection.entities[0]
        assert geo.signature("boundary", b)
        page, anchor = helpmap.help_page(node.kind)
        descriptor = dict(fixture="docs/modules/ROOT/attachments/busbar.esm", selection=b,
                          tag=node.tag, component=m.component.tag, kind=node.kind, field=prop.key,
                          unit=prop.unit, value=node.get(prop.key), choices=prop.choices,
                          help=page+"#"+helpmap.field_anchor(node.kind,prop.key),
                          evidence=ec["backends"][0], readOnly=True)
        warnings = {s: units.unit_warnings(s,prop.unit,diagnostics.symbol_dims(m))
                    for s in ["Vtot","20[mV]","20[K]","unknown_var"]}
        assert warnings["20[K]"] and not warnings["20[mV]"]
        parent=node.parent
        parent.remove(node)
        reuse=m.new_tag(nt.prefix)
        assert reuse==node.tag
    finally:
        project.discard_workdir(work)

    # Controlled ambiguity, deliberately synthetic. Neither ID has stronger evidence.
    bbox=(0,0,0,1,1,1)
    tie=GeometryResult(3,"m",1,bbox,numbers={"boundary":[1,2]},
                       bbox_of={"boundary":{1:bbox,2:bbox}})
    sig=tie.signature("boundary",1)
    matches=[tie.match("boundary",sig)]
    tie.numbers["boundary"].reverse()
    matches.append(tie.match("boundary",sig))
    assert matches==[(1,0.),(2,0.)]
    return dict(registryExample=descriptor, recycled=reuse, warnings=warnings,
                unknownEvaluates=units.try_evaluate("unknown_var"), syntheticTie=matches)


if __name__=="__main__":
    print(json.dumps(probe(),indent=2))
