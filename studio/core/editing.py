"""Registry context and edit effects shared by native and service adapters.

These operate on a caller-owned model after authorization and validation.
"""
from .builder import study_steps


def property_context(model, node, sdim, axi):
    d = dict(node.props)
    d["__sdim"] = sdim
    d["__axi"] = axi
    ph = node.ancestor("physics.")                 # a feature's fields may depend on its interface's settings
    d["__physics"] = dict(ph.props) if ph is not None else {}
    flow = node if node.kind == "physics.spf" else ph
    if flow is not None and flow.kind == "physics.spf":
        backends = {st.get("backend", "elmer") for st in model.studies()
                    if st.enabled and any(step.kind in ("study.stationary", "study.time")
                                          and step.get("physics", {}).get(flow.tag, True)
                                          for step in study_steps(st))}
        d["__flow_backend"] = next(iter(backends)) if len(backends) == 1 else None
        d["__physics"]["__flow_backend"] = d["__flow_backend"]
    return d


def global_change(node):
    return node.kind in ("params", "variables") or node.kind.startswith("func.")


def set_parameters(params, overrides):
    table = [dict(r) for r in params.props.get("table") or []]
    names = {str(row.get("name")) for row in table}
    for k, v in overrides.items():
        if k not in names:
            raise ValueError(f"unknown parameter '{k}' (available: {sorted(names)})")
        row = next(r for r in table if str(r.get("name")) == k)
        row["expr"] = str(v)
    params.props["table"] = table


def change_selection(node, geo, all_=None, entities=None, named=None):
    sel = node.selection
    if all_ is not None:
        sel.all = all_
        sel.named = ""
    if entities is not None:
        sel.entities = list(entities)
        sel.all = False
        sel.named = ""
    if named:
        sel.named, sel.all = named, False
        hit = geo.named.get(named) if geo is not None else None
        if hit is not None and hit[0] == sel.level:
            sel.entities = list(hit[1])


def sign_selection(node, geo):
    sel = node.selection
    node.meta.pop("lost", None)
    if sel is None or geo is None or sel.all or sel.named:
        return
    sel.sig = {str(e): geo.signature(sel.level, e) for e in sel.entities if geo.signature(sel.level, e)}
