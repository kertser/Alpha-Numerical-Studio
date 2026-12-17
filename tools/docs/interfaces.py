"""Export public, read-only interface metadata from the source runtime."""
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from elmerstudio import PACKAGE_VERSION
from elmerstudio.core import dose, optics, project
from elmerstudio.core.headless import run_headless
from elmerstudio.core.solver_manager import SolverManager
from elmerstudio.core.update_manager import UpdateManager

COMMANDS = (
    ("elmerstudio", "run"), ("elmerstudio", "solvers"), ("elmerstudio", "updates"),
    ("elmerstudio.optical", "run"), ("elmerstudio.optical", "capabilities"),
)
API = (project.load, project.save, run_headless, SolverManager.inventory, SolverManager.resolve,
       UpdateManager.plan, UpdateManager.status, optics.solve, dose.analyse)
DESTINATION = Path("docs/modules/ROOT/attachments/interfaces.json")


def main():
    commands = []
    with TemporaryDirectory(prefix="studio-doc-cli-") as profile:
        env = dict(os.environ, ALPHA_NUMERICAL_DATA=profile, ELMERSTUDIO_OFFLINE="1", COLUMNS="100")
        env.pop("ALPHA_NUMERICAL_UPDATES", None)
        for module, command in COMMANDS:
            prefix = ["python", "-m", module, command]
            result = subprocess.run([sys.executable, *prefix[1:], "--help"], env=env, check=True,
                                    capture_output=True, encoding="utf-8", timeout=30)
            usage, _, help_text = result.stdout.partition("\n\n")
            sections = []
            for line in help_text.splitlines():
                if line and not line[0].isspace() and line.endswith(":"):
                    sections.append({"name": line.removesuffix(":"), "items": []})
                elif sections and line.strip():
                    if line.startswith("  ") and not line.startswith("    "):
                        key, *parts = re.split(r"\s{2,}", line.strip(), maxsplit=1)
                        sections[-1]["items"].append({"syntax": key, "description": parts[0] if parts else ""})
                    elif sections[-1]["items"]:
                        item = sections[-1]["items"][-1]
                        item["description"] = " ".join(filter(None, (item["description"], line.strip())))
            commands.append({"argv_prefix": prefix, "usage": " ".join(usage.split()), "sections": sections})
    public = []
    for obj in API:
        signature = re.sub(r" at 0x[0-9a-fA-F]+", "", str(inspect.signature(obj)))
        public.append({"symbol": f"{obj.__module__}.{obj.__qualname__}", "signature": signature,
                       "summary": (inspect.getdoc(obj) or "").partition("\n")[0]})
    result = {"schema": 1, "package_version": PACKAGE_VERSION, "commands": commands, "python": public}
    DESTINATION.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
