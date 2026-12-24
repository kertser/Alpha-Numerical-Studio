"""Local host entry point. Commands are one JSON object per line on stdin."""
import argparse
import sys
from pathlib import Path

from .contracts import Error, decode, encode, require
from .ingest import LIMIT
from .local import MAX_REQUEST, Loopback
from .service import Service


def main():
    parser = argparse.ArgumentParser(prog="python -m studio.engineering")
    parser.add_argument("workspace", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect", action="store_true")
    mode.add_argument("--cad", action="store_true")
    mode.add_argument("--create", action="store_true")
    mode.add_argument("--import-copy", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--serve", action="store_true")
    action.add_argument("--export-copy", type=Path)
    action.add_argument("--fork", type=Path)
    parser.add_argument("--base", type=int)
    args = parser.parse_args()
    if args.inspect:
        print(encode(Service.inspect(args.workspace)))
        return
    if args.cad:
        service = Service.blank(args.workspace)
    elif args.create:
        service = Service.create(args.workspace)
    elif args.import_copy:
        with args.import_copy.open("rb") as src:
            service = Service.import_copy(args.workspace, src.read(LIMIT+1))
    else:
        service = Service(args.workspace)
    with service:
        if args.serve:
            with Loopback(service) as server, open("/dev/tty", "w") as terminal:
                print(server.origin, "Single-use launch secret", server.invite(), file=terminal, flush=True)
                server.serve_forever()
        elif args.export_copy:
            print(service.export_copy(args.export_copy, args.base))
        elif args.fork:
            with service.fork(args.fork, args.base) as copy:
                print(copy.project)
        else:
            print(encode(dict(version=1, project=service.project)), flush=True)
            while raw := sys.stdin.buffer.readline(MAX_REQUEST+1):
                require(len(raw) <= MAX_REQUEST, "body-size")
                try:
                    print(encode(service.execute(decode(raw))), flush=True)
                except Error as exc:
                    print(encode(exc.payload()), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Error as exc:
        print(encode(exc.payload()), file=sys.stderr)
        sys.exit(1)
