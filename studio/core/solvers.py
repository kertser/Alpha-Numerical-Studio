"""Approved solver distributions and explicit installation.

Public compatibility entry points are retained for the desktop and historical scripts.
Solver Manager supplies explicit archive/version selection and shares this installer.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .solver_storage import (CHUNK, FileLock, SolverError, atomic_json, check_cancel, extract, relative_parts)

MARKER = ".installed.json"
TRANSACTION = ".solver-transaction.json"
MANIFEST = Path(__file__).with_name("solver_distributions.json")
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}")


def load_manifest(path):
    """Read a versioned distribution manifest. External manifests are for offline use."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["schema"] != 1 or not isinstance(data["distributions"], list):
            raise ValueError("expected solver distribution schema 1")
        seen = set()
        for entry in data["distributions"]:
            key = tuple(entry[k] for k in ("name", "version", "build"))
            if not all(isinstance(item, str) and IDENTIFIER.fullmatch(item) for item in key) or key in seen:
                raise ValueError("invalid or duplicate solver distribution identifier")
            seen.add(key)
            for field in ("title", "provenance", "license", "source", "build_source", "url"):
                if not isinstance(entry[field], str) or not entry[field]:
                    raise ValueError(f"missing {field}")
            for field in ("source", "build_source", "url"):
                url = urllib.parse.urlsplit(entry[field])
                if url.scheme != "https" or not url.hostname or url.username is not None:
                    raise ValueError(f"{field} must be an HTTPS URL without credentials")
            if (not isinstance(entry["check"], list) or not entry["check"]
                    or not all(relative_parts(name) for name in entry["check"])):
                raise ValueError("expected executable paths are required")
            if not entry["platforms"]:
                raise ValueError("platform builds are required")
            for name, spec in entry["platforms"].items():
                if not IDENTIFIER.fullmatch(name) or relative_parts(spec["file"]) != (spec["file"],):
                    raise ValueError("invalid platform or archive filename")
                if not spec["file"].endswith((".zip", ".tar.gz", ".tar.xz", ".tar.bz2", ".tar")):
                    raise ValueError("unsupported archive format")
                if (type(spec["size"]) is not int or type(spec["unpacked_limit"]) is not int
                        or not 0 < spec["size"] <= spec["unpacked_limit"] <= 16 * 2**30
                        or not re.fullmatch("[0-9a-fA-F]{64}", spec["sha256"])):
                    raise ValueError("invalid archive sizes or SHA-256 digest")
                for field in ("architecture", "abi", "mpi"):
                    if not isinstance(spec[field], str) or not spec[field]:
                        raise ValueError(f"missing {field}")
        return data["distributions"]
    except (KeyError, TypeError, ValueError, OSError, AttributeError, SolverError) as exc:
        raise SolverError(f"Invalid solver manifest {path}: {exc}") from exc


DISTRIBUTIONS = load_manifest(MANIFEST)
PACKAGES = {}
for item in DISTRIBUTIONS:
    PACKAGES.setdefault(item["name"], item)


# --------------------------------------------------------------------------- platform and folders
def platform_key() -> str:
    """The platform key of this machine, the same names as the release files: windows-x64, linux-x86_64, ..."""
    machine = platform.machine().lower()
    if sys.platform == "win32":
        machine = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE")
                   or machine).lower()
        return "windows-" + {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(machine, machine)
    if sys.platform == "darwin":
        return "macos-" + {"x86_64": "x64", "aarch64": "arm64"}.get(machine, machine)
    if sys.platform.startswith("linux"):
        return "linux-" + {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    return f"{sys.platform}-{machine}"


def data_dir() -> str:
    from .. import APP_ID

    override = os.environ.get("ALPHA_NUMERICAL_DATA") or os.environ.get("ELMERSTUDIO_DATA")
    if override:
        return override
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_ID)


def bundle_dirs() -> list[str]:
    """Folders that may hold archives shipped with the application (the frozen data folder first)."""
    out = []
    override = os.environ.get("ALPHA_NUMERICAL_BUNDLE") or os.environ.get("ELMERSTUDIO_BUNDLE")
    if override:
        out.append(override)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        out.append(os.path.join(meipass, "solvers"))
    if getattr(sys, "frozen", False):
        out.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "solvers"))
    return out


@dataclass
class Pin:
    name: str
    version: str
    build: str
    plat: str
    file: str
    url: str
    size: int
    sha256: str
    check: list
    min_glibc: str = ""
    title: str = ""
    architecture: str = ""
    abi: str = ""
    mpi: str = ""
    license: str = ""
    source: str = ""
    build_source: str = ""
    provenance: str = ""
    unpacked_limit: int = 1024**3

    @property
    def label(self) -> str:
        return f"{self.title or self.name} {self.version}"

    def home(self, data=None) -> str:
        return os.path.join(data if data is not None else data_dir(), "solvers", self.name,
                            f"{self.version}-{self.build}-{self.plat}")


