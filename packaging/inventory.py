"""Record actual frozen payload files, their source packages, and review status."""
from __future__ import annotations

import hashlib
import importlib.metadata as metadata
import json
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


SOURCES = {
    "CPython": "https://www.python.org/downloads/source/",
    "PyInstaller": "https://github.com/pyinstaller/pyinstaller/releases",
    "Qt/PySide6": "https://download.qt.io/official_releases/qt/",
    "Shiboken/PySide6 bindings": "https://code.qt.io/cgit/pyside/pyside-setup.git/",
    "Gmsh": "https://gmsh.info/src/",
    "VTK": "https://vtk.org/download/",
    "GCC/OpenMP": "https://gcc.gnu.org/releases.html",
    "MinGW-w64 and winpthreads": "https://sourceforge.net/projects/mingw-w64/files/",
    "MSYS2 package recipes": "https://github.com/msys2/MINGW-packages",
    "AppImage type-2 runtime": "https://github.com/AppImage/type2-runtime/tree/20251108",
    "NSIS": "https://nsis.sourceforge.io/Download",
}


def digest(path, algorithm):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def system_packages(bundle, evidence):
    """Map collected Linux inputs back to their dpkg packages and notices."""
    if not sys.platform.startswith("linux"):
        return {}
    import ast

    toc = bundle.parents[1] / "build/elmerstudio/COLLECT-00.toc"
    records = ast.literal_eval(toc.read_text())
    paths = [item[1] for item in records[0] if isinstance(item, tuple) and len(item) == 3
             and item[1].startswith(("/usr/lib", "/lib"))]
    packages = {}
    if not paths:
        return packages
    query = subprocess.run(["dpkg-query", "-S", *sorted(set(paths))], capture_output=True, text=True)
    names = {line.split(": ", 1)[0] for line in query.stdout.splitlines() if ": " in line}
    for name in sorted(names):
        info = subprocess.run(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${source:Package}\t${source:Version}", name],
                              text=True, capture_output=True)
        if info.returncode:
            continue
        package, version, source, source_version = info.stdout.split("\t")
        packages[name] = {"version": version, "source": source, "source_version": source_version,
                          "source_index": f"https://launchpad.net/ubuntu/+source/{source}"}
        notice = Path("/usr/share/doc") / package / "copyright"
        if notice.is_file():
            target = bundle / "notices" / "ubuntu" / package / "copyright"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notice, target)
    (evidence / "ubuntu-packages.json").write_text(json.dumps(packages, indent=2) + "\n")
    return packages


