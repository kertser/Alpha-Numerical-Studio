"""Context help: the documentation page (and section) that describes a Model Builder node.

The Reference pages are generated from the node registry (tools/gen_docs_reference.py), with one anchor per node
type, so F1 on a node opens the section of the page that lists exactly the settings the Settings window shows.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

from .. import APP_NAME, PACKAGE_VERSION

# reference page -> node kinds it documents (a kind matches a prefix exactly or as "<prefix>.<...>")
REFERENCE_PAGES = [
    ("definitions", ["global", "params", "func", "definitions", "variables", "cpl"]),
    ("geometry", ["geometry", "geom"]),
    ("materials", ["materials", "material"]),
    ("mesh", ["mesh"]),
    ("studies", ["study"]),
    ("datasets", ["dset"]),
    ("derived-values", ["eval", "table"]),
    ("plots", ["pg3d", "pg2d", "pg1d", "pgpolar", "plot"]),
    ("particle-tracing", ["results.particles", "particle"]),
    ("optical-transport", ["results.optical", "optical", "raytrace"]),
    ("optical-dose", ["results.dose"]),
    ("export", ["export"]),
    ("multiphysics", ["multiphysics", "mp"]),
]
# nodes without a reference section: the user-guide page about them
GUIDE_PAGES = {"root": "user-guide/models-and-files", "component": "user-guide/models-and-files",
               "results": "user-guide/results", "results.datasets": "user-guide/results",
               "results.derived": "user-guide/results", "results.tables": "user-guide/results",
               "results.export": "user-guide/results"}


def anchor(kind: str) -> str:
    return kind.replace(".", "-").replace("@", "")


def field_anchor(kind: str, field: str) -> str:
    return f"{anchor(kind)}-field-{field.replace('.', '-')}"


def documentation_root(folder: str) -> Path:
    """Validate an offline documentation export against this application's version."""
    root = Path(folder).expanduser().resolve()
    try:
        manifest = json.loads((root / "studio-docs.json").read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or manifest.get("schema") != 1 or manifest.get("product") != APP_NAME:
            raise ValueError("Choose the root directory of an Alpha-Numerical Studio documentation build.")
        if manifest.get("package_version") != PACKAGE_VERSION:
            raise ValueError(f"The documentation is for {manifest.get('package_version')}. This install is {PACKAGE_VERSION}.")
        if manifest.get("entry") != "index.html" or not (root / "index.html").is_file():
            raise ValueError("The documentation entry page is missing.")
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Choose the root directory of an Alpha-Numerical Studio documentation build.") from exc
    return root


def offline_help_url(folder: str, kind: str | None = None, field: str | None = None) -> str:
    root = documentation_root(folder)
    if not kind:
        return (root / "index.html").as_uri()
    page, section = help_page(kind)
    path = (root / f"{page}.html").resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return (root / "index.html").as_uri()
    rendered = path.read_text(encoding="utf-8")
    if field:
        exact = field_anchor(kind, field)
        if f'id="{exact}"' in rendered:
            section = exact
    fragment = f"#{quote(section)}" if section and f'id="{section}"' in rendered else ""
    return path.as_uri() + fragment


def _matches(kind: str, prefixes) -> bool:
    return any(kind == p or kind.startswith(p + ".") for p in prefixes)


def help_page(kind: str) -> tuple[str, str]:
    """(page path below the site root without .html, anchor or "") for a node kind."""
    if kind in GUIDE_PAGES:
        return GUIDE_PAGES[kind], ""
    from .physics import PHYSICS
    for pid, d in PHYSICS.items():
        if kind == d.kind:
            return f"reference/physics-{pid}", ""
        if _matches(kind, [pid]):
            return f"reference/physics-{pid}", anchor(kind)
    for page, prefixes in REFERENCE_PAGES:
        if _matches(kind, prefixes):
            return f"reference/{page}", anchor(kind)
    return "user-interface", ""


def help_url(kind: str | None, base: str) -> str:
    if not kind:
        return base
    page, anc = help_page(kind)
    base = base.rstrip("/")
    fragment = f"#{anc}" if anc else ""
    if base.startswith("https://github.com/") and base.endswith("/tree/main/docs"):
        module, _, filename = page.rpartition("/")
        return f"{base.replace('/tree/', '/blob/', 1)}/modules/{module or 'ROOT'}/pages/{filename}.adoc{fragment}"
    return f"{base}/{page}.html{fragment}"
