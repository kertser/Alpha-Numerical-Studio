"""Write the identity record for a generated offline manual using only the standard library."""
import json
from pathlib import Path
import subprocess
import sys

from elmerstudio import APP_NAME, PACKAGE_VERSION
from elmerstudio.core.helpmap import reference_schema_id


def main():
    source_revision = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    source_dirty = bool(subprocess.check_output([
        "git", "status", "--porcelain", "--", "docs", "elmerstudio", "tools/docs",
        "antora-playbook.yml", "package.json", "package-lock.json",
    ], text=True).strip())
    output = Path(sys.argv[1]) / "studio-docs.json"
    output.write_text(json.dumps({
        "schema": 2,
        "product": APP_NAME,
        "package_version": PACKAGE_VERSION,
        "source_revision": source_revision,
        "source_dirty": source_dirty,
        "reference_schema": reference_schema_id(),
        "entry": "index.html",
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
