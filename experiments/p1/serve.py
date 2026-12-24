"""Static, read-only, loopback lab. No project, process or model endpoints."""
import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


def assets(path):
    result = {name: (HERE / name).read_bytes() for name in
              ("index.html", "style.css", "view.js", "app.js")}
    for key, source, checksum in [
        ("vtk.tar.gz", "vtk.tar.gz", "26bfda47ea109e9c61036e8f02626805be971ed462ea7ad22ff502438ba1d363"),
        ("vtk.js", "node_modules/@kitware/vtk-wasm/dist/umd/vtk.umd.js",
         "3db98636dd7a0cfbad69bcaa52a8a257aac9a9986b13f4ac664b421739c554bf")
    ]:
        result[key] = (path / source).read_bytes()
        if sha256(result[key]).hexdigest() != checksum:
            raise ValueError(f"Wrong build of {key}")
    result["manifest.json"] = (path / "data/manifest.json").read_bytes()
    for item in json.loads(result["manifest.json"])["scenes"]:
        key = item["buffer"]
        if len(key) != 64 or not all(c in "0123456789abcdef" for c in key):
            raise ValueError("Invalid artifact ID")
        data = (path / f"data/{key}.bin").read_bytes()
        if sha256(data).hexdigest() != key or len(data) != item["bytes"]:
            raise ValueError("Damaged scene")
        result[key + ".bin"] = data
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log the private route.

    def do_GET(self):
        host = f"127.0.0.1:{self.server.server_port}"
        path = urlsplit(self.path).path
        route = self.server.route
        if (self.headers.get("Host") != host or not path.startswith(route)
                or self.headers.get("Origin", "http://" + host) != "http://" + host
                or self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin")):
            return self.send_error(403)
        key = path[len(route):] or "index.html"
        content = self.server.files.get(key)
        if content is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", {"html": "text/html; charset=utf-8", "js": "text/javascript",
                         "json": "application/json", "css": "text/css"}.get(key.split(".")[-1],
                                                                          "application/octet-stream"))
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self' blob: 'unsafe-eval'; "
                         "worker-src blob:; style-src 'self'; connect-src 'self' blob:; img-src 'self' data:; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, max-age=600" if key.startswith("vtk.") else "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        http.files = assets(parser.parse_args().lab)
        http.route = "/" + secrets.token_urlsafe() + "/"
        print(f"http://127.0.0.1:{http.server_port}{http.route}", flush=True)
        http.serve_forever()
