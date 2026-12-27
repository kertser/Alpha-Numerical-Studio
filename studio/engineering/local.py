"""Launcher-owned loopback adapter. One project per server. No static host or file routes."""
from __future__ import annotations

import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from .contracts import Error, decode, encode, require

MAX_REQUEST = 64 * 1024


class Loopback(HTTPServer):
    def __init__(self, service):
        super().__init__(("127.0.0.1", 0), Handler)
        self.authority = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.authority
        self.service = service
        self.invites = {}
        self.sessions = {}

    def invite(self, grant=None):
        # Deliver via launcher IPC or local controlling terminal only.
        execute = self.service.execute if grant is None else self.service.agent(grant)
        token = secrets.token_urlsafe(32)
        self.invites[token] = (time.monotonic()+60, execute)
        return token

    def authenticate(self, path, authorization, csrf):
        now = time.monotonic()
        require(authorization.startswith("Bearer "), "forbidden")
        key = authorization[7:]
        if path == "/v1/session":
            expiry, execute = self.invites.pop(key, (0, None))
            require(now < expiry, "forbidden")
            session, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            self.sessions[session] = (now+3600, execute, nonce)
            return dict(session=session, csrf=nonce, project=self.service.project)
        expiry, execute, nonce = self.sessions.get(key, (0, None, None))
        require(now < expiry and csrf == nonce, "forbidden")
        return execute


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def log_message(self, *args):
        pass

    def send_error(self, code, *args):
        self.respond(code, {"error": "bad-request"})

    def respond(self, status, payload):
        raw = isinstance(payload, bytes)
        data = payload if raw else encode(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream" if raw else "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def request_info(self, mime, maximum):
        require(self.headers.get_all("Host") == [self.server.authority]
                and self.headers.get_all("Origin") == [self.server.origin]
                and self.headers.get("Sec-Fetch-Site", "same-origin") == "same-origin", "forbidden")
        require(self.headers.get_all("Content-Type") == [mime]
                and "Transfer-Encoding" not in self.headers, "malformed")
        for key in ("Authorization", "Content-Length", "X-Studio-CSRF"):
            require(len(self.headers.get_all(key, [])) <= 1, "malformed")
        length = self.headers.get("Content-Length", "")
        require(length.isascii() and length.isdigit() and len(length) <= 6
                and 0 < int(length) <= maximum, "body-size")
        auth = self.server.authenticate(self.path, self.headers.get("Authorization", ""),
                                        self.headers.get("X-Studio-CSRF"))
        return auth, int(length)

    def handle_request(self):
        require(self.path in ("/v1/session", "/v1/command", "/v1/artifact"), "malformed")
        auth, length = self.request_info("application/json", MAX_REQUEST)
        data = decode(self.rfile.read(length))
        if self.path == "/v1/session":
            require(data == {}, "malformed")
            return auth
        if self.path == "/v1/artifact":
            require(auth == self.server.service.execute, "forbidden")
            return self.server.service.artifact(data)
        return auth(data)

    def do_POST(self):
        try:
            result = self.handle_request()
        except Error as exc:
            self.respond({"forbidden": 403, "stale": 409, "key-conflict": 409,
                          "stale-topology": 409, "body-size": 413}.get(exc.code, 400), exc.payload())
        except Exception:
            self.respond(500, {"error": "internal"})
        else:
            self.respond(200, result)
