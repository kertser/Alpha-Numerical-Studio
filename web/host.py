"""Private local host for the Studio browser client. One P2 owner per process."""
from __future__ import annotations

import argparse
import gzip
import io
import os
import re
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from studio.core.quantity_units import CHOICES
from studio.core.units import unit_info
from studio.engineering import cad_transfer, local
from studio.engineering.contracts import Error, Id, Record, Revision, decode, digest, encode, require
from studio.engineering.ingest import LIMIT
from studio.engineering.service import Service

from . import runtime
from .scene import Scene, render_data

CSP = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
       "style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
       "frame-ancestors 'none'; form-action 'none'; object-src 'none'")
MIME = {"json": "application/json", "html": "text/html; charset=utf-8", "js": "text/javascript", "mjs": "text/javascript",
        "jpeg": "image/jpeg", "png": "image/png", "ico": "image/x-icon", "svg": "image/svg+xml",
        "css": "text/css", "wasm": "application/wasm"}


class OwnerRead(Record):
    version: Literal[1]
    project: Id


class Export(OwnerRead):
    op: Literal["export"]
    base: Revision


class Original(OwnerRead):
    op: Literal["original-cad"]
    base: Revision
    node: Id


class Help(OwnerRead):
    op: Literal["help"]
    base: Revision
    node: Id


class Preferences(OwnerRead):
    op: Literal["preferences"]
    tab: Id
    # Opaque presentation JSON, never interpreted as commands or filesystem names.
    layout: str | None = None
    view: str | None = None
    sequence: int = 0


class Thumbnail(OwnerRead):
    op: Literal["thumbnail"]
    base: Revision
    png: Annotated[str, Field(min_length=16, max_length=60000)]


