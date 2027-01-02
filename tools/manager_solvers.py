"""Inventory and row-scoped operations for the native Studio Manager."""
from dataclasses import asdict
from hashlib import sha256

from studio.core import solvers, update_activity
from studio.core.backends.openfoam.install import WORKBENCH_FOUNDATION
from studio.core.solver_manager import PROFILE_KINDS, Installation, SolverError
from studio.engineering.contracts import require


def identity(*parts):
    return sha256(repr(parts).encode()).hexdigest()[:24]


def inventory(manager, workstation):
    state = manager.configuration()
    bindings = state["active"]
    installations = manager.inventory()
    paths = {(row.solver, row.path) for row in installations}
    for name, profile in state["profiles"].items():
        kind, path = profile["solver"], profile["path"]
        if (kind, path) not in paths:
            try:
                resolved = manager.resolve(kind, profile=name)
                row = Installation(kind, "host-managed", path) if kind != "openfoam" else Installation(
                    kind, "host-managed", path, resolved.version, resolved.bash,
                    {"execution": resolved.kind, "dialect": resolved.dialect.family},
                )
            except SolverError as exc:
                row = Installation(kind, "unavailable", path, diagnostic=str(exc))
            installations.append(row)
            paths.add((kind, path))

    default_foam = next((row.path for version in WORKBENCH_FOUNDATION for row in installations
                         if row.solver == "openfoam" and row.version == version
                         and (row.capabilities or {}).get("execution") == "linux"), None)
    rows = []
    for item in installations:
        kind, path = item.solver, item.path
        selected = bindings.get(kind)
        configured = state["profiles"].get(selected, {})
        active = bool(path and configured.get("path") == path)
        default = bool(path and not selected and
                       (kind == "openfoam" and path == default_foam or kind == "optical"))
        available = bool(path and item.ownership != "unavailable")
        compatible = available and not item.diagnostic
        diagnostic = item.diagnostic
        if kind == "openfoam" and available:
            compatible = (item.version in WORKBENCH_FOUNDATION
                          and (item.capabilities or {}).get("execution") == "linux"
                          and (item.capabilities or {}).get("dialect", "Foundation") == "Foundation")
            if not compatible:
                diagnostic = "Planar OpenFOAM flow requires Foundation 13 or 14 on Linux."
        actions = ["Check"] if available else []
        if kind in PROFILE_KINDS and compatible and not active:
            actions.append("Use for new studies")
        if active and kind in state["previous"]:
            actions.append("Roll back")
        rows.append(dict(**{**asdict(item), "diagnostic": diagnostic},
                         id=identity(workstation, kind, path, item.version),
                         workstation=workstation, active=active, default=default, available=available,
                         compatible=compatible, actions=actions, check=None, package=False))

    for entry in solvers.DISTRIBUTIONS:
        if entry["name"] != "elmer":
            continue
        try:
            package = manager.distribution("elmer", version=entry["version"], build=entry["build"])
        except SolverError:
            continue
        diagnostic = solvers.unsupported(package)
        installed = solvers.installed(package, manager.data)
        if installed:
            continue
        rows.append(dict(id=identity(workstation, "package", package.sha256), workstation=workstation,
                         solver="elmer", version=package.version, build=package.build,
                         path=package.home(manager.data), ownership="application-managed",
                         active=False, available=True, compatible=not diagnostic, check=None, package=True,
                         actions=[] if diagnostic else ["Install"],
                         diagnostic=diagnostic, size=package.size, mpi=package.mpi, abi=package.abi))
    return rows


def execute(manager, request):
    workstation = request.get("workstation", "local")
    require(isinstance(workstation, str) and len(workstation) <= 48, "invalid-workstation")
    rows = inventory(manager, workstation)
    operation = request.get("operation")
    selected = request.get("selection")
    check = None
    if operation:
        row = next((row for row in rows if row["id"] == selected), None)
        require(row and operation in row["actions"], "Solver target changed. Refresh the inventory and select it again.")
        kind, path = row["solver"], row["path"]
        if operation == "Check":
            check = manager.health(kind, path=path)
        elif operation == "Install":
            root = manager.install(kind, version=row["version"], build=row["build"], online=True)
            check = manager.health(kind, path=root)
            require(check["status"] == "ok", check.get("error") or "The installed solver did not pass its probe.")
        else:
            with update_activity.idle_for_activation(update_activity.default_update_root()):
                if operation == "Roll back":
                    manager.rollback(kind)
                else:
                    check = manager.health(kind, path=path)
                    require(check["status"] == "ok", check.get("error") or "The solver did not pass its probe.")
                    profile = kind + "-" + row["id"]
                    manager.register(profile, kind, path)
                    manager.activate(kind, profile)
        rows = inventory(manager, workstation)
        for row in rows:
            if row["id"] == selected or (operation == "Install" and row["path"] == root):
                row["check"] = check
    return dict(workstation=workstation, inventory=rows)