def pin(name: str, plat: str | None = None, *, version=None, build=None, manifest=None) -> Pin:
    if manifest is not None:
        candidates = [entry for entry in load_manifest(manifest) if entry["name"] == name]
    elif version is not None or build is not None:
        candidates = [entry for entry in DISTRIBUTIONS if entry["name"] == name]
    else:
        candidates = [PACKAGES[name]] if name in PACKAGES else []
    candidates = [entry for entry in candidates if (version is None or entry["version"] == version)
                  and (build is None or entry["build"] == build)]
    if not candidates:
        raise SolverError(f"No solver distribution matches {name!r} {version or ''} {build or ''}".rstrip())
    if len(candidates) > 1:
        raise SolverError("More than one solver distribution matches. Choose its version and build explicitly.")
    pkg = candidates[0]
    plat = plat or platform_key()
    p = pkg["platforms"].get(plat)
    if p is None:
        raise SolverError(f"{pkg['title']} {pkg['version']} has no build for {plat}")
    return Pin(name, pkg["version"], pkg.get("build", ""), plat, p["file"], pkg["url"] + p["file"], int(p["size"]),
               p["sha256"].lower(), list(pkg.get("check", [])), p.get("min_glibc", ""), pkg["title"],
               p.get("architecture", ""), p.get("abi", ""), p.get("mpi", ""), pkg.get("license", ""),
               pkg.get("source", ""), pkg.get("build_source", ""), pkg.get("provenance", ""),
               p.get("unpacked_limit", 1024**3))


# --------------------------------------------------------------------------- checks
def glibc_version() -> str:
    try:
        name = os.confstr("CS_GNU_LIBC_VERSION") or ""       # "glibc 2.35"
    except (AttributeError, ValueError, OSError):
        return ""
    m = re.search(r"(\d+\.\d+)", name)
    return m.group(1) if m else ""


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def offline() -> bool:
    """ALPHA_NUMERICAL_OFFLINE=1: never download a solver (locked-down machines; the test suite)."""
    return application_only() or network_disabled()


def network_disabled() -> bool:
    return os.environ.get("ALPHA_NUMERICAL_OFFLINE", os.environ.get("ELMERSTUDIO_OFFLINE", "")).strip().lower() not in ("", "0", "false", "no")


def application_only() -> bool:
    return getattr(sys, "frozen", False) and os.environ.get("ALPHA_NUMERICAL_APP_ONLY") == "1"


def obtainable(p: Pin) -> str | None:
    """Why the pinned package can be neither used nor installed here (None: it is installed or can be)."""
    why = unsupported(p)
    if why:
        return why
    if offline() and not installed(p) and not bundled_archive(p):
        if application_only():
            return f"This application package uses an existing {p.label} installation"
        return f"{p.label} is not installed and downloads are off (ALPHA_NUMERICAL_OFFLINE)"
    return None


def unsupported(p: Pin) -> str | None:
    """Why the pinned build cannot run on this machine (None: it can)."""
    host = platform_key()
    if p.plat != host:
        return f"{p.label} targets {p.plat}, but this host is {host}"
    expected = host.split("-", 1)[1] if "-" in host else ""
    expected = {"x64": "x86_64", "arm64": "aarch64"}.get(expected, expected)
    emulated = host == "windows-arm64" and p.architecture == "x86_64"
    if p.architecture and p.architecture != expected and not emulated:
        return f"{p.label} declares {p.architecture}, which does not match the host architecture {expected}"
    host_abi = "glibc" if sys.platform.startswith("linux") else "Windows" if sys.platform == "win32" else "macOS"
    if p.abi and p.abi != host_abi:
        return f"{p.label} declares ABI {p.abi}, but this host requires {host_abi}"
    if p.abi == "glibc" and not glibc_version():
        return f"{p.label} requires glibc; this Linux libc could not be identified"
    if p.min_glibc and sys.platform.startswith("linux"):
        have = glibc_version()
        if not have:
            return f"{p.label} requires glibc {p.min_glibc}; this Linux libc could not be identified"
        if _ver(have) < _ver(p.min_glibc):
            return f"{p.label} for Linux needs glibc {p.min_glibc} or newer; this system has glibc {have}"
    return None


def sha256_of(path, cancel=lambda: False) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            check_cancel(cancel)
            h.update(chunk)
    return h.hexdigest()


