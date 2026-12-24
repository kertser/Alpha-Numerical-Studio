"""Exercise the real authenticated host, including the binary and original-file routes."""
import base64
import threading

import pytest

from experiments.p3a.test_host import connect, send
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.service import Service
from web.host import Host
from .test_cad import cubes, upload
from .test_model import Editor


def test_only_current_owner_can_read_cad(tmp_path):
    data = cubes(tmp_path/"pair.step")
    with Service.blank(tmp_path/"private") as writer, Host(writer, {"/index.html": b"shell"}) as host:
        e = Editor(writer)
        geom = e.edit("component", dimension="3D")
        e.edit("configure", node=geom, fields={"unit": "mm"})
        feature = e.insert("import", file=upload(e, data))
        shape = e.build()
        address = dict(project=writer.project, version=1)
        original = dict(**address, op="original-cad", node=feature, base=e.base)
        scene = dict(**address, op="scene", build=shape["build"], revision=e.base)
        worker = threading.Thread(target=host.serve_forever)
        worker.start()
        try:
            owner, agent = connect(host), connect(host, writer.grant(e.base))
            for cmd, expected in ((original, digest(data)), (scene, shape["packet"])):
                code, headers, response = send(host, body=cmd, **owner)
                assert code == 200 and digest(response) == expected
                assert headers["Cache-Control"] == "no-store"
                for bad in (agent, {}, dict(owner, Origin="null"),
                            dict(owner, **{"X-Studio-CSRF": "wrong"})):
                    assert send(host, body=cmd, **bad)[0] != 200
                assert send(host, body=dict(cmd, project=uid()), **owner)[0] == 403
                assert send(host, body=dict(cmd, path="another.step"), **owner)[0] == 400
            assert send(host, body=dict(scene, build="0"*64), **owner)[0] != 200
            assert send(host, body=dict(scene, revision=1), **owner)[0] != 200
            assert send(host, body=dict(**address, op="export", base=e.base), **owner)[0] != 200
            e.edit("delete", node=feature)
            assert send(host, body=original, **owner)[0] != 200
            assert send(host, body=dict(original, base=e.base), **owner)[0] != 200
        finally:
            host.shutdown()
            worker.join()


def test_chunk_offsets_checksums_and_quota(tmp_path):
    with Service.blank(tmp_path/"private") as writer:
        e = Editor(writer)
        chunk = dict(format="step", base=e.base, checksum=digest(b"abcdef"))
        for payload, error in [("!!!!", "invalid-chunk"), ("YWJj", "asset-integrity")]:
            with pytest.raises(Error, match=error):
                e.call("upload", **chunk, offset=0, final=True, chunk=payload)
        half = base64.b64encode(b"abc").decode()
        assert e.call("upload", **chunk, offset=0, final=False, chunk=half) == {"offset": 3}
        with pytest.raises(Error, match="offset"):
            e.call("upload", **chunk, offset=1, final=True, chunk=half)
        with pytest.raises(Error, match="malformed"):
            e.call("upload", **dict(chunk, format="../step"), offset=0, final=True, chunk=half)
        for i in range(32):
            upload(e, bytes([i]))
        with pytest.raises(Error, match="asset-budget"):
            upload(e, b"over")
        with writer.tx(False) as db:
            assert db.execute("SELECT count(*) FROM assets").fetchone()[0] == 32
        assert e.snap == e.call("snapshot")
