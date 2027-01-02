"""Explicit update management for desktops, servers and automation."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .core.solver_storage import SolverError, atomic_json
from .core.update_manager import MODELS, UpdateManager
from .core.update_repository import CHANNELS, COMPONENTS, UpdateCancelled, UpdateError


def main(argv=None):
    parser = argparse.ArgumentParser(prog="alpha-numerical-updates", description=__doc__)
    parser.add_argument("--root", help="select an independent update deployment")
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--output", type=Path, help="write the JSON result to this file")
    commands = parser.add_subparsers(dest="command", required=True)
    trust = commands.add_parser("trust", help="enroll an out-of-band TUF trust root for one channel")
    trust.add_argument("channel", choices=CHANNELS)
    trust.add_argument("root_file")
    trust.add_argument("--sha256", required=True, help="independently obtained SHA-256 of the bootstrap root")
    for action in ("check", "stage", "activate"):
        command = commands.add_parser(action)
        command.add_argument("channel", choices=CHANNELS)
        command.add_argument("component", choices=COMPONENTS)
        command.add_argument("--source", required=True,
                             help="offline mirror, github:owner/repository, or development HTTPS URL")
        if action != "check":
            command.add_argument("--approve", required=True, help="exact approval token from check")
    rollback = commands.add_parser("rollback", help="restore the verified previous component")
    rollback.add_argument("component", choices=COMPONENTS)
    rollback.add_argument("--baseline", action="store_true", help="restore the original application")
    commands.add_parser("status")
    commands.add_parser("recover", help="remove recognized interrupted staging data")
    launch = commands.add_parser("launch", help="run the active application in this deployment")
    launch.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    def emit(result, *, error=False):
        if args.output:
            atomic_json(args.output, result)
        else:
            print(json.dumps(result, indent=None if error else 2), file=sys.stderr if error else sys.stdout)

    try:
        manager = UpdateManager(args.root, model=args.model)
        if args.command == "trust":
            result = manager.trust(args.channel, args.root_file, args.sha256)
        elif args.command == "check":
            result = asdict(manager.plan(args.channel, args.component, args.source))
        elif args.command == "stage":
            def progress(done, total):
                print(f"\r{done} / {total} bytes", file=sys.stderr, end="", flush=True)
            try:
                result = asdict(manager.stage(args.channel, args.component, args.source, args.approve, progress=progress))
            finally:
                print(file=sys.stderr)
        elif args.command == "activate":
            result = asdict(manager.activate(args.channel, args.component, args.source, args.approve))
        elif args.command == "rollback":
            result = manager.rollback(args.component, baseline=args.baseline)
        elif args.command == "recover":
            result = {"removed": manager.recover()}
        elif args.command == "launch":
            command = args.args[1:] if args.args[:1] == ["--"] else args.args
            code = manager.launch(command)
            if code is None:
                raise UpdateError("No managed application update is active. Launch the original application.")
            return code
        else:
            result = manager.status()
    except (KeyboardInterrupt, UpdateCancelled):
        result, code = {"code": "cancelled", "error": "Update cancelled."}, 130
    except (OSError, SolverError, UpdateError) as exc:
        result, code = {"code": "update_failed", "error": str(exc)}, 2
    else:
        code = 0
    try:
        emit(result, error=bool(code))
    except OSError as exc:
        print(json.dumps({"code": "result_write_failed", "error": str(exc)}), file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())