def installed_record(home, name):
    """Read legacy and current markers without accepting redirection outside the registered slot."""
    home = Path(home)
    try:
        marker = home / MARKER
        if home.is_symlink() or home.resolve() != home.parent.resolve() / home.name or marker.is_symlink():
            return None
        record = json.loads(marker.read_text(encoding="utf-8"))
        if record["package"] != name or record.get("schema", 1) != 1:
            return None
        if not re.fullmatch("[0-9a-f]{64}", record["sha256"]):
            return None
        if not all(IDENTIFIER.fullmatch(record[k]) for k in ("version", "build", "platform")):
            return None
        if home.name != "-".join(record[k] for k in ("version", "build", "platform")):
            return None
        root = home.joinpath(*relative_parts(record.get("root", "")))
        if root.resolve() != home.resolve().joinpath(*relative_parts(record.get("root", ""))) or not root.is_dir():
            return None
        return root, record
    except (OSError, ValueError, KeyError, TypeError, SolverError, RuntimeError):
        return None


def installed(p: Pin, data=None) -> str | None:
    record = installed_record(p.home(data), p.name)
    if record is None or record[1]["sha256"] != p.sha256:
        return None
    root = record[0]
    if any((root / c).is_file() and (root / c).resolve().is_relative_to(root.resolve()) for c in p.check):
        return str(root)
    return None


# --------------------------------------------------------------------------- obtaining the archive
def bundled_archive(p: Pin) -> str | None:
    if application_only():
        return None
    for d in bundle_dirs():
        f = os.path.join(d, p.file)
        if os.path.isfile(f) and os.path.getsize(f) == p.size:
            return f
    return None


def download(p: Pin, dest, progress=None, *, cancel=lambda: False, explicit=False):
    """Download the pinned archive to dest. Frozen packages require an explicit Manager action."""
    if network_disabled() or (application_only() and not explicit):
        raise SolverError("This application package does not download solvers." if application_only() and not explicit
                          else "Solver downloads are disabled (ALPHA_NUMERICAL_OFFLINE).")
    dest = Path(dest)
    req = urllib.request.Request(p.url, headers={"User-Agent": "AlphaNumericalStudio"})
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".solver-download-", delete=False) as f:
            temp = Path(f.name)
            try:
                with urllib.request.urlopen(req, timeout=30) as remote:
                    if urllib.parse.urlsplit(getattr(remote, "geturl", lambda: p.url)()).scheme != "https":
                        raise SolverError("The approved solver download redirected outside HTTPS.")
                    _copy_archive(remote, f, p, cancel, progress, "download")
                f.flush()
                os.fsync(f.fileno())
                f.close()
                os.replace(temp, dest)
            finally:
                f.close()
                temp.unlink(missing_ok=True)
    except OSError as exc:
        raise SolverError(f"Could not download {p.label} from {p.url}: {exc}") from exc


def _copy_archive(source, target, p, cancel, progress, origin):
    digest = hashlib.sha256()
    total = 0
    while True:
        check_cancel(cancel)
        chunk = source.read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > p.size:
            raise SolverError(f"{p.file} is larger than the pinned {p.size} bytes")
        digest.update(chunk)
        target.write(chunk)
        if progress:
            progress(total, p.size)
    if total != p.size or digest.hexdigest() != p.sha256:
        raise SolverError(f"The {origin} does not match the pin for {p.file} "
                          f"({total} bytes, SHA-256 {digest.hexdigest()}); use the approved archive.")


