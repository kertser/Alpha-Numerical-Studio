"""Compile the per-user NSIS installer for the same files as the portable ZIP."""
from __future__ import annotations

import subprocess
from pathlib import Path

from packaging.version import Version


def windows_version(package_version):
    """Encode the release components in the Windows four-word version field."""
    version = Version(package_version)
    release = version.release
    if version.epoch or len(release) > 4 or any(part > 65535 for part in release):
        raise ValueError(f"Version cannot be represented as a Windows product version: {package_version}")
    return ".".join(map(str, release + (0,) * (4 - len(release))))


def quote(value):
    return '"' + str(value).replace("$", "$$").replace('"', '$\\"') + '"'


def installer(bundle, setup, icons, makensis, display_version, product_version):
    script = Path(__file__).with_name("windows.nsi")
    includes = setup.parent.parent
    files = sorted(file for file in bundle.rglob("*") if file.is_file())
    directories = sorted({file.relative_to(bundle).parent for file in files},
                         key=lambda path: (-len(path.parts), path))
    install_lines = []
    uninstall_lines = []
    for folder in reversed(directories):
        target = "" if folder == Path(".") else "\\" + "\\".join(folder.parts)
        install_lines.append('SetOutPath "$INSTDIR\\app' + target + '"')
        for file in files:
            if file.relative_to(bundle).parent == folder:
                install_lines.append(f"File {quote(file)}")
                uninstall_lines.append('Delete "$INSTDIR\\app' + target + "\\" + file.name.replace("$", "$$") + '"')
    for folder in directories:
        target = "" if folder == Path(".") else "\\" + "\\".join(folder.parts)
        uninstall_lines.append('RMDir "$INSTDIR\\app' + target + '"')
    (includes / "install-files.nsh").write_text("\n".join(install_lines) + "\n", encoding="utf-8")
    (includes / "uninstall-files.nsh").write_text("\n".join(uninstall_lines) + "\n", encoding="utf-8")
    subprocess.run([makensis, "/INPUTCHARSET", "UTF8", f"/DOUTPUT={setup}",
                    f"/DINCLUDES={includes}", f"/DICON={icons / 'alpha-numerical-studio.ico'}",
                    f"/DAPP_VERSION={display_version}", f"/DPRODUCT_VERSION={product_version}",
                    f"/DLICENSEFILE={bundle / '_internal' / 'LICENSE'}", str(script)], check=True)
