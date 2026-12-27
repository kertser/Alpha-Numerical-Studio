"""The binary CAD channel shares the real owner's authentication and project writer."""
import http.client
import json
import threading

import pytest

from experiments.p3a.test_host import connect, send
from experiments.p3b1.test_cad import cubes
from experiments.p3b1.test_model import Editor
from studio.engineering.cad_transfer import CHUNK, Policy
from studio.engineering.contracts import digest, uid
from studio.engineering.service import Service
from web.host import Host


@pytest.fixture
def host(tmp_path):
    with Service.blank(tmp_path / "project") as service, Host(service, {}) as server:
        worker = threading.Thread(target=server.serve_forever, args=(.05,))
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def control(host, auth, op, **kwargs):
    cmd = dict(version=1, project=host.service.project, op=op)
    status, _, body = send(host, body={**cmd, **kwargs}, **auth)
    return status, json.loads(body)


def begin(host, auth, data, **overrides):
    params = dict(base=1, checksum=digest(data), format="step", size=len(data))
    return control(host, auth, "begin-cad", **{**params, **overrides})


def block(host, auth, transfer, data, offset=0, **overrides):
    params = dict(transfer=transfer, offset=offset, checksum=digest(data))
    headers = {"Content-Type": "application/octet-stream", "Origin": host.origin, **auth,
               "X-Studio-Block": json.dumps({**params, **overrides})}
    conn = http.client.HTTPConnection(host.authority, timeout=10)
    try:
        try:
            conn.request("POST", "/v1/cad-chunk", data, headers)
        except BrokenPipeError:
            # A header-level size rejection can close the write side before
            # sendall returns. Still require the actual HTTP status and JSON.
            if len(data) <= CHUNK:
                raise
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def assets(host):
    with host.service.tx(False) as db:
        return dict(db.execute("SELECT name,data FROM assets"))


def test_scoped_transfer_and_abort(host):
    owner, other, agent = connect(host), connect(host), connect(host, host.service.grant(1))
    data = b"x" * 64
    assert begin(host, agent, data)[0] != 200
    for overrides in (dict(format="../step"), dict(path="/tmp/data.step"), dict(project=uid()),
                      dict(size=0), dict(size=host.service.cad.policy.file + 1)):
        assert begin(host, owner, data, **overrides)[0] != 200
    transfer = begin(host, owner, data)[1]["transfer"]
    assert begin(host, other, data)[1]["error"] == "upload-busy"
    for auth in (agent, other, {}, dict(owner, Origin="null"), dict(owner, **{"X-Studio-CSRF": "wrong"})):
        assert block(host, auth, transfer, data)[0] != 200
        assert control(host, auth, "abort-cad", transfer=transfer)[0] != 200
    assert block(host, owner, transfer, data, path="../outside.step")[0] == 400
    assert block(host, owner, transfer, b"x" * (CHUNK+1))[0] == 413
    assert block(host, owner, transfer, data)[1]["offset"] == len(data)
    assert control(host, other, "publish-cad", transfer=transfer)[0] != 200
    pending = host.transfers.pending
    assert control(host, owner, "abort-cad", transfer=transfer) == (200, {"aborted": True})
    assert pending.closed
    assert control(host, owner, "publish-cad", transfer=transfer)[0] != 200
    assert not assets(host)


def test_expiry_integrity_stale_and_cleanup(host):
    owner = connect(host)
    data = b"ISO-10303-21;\nEND-ISO-10303-21;"
    transfer = begin(host, owner, data)[1]["transfer"]
    pending = host.transfers.pending
    host.transfers.deadline = 0
    host.transfers.expire()
    assert pending.closed and block(host, owner, transfer, data)[0] != 200
    for part, params, code in ((data, dict(offset=1), "offset"), (data[:-1], {}, "invalid-chunk"),
                               (data, dict(checksum=digest(b"wrong")), "asset-integrity")):
        transfer = begin(host, owner, data)[1]["transfer"]
        assert block(host, owner, transfer, part, **params)[1]["error"] == code
        assert host.transfers.pending is None
    transfer = begin(host, owner, data)[1]["transfer"]
    assert control(host, owner, "publish-cad", transfer=transfer)[1]["error"] == "invalid-chunk"
    for content, checksum, code in ((data, digest(b"wrong"), "asset-integrity"), (b"bogus", None, "cad-format"),
                                    (data.replace(b"\n", b"<script>"), None, "unsafe-cad"),
                                    (data.replace(b"\n", b"../part.step"), None, "unsafe-cad"),
                                    (data, None, "stale")):
        transfer = begin(host, owner, content, checksum=checksum or digest(content))[1]["transfer"]
        assert block(host, owner, transfer, content)[0] == 200
        if code == "stale":
            Editor(host.service).edit("component", dimension="3D")
        assert control(host, owner, "publish-cad", transfer=transfer)[1]["error"] == code
        assert host.transfers.pending is None and not assets(host)


def test_ordered_blocks_deduplication_and_quota(host, tmp_path):
    owner = connect(host)
    # Stress the block boundary with a legal STEP comment. The rendered replay
    # separately uses an unpadded 201 x 201 control net.
    data = cubes(tmp_path / "part.step").replace(b"HEADER;", b"HEADER;/*" + b"a"*CHUNK + b"*/", 1)
    host.service.cad.policy = Policy(len(data), len(data))
    transfer = begin(host, owner, data)[1]["transfer"]
    assert block(host, owner, transfer, data[:CHUNK])[0] == 200
    assert block(host, owner, transfer, data[:CHUNK])[1]["error"] == "offset"
    assert not assets(host)
    for _ in range(2):
        transfer = begin(host, owner, data)[1]["transfer"]
        assert block(host, owner, transfer, data[:CHUNK])[1] == {"offset": CHUNK}
        assert block(host, owner, transfer, data[CHUNK:], CHUNK)[1] == {"offset": len(data)}
        assert control(host, owner, "publish-cad", transfer=transfer)[1] == dict(name=digest(data)+".step", size=len(data))
    assert assets(host) == {digest(data)+".step": data}
    assert begin(host, owner, b"x")[1]["error"] == "asset-budget"
    assert Editor(host.service).base == 1


def test_policy(monkeypatch):
    monkeypatch.setenv("STUDIO_CAD_FILE_MIB", "64")
    monkeypatch.setenv("STUDIO_CAD_PROJECT_MIB", "16")
    assert Policy.configured() == Policy(16 << 20, 16 << 20)
    for value in ("", "0", "65", "-1", "unbounded"):
        monkeypatch.setenv("STUDIO_CAD_FILE_MIB", value)
        with pytest.raises(ValueError):
            Policy.configured()


@pytest.mark.parametrize("ext", ["step", "stp", "iges", "igs", "brep"])
def test_exchange_formats(host, tmp_path, ext):
    auth = connect(host)
    suffix = {"stp": "step", "igs": "iges"}.get(ext, ext)
    data = cubes(tmp_path / ("original." + suffix))
    transfer = begin(host, auth, data, format=ext)[1]["transfer"]
    assert block(host, auth, transfer, data)[0] == 200
    assert control(host, auth, "publish-cad", transfer=transfer)[0] == 200
    assert assets(host) == {digest(data) + "." + ext: data}
