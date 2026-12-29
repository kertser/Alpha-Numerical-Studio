import http.client
import json
import struct
import threading

import numpy as np
import pytest

from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service
from web.host import Host
from web.scene import Scene, render_data


@pytest.fixture
def server(tmp_path):
    with Service.create(tmp_path / "project") as service, Host(service, {"/index.html": b"shell"}) as host:
        t = threading.Thread(target=host.serve_forever)
        t.start()
        yield host
        host.shutdown()
        t.join()


def send(host, path="/v1/command", body=None, **headers):
    client = http.client.HTTPConnection(host.authority)
    client.request("GET" if body is None else "POST", path, json.dumps(body) if body is not None else None,
                   {"Content-Type": "application/json", "Origin": host.origin, **headers})
    res = client.getresponse()
    data = res.read()
    client.close()
    return res.status, res.headers, data


def connect(host, grant=None):
    invite = {"Authorization": "Bearer "+host.invite(grant)}
    status, _, data = send(host, "/v1/session", {}, **invite)
    assert status == 200 and send(host, "/v1/session", {}, **invite)[0] == 403
    auth = json.loads(data)
    return {"Authorization": "Bearer "+auth["session"], "X-Studio-CSRF": auth["csrf"]}


def test_gates(server):
    s = server.service
    status, headers, body = send(server, "/")
    assert (status, body) == (200, b"shell")
    policy = headers["Content-Security-Policy"]
    assert "'unsafe-eval'" not in policy and "blob:" not in policy and "frame-ancestors 'none'" in policy
    assert send(server, "/", Host="fake.site")[0] == send(server, "/", Origin="null")[0] == 403
    assert send(server, "/../project.sqlite")[0] == 404
    cmd = dict(op="scene", version=1, project=s.project, revision=1)
    auth = connect(server)
    for bad in [{}, dict(auth, Origin="null"), dict(auth, **{"X-Studio-CSRF": "bad"}),
                dict(auth, **{"Sec-Fetch-Site": "cross-site"}), connect(server, s.grant(1))]:
        assert send(server, body=cmd, **bad)[0] != 200
    assert send(server, body=dict(cmd, project="0"*32), **auth)[0] == 403
    assert send(server, body=dict(cmd, path="/foo"), **auth)[0] == 400
    status, headers, data = send(server, body=cmd, **auth)
    assert status == 200 and headers["Cache-Control"] == "no-store"
    size, = struct.unpack("<I", data[:4])
    manifest = json.loads(data[4:size+4])
    raw = data[size+4:]
    assert digest(raw) == manifest["hash"] and manifest["domains"] == 7
    start = 24*manifest["points"] + 12*manifest["triangles"]
    faces = np.frombuffer(raw, "<i4", manifest["triangles"], start)
    geometry = s.execute(dict(version=1, project=s.project, base=1, op="geometry"))
    assert geometry["terminals"] == manifest["terminals"]
    for disk in manifest["terminals"]:
        ref = disk["ref"]
        assert manifest["signatures"][str(ref["number"])] == ref["signature"]
        assert ref["number"] in faces and manifest["owners"][str(ref["number"])] == ref["owner"]
    with pytest.raises(Error, match="missing-revision"):
        render_data(s, Scene(**dict(cmd, revision=10)))


