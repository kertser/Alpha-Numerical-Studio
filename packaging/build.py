"""Build review-only application packages from a clean Git checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from elmerstudio import PACKAGE_VERSION, __version__ as VERSION  # noqa: E402

NAME = "AlphaNumericalStudio"
SLUG = "alpha-numerical-studio"
DESKTOP = """[Desktop Entry]
Type=Application
Name=Alpha-Numerical Studio
Comment=Engineering simulation and analysis
Exec=AlphaNumericalStudio %f
Icon=alpha-numerical-studio
Categories=Science;Engineering;
Terminal=false
"""


def run(*args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)


def output(*args):
    return subprocess.check_output([str(a) for a in args], cwd=ROOT, text=True).strip()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_commit():
    if output("git", "status", "--porcelain"):
        raise SystemExit("Build from a clean checkout.")
    return output("git", "rev-parse", "HEAD")


def get_tools(directory, keys):
    directory.mkdir(parents=True, exist_ok=True)
    tools = {}
    manifest = json.loads((ROOT / "packaging/tools.json").read_text())
    for key in keys:
        spec = manifest[key]
        path = directory / spec["name"]
        if not path.exists():
            with urllib.request.urlopen(spec["url"], timeout=120) as source, path.open("wb") as dest:
                shutil.copyfileobj(source, dest)
        if sha(path) != spec["sha256"]:
            raise SystemExit(f"Tool checksum mismatch: {path}")
        path.chmod(0o755)
        tools[key] = path
    return tools


def make_icons(directory):
    from PIL import Image

    directory.mkdir()
    with Image.open(ROOT / "elmerstudio/brand.webp") as source:
        logo = source.convert("RGBA")
    logo.thumbnail((512, 512), Image.Resampling.LANCZOS)
    icon = Image.new("RGBA", (512, 512))
    icon.alpha_composite(logo, ((512 - logo.width) // 2, (512 - logo.height) // 2))
    icon.save(directory / f"{SLUG}.png")
    icon.save(directory / f"{SLUG}.ico", sizes=[(n, n) for n in (16, 32, 48, 64, 128, 256)])


def make_appimage(bundle, directory, icons, tools):
    appdir = directory.parent / f"{NAME}.AppDir"
    shutil.copytree(bundle, appdir / "usr/lib" / SLUG, symlinks=True)
    (appdir / f"{SLUG}.desktop").write_text(DESKTOP, encoding="utf-8")
    shutil.copy2(icons / f"{SLUG}.png", appdir)
    (appdir / ".DirIcon").symlink_to(f"{SLUG}.png")
    apprun = appdir / "AppRun"
    apprun.write_text('#!/bin/sh\nexec "${0%/*}/usr/lib/alpha-numerical-studio/AlphaNumericalStudio" "$@"\n')
    apprun.chmod(0o755)
    image = directory / f"{NAME}-{VERSION}-linux-x86_64.AppImage"
    run(tools["appimagetool"], "--runtime-file", tools["appimage_runtime"], appdir, image,
        env=dict(os.environ, ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1"))
    return image


def make_windows(bundle, directory, icons, makensis, product_version):
    from windows_installer import installer

    portable = directory / f"{NAME}-{VERSION}-windows-x64.zip"
    with zipfile.ZipFile(portable, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for file in sorted(bundle.rglob("*")):
            if file.is_file():
                archive.write(file, Path(NAME) / file.relative_to(bundle))
    setup = directory / f"{NAME}-{VERSION}-windows-x64-setup.exe"
    installer(bundle, setup, icons, makensis, VERSION, product_version)
    return portable, setup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tools", type=Path)
    parser.add_argument("--makensis", type=Path, help="use a separately verified NSIS 3.11 compiler")
    args = parser.parse_args()
    windows = sys.platform == "win32"
    if sys.platform not in ("linux", "win32") or platform.machine().lower() not in ("amd64", "x86_64"):
        parser.error("The Phase 2B build supports Linux x86-64 and Windows x64")
    commit = source_commit()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        parser.error("Use an empty output directory for each build")
    artifacts = directory / "artifacts"
    artifacts.mkdir()
    evidence = directory / "evidence"
    evidence.mkdir()
    icons = directory / "icons"
    make_icons(icons)
    (directory / ".commit").write_text(commit + "\n")
    from elmerstudio.core.optical_native import compiler_path
    env = dict(os.environ, ALPHA_PACKAGE_BUILD=str(directory), XDG_CACHE_HOME=str(directory / "cache"))
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath",
        directory / "frozen", "--workpath", directory / "build", ROOT / "packaging/elmerstudio.spec",
        cwd=ROOT, env=env)
    if source_commit() != commit:
        raise RuntimeError("Git revision changed during packaging")
    bundle = directory / "frozen" / NAME
    from inventory import build_inventory
    inventory = build_inventory(bundle, evidence, commit, output(compiler_path(), "--version").splitlines()[0])
    inventory.update(version=VERSION, package_version=PACKAGE_VERSION)
    # Ship the manifest and provisional redistribution review with each candidate.
    shutil.copy2(evidence / "sbom.spdx.json", bundle)
    shutil.copy2(evidence / "THIRD-PARTY.md", bundle)
    tool_dir = (args.tools or directory / "tools").resolve()
    if windows:
        from windows_installer import windows_version

        product_version = windows_version(PACKAGE_VERSION)
        makensis = args.makensis
        if makensis is None:
            nsis = get_tools(tool_dir, ["nsis"])["nsis"]
            with zipfile.ZipFile(nsis) as archive:
                archive.extractall(directory / "nsis")
            makensis, = (directory / "nsis").glob("*/makensis.exe")
            inventory["nsis_input_sha256"] = sha(nsis)
        inventory["nsis_version"] = output(makensis, "/VERSION")
        inventory["windows_product_version"] = product_version
        files = make_windows(bundle, artifacts, icons, makensis, product_version)
    else:
        tools = get_tools(tool_dir, ["appimagetool", "appimage_runtime"])
        inventory["appimage_tools"] = {key: sha(path) for key, path in tools.items()}
        files = (make_appimage(bundle, artifacts, icons, tools),)
    inventory["artifacts"] = {file.name: {"bytes": file.stat().st_size, "sha256": sha(file)} for file in files}
    (evidence / "build.json").write_text(json.dumps(inventory, indent=2) + "\n")
    (artifacts / "SHA256SUMS").write_text("".join(f"{data['sha256']}  {name}\n"
                                                  for name, data in inventory["artifacts"].items()))
    print(json.dumps(inventory["artifacts"], indent=2))


if __name__ == "__main__":
    main()