def reference(service, request):
    descriptor = service.execute(dict(request.model_dump(), op="describe"))
    page, anchor = descriptor["help"]
    require(re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+", page), "missing-help")
    module, slug = page.split("/")
    path = runtime.HERE.parent / "docs/modules" / module / "pages" / (slug + ".adoc")
    require(path.is_file(), "missing-help")
    text = path.read_text()
    if anchor:
        text = text.partition("[#" + anchor + "]")[2]
        require(text, "missing-help")
    return dict(page=page, anchor=anchor, text=text.split("\n[#", 1)[0].strip()[:12000])


class ResponseWriter(io.BufferedIOBase):
    """Unbuffered HTTP writes isolated from native changes to SIGPIPE."""

    def __init__(self, connection):
        self.connection = connection

    def writable(self):
        return True

    def write(self, data):
        # After CAD initialization a closed peer can kill the whole process.
        # Suppress the signal on this send only, including headers and API data.
        self.connection.sendall(data, socket.MSG_NOSIGNAL)
        return memoryview(data).nbytes


class StaticHandler(local.Handler):
    def setup(self):
        super().setup()
        if hasattr(socket, "MSG_NOSIGNAL"):
            self.wfile = ResponseWriter(self.connection)

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def handle_request(self):
        if self.path != "/v1/cad-chunk":
            return super().handle_request()
        session, length = self.request_info("application/octet-stream", cad_transfer.CHUNK)
        fields = self.headers.get_all("X-Studio-Block", [])
        require(len(fields) == 1 and len(fields[0]) <= 256, "malformed")
        try:
            block = cad_transfer.Block.model_validate(decode(fields[0]))
        except ValidationError as exc:
            raise Error("malformed") from exc
        # Bound the whole binary read, even for a peer sending a trickle of data.
        deadline = time.monotonic() + 30
        data = bytearray()
        try:
            while len(data) < length:
                remaining = deadline - time.monotonic()
                require(remaining > 0, "invalid-chunk")
                self.connection.settimeout(remaining)
                part = self.rfile.read1(length - len(data))
                require(part, "invalid-chunk")
                data.extend(part)
        finally:
            self.connection.settimeout(3)
        return self.server.transfers.append(session, block, bytes(data))

    def do_GET(self):
        host = self.server
        if (self.headers.get_all("Host") != [host.authority]
                or self.headers.get_all("Origin", [host.origin]) != [host.origin]
                or self.headers.get_all("Sec-Fetch-Site", ["none"]) not in (["none"], ["same-origin"])):
            return self.send_error(403)
        path = "/index.html" if self.path == "/" else self.path
        data = host.assets.get(path)
        if data is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", MIME[path.rsplit(".", 1)[-1]])
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        wasm = path == "/vtkWebAssembly.wasm"
        if wasm:
            self.send_header("Vary", "Accept-Encoding")
            encodings = self.headers.get("Accept-Encoding", "").lower().split(",")
            if any(item.strip() == "gzip" for item in encodings):
                self.send_header("Content-Encoding", "gzip")
                data = host.compressed
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        # Leave P2 header, command and body deadlines intact. Only the public
        # pinned renderer can take longer to drain over a forwarded connection.
        previous = self.connection.gettimeout()
        try:
            if wasm:
                self.connection.settimeout(45)
            self.wfile.write(data)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        finally:
            self.connection.settimeout(previous)


class Host(ThreadingMixIn, local.Loopback):
    def server_bind(self):
        # P2 sets Host and Origin from the bound port, after this hook.
        self.server_address = ("127.0.0.1", self.forward_port)
        super().server_bind()

    def __init__(self, service, assets, forward_port=0, client_port=0):
        self.forward_port = forward_port
        super().__init__(service)
        if client_port:
            # Only the launcher specifies the exact forwarded browser origin.
            self.authority = f"127.0.0.1:{client_port}"
            self.origin = "http://" + self.authority
        self.RequestHandlerClass = StaticHandler
        self.forwarded = bool(client_port)
        self.assets = assets
        self.compressed = gzip.compress(assets.get("/vtkWebAssembly.wasm", b""), compresslevel=1, mtime=0)
        self.guard = threading.Lock()
        self.slots = threading.BoundedSemaphore(12)
        self.views = {}
        self.transfers = cad_transfer.Transfers(service)

    def service_actions(self):
        self.transfers.expire()

    def server_close(self):
        super().server_close()
        if hasattr(self, "transfers"):
            self.transfers.expire(close=True)

    def process_request(self, request, address):
        if self.slots.acquire(False):
            super().process_request(request, address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def invite(self, grant=None):
        with self.guard:
            now = time.monotonic()
            for group in (self.invites, self.sessions):
                for key, value in list(group.items()):
                    if value[0] <= now:
                        del group[key]
            return super().invite(grant)

    def authenticate(self, path, authorization, csrf):
        with self.guard:
            auth = super().authenticate(path, authorization, csrf)
        if path == "/v1/cad-chunk":
            require(auth == self.service.execute, "forbidden")
            return digest(authorization)
        if path == "/v1/command" and auth == self.service.execute:
            return lambda data: self.owner_command(data, digest(authorization))
        return auth

    def owner_command(self, data, session):
        require(isinstance(data, dict), "malformed")
        op = data.get("op")
        if op not in ("scene", "export", "preferences", "thumbnail", "help", "original-cad", "begin-cad", "publish-cad", "abort-cad"):
            return self.service.execute(data)
        require(data.get("project") == self.service.project, "forbidden")
        try:
            if op == "thumbnail":
                from studio.engineering.project_preview import write

                request = Thumbnail.model_validate(data)
                return write(self.service, request.base, request.png)
            if op == "begin-cad":
                return self.transfers.begin(session, cad_transfer.Begin.model_validate(data))
            if op in ("publish-cad", "abort-cad"):
                return self.transfers.end(session, cad_transfer.End.model_validate(data))
            if op == "scene":
                return render_data(self.service, Scene.model_validate(data))
            if op == "help":
                return reference(self.service, Help.model_validate(data))
            if op == "original-cad":
                request = Original.model_validate(data)
                return self.service.original_cad(request.project, request.base, request.node)
            if op == "export":
                request = Export.model_validate(data)
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / "model.esm"
                    checksum = self.service.export_copy(dest, request.base)
                    raw = dest.read_bytes()
                    require(digest(raw) == checksum, "integrity")
                    return raw
            with self.guard, self.service.tx(False):
                return self.preferences(Preferences.model_validate(data))
        except ValidationError as exc:
            raise Error("malformed") from exc

    def preferences(self, request):
        root = self.service.root
        path = root / "workbench.json"
        require(not path.is_symlink(), "ownership-lost")
        seq, view = self.views.get(request.tab, (0, None))
        if request.layout is None and request.view is None:
            try:
                layout = path.read_text() if path.is_file() and path.stat().st_size <= 32768 else None
            except (OSError, UnicodeError):
                layout = None
            return dict(layout=layout, view=view, sequence=seq, forwarded=self.forwarded,
                        cadFile=self.service.cad.policy.file, cadBudget=self.service.cad.policy.project,
                        cadFiles=cad_transfer.COUNT,
                        temperatures=[(label, *unit_info(code)) for label, code in CHOICES["K"]])
        require(request.sequence > seq, "stale-view")
        if request.layout is not None:
            require(len(request.layout.encode()) <= 32768, "layout-limit")
            decode(request.layout)
            with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
                tmp.write(request.layout.encode())
            os.replace(tmp.name, path)
        if len(self.views) >= 64 and request.tab not in self.views:
            del self.views[next(iter(self.views))]
        self.views[request.tab] = (request.sequence, request.view or view)
        return dict(sequence=request.sequence)


def files():
    dist = runtime.HERE / "dist"
    assets = {"/index.html": (dist / "index.html").read_bytes()}
    if (dist / "graphics.html").is_file():
        assets["/graphics.html"] = (dist / "graphics.html").read_bytes()
    for name in ("studio.png", "studio.ico", "alpha-numerical-studio.jpeg"):
        assets["/identity/" + name] = (dist / "identity" / name).read_bytes()
    for path in (dist / "assets").glob("*"):
        if re.fullmatch(r"[A-Za-z0-9_.-]+\.(css|js)", path.name) and not path.is_symlink():
            assets["/assets/"+path.name] = path.read_bytes()
    try:
        assets.update(runtime.assets())
    except (OSError, ValueError) as exc:
        print(f"Graphics unavailable. {exc}", file=sys.stderr)
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--cad", action="store_true")
    parser.add_argument("--import-copy", type=Path)
    parser.add_argument("--forward-port", type=int, default=0)
    parser.add_argument('--client-port', type=int, default=0)
    args = parser.parse_args()
    if any(port and not 1024 <= port <= 65535 for port in (args.forward_port, args.client_port)):
        parser.error("Expected a non-privileged loopback port")
    os.umask(0o077)
    if args.import_copy:
        with args.import_copy.open("rb") as f:
            service = Service.import_copy(args.workspace, f.read(LIMIT + 1))
    elif args.workspace.exists():
        service = Service(args.workspace)
    else:
        service = Service.blank(args.workspace) if args.cad else Service.create(args.workspace)
    with service, Host(service, files(), args.forward_port, args.client_port) as host:
        thread = threading.Thread(target=host.serve_forever, daemon=True)
        thread.start()
        try:
            # Only a controlling terminal or the private launcher pipe receives invites.
            print(host.origin, flush=True)
            while True:
                print(host.invite(), flush=True)
                if not sys.stdin.readline():
                    break
        except KeyboardInterrupt:
            pass
        finally:
            host.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
