"""Validate the rendered manual's navigation, offline assets, and public inputs."""
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE))
from elmerstudio.core.helpmap import documentation_root  # noqa: E402


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.anchors = set()
        self.links = []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if value := attrs.get("id"):
            self.anchors.add(value)
        if tag == "a" and (value := attrs.get("href")):
            self.links.append((value, False))
        if tag in ("img", "script", "iframe") and (value := attrs.get("src")):
            self.links.append((value, True))
        if tag == "link" and attrs.get("rel") in ("stylesheet", "icon") and (value := attrs.get("href")):
            self.links.append((value, True))


def check(root):
    pages = {path: Page(path.read_text(encoding="utf-8")) for path in root.rglob("*.html")}
    errors = []
    for path, page in pages.items():
        for value, asset in page.links:
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc:
                if asset and parsed.scheme in ("https", "http"):
                    errors.append(f"{path.relative_to(root)} embeds a remote asset: {value}")
                continue
            target = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path
            if target.is_dir():
                target /= "index.html"
            if not target.is_relative_to(root) or not target.is_file():
                errors.append(f"{path.relative_to(root)} links to a missing file: {value}")
            elif parsed.fragment and target in pages and unquote(parsed.fragment) not in pages[target].anchors:
                errors.append(f"{path.relative_to(root)} links to a missing anchor: {value}")
    home, science, help_page = (root / name for name in ("index.html", "science-lab.html", "reference/geometry.html"))
    for file, marker in [(science, "beer-lambert"), (science, "channel"), (science, "exposure"),
                         (help_page, "geom-block-field-w")]:
        if marker not in pages[file].anchors:
            errors.append(f"{file.relative_to(root)} is missing #{marker}")
    if home not in pages:
        errors.append("Missing home page")
    mandatory = ("studio-docs.json", "search-index.js", "_/js/search-ui.js", "_/js/science.js",
                 "_/mathjax/tex-svg.js")
    for name in mandatory:
        if not (root / name).is_file():
            errors.append(f"Missing offline resource: {name}")
    attachments = root / "_attachments"
    try:
        documentation_root(str(root))
    except ValueError as exc:
        errors.append(str(exc))
    metadata = json.loads((root / "studio-docs.json").read_text(encoding="utf-8"))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE, text=True).strip()
    if metadata.get("source_revision") != revision:
        errors.append("The manual was built from a different source revision.")
    interfaces = json.loads((attachments / "interfaces.json").read_text(encoding="utf-8"))
    if metadata["package_version"] != interfaces["package_version"]:
        errors.append("Manual and interface index versions differ")
    for name in ("heat-sink", "busbar", "particle-cylinder"):
        with ZipFile(attachments / f"{name}.esm") as project:
            if set(project.namelist()) != {"model.json", "manifest.json"}:
                errors.append(f"Public project {name} includes unexpected files")
            manifest = json.loads(project.read("manifest.json"))
            if manifest.get("assets") or manifest.get("solutions") != "excluded":
                errors.append(f"Public project {name} includes assets or solutions")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Validated local links and resources in {len(pages)} pages, search, equations and public attachments.")
    return 0


if __name__ == "__main__":
    sys.exit(check(Path(sys.argv[1]).resolve()))
