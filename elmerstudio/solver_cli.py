"""JSON-first Solver Manager entry point for desktops, servers and automation."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .core.solver_manager import INSTALL_GUIDES, KINDS, PROFILE_KINDS, SolverManager
from .core.solver_storage import InstallCancelled, SolverError


def _archive_args(parser):
    parser.add_argument("solver", choices=("elmer",))
    parser.add_argument("--version")
    parser.add_argument("--build")
    parser.add_argument("--manifest", help="operator-approved schema 1 manifest for an offline archive")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="alpha-numerical-solvers", description=__doc__)
    parser.add_argument("--data-dir", help="use a separate app data directory for installations and profiles")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="list discovered installations and profiles without running any solver")
    doctor = sub.add_parser("doctor", help="probe a trusted selection and produce diagnostics")
    doctor.add_argument("solver", choices=KINDS)
    selection = doctor.add_mutually_exclusive_group()
    selection.add_argument("--profile")
    selection.add_argument("--path")
    reg = sub.add_parser("register", help="create a named profile for an existing installation")
    reg.add_argument("name")
    reg.add_argument("solver", choices=PROFILE_KINDS)
    reg.add_argument("path")
    reg.add_argument("--mpi", help="explicit MPI launcher for an Elmer profile")
    use = sub.add_parser("use", help="activate a profile, or use 'auto' for automatic discovery")
    use.add_argument("solver", choices=PROFILE_KINDS)
    use.add_argument("profile")
    rollback = sub.add_parser("rollback", help="restore the previous profile without changing solver files")
    rollback.add_argument("solver", choices=PROFILE_KINDS)
    sub.add_parser("distributions", help="show approved package versions, digests, licensing and provenance")
    install = sub.add_parser("install", help="explicitly install into the per-user solver store")
    _archive_args(install)
    origin = install.add_mutually_exclusive_group(required=True)
    origin.add_argument("--archive")
    origin.add_argument("--download", action="store_true")
    recover = sub.add_parser("recover", help="clear owned staging data from an interrupted installation")
    _archive_args(recover)
    args = parser.parse_args(argv)
    manager = SolverManager(args.data_dir)
    status = 0
    try:
        if args.command == "list":
            result = {"installations": [asdict(item) for item in manager.inventory()],
                      "configuration": manager.configuration(), "guides": INSTALL_GUIDES}
        elif args.command == "doctor":
            if args.solver == "optical" and (args.profile or args.path):
                raise SolverError("The native optical kernel is selected by the application.")
            result = manager.health(args.solver, profile=args.profile, path=args.path)
            status = int(result["status"] in ("unavailable", "failed"))
        elif args.command == "register":
            result = asdict(manager.register(args.name, args.solver, args.path, mpi=args.mpi))
        elif args.command == "use":
            result = {"active": manager.activate(args.solver, None if args.profile == "auto" else args.profile)}
        elif args.command == "rollback":
            result = {"active": manager.rollback(args.solver)}
        elif args.command == "distributions":
            from .core.solvers import DISTRIBUTIONS, platform_key
            result = {"host": platform_key(), "distributions": DISTRIBUTIONS, "guides": INSTALL_GUIDES}
        elif args.command == "install":
            root = manager.install(args.solver, version=args.version, build=args.build, manifest=args.manifest,
                                   archive=args.archive, online=args.download)
            result = {"installed": root}
        else:
            result = {"cleared": manager.recover(args.solver, version=args.version, build=args.build,
                                                 manifest=args.manifest)}
    except (KeyboardInterrupt, InstallCancelled):
        print(json.dumps({"error": "Solver operation cancelled.", "code": "cancelled"}), file=sys.stderr)
        return 130
    except (SolverError, OSError) as exc:
        print(json.dumps({"error": str(exc), "code": "solver_configuration"}), file=sys.stderr)
        return 2
    print(json.dumps({"schema": 1, **result}, indent=2))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