def test_owner_read_and_restore(server):
    import base64
    import io
    from PIL import Image
    from studio.engineering.project_preview import HEIGHT, WIDTH, read

    key = dict(version=1, project=server.service.project)
    auth = connect(server)

    def call(**data):
        status, _, raw = send(server, body=dict(**key, **data), **auth)
        assert status == 200
        return raw

    snap = json.loads(call(op="snapshot"))
    node = next(n["node"] for n in snap["nodes"] if n["tag"] == "pot1")
    assert b"ec-pot-field-V0" in call(op="help", base=1, node=node)
    assert call(op="export", base=1).startswith(b"PK")
    prefs = dict(op="preferences", tab="a"*32)
    call(**prefs, layout='{"name":"Desk"}', sequence=3, view="draft")
    assert send(server, body=dict(**key, **prefs, sequence=2, view="late"), **auth)[0] == 400
    restored = json.loads(call(**prefs))
    assert restored["view"] == "draft" and not restored["forwarded"]
    assert ["°C", 1, 273.15] in restored["temperatures"]
    assert json.loads(call(op="preferences", tab="b"*32))["view"] is None
    preview = io.BytesIO()
    Image.new("RGB", (WIDTH, HEIGHT), "teal").save(preview, format="PNG")
    thumbnail = dict(op="thumbnail", base=1, png=base64.b64encode(preview.getvalue()).decode("ascii"))
    assert send(server, body=dict(**key, **thumbnail), **connect(server, server.service.grant(1)))[0] != 200
    assert json.loads(call(**thumbnail))["revision"] == 1
    stale = dict(thumbnail, base=2)
    assert send(server, body=dict(**key, **stale), **auth)[0] != 200
    with server.service.tx(False) as db:
        assert read(db)["revision"] == 1
    assert snap["model_hash"] == json.loads(call(op="snapshot"))["model_hash"]


def test_forwarded_origin_and_port_isolation(tmp_path):
    with Service.create(tmp_path / "project") as service, Host(service, {"/index.html": b"shell"}, client_port=18881) as host:
        assert host.server_address[0] == "127.0.0.1"
        assert host.origin == "http://127.0.0.1:18881"
        t = threading.Thread(target=host.serve_forever)
        t.start()
        try:
            # A forward changes TCP destination, never the request origin.
            def request(authority, origin):
                client = http.client.HTTPConnection(*host.server_address)
                client.request("GET", "/", headers={"Origin": origin, "Host": authority})
                status = client.getresponse().status
                client.close()
                return status
            assert request(host.authority, host.origin) == 200
            assert request("127.0.0.1:18882", host.origin) == 403
            assert request(host.authority, "http://localhost:18881") == 403
        finally:
            host.shutdown()
            t.join()


def test_wasm_write_survives_slow_reader(tmp_path):
    import gzip
    import os
    import time

    path = "/vtkWebAssembly.wasm"
    data = os.urandom(8 << 20)
    with Service.create(tmp_path / "owner") as service, Host(service, {path: data}) as host:
        thread = threading.Thread(target=host.serve_forever)
        thread.start()
        try:
            client = http.client.HTTPConnection(host.authority, timeout=12)
            client.request("GET", path, headers={"Accept-Encoding": "br, gzip"})
            response = client.getresponse()
            time.sleep(3.5)  # exceed the P2 inbound request deadline with a full send buffer
            payload = response.read()
            client.close()
            assert response.getheader("Content-Encoding") == "gzip"
            assert gzip.decompress(payload) == data
            assert send(host, path, **{"Accept-Encoding": "gzip;q=0"})[2] == data
        finally:
            host.shutdown()
            thread.join()


def test_abandoned_browser_request_does_not_terminate_host():
    # Native libraries can reset Python's SIGPIPE disposition while building
    # CAD. Model it in an isolated process with deterministic peer shutdown.
    import socket
    import subprocess
    import sys

    if not hasattr(socket, "MSG_NOSIGNAL"):
        pytest.skip("Linux host signal handling")
    result = subprocess.run([sys.executable, "-c", """
import signal
import socket
from types import SimpleNamespace
from web.host import StaticHandler
signal.signal(signal.SIGPIPE, signal.SIG_DFL)
host = SimpleNamespace(authority="127.0.0.1:8765", origin="http://127.0.0.1:8765",
                       assets={"/index.html": b"shell"})
for request in (b"GET /", b"POST /v1/command"):
    client, server = socket.socketpair()
    client.sendall(request + b" HTTP/1.0\\r\\nHost: 127.0.0.1:8765\\r\\n\\r\\n")
    client.close()
    StaticHandler(server, ("127.0.0.1", 8765), host)
    server.close()
"""], timeout=30)
    assert result.returncode == 0
