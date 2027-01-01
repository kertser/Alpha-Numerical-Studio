"""Health and reproducibility probes for the existing execution adapters."""
from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from . import elmer, solvers

MPI_NAMES = ("mpiexec.exe", "mpirun.exe") if os.name == "nt" else ("mpiexec", "mpirun")
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def mpi_executable(path):
    if not path:
        return None
    path = Path(path).expanduser().absolute()
    choices = (path / name for name in MPI_NAMES) if path.is_dir() else (path,)
    return next((str(p) for p in choices if p.name.lower() in MPI_NAMES
                 and p.is_file() and os.access(p, os.X_OK)), None)


def mpi_installations():
    directories = os.get_exec_path() + [os.environ.get("MSMPI_BIN")] + elmer.MPI_DIRS.get(platform.system(), [])
    seen = set()
    for directory in directories:
        path = mpi_executable(directory)
        if path:
            key = os.path.normcase(os.path.realpath(path))
            if key not in seen:
                seen.add(key)
                yield path


def _run(command, env, timeout=12):
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                errors="replace", timeout=timeout, creationflags=_NOWIN)
        return result.returncode, result.stdout + result.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)


def mpi_family(text):
    if re.search(r"(?i)open[ -]?mpi|openrte|open mpi", text):
        return "Open MPI"
    if re.search(r"(?i)microsoft (?:mpi|hpc)|ms-mpi", text):
        return "MS-MPI"
    if re.search(r"(?i)intel.*mpi", text):
        return "Intel MPI"
    if re.search(r"(?i)mpich|hydra", text):
        return "MPICH"
    return None


def mpi_health(path, env=None):
    if not path:
        return {"status": "unavailable", "error": "No MPI launcher is selected or discoverable."}
    # The MPI launcher version probe does not start any ranks.
    options = ("-help", "--version") if os.name == "nt" else ("--version",)
    for option in options:
        code, output = _run([path, option], env if env is not None else elmer._host_environ())
        family = mpi_family(output)
        if family or code == 0:
            lines = [line.strip() for line in output.splitlines() if line.strip()]
            version = next((line for line in lines if mpi_family(line) == family and re.search(r"\d", line)),
                           lines[0] if lines else "")
            return {"status": "ok" if family else "unverified", "family": family,
                    "launcher": Path(path).name, "version": version[:200] or None}
    return {"status": "failed", "error": output.strip()[:500] or "The MPI launcher version probe failed."}


def expected_elmer_mpi(executable, env=None):
    """Inspect Linux ELF dependencies without running the solver or the ELF loader."""
    if not sys.platform.startswith("linux"):
        return None
    env = elmer._host_environ() if env is None else env
    readelf = shutil.which("readelf", path=env.get("PATH", os.defpath))
    if not readelf:
        return None
    code, output = _run([readelf, "-d", executable], env)
    if code:
        return None
    if re.search(r"\[lib(?:mpi\.so\.40|open-rte\.so[^\]]*)\]", output):
        return "Open MPI"
    if re.search(r"\[libmpich\.so[^\]]*\]", output):
        return "MPICH"
    return None


def elmer_mpi_problem(inst):
    env = inst.env()
    expected = expected_elmer_mpi(inst.solver_mpi, env) if inst.solver_mpi else None
    if expected and inst.mpiexec:
        actual = mpi_health(inst.mpiexec, env)
        if actual["status"] == "failed":
            return actual["error"]
        if actual.get("family") and expected != actual["family"]:
            return f"This Elmer requires {expected}, but the configured launcher is {actual['family']}. Select a compatible MPI profile."
    return None


