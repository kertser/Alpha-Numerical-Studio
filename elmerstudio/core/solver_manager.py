"""GUI-independent solver inventory, selection, profiles and explicit installation."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from . import elmer, solvers
from .backends.openfoam.install import discover_openfoam, find_openfoam
from .solver_runtime import elmer_mpi_problem, foam_health, mpi_executable, mpi_health, mpi_installations
from .solver_storage import FileLock, SolverError, atomic_json

PROFILE_KINDS = ("elmer", "openfoam", "mpi")
KINDS = (*PROFILE_KINDS, "optical")
INSTALL_GUIDES = {
    "elmer": "https://github.com/AltElmer/elmer-portable/releases",
    "openfoam": "https://openfoam.org/download/",
    "mpi": "https://www.open-mpi.org/software/",
}


@dataclass(frozen=True)
class Profile:
    solver: str
    path: str
    mpi: str | None = None
    archive_sha256: str | None = None


@dataclass
class Installation:
    solver: str
    ownership: str
    path: str | None = None
    version: str | None = None
    launcher: str | None = None
    capabilities: dict | None = None
    archive_sha256: str | None = None
    diagnostic: str | None = None


class SolverManager:
    """Owns only its user data directory. Discovery never installs or activates anything."""

    def __init__(self, data=None):
        self.data = Path(data if data is not None else solvers.data_dir()).expanduser().absolute()
        self.profile_file = self.data / "solver-profiles.json"

    def _state(self):
        try:
            state = json.loads(self.profile_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"schema": 1, "profiles": {}, "active": {}, "previous": {}}
        except (OSError, ValueError) as exc:
            raise SolverError(f"Cannot read solver profiles at {self.profile_file}: {exc}") from exc
        try:
            if state["schema"] != 1:
                raise ValueError("unsupported schema")
            for name, value in state["profiles"].items():
                if not solvers.IDENTIFIER.fullmatch(name) or name == "auto":
                    raise ValueError(f"invalid profile identifier: {name}")
                item = Profile(**value)
                if (item.solver not in PROFILE_KINDS or not isinstance(item.path, str)
                        or (item.mpi is not None and (item.solver != "elmer" or not isinstance(item.mpi, str)))
                        or (item.archive_sha256 is not None and not isinstance(item.archive_sha256, str))):
                    raise ValueError(f"invalid profile: {name}")
            for slot in ("active", "previous"):
                for kind, name in state[slot].items():
                    if kind not in PROFILE_KINDS or (name is not None and state["profiles"][name]["solver"] != kind):
                        raise ValueError(f"inconsistent {slot} profile for {kind}")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise SolverError(f"Invalid solver profiles at {self.profile_file}: {exc}") from exc
        return state

    def configuration(self):
        """Return a serializable snapshot suitable for a CLI or service."""
        return self._state()

    def _mutate(self, change):
        self.data.mkdir(parents=True, exist_ok=True)
        if self.profile_file.is_symlink():
            raise SolverError("Refusing to modify a redirected solver profile file.")
        with FileLock(self.data / ".solver-profiles.lock", wait=20):
            state = self._state()
            result = change(state)
            atomic_json(self.profile_file, state)
            return result

    def _managed_elmer(self):
        store = self.data / "solvers" / "elmer"
        if store.is_symlink() or store.parent.is_symlink():
            return
        try:
            paths = sorted(store.iterdir(), reverse=True)
        except OSError:
            return
        for path in paths:
            record = solvers.installed_record(path, "elmer")
            if record is None or record[1]["platform"] != solvers.platform_key():
                continue
            root, marker = record
            inst = elmer._probe(str(root))
            if inst and Path(inst.solver).resolve().is_relative_to(root.resolve()):
                inst.source = "own"
                inst.distribution_digest = marker["sha256"]
                inst.distribution_version = marker["version"]
                minimum = marker.get("min_glibc")
                if minimum:
                    actual = solvers.glibc_version()
                    if not actual or solvers._ver(actual) < solvers._ver(minimum):
                        inst.compatibility_issue = f"This distribution requires glibc {minimum}. Choose a compatible Elmer build."
                yield inst, marker

    @staticmethod
    def _key(path):
        return os.path.normcase(os.path.realpath(path))

    def _probe(self, kind, path):
        if kind == "elmer":
            location = Path(path).expanduser().absolute()
            if location.is_file() and location.name.lower() in {"elmersolver", "elmersolver.exe",
                                                                  "elmersolver_mpi", "elmersolver_mpi.exe"}:
                location = location.parent
            inst = elmer.find_elmer(str(location), fallback=False)
            if inst:
                for managed, _ in self._managed_elmer():
                    if self._key(managed.solver) == self._key(inst.solver):
                        return managed
            return inst
        if kind == "openfoam":
            return find_openfoam(path, fallback=False)
        if kind == "mpi":
            return mpi_executable(path)
        raise SolverError(f"{kind!r} does not accept an external solver profile.")

    def _profile(self, state, kind, name):
        profile = state["profiles"].get(name)
        if profile is None or profile["solver"] != kind:
            raise SolverError(f"No {kind} profile named {name!r}.")
        item = Profile(**profile)
        resolved = self._probe(kind, item.path)
        if resolved is None:
            raise SolverError(f"Profile {name!r} is unavailable at {item.path}. Restore the path or select another profile.")
        if item.archive_sha256 and getattr(resolved, "distribution_digest", None) != item.archive_sha256:
            raise SolverError(f"The managed build for profile {name!r} changed or is missing. Select a verified installation.")
        if problem := getattr(resolved, "compatibility_issue", None):
            raise SolverError(problem)
        if item.mpi:
            resolved.mpiexec = mpi_executable(item.mpi)
            if resolved.mpiexec is None:
                raise SolverError(f"Profile {name!r} refers to an unavailable MPI launcher at {item.mpi}.")
        return resolved

    def register(self, name, kind, path, *, mpi=None):
        if not solvers.IDENTIFIER.fullmatch(name) or name == "auto":
            raise SolverError("Use a profile name with letters, digits, dots, underscores or hyphens. 'auto' is reserved.")
        resolved = self._probe(kind, path)
        if resolved is None:
            raise SolverError(f"No {kind} installation was found at {path}. Select its installation folder or executable.")
        if problem := getattr(resolved, "compatibility_issue", None):
            raise SolverError(problem)
        if mpi and kind != "elmer":
            raise SolverError("An MPI override applies to Elmer profiles. OpenFOAM uses its own sourced MPI environment.")
        mpi_path = mpi_executable(mpi)
        if mpi and not mpi_path:
            raise SolverError(f"No MPI launcher found at {mpi}.")
        if kind == "elmer":
            path = str(Path(resolved.home).absolute())
        elif kind == "openfoam":
            path = "wsl:" + resolved.root if resolved.kind == "wsl" else str(Path(resolved.root).absolute())
        else:
            path = resolved
        value = Profile(kind, path, mpi_path, getattr(resolved, "distribution_digest", None))
        def change(state):
            old = state["profiles"].get(name)
            if old is not None and old != asdict(value):
                raise SolverError(f"Profile {name!r} already exists. Choose a new name to preserve its previous target.")
            state["profiles"][name] = asdict(value)
            return value
        return self._mutate(change)

    def activate(self, kind, name=None):
        if kind not in PROFILE_KINDS:
            raise SolverError(f"No profile selection for {kind}.")
        def change(state):
            if name is not None:
                self._profile(state, kind, name)
            current = state["active"].get(kind)
            if current != name:
                state["previous"][kind] = current
                state["active"][kind] = name
            return name
        return self._mutate(change)

    def rollback(self, kind):
        """Switch to the previous binding. Both installations and all profiles are retained."""
        if kind not in PROFILE_KINDS:
            raise SolverError(f"No profile selection for {kind}.")
        def change(state):
            if kind not in state["previous"]:
                raise SolverError(f"No previous {kind} selection to restore.")
            previous = state["previous"][kind]
            if previous is not None:
                self._profile(state, kind, previous)
            state["active"][kind], state["previous"][kind] = previous, state["active"].get(kind)
            return previous
        return self._mutate(change)

    def resolve(self, kind, *, profile=None, path=None, legacy=None):
        """Resolve an adapter from one profile snapshot, without silently replacing a broken binding."""
        if kind not in PROFILE_KINDS:
            raise SolverError(f"{kind!r} is not a selectable external solver.")
        if profile is not None and path is not None:
            raise SolverError("Choose a profile or an explicit path for this run.")
        if path is not None:
            result = self._probe(kind, path)
            if result is None:
                raise SolverError(f"No {kind} installation was found at {path}.")
            if problem := getattr(result, "compatibility_issue", None):
                raise SolverError(problem)
            if kind != "elmer" or not result.solver_mpi:
                return result
        state = self._state()
        selected = None if path is not None else (profile if profile is not None else state["active"].get(kind))
        # An explicit Elmer path bypasses the Elmer profile, but not the separate MPI selection.
        if selected is not None:
            result = self._profile(state, kind, selected)
        elif path is None and kind == "elmer":
            result = self._probe(kind, legacy) if legacy else None
            if result is None and os.environ.get("ELMER_HOME"):
                result = self._probe(kind, os.environ["ELMER_HOME"])
                if result and result.source != "own":
                    result.source = "ELMER_HOME"
            if result is None:
                try:
                    default = solvers.pin("elmer")
                    location = solvers.installed(default, self.data) if not solvers.unsupported(default) else None
                    result = self._probe(kind, location) if location else None
                except SolverError:
                    pass
            if result is None:
                result = elmer.find_elmer(own=False)
        elif path is None and kind == "openfoam":
            result = find_openfoam()
        elif path is None:
            result = next(mpi_installations(), None)
        if kind == "elmer" and result is not None and result.solver_mpi:
            binding = state["profiles"].get(selected) if selected else None
            mpi_profile = state["active"].get("mpi")
            if mpi_profile and not (binding and binding["mpi"]):
                result.mpiexec = self._profile(state, "mpi", mpi_profile)
        if problem := getattr(result, "compatibility_issue", None):
            raise SolverError(problem)
        return result

    def inventory(self):
        rows = []
        seen = set()
        for inst, marker in self._managed_elmer():
            seen.add(self._key(inst.solver))
            rows.append(Installation("elmer", "application-managed", inst.home, marker["version"], inst.solver,
                                     {"mesh_partitioner": bool(inst.grid), "mpi_build": bool(inst.solver_mpi)},
                                     marker["sha256"], inst.compatibility_issue))
        for root in [os.environ.get("ELMER_HOME"), *elmer._candidate_homes()]:
            inst = elmer._probe(root)
            if inst and self._key(inst.solver) not in seen:
                seen.add(self._key(inst.solver))
                rows.append(Installation("elmer", "host-managed", inst.home, None, inst.solver,
                                         {"mesh_partitioner": bool(inst.grid), "mpi_build": bool(inst.solver_mpi)}))
        for inst in discover_openfoam():
            path = "wsl:" + inst.root if inst.kind == "wsl" else inst.root
            rows.append(Installation("openfoam", "host-managed", path, inst.version, inst.bash,
                                     {"execution": inst.kind, "dialect": inst.dialect.family}))
        rows.extend(Installation("mpi", "host-managed", launcher, launcher=launcher) for launcher in mpi_installations())
        from . import optical_native
        optical = optical_native.library_path()
        if optical.is_file():
            rows.append(Installation("optical", "bundled-native" if getattr(sys, "frozen", False)
                                     else "application-managed", str(optical), launcher=str(optical)))
        for kind in KINDS:
            if not any(row.solver == kind for row in rows):
                rows.append(Installation(kind, "unavailable", diagnostic="No compatible candidate was discovered."))
        return rows

    def health(self, kind, *, profile=None, path=None):
        """Explicit health probe of a trusted selection. No compiler, solver download or case run."""
        if kind == "optical":
            from . import optical_native
            try:
                optical_native.prepare(allow_build=False)
            except RuntimeError as exc:
                return {"status": "unavailable", "error": str(exc)}
            return {"status": "ok", "compute": "native", "path": str(optical_native.library_path())}
        inst = self.resolve(kind, profile=profile, path=path)
        if kind == "mpi":
            return mpi_health(inst)
        if kind == "openfoam":
            return foam_health(inst)
        if inst is None:
            return {"status": "unavailable", "error": "No Elmer installation was located."}
        version = elmer.elmer_version(inst)
        capabilities = elmer.capabilities(inst)
        capabilities["mpi_build"] = bool(inst.solver_mpi)
        problem = elmer_mpi_problem(inst) or elmer.parallel_problem(inst, 2)
        return {"status": "ok" if version else "failed", "version": version or None, "capabilities": capabilities,
                "parallel": {"ready": problem is None, "diagnostic": problem,
                             "mpi": mpi_health(inst.mpiexec, inst.env()) if inst.mpiexec else None},
                "error": None if version else "ElmerSolver could not report its version. Check its binary and runtime libraries."}

    def distribution(self, name="elmer", *, version=None, build=None, manifest=None):
        if name != "elmer":
            raise SolverError(f"{name} is host-managed or bundled-native. An application-managed archive is unavailable.")
        return solvers.pin(name, version=version, build=build, manifest=manifest)

    def install(self, name="elmer", *, version=None, build=None, manifest=None, archive=None,
                online=False, cancel=lambda: False, progress=None):
        if bool(archive) == bool(online) or (manifest is not None and not archive):
            raise SolverError("Choose either an approved download or a verified offline archive. A custom manifest is offline only.")
        package = self.distribution(name, version=version, build=build, manifest=manifest)
        return solvers.install(name, selected=package, archive=archive, allow_download=online, data=self.data,
                               explicit=True, cancel=cancel, progress=progress)

    def recover(self, name="elmer", *, version=None, build=None, manifest=None):
        package = self.distribution(name, version=version, build=build, manifest=manifest)
        return solvers.recover(package, data=self.data)
