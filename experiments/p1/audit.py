"""R0 inventory. Run against repository sources with isolated Qt settings, no user project."""
import ast
from collections import Counter
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from studio.core import builder, helpmap, model, physics
import capability_ledger as ledger


def inventory():
    for kind, nt in sorted(model.REGISTRY.items()):
        page, anchor = helpmap.help_page(kind)
        yield kind, dict(help=page + ("#" + anchor if anchor else ""),
                         children="dynamic" if callable(nt.children) else nt.children,
                         selection=[nt.selection, nt.selection_all, nt.selection_locked,
                                    nt.single_select, callable(nt.selection_visible)],
                         props=[[p.key, p.kind, p.unit, p.readonly, callable(p.visible),
                                 callable(p.enabled_if), len(p.choices)] for p in nt.props])


def sites():
    result = []
    for path in sorted((ROOT / "studio").rglob("*.py")):
        source = path.read_text()
        tree = ast.parse(source)
        rel = path.relative_to(ROOT).as_posix()
        parents = {c: n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
        for n in ast.walk(tree):
            kind = None
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                if re.search(r"PySide|pyvistaqt|studio\.ui|from \.+ui\b", ast.unparse(n)):
                    kind = "Qt/UI import"
            elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)):
                targets = n.targets if hasattr(n, "targets") else [n.target]
                if any(re.search(r"\.(props|selection|meta|children|enabled|label)\b", ast.unparse(t))
                       for t in targets):
                    kind = "write candidate"
            elif isinstance(n, ast.Call):
                name = ast.unparse(n.func)
                if re.search(r"\.(props|children|selection|meta)\b.*\.(pop|update|clear|append|setdefault|remove)$", name):
                    kind = "write candidate"
                elif re.search(r"(^|\.)(QAction|QShortcut|QPushButton|QToolButton|addAction|addShortcut|"
                               r"add_argument|add_parser|setShortcut|add_kind|_a|_menu|a|setShortcuts)$", name):
                    kind = "action"
                elif name.endswith(".connect"):
                    kind = "signal"
                elif name.endswith(("._push_undo", ".set_prop", ".set_selection", ".create_node", ".set_active")):
                    kind = "edit call"
            elif isinstance(n, ast.FunctionDef) and n.name in ("keyPressEvent", "eventFilter", "run_script"):
                kind = "input"
            if not kind:
                continue
            parent = n
            while parent in parents and not isinstance(parent, ast.FunctionDef):
                parent = parents[parent]
            method = getattr(parent, "name", "")
            code = source.splitlines()[n.lineno-1].strip() if kind == "input" else ast.unparse(n)[:180]
            if isinstance(n, ast.Call) and ast.unparse(n.func).endswith(".add_argument"):
                code = ", ".join(ast.unparse(arg) for arg in n.args)
            result.append([rel, n.lineno, method, kind, code])
    return sorted(result)


def group(key):
    for family, pattern in [
        ("host", r"run_script|updates|solvers|open_case|docs_folder"),
        ("file", r"new$|open$|save|recovery|export_case"),
        ("view", r"focus|layout|_section|reset_desktop|window|prefs|about|help|docs|filter_tree|go_|zoom|sel_|maximize|minimize"),
        ("run", r"compute|stop|solve|clear_sol|show_sif"),
        ("build", r"build|statistics|quality|mesh_(clear|qual|stats)"),
        ("results", r"plot|pg|eval|table|export|dataset|^r_"),
        ("specialist", r"optic|^ray|particl|dose|spectr")]:
        if re.search(pattern, key):
            return family
    return "model"


def qt():
    from PySide6.QtWidgets import QApplication
    from studio.ui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow(show_new=False)
    w.no_modal = True
    actions = {k: [a.text().replace("\n", " "), [s.toString() for s in a.shortcuts()], group(k)]
               for k, a in sorted(w.act.items())}
    w.close()
    app.processEvents()
    return actions


if __name__ == "__main__":
    nodes = dict(inventory())
    src = sites()
    cap = ledger.load_capabilities()
    issues = ledger.validate(cap)
    actions = qt()
    stats = dict(nodes=len(nodes), props=sum(len(n["props"]) for n in nodes.values()),
                 childrenCallbacks=sum(n["children"] == "dynamic" for n in nodes.values()),
                 selectionCallbacks=sum(n["selection"][-1] for n in nodes.values()),
                 visible=sum(p[4] for n in nodes.values() for p in n["props"]),
                 enabled=sum(p[5] for n in nodes.values() for p in n["props"]),
                 physics=len(physics.PHYSICS), features=len(physics.FEATURES), couplings=len(physics.COUPLINGS),
                 actions=len(actions), uiSites=Counter(s[3] for s in src if s[0].startswith("studio/ui/")),
                 ledger=ledger.counts(cap), evidenceIssues=issues)
    # Keep related probe sites and schema entries together, one row per line.
    lines = ['{"stats": ' + json.dumps(stats), ', "actions": {']
    lines.append(',\n'.join(json.dumps(k)+': '+json.dumps(v) for k, v in actions.items()))
    lines.append('}, "registry": {')
    lines.append(',\n'.join(json.dumps(k)+': '+json.dumps(v) for k, v in nodes.items()))
    lines.append('}, "sites": [')
    lines.append(',\n'.join(map(json.dumps, src)))
    lines.append(']}')
    Path(sys.argv[1]).write_text("\n".join(lines) + "\n")
    print(json.dumps(stats))