def foam_health(inst, *, solver_module=None):
    if inst is None:
        return {"status": "unavailable", "error": "No OpenFOAM installation was located."}
    # Source only the chosen installation and inspect the tools it exposes.
    script = inst.source_command() + """; printf 'ANS_VERSION=%s\\n' "$WM_PROJECT_VERSION";
for app in blockMesh foamRun simpleFoam icoFoam laplacianFoam decomposePar reconstructPar; do
    command -v "$app" >/dev/null && printf 'ANS_TOOL=%s\\n' "$app"
done
printf 'ANS_MPI=%s\\n' "$WM_MPLIB"
if command -v mpirun >/dev/null; then
    printf 'ANS_MPI_VERSION=%s\\n' "$(mpirun --version 2>/dev/null | head -n 1)"
fi
"""
    if module := solver_module or inst.workbench_module:
        script += f"""
printf 'ANS_ROOT=%s\\n' "$WM_PROJECT_DIR"
printf 'ANS_MESH=%s\\n' "$(command -v blockMesh)"
printf 'ANS_SOLVER=%s\\n' "$(command -v foamRun)"
printf 'ANS_MODULE=%s\\n' "$FOAM_LIBBIN/{module}"
printf 'ANS_DECOMPOSE=%s\\n' "$(command -v decomposePar)"
printf 'ANS_RECONSTRUCT=%s\\n' "$(command -v reconstructPar)"
printf 'ANS_MPI_LAUNCHER=%s\\n' "$(command -v mpirun)"
printf 'ANS_CHECK_MESH=%s\\n' "$(command -v checkMesh)"
printf 'ANS_POST_PROCESS=%s\\n' "$(command -v foamPostProcess)"
blockMesh -help >/dev/null && foamRun -help >/dev/null &&
    test -f "$FOAM_LIBBIN/{module}" || exit 95
dependencies=$(ldd "$FOAM_LIBBIN/{module}") || exit 95
if [[ "$dependencies" == *'not found'* ]]; then
    printf '%s\\n' "$dependencies"
    exit 95
fi
"""
    code, output = _run(inst.shell_argv(script), inst.env())
    values = {}
    for line in output.splitlines():
        if line.startswith("ANS_") and "=" in line:
            key, value = line.split("=", 1)
            values.setdefault(key, []).append(value.strip()[:240])
    tools = values.get("ANS_TOOL", [])
    version = (values.get("ANS_VERSION") or [inst.version])[0] or inst.version
    health = {"status": "ok", "version": version, "tools": tools, "mpi_abi": (values.get("ANS_MPI") or [None])[0],
              "mpi_version": (values.get("ANS_MPI_VERSION") or [None])[0]}
    if code != 0 or "blockMesh" not in tools or not set(tools).intersection({"foamRun", "simpleFoam", "icoFoam", "laplacianFoam"}):
        health.update(status="failed", error="OpenFOAM's environment did not expose blockMesh and a supported solver. "
                      "Check that the selected project's etc/bashrc can be sourced and the binaries are installed.")
    if module:
        paths = {k: Path((values.get("ANS_" + k.upper()) or [""])[0]).resolve()
                 for k in ("root", "mesh", "solver", "module")}
        root = Path(inst.root).resolve()
        if (health["status"] != "ok" or version != inst.version or paths["root"] != root
                or any(not path.is_file() or not path.is_relative_to(root)
                       for k, path in paths.items() if k != "root")):
            missing = [line.strip() for line in output.splitlines() if "not found" in line][:5]
            health.update(status="failed", error=f"Foundation {inst.version} requires blockMesh, foamRun and "
                          f"{module} with working shared libraries in the selected installation."
                          + (" " + "; ".join(missing) if missing else ""))
        else:
            health["executables"] = {k: str(paths[k]) for k in ("mesh", "solver", "module")}
            for key in ("check_mesh", "post_process"):
                tool = Path((values.get("ANS_" + key.upper()) or [""])[0]).resolve()
                if tool.is_file() and tool.is_relative_to(root):
                    health[key] = str(tool)
            if health["mpi_version"]:
                mpi_bin = Path((values.get("ANS_MPI_LAUNCHER") or [""])[0]).resolve()
                utilities = {key: Path((values.get("ANS_" + key.upper()) or [""])[0]).resolve()
                             for key in ("decompose", "reconstruct")}
                if mpi_bin.is_file() and all(p.is_file() and p.is_relative_to(root) for p in utilities.values()):
                    health["parallel"] = {"mpi": str(mpi_bin), **{k: str(p) for k, p in utilities.items()}}
    return health


def environment(kind, *, version=None, executable=None, ownership=None, **extra):
    """Persist a minimal allowlist, never a process environment or a user-specific path."""
    from .. import __version__

    return {"schema": 1, "application_version": __version__, "solver": kind, "version": version or None,
            "executable": Path(executable).name if executable else None, "ownership": ownership,
            "host": {"platform": platform.system(), "architecture": platform.machine(),
                     "glibc": solvers.glibc_version() or None}, **extra}


def elmer_environment(inst, nproc):
    actual = replace(inst, solver=inst.solver_mpi) if nproc > 1 and inst.solver_mpi else inst
    version = elmer.elmer_version(actual)
    return environment("elmer", version=version, executable=actual.solver,
                       ownership="application-managed" if inst.source == "own" else "host-managed",
                       processes=nproc, openmp_threads=inst.env().get("OMP_NUM_THREADS"),
                       mpi=mpi_health(inst.mpiexec, inst.env()) if nproc > 1 else None,
                       archive_sha256=inst.distribution_digest, distribution_version=inst.distribution_version)


def optical_environment():
    from . import optical_native

    path = optical_native.library_path()
    try:
        digest = solvers.sha256_of(path)
    except OSError:
        digest = None
    return environment("optical", version=digest, executable=path,
                       ownership="bundled-native" if getattr(sys, "frozen", False) else "application-managed",
                       native_library_sha256=digest, pointer_bits=ctypes.sizeof(ctypes.c_void_p) * 8)
