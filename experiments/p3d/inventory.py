"""Run with clean, trusted main and extended worktrees as arguments, from ANS root."""
import importlib
import json
from pathlib import Path
import subprocess
import sys

import yaml

PINS = {"main": "b1a444ca0a797b21d276fa50515b3ac4e54469e1",
        "extended": "963fb456f38d85e53b08bd2c4f2f3a42716a1bfe",
        "baseline": "9e9d962a1d45bda49323ce97054bae7f9430a561"}


def extract(package):
    sys.path.insert(0, str(Path.cwd()))
    core = package + ".core."
    model = importlib.import_module(core + "model")
    rows = {}
    register = model.register

    def capture(node):
        frame = sys._getframe(1)
        while frame.f_code.co_name in ("feature", "interface"):
            frame = frame.f_back
        path = Path(frame.f_code.co_filename).relative_to(Path.cwd())
        rows["node:" + node.kind] = dict(source=f"{path}:{frame.f_lineno}",
            selection=node.selection, properties=[[p.key, p.unit] for p in node.props])
        return register(node)

    model.register = capture
    importlib.import_module(core + "builder")
    physics = importlib.import_module(core + "physics")
    assert len(rows) == len(model.REGISTRY)
    for key, feature in physics.FEATURES.items():
        fn = feature.fn
        rows["feature:" + key] = dict(level=feature.level, section=feature.section,
            source=(f"{Path(fn.__code__.co_filename).relative_to(Path.cwd())}:{fn.__code__.co_firstlineno}"
                    if fn else rows["node:" + feature.kind]["source"]))
    for key, interface in physics.PHYSICS.items():
        rows["node:physics." + key].update(dimensions=interface.dims, studies=interface.studies,
                                           variables=interface.depvars)
    return rows


def inventory(main, extended):
    ledger = dict(pins=PINS, historical={}, rows={})
    for branch, root in zip(PINS, (main, extended, ".")):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
        package = "studio" if branch == "baseline" else "elmerstudio"
        if branch != "baseline":
            if git("rev-parse", "HEAD") != PINS[branch] or git("status", "--porcelain"):
                raise ValueError(f"Expected clean {branch} at {PINS[branch]}")
            ledger["historical"][branch] = yaml.safe_load((Path(root)/"docs/capabilities.yml").read_text())
        entries = json.loads(subprocess.check_output(
            [sys.executable, str(Path(__file__).resolve()), "--extract", package], cwd=root))
        for path in git("ls-files", package+"/core", package+"/ui", "examples", "tests", "tools").splitlines():
            if path.endswith((".py", ".cpp")) or path.startswith("examples/"):
                entries["file:"+path.replace(package+"/", "app/", 1)] = dict(source=path)
        for key, entry in entries.items():
            ledger["rows"].setdefault(key, {})[branch] = entry
    for key, row in json.loads(Path("experiments/p1/evidence/parity.json").read_text())["rows"].items():
        ledger["rows"]["register:"+key] = {"r0": row}
    for row in ledger["rows"].values():
        row.update(state="Migration pending", ui=None, scientific=None, interaction=None)
    return ledger


if __name__ == "__main__":
    if sys.argv[1] == "--extract":
        print(json.dumps(extract(sys.argv[2])))
    else:
        data = inventory(*sys.argv[1:])
        path = Path(__file__).with_name("ledger.json")
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False)+"\n")
