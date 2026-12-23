"""Verified, explicitly approved updates and per-component activation."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from packaging.specifiers import SpecifierSet
from packaging.version import Version
from tuf.api import exceptions

from .. import APP_NAME, PACKAGE_VERSION
from . import elmer, solvers
from .solver_storage import FileLock, SolverError, atomic_json, extract
from .update_activity import default_update_root, idle_for_activation
from .update_repository import (COMPONENTS, DIGEST, MANIFEST_LIMIT, Repository, UpdateError, cancelled, enroll, named)

MODELS = ("linux-appimage", "python-runtime", "windows-portable", "windows-installed")
STAGING = ".update-stage.json"
READY = ".update-ready.json"
LIBRARY_TYPES = {".json", ".csv", ".tsv", ".parquet", ".txt", ".md", ".xml"}
SOURCE_COMMIT = re.compile(r"[0-9a-f]{40}")
SLOT_LENGTH = 24
REPOSITORY_ERRORS = (OSError, SolverError, exceptions.RepositoryError, exceptions.DownloadError)


def default_model():
    inherited = os.environ.get("ALPHA_NUMERICAL_UPDATE_MODEL")
    if inherited and os.environ.get("ALPHA_NUMERICAL_UPDATE_CHILD"):
        return inherited
    if not getattr(sys, "frozen", False):
        return "python-runtime"
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        installed = Path(local or ".") / "Programs" / APP_NAME
        return "windows-installed" if local and Path(sys.executable).is_relative_to(installed) else "windows-portable"
    return "linux-appimage"


class ActiveUpdateError(UpdateError):
    """The original application is available for recovery."""


@dataclass(frozen=True)
class Plan:
    component: str
    channel: str
    version: str
    model: str
    release_notes: str
    provenance: dict
    target: str
    bytes: int
    sha256: str
    max_unpacked: int
    compatibility: dict
    approval: str


def _release_version(value, channel):
    version = Version(value)
    if version.epoch or version.local is not None:
        raise ValueError("release epochs and local version labels are unsupported")
    if channel == "stable" and version.is_prerelease:
        raise ValueError("stable requires a final version")
    if channel == "preview" and (version.pre is None or version.is_devrelease):
        raise ValueError("preview requires an alpha, beta or release candidate")
    if channel == "development" and not version.is_devrelease:
        raise ValueError("development requires a dev version")
    return version


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _check_compatibility(requirements, app_version):
    machine = platform.machine().lower()
    architecture = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    for field, actual in (("os", platform.system().lower()), ("architecture", architecture)):
        values = requirements[field]
        if actual not in values:
            raise UpdateError(f"The update requires {field} in {values}; this host is {actual}.")
    for field, actual in (("application", app_version), ("python", platform.python_version())):
        wanted = requirements.get(field)
        if wanted and not SpecifierSet(wanted).contains(actual, prereleases=True):
            raise UpdateError(f"The update requires {field} {wanted}; this host reports {actual}.")
    minimum = requirements.get("min_glibc")
    if minimum:
        host = solvers.glibc_version()
        if not host or Version(host) < Version(minimum):
            raise UpdateError(f"The update needs glibc {minimum} or newer; this host reports {host or 'unknown'}.")


def _child_environment():
    env = elmer._host_environ()
    for name in ("APPIMAGE", "APPDIR", "OWD", "PYTHONHOME", "PYTHONPATH"):
        env.pop(name, None)
    return env


class UpdateManager:
    """An operator-owned deployment. Installed application files are never overwritten."""

    def __init__(self, root=None, *, model=None, installed_version=PACKAGE_VERSION):
        self.model = named(model or default_model(), MODELS, "deployment model")
        override = os.environ.get("ALPHA_NUMERICAL_UPDATES")
        if root is not None or override:
            self.root = Path(root if root is not None else override).expanduser().resolve()
            shared = os.environ.get("ALPHA_NUMERICAL_UPDATE_ACTIVITY") if root is None else None
            self.activity = Path(shared) if shared else self.root
        else:
            anchor = Path(os.environ.get("APPIMAGE") or (sys.prefix if self.model == "python-runtime"
                          else sys.executable)).resolve()
            identity = hashlib.sha256(os.path.normcase(str(anchor)).encode()).hexdigest()[:24]
            self.activity = default_update_root()
            self.root = self.activity / "deployments" / f"{self.model}-{identity}"
        self.installed_version = str(Version(installed_version))
        self.state_file = self.root / "deployment.json"

    def trust(self, channel, root, fingerprint):
        try:
            return enroll(self.root, channel, root, fingerprint)
        except REPOSITORY_ERRORS + (ValueError,) as exc:
            raise UpdateError(str(exc)) from exc

    def status(self):
        """Return the per-component pointers and retained anti-downgrade floor."""
        try:
            state = _json(self.state_file)
        except FileNotFoundError:
            return {"schema": 1, "model": self.model, "active": {}, "previous": {}, "highest": {}}
        except (OSError, ValueError) as exc:
            raise UpdateError(f"Cannot read deployment state: {exc}") from exc
        try:
            if state["schema"] != 1 or state["model"] != self.model:
                raise ValueError("deployment schema or model mismatch")
            for key in ("active", "previous"):
                for component, token in state[key].items():
                    named(component, COMPONENTS, "component")
                    if token is not None and not DIGEST.fullmatch(token):
                        raise ValueError("invalid deployment slot")
            for token, digest in state.get("application_records", {}).items():
                if not DIGEST.fullmatch(token) or not DIGEST.fullmatch(digest):
                    raise ValueError("invalid application integrity record")
            for component, version in state["highest"].items():
                named(component, COMPONENTS, "component")
                Version(version)
        except (ValueError, TypeError, AttributeError, KeyError) as exc:
            raise UpdateError(f"Deployment state is invalid: {exc}") from exc
        return state

    def _require_upgrade(self, plan, state):
        highest = state["highest"].get(plan.component)
        if plan.component == "application":
            highest = max((v for v in (highest, self.installed_version) if v), key=Version)
        if highest and Version(plan.version) <= Version(highest):
            raise UpdateError(f"Version {plan.version} is at or below the accepted version {highest}. "
                              "Use local rollback to restore the previous installation.")
        token = state["active"].get("application")
        version = self._ready(token)["version"] if token else self.installed_version
        _check_compatibility(plan.compatibility, version)

    def _plan(self, repo, component, scratch):
        channel = repo.channel
        name = f"channels/{channel}/{component}"
        target = repo.target(f"{name}/release.json")
        release_path = scratch / "release.json"
        repo.download(target, release_path, limit=MANIFEST_LIMIT)
        try:
            release = _json(release_path)
            if release["schema"] != 1 or release["channel"] != channel or release["component"] != component:
                raise ValueError("manifest schema, channel or component does not match the requested release")
            version = str(_release_version(release["version"], channel))
            notes, provenance = release["release_notes"], release["provenance"]
            if not isinstance(notes, str) or len(notes) > 48_000:
                raise ValueError("invalid release notes")
            source = urlsplit(provenance["source"])
            if (source.scheme != "https" or not source.hostname or source.username is not None
                    or not SOURCE_COMMIT.fullmatch(provenance["commit"])):
                raise ValueError("provenance requires HTTPS source and a full Git commit")
            if component == "libraries" and release.get("redistributable") is not True:
                raise ValueError("only explicitly redistributable scientific libraries can be updated")
            model = self.model if component == "application" else "data"
            platforms = {"linux-appimage": "linux", "windows-portable": "windows", "windows-installed": "windows"}
            if model in platforms and platforms[model] != platform.system().lower():
                raise UpdateError(f"The {model} deployment model is unavailable on this host.")
            artifact = release["artifacts"].get(model)
            if artifact is None:
                raise UpdateError(f"This release has no {model} artifact.")
            path = artifact["target"]
            if not path.startswith(name + "/") or path == target.path:
                raise ValueError("artifact belongs to a different release lifecycle")
            digest, size, limit = artifact["sha256"], artifact["bytes"], artifact["max_unpacked"]
            compat = artifact["compatibility"]
            if (not DIGEST.fullmatch(digest) or type(size) is not int or type(limit) is not int
                    or not 0 < size <= limit <= 12 * 2**30 or not isinstance(compat, dict)):
                raise ValueError("invalid artifact digest, limits or compatibility")
            for key in ("os", "architecture"):
                value = compat.get(key)
                if not isinstance(value, list) or not value or not all(isinstance(x, str) for x in value):
                    raise ValueError(f"compatibility requires nonempty {key}")
            binary = repo.target(path)
            if binary.length != size or binary.hashes.get("sha256") != digest:
                raise ValueError("manifest artifact does not match the signed target metadata")
            approval = hashlib.sha256((self.model + ":" + solvers.sha256_of(release_path) + ":" + digest).encode()).hexdigest()
            plan = Plan(component, channel, version, model, notes, provenance, path, size, digest, limit, compat, approval)
            self._require_upgrade(plan, self.status())
            return plan, binary
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise UpdateError(f"Invalid signed release manifest: {exc}") from exc

    def plan(self, channel, component, source, *, cancel=lambda: False):
        named(component, COMPONENTS, "component")
        try:
            with Repository(self.root, channel, source, cancel) as repo, tempfile.TemporaryDirectory() as work:
                return self._plan(repo, component, Path(work))[0]
        except REPOSITORY_ERRORS as exc:
            cancelled(cancel)
            raise UpdateError(str(exc)) from exc

    def _slot(self, token):
        if not isinstance(token, str) or not DIGEST.fullmatch(token):
            raise UpdateError("An exact update approval token is required.")
        # Windows CreateProcess and native DLL loaders can require short paths.
        # The complete token is verified in the slot record before reuse.
        return self.root / "slots" / token[:SLOT_LENGTH]

    def _ready_record(self, token):
        slot = self._slot(token)
        try:
            if slot.is_symlink() or slot.resolve() != slot.parent.resolve() / slot.name:
                raise ValueError("redirected deployment slot")
            record = _json(slot / READY)
            if (record["schema"] != 1 or record["plan"]["approval"] != token
                    or not DIGEST.fullmatch(record["prepared_sha256"])):
                raise ValueError("approval record does not match the slot")
            return record
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise UpdateError(f"Verified update slot is missing or invalid: {token}") from exc

    @staticmethod
    def _record_digest(record):
        return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()

    def _active_application_record(self, state, token):
        record = self._ready_record(token)
        expected = state.get("application_records", {}).get(token)
        if expected is not None and expected != self._record_digest(record):
            raise UpdateError("The activation record has changed since the slot was approved.")
        return record

    def _ready(self, token):
        return self._ready_record(token)["plan"]

    def _verify_target(self, slot, plan, cancel=lambda: False):
        path = slot / "download"
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) &
                stat.FILE_ATTRIBUTE_REPARSE_POINT or info.st_size != plan.bytes
                or solvers.sha256_of(path, cancel) != plan.sha256):
            raise UpdateError("The staged archive no longer matches the signed target.")

    def _entry(self, slot, plan):
        if plan.model == "linux-appimage":
            return [slot / "download"]
        if plan.model in ("windows-portable", "windows-installed"):
            return [slot / "app" / "AlphaNumericalStudio.exe"]
        if plan.model == "python-runtime":
            python = slot / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            # Previously verified Phase 2 slots own their own interpreter
            # and package. Never import their modules into this process.
            sites = (slot / "venv").glob("Lib/site-packages" if os.name == "nt" else "lib/python*/site-packages")
            module = "studio"
            for site in sites:
                if (site / "elmerstudio/__main__.py").is_file() and not (site / "studio/__main__.py").is_file():
                    module = "elmerstudio"
                    break
            return [python, "-I", "-B", "-m", module]
        raise UpdateError("This update component has no application executable.")

    def _prepared_digest(self, slot, plan, cancel, *, workers=1):
        if plan.model == "linux-appimage":
            return plan.sha256
        folder = {"python-runtime": "venv", "windows-portable": "app", "windows-installed": "app"}
        root = slot / folder.get(plan.model, "payload")
        if root.is_symlink() or not root.is_dir() or root.resolve() != slot.resolve() / root.name:
            raise UpdateError("The prepared update directory is missing or redirected.")

        def list_entries(directory):
            for path in directory.iterdir():
                cancelled(cancel)
                info = path.lstat()
                mode = info.st_mode
                if not stat.S_ISLNK(mode) and getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise UpdateError("The prepared update contains a redirected filesystem entry.")
                yield path, mode
                if stat.S_ISDIR(mode):
                    yield from list_entries(path)

        def encode(item):
            path, mode = item
            cancelled(cancel)
            name = path.relative_to(root).as_posix()
            if stat.S_ISLNK(mode):
                if plan.model != "python-runtime":
                    raise UpdateError("The prepared update contains an unexpected symbolic link.")
                entry = [name, "symlink", os.readlink(path)]
            elif stat.S_ISREG(mode):
                entry = [name, "file", solvers.sha256_of(path, cancel)]
            elif stat.S_ISDIR(mode):
                entry = [name, "directory"]
            else:
                raise UpdateError("The prepared update contains an unsupported filesystem entry.")
            return json.dumps(entry).encode() + b"\n"

        entries = sorted(list_entries(root))
        digest = hashlib.sha256()
        if workers > 1 and len(entries) >= 128:
            # Preserve digest order and bound outstanding reads on large installed environments.
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for offset in range(0, len(entries), 128):
                    for encoded in pool.map(encode, entries[offset:offset + 128]):
                        digest.update(encoded)
        else:
            for encoded in map(encode, entries):
                digest.update(encoded)
        return digest.hexdigest()

    def _verify_prepared(self, slot, plan, cancel):
        self._verify_target(slot, plan, cancel)
        record = self._ready_record(plan.approval)
        self._verify_prepared_tree(slot, plan, record["prepared_sha256"], cancel)
        return record

    def _verify_prepared_tree(self, slot, plan, expected, cancel=lambda: False, *, workers=1):
        if expected != self._prepared_digest(slot, plan, cancel, workers=workers):
            raise UpdateError("The prepared application or data has changed since it was verified.")

    def _prepare(self, slot, plan, cancel):
        binary = slot / "download"
        if plan.model == "linux-appimage":
            binary.chmod(0o700)
            return
        payload = slot / "payload"
        payload.mkdir()
        archive = slot / "payload.zip"
        os.rename(binary, archive)
        try:
            extract(archive, payload, plan.max_unpacked, cancel)
        finally:
            os.rename(archive, binary)
        if plan.model in ("windows-portable", "windows-installed"):
            root = payload / "AlphaNumericalStudio"
            if list(payload.iterdir()) != [root] or not (root / "AlphaNumericalStudio.exe").is_file():
                raise UpdateError("The Windows archive must contain the standalone application directory.")
            root.rename(slot / "app")
            payload.rmdir()
        elif plan.model == "python-runtime":
            if getattr(sys, "frozen", False):
                raise UpdateError("Python-runtime updates require the independent Python launcher.")
            wheels = sorted(payload.glob("*.whl"))
            if len(wheels) != len(list(payload.iterdir())) or len([w for w in wheels
                    if w.name.startswith("alpha_numerical_studio-")]) != 1:
                raise UpdateError("The offline wheelhouse must contain exactly one application wheel.")
            self._run([sys.executable, "-I", "-m", "venv", slot / "venv"], cancel, seconds=180)
            python = self._entry(slot, plan)[0]
            self._run([python, "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", *wheels],
                      cancel, seconds=240)
            self._run([python, "-I", "-m", "pip", "--isolated", "check"], cancel, seconds=90)
        elif plan.component == "documentation":
            if not (payload / "index.html").is_file():
                raise UpdateError("The documentation target is missing index.html.")
        elif plan.component == "libraries":
            files = [p for p in payload.rglob("*") if p.is_file()]
            if not files or any(p.suffix.lower() not in LIBRARY_TYPES for p in files):
                raise UpdateError("Library targets must contain distributable data and notices only.")
        elif plan.component == "solver":
            p = solvers.pin("elmer", version=plan.version, manifest=payload / "solver.json")
            if issue := solvers.unsupported(p):
                raise UpdateError(issue)
            archive = payload / p.file
            if archive.stat().st_size != p.size or solvers.sha256_of(archive) != p.sha256:
                raise UpdateError("The signed solver package does not match its distribution manifest.")

    def _run(self, command, cancel, *, seconds, env=None, cwd=None):
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen([str(arg) for arg in command], env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                deadline = time.monotonic() + seconds
                while process.poll() is None:
                    cancelled(cancel)
                    if time.monotonic() >= deadline:
                        raise UpdateError(f"Update command timed out: {Path(command[0]).name}")
                    time.sleep(0.1)
                if process.returncode:
                    log.seek(0, os.SEEK_END)
                    log.seek(max(0, log.tell() - 2000))
                    message = log.read().decode(errors="replace").strip()
                    raise UpdateError(f"Update command exited {process.returncode}: {message}")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()

    def _health(self, slot, plan, cancel):
        if plan.component != "application":
            return
        with tempfile.TemporaryDirectory(prefix="alpha-update-health-") as folder:
            work = Path(folder)
            report = work / "health.json"
            env = _child_environment()
            for key in ("ELMER_HOME", "OPENFOAM_ROOT"):
                env.pop(key, None)
            env.update(ALPHA_NUMERICAL_DATA=str(work / "data"), ALPHA_NUMERICAL_LIBRARY_DIR=str(work / "library"),
                       ALPHA_NUMERICAL_RECOVERY_DIR=str(work / "recovery"), XDG_CONFIG_HOME=str(work / "config"),
                       XDG_CACHE_HOME=str(work / "cache"), ALPHA_NUMERICAL_OFFLINE="1", APPIMAGE_EXTRACT_AND_RUN="1",
                       PYINSTALLER_RESET_ENVIRONMENT="1", ALPHA_NUMERICAL_UPDATE_CHILD="1")
            self._run([*self._entry(slot, plan), "--update-health", report], cancel, seconds=90, env=env, cwd=work)
            try:
                result = _json(report)
                if (result["ok"] is not True or result["name"] != APP_NAME
                        or Version(result["version"]) != Version(plan.version)):
                    raise ValueError("candidate did not report the signed application version")
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise UpdateError(f"Candidate health check failed: {exc}") from exc

    def _owned_partial(self, slot):
        if slot.is_symlink() or slot.resolve() != slot.parent.resolve() / slot.name or (slot / READY).exists():
            return None
        try:
            record = _json(slot / STAGING)
            token = record["approval"]
            if record["schema"] == 1 and self._slot(token) == slot:
                return token
        except (OSError, ValueError, TypeError, KeyError, UpdateError):
            pass
        return None

    def recover(self):
        slots = self.root / "slots"
        if not slots.is_dir():
            return []
        removed = []
        with FileLock(self.root / ".operations.lock", wait=10):
            for slot in slots.iterdir():
                if token := self._owned_partial(slot):
                    shutil.rmtree(slot)
                    removed.append(token)
        return removed

    def stage(self, channel, component, source, approval, *, cancel=lambda: False, progress=None):
        slot = self._slot(approval)
        named(component, COMPONENTS, "component")
        slot.parent.mkdir(parents=True, exist_ok=True)
        try:
            with FileLock(self.root / ".operations.lock", cancel=cancel, wait=20):
                with Repository(self.root, channel, source, cancel) as repo, tempfile.TemporaryDirectory() as temp:
                    plan, target = self._plan(repo, component, Path(temp))
                    if plan.approval != approval:
                        raise UpdateError("The authenticated release changed. Review it before approving again.")
                    if (slot / READY).is_file():
                        self._ready(approval)
                        self._verify_prepared(slot, plan, cancel)
                        return plan
                    if self._owned_partial(slot) == approval:
                        shutil.rmtree(slot)
                    if slot.exists() or slot.is_symlink():
                        raise UpdateError("Unrecognized data occupies the update slot. It was preserved.")
                    slot.mkdir(mode=0o700)
                    atomic_json(slot / STAGING, {"schema": 1, "approval": approval})
                    try:
                        repo.download(target, slot / "download", progress=progress)
                        self._prepare(slot, plan, cancel)
                        self._health(slot, plan, cancel)
                        prepared = self._prepared_digest(slot, plan, cancel)
                        cancelled(cancel)
                        atomic_json(slot / READY, {"schema": 1, "plan": asdict(plan), "prepared_sha256": prepared})
                    except BaseException:
                        if self._owned_partial(slot) == approval:
                            shutil.rmtree(slot)
                        raise
                return plan
        except REPOSITORY_ERRORS as exc:
            cancelled(cancel)
            raise UpdateError(str(exc)) from exc

    def activate(self, channel, component, source, approval, *, cancel=lambda: False):
        slot = self._slot(approval)
        named(component, COMPONENTS, "component")
        if not slot.is_dir():
            raise UpdateError("Stage and verify this update before activating it.")
        try:
            with FileLock(self.root / ".operations.lock", cancel=cancel, wait=20):
                with Repository(self.root, channel, source, cancel) as repo, tempfile.TemporaryDirectory() as temp:
                    plan, _ = self._plan(repo, component, Path(temp))
                    if plan.approval != approval or self._ready(approval) != asdict(plan):
                        raise UpdateError("A fresh authenticated release no longer matches the staged approval.")
                    record = self._verify_prepared(slot, plan, cancel)
                    with idle_for_activation(self.activity):
                        self._health(slot, plan, cancel)
                        self._commit(plan, slot, record, cancel)
            return plan
        except REPOSITORY_ERRORS as exc:
            cancelled(cancel)
            raise UpdateError(str(exc)) from exc

    def _commit(self, plan, slot, record, cancel):
        state = self.status()
        self._require_upgrade(plan, state)
        if plan.component == "solver":
            payload = slot / "payload"
            package = solvers.pin("elmer", version=plan.version, manifest=payload / "solver.json")
            solvers.install("elmer", selected=package, archive=payload / package.file, allow_download=False, cancel=cancel)
        cancelled(cancel)
        state["previous"][plan.component] = state["active"].get(plan.component)
        state["active"][plan.component] = plan.approval
        state["highest"][plan.component] = plan.version
        if plan.component == "application":
            records = state.get("application_records", {})
            previous = state["previous"].get("application")
            state["application_records"] = {token: value for token, value in records.items() if token == previous}
            state["application_records"][plan.approval] = self._record_digest(record)
        atomic_json(self.state_file, state)

    def rollback(self, component, *, baseline=False):
        named(component, COMPONENTS, "component")
        if not self.state_file.is_file():
            raise UpdateError("There is no previous update to restore.")
        try:
            with FileLock(self.root / ".operations.lock", wait=20), idle_for_activation(self.activity):
                state = self.status()
                if baseline and component != "application":
                    raise UpdateError("An original installation is available only for the application.")
                if component not in state["previous"] and not (baseline and state["active"].get(component)):
                    raise UpdateError("There is no previous update to restore.")
                previous = None if baseline else state["previous"][component]
                if baseline and not state["active"].get(component):
                    return {"component": component, "version": None, "baseline": True}
                version = None
                if previous is not None:
                    slot = self._slot(previous)
                    record = (self._active_application_record(state, previous) if component == "application"
                              else self._ready_record(previous))
                    plan = Plan(**record["plan"])
                    self._verify_prepared(slot, plan, lambda: False)
                    self._health(slot, plan, lambda: False)
                    version = plan.version
                state["active"][component], state["previous"][component] = previous, state["active"].get(component)
                atomic_json(self.state_file, state)
                return {"component": component, "version": version, "baseline": previous is None}
        except (OSError, SolverError) as exc:
            raise UpdateError(str(exc)) from exc

    def active_path(self, component):
        named(component, COMPONENTS, "component")
        token = self.status()["active"].get(component)
        if token is None:
            return None
        plan = Plan(**self._ready(token))
        slot = self._slot(token)
        return Path(self._entry(slot, plan)[0]) if component == "application" else slot / "payload"

    def launch(self, argv):
        state = self.status()
        token = state["active"].get("application")
        if token is None:
            return None
        slot = self._slot(token)
        try:
            record = self._active_application_record(state, token)
            plan = Plan(**record["plan"])
            if plan.component != "application" or plan.model != self.model:
                raise UpdateError("The selected slot does not contain an application for this installation.")
            # Read executable content once. The archived ZIP is only an input to staging.
            if plan.model == "linux-appimage":
                self._verify_target(slot, plan)
            else:
                self._verify_prepared_tree(slot, plan, record["prepared_sha256"],
                                           workers=min(os.cpu_count() or 1, 4))
            command = self._entry(slot, plan)
        except (OSError, TypeError, ValueError, UpdateError) as exc:
            raise ActiveUpdateError(
                f"The activated application could not be verified. {exc} "
                "Use --original for one launch, or use updates rollback application to restore the previous version. "
                "Add --baseline to restore the original installation."
            ) from exc
        env = _child_environment()
        env.update(ALPHA_NUMERICAL_UPDATES=str(self.root), ALPHA_NUMERICAL_UPDATE_ACTIVITY=str(self.activity),
                   ALPHA_NUMERICAL_UPDATE_CHILD="1",
                   ALPHA_NUMERICAL_UPDATE_MODEL=self.model, PYINSTALLER_RESET_ENVIRONMENT="1")
        try:
            return subprocess.call([*map(str, command), *argv], env=env)
        except OSError as exc:
            raise ActiveUpdateError(f"The verified application could not start. {exc} "
                                    "Use --original for one launch or updates rollback application.") from exc