def files_and_abi(bundle):
    records, glibc = [], {}
    blocked = re.compile(r"(^|/)(elfersolver(_mpi)?|elmergrid|foamrun|simplefoam)(\.exe)?$"
                         r"|(^|/)solvers/|(^|/)tracepro[^/]*\.(db|sqlite3?)$|\.esm$", re.I)
    for path in sorted(bundle.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(bundle).as_posix()
        if blocked.search(name):
            raise RuntimeError(f"Forbidden content in application payload: {name}")
        with path.open("rb") as stream:
            elf = stream.read(4) == b"\x7fELF"
        if elf:
            proc = subprocess.run(["readelf", "--version-info", str(path)], capture_output=True, text=True, check=True)
            needs = proc.stdout.split("Version needs section", 1)[-1] if "Version needs section" in proc.stdout else ""
            for version in re.findall(r"Name: GLIBC_([0-9.]+)", needs):
                glibc.setdefault(version, []).append(name)
        records.append({"path": name, "bytes": path.stat().st_size, "sha256": digest(path, "sha256"),
                        "sha1": digest(path, "sha1"), "symlink": str(path.readlink()) if path.is_symlink() else None})
    floor = max(glibc, key=lambda v: tuple(map(int, v.split("."))), default=None)
    return records, {"maximum_required": floor, "consumers": sorted(set(glibc.get(floor, [])))}


def build_inventory(bundle, evidence, commit, compiler):
    packages = []
    for dist in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].casefold()):
        m = dist.metadata
        license_name = m.get("License-Expression") or m.get("License")
        if not license_name or len(license_name) > 100 or "\n" in license_name:
            license_name = ", ".join(c.split(" :: ")[-1] for c in m.get_all("Classifier", [])
                                     if c.startswith("License ::")) or "NOASSERTION"
        packages.append({"name": m["Name"], "version": dist.version, "license_claim": license_name,
                         "project_urls": m.get_all("Project-URL", []),
                         "source_index": f"https://pypi.org/project/{m['Name']}/{dist.version}/#files",
                         "metadata_bundled": any((bundle / "_internal").glob(
                             f"{m['Name'].lower().replace('-', '_')}-{dist.version}.dist-info"))})
    apt = system_packages(bundle, evidence)
    files, glibc = files_and_abi(bundle)
    sbom = {"spdxVersion": "SPDX-2.3", "dataLicense": "CC0-1.0", "SPDXID": "SPDXRef-DOCUMENT",
            "name": "Alpha-Numerical Studio frozen payload",
            "documentNamespace": f"https://github.com/kertser/Alpha-Numerical-Studio/sbom/{commit}/{platform.system()}/{files[0]['sha256']}",
            "creationInfo": {"created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "creators": ["Tool: Alpha-Numerical-Studio-packaging"]},
            "packages": [{"name": "Alpha-Numerical Studio frozen payload", "SPDXID": "SPDXRef-Payload",
                          "downloadLocation": "NOASSERTION", "filesAnalyzed": True,
                          "packageVerificationCode": {"packageVerificationCodeValue":
                              hashlib.sha1("".join(sorted(f["sha1"] for f in files)).encode()).hexdigest()},
                          "licenseConcluded": "NOASSERTION", "licenseDeclared": "NOASSERTION",
                          "copyrightText": "NOASSERTION"}],
            "files": [
                {"fileName": "./" + f["path"], "SPDXID": f"SPDXRef-File-{i}",
                 "checksums": [{"algorithm": "SHA1", "checksumValue": f["sha1"]},
                               {"algorithm": "SHA256", "checksumValue": f["sha256"]}],
                 "licenseConcluded": "NOASSERTION", "licenseInfoInFiles": [],
                 "copyrightText": "NOASSERTION"} for i, f in enumerate(files)
            ],
            "relationships": [
                {"spdxElementId": "SPDXRef-DOCUMENT", "relationshipType": "DESCRIBES", "relatedSpdxElement": "SPDXRef-Payload"},
                *({"spdxElementId": "SPDXRef-Payload", "relationshipType": "CONTAINS", "relatedSpdxElement": f"SPDXRef-File-{i}"}
                  for i in range(len(files))),
            ]}
    (evidence / "sbom.spdx.json").write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")
    (evidence / "payload.json").write_text(json.dumps(files, indent=2) + "\n", encoding="utf-8")
    notices = [
        "# Third-party inventory · review candidate",
        "",
        "License claims below come from the pinned Python distribution metadata. Presence of build-environment",
        "metadata alone does not establish redistribution of a component. Match the payload SBOM and native inputs",
        "against exact source and notices before making a release. NOASSERTION marks a pending file-level determination.",
        "",
        "| Package | Version | Declared license or classifier |",
        "| --- | --- | --- |",
    ]
    notices.extend(f"| [{p['name']}]({p['source_index']}) | {p['version']} | {p['license_claim'].replace('|', ' / ')} |"
                   for p in packages)
    notices.extend(["", "## Native and application sources", "",
                    f"- Application source: https://github.com/kertser/Alpha-Numerical-Studio/tree/{commit}",
                    "- Inherited attribution and scientific data scope are in the packaged NOTICE.md and LICENSE."])
    notices.extend(f"- [{name}]({url})" for name, url in SOURCES.items())
    (evidence / "THIRD-PARTY.md").write_text("\n".join(notices) + "\n", encoding="utf-8")
    return {"commit": commit, "platform": platform.platform(), "python": sys.version, "compiler": compiler,
            "glibc": glibc, "python_distributions": packages, "ubuntu_packages": apt, "payload_files": len(files),
            "optical_kernel": [f for f in files if Path(f["path"]).name in ("transport.so", "transport.dll")]}