def _recover_slot(home, p):
    removed = []
    for directory in home.parent.glob(f".{home.name}.stage-*"):
        try:
            if directory.is_symlink():
                continue
            transaction = json.loads((directory / TRANSACTION).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if transaction == {"schema": 1, "slot": home.name, "package": p.name}:
            shutil.rmtree(directory)
            removed.append(directory.name)
    return removed


def recover(p: Pin, *, data=None, cancel=lambda: False):
    """Clear only owned staging folders for a single slot, under its installation lock."""
    home = Path(p.home(data))
    if not home.parent.is_dir():
        return []
    if home.parent.is_symlink() or home.parent.parent.is_symlink():
        raise SolverError(f"Refusing recovery through a redirected store: {home.parent}")
    with FileLock(home.with_name(home.name + ".lock"), cancel=cancel):
        return _recover_slot(home, p)


def install(name: str, progress=None, allow_download=True, plat: str | None = None, *,
            selected: Pin | None = None, archive=None, data=None, cancel=lambda: False, explicit=False) -> str:
    """Install an approved or explicitly supplied offline distribution into its immutable version slot."""
    p = selected or pin(name, plat)
    if name != p.name or (selected is not None and p.plat != platform_key()):
        raise SolverError(f"This solver requires {p.plat}; the host is {platform_key()}.")
    for component in (p.name, p.version, p.build, p.plat):
        if not IDENTIFIER.fullmatch(component) or len(relative_parts(component)) != 1:
            raise SolverError("Invalid solver installation slot.")
    why = unsupported(p)
    if why:
        raise SolverError(why)
    check_cancel(cancel)
    root = installed(p, data)
    if root:
        return root
    if explicit and allow_download and archive is None and p != pin(name, version=p.version, build=p.build):
        raise SolverError("Only built-in approved manifests may authorize an online installation.")
    online = allow_download and not network_disabled() and (explicit or not application_only())
    source = archive if archive is not None else bundled_archive(p)
    if source is None and not online:
        raise SolverError(f"{p.label} is not installed and this build carries no copy of it. "
                          "Choose a verified offline archive or explicitly request an approved download.")
    home = Path(p.home(data))
    try:
        home.parent.mkdir(parents=True, exist_ok=True)
        if home.parent.is_symlink() or home.parent.parent.is_symlink():
            raise SolverError(f"Refusing to install through a redirected store: {home.parent}")
        with FileLock(home.with_name(home.name + ".lock"), cancel=cancel):
            _recover_slot(home, p)
            if root := installed(p, data):
                return root
            if os.path.lexists(home):
                raise SolverError(f"The version slot {home} contains existing data. Preserve it and select a different build.")
            with tempfile.TemporaryDirectory(prefix=f".{home.name}.stage-", dir=home.parent) as folder:
                stage = Path(folder)
                atomic_json(stage / TRANSACTION, {"schema": 1, "slot": home.name, "package": p.name})
                verified = stage / p.file
                origin = "offline" if archive is not None else "bundled" if source else "download"
                if source is None:
                    download(p, verified, progress, cancel=cancel, explicit=explicit)
                else:
                    if Path(source).stat().st_size != p.size:
                        raise SolverError(f"{p.file}: the archive size does not match the pinned {p.size} bytes")
                    with Path(source).open("rb") as inp, verified.open("xb") as out:
                        _copy_archive(inp, out, p, cancel, progress, origin)
                unpack = stage / "unpack"
                unpack.mkdir()
                extract(verified, unpack, p.unpacked_limit, cancel)
                children = [item for item in unpack.iterdir() if not item.name.startswith(".")]
                top = children[0].name if len(children) == 1 and children[0].is_dir() else ""
                if not any((unpack / top / c).is_file() for c in p.check):
                    raise SolverError(f"{p.file} unpacked without {' or '.join(p.check)}")
                if (unpack / MARKER).exists():
                    raise SolverError("Solver archives must not supply the application's installation marker.")
                atomic_json(unpack / MARKER, {"schema": 1, "package": p.name, "version": p.version, "build": p.build,
                            "platform": p.plat, "file": p.file, "url": p.url, "sha256": p.sha256, "root": top,
                            "source": origin, "installed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "architecture": p.architecture, "abi": p.abi, "min_glibc": p.min_glibc,
                            "mpi": p.mpi, "license": p.license,
                            "source_reference": p.source, "provenance": p.provenance})
                check_cancel(cancel)
                os.rename(unpack, home)
    except OSError as exc:
        raise SolverError(f"Could not install {p.label} in {home}: {exc}") from exc
    return str(home / top)


def ensure(name: str, progress=None, allow_download=False) -> tuple[str | None, str | None]:
    """(root folder, None) when the package is or can be made available, else (None, reason).  Without
    allow_download only an installed copy or the copy bundled with the application are used."""
    try:
        return install(name, progress=progress, allow_download=allow_download), None
    except SolverError as e:
        return None, str(e)
    except OSError as e:
        return None, f"could not install {name}: {e}"


def status(name: str) -> dict:
    p = pin(name)
    return {"package": name, "version": p.version, "build": p.build, "platform": p.plat, "file": p.file,
            "url": p.url, "sha256": p.sha256, "installed": installed(p), "bundled": bundled_archive(p),
            "unsupported": unsupported(p), "home": p.home()}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio.core.solvers", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list")
    i = sub.add_parser("install")
    i.add_argument("package")
    i.add_argument("--platform")
    f = sub.add_parser("fetch", help="download a pinned archive into a folder (for bundling into a build)")
    f.add_argument("package")
    f.add_argument("dest")
    f.add_argument("--platform")
    pa = sub.add_parser("path")
    pa.add_argument("package")
    a = ap.parse_args(argv)
    if a.cmd in (None, "list"):
        print(json.dumps([status(n) for n in PACKAGES], indent=1))
    elif a.cmd == "install":
        def prog(done, total):
            print(f"\r{done / 2**20:7.1f} / {total / 2**20:.1f} MiB", end="", file=sys.stderr, flush=True)
        print(install(a.package, progress=prog, plat=a.platform))
    elif a.cmd == "fetch":
        p = pin(a.package, a.platform)
        os.makedirs(a.dest, exist_ok=True)
        dest = os.path.join(a.dest, p.file)
        if not (os.path.isfile(dest) and os.path.getsize(dest) == p.size and sha256_of(dest) == p.sha256):
            download(p, dest)
        print(dest)
    elif a.cmd == "path":
        r = installed(pin(a.package))
        print(r or "")
        return 0 if r else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
