"""Contract and migration checks. Use pytest experiments/p2 with the engineering extra."""
import concurrent.futures
import io
import json
import shutil
import stat
import zipfile

import pytest

from studio.core import project
from studio.engineering import contracts, domain, ingest, storage
from studio.engineering.contracts import Error
from studio.engineering.service import Service


class Client:
    def __init__(self, service, execute=None):
        self.service = service
        self.execute = execute or service.execute
        snap = self.call("snapshot")
        self.ids = {x["tag"]: x["node"] for x in snap["nodes"]}

    def call(self, op, **kw):
        return self.execute(dict(version=1, project=self.service.project, op=op, **kw))

    def set(self, value, tag="init2", field="T0", **kw):
        return dict(op="set", node=self.ids[tag], field=field, expression=value, **kw)

    def apply(self, changes, base=1, key="apply", op="commit"):
        plan = self.call("preview", base=base, changes=changes)
        return self.call(op, base=base, key=key, plan=plan["plan"], changes=changes)


@pytest.fixture
def c(tmp_path):
    with Service.create(tmp_path/"project") as service:
        yield Client(service)


def test_manual_transaction_and_descriptors(c):
    before = c.call("snapshot")
    flux = c.call("describe", base=1, node=c.ids["hf1"])
    fields = {p["field"]: p for p in flux["fields"]}
    assert fields["h"]["writable"] and not fields["q0"]["visible"]
    assert fields["Text"]["help"] == "ht-heatflux-field-Text"
    changes = [c.set("20", display_unit="degC"), c.set("50", "param", "wbb", display_unit="mm")]
    plan = c.call("preview", base=1, changes=changes)
    assert plan["after"]["T0"]["si"] == 293.15
    assert plan["after"]["wbb"]["expression"] == "50[mm]"
    assert set(plan["effects"]) == {"geometry", "mesh", "results"}
    assert c.call("snapshot") == before
    with pytest.raises(Error, match="plan-conflict"):
        c.call("commit", changes=changes, plan="0"*64, key="a", base=1)
    with pytest.raises(Error, match="unsupported"):
        c.call("preview", changes=changes+[c.set("1", "hf1", "q0")], base=1)
    assert c.call("snapshot") == before
    assert c.apply(changes)["revision"] == 2
    assert c.call("undo", base=2, key="b")["revision"] == 3
    assert c.call("snapshot")["model_hash"] == before["model_hash"]
    with pytest.raises(Error, match="stale"):
        c.call("undo", base=2, key="other")


@pytest.mark.parametrize("value,reason", [("", "incomplete"), ("2[m]", "dimension"),
    ("bad+1", "unknown-symbol"), ("2[K]+3[m]", "dimension"), ("1e309[K]", "nonfinite"),
    ("1/", "invalid-expression"), ("1/0", "invalid-expression"), ("2**9999999999", "unsupported-expression"),
    ("1[bad]", "invalid-expression"), ("2[V/V]", "dimension")])
def test_edit_rejected_draft_retained(c, value, reason):
    changes = [c.set(value)]
    draft = c.call("draft", base=1, changes=changes)
    assert draft["changes"][0]["expression"] == value
    assert draft["diagnostics"][0]["error"] == reason
    for op, extra in [("preview", {}), ("commit", dict(key="x", plan="0"*64))]:
        with pytest.raises(Error, match=reason):
            c.call(op, changes=changes, base=1, **extra)
    assert c.call("snapshot")["revision"] == 1


def test_cycle_unsupported_and_malformed(c):
    with pytest.raises(Error, match="cycle"):
        c.apply([c.set("wbb", "param", "wbb")])
    for bad in ({"op": "install"}, {"op": "stop", "run": "../x"}, {"op": "snapshot", "actor": "owner"},
                {"op": "geometry", "base": True}, {"op": "snapshot", "version": True}):
        with pytest.raises(Error, match="malformed"):
            c.execute({"project": c.service.project, "version": 1, **bad})
    for payload in ('{"v":NaN}', '{"v":1e400}', '{"x":0,"x":2}'):
        with pytest.raises(Error):
            contracts.decode(payload)
    with pytest.raises(Error, match="forbidden"):
        c.execute(dict(version=1, project=contracts.uid(), op="snapshot"))


def test_topology_and_side_effects(c):
    geo = c.call("geometry", base=1)
    face = geo["terminals"][0]["ref"]
    terminal = dict(op="terminal", node=c.ids["pot1"], face=face)
    for k, value in (("number", 999), ("signature", "0"*64), ("owner", c.ids["ec"]),
                     ("component", c.ids["ec"]), ("topology", "0"*64), ("project", contracts.uid())):
        with pytest.raises(Error, match="stale-topology"):
            c.apply([{**terminal, "face": {**face, k: value}}])
    c.apply([terminal])
    ground = c.call("describe", node=c.ids["gnd1"], base=2)["selection"]
    assert sorted(ground["entities"]+[face["number"]]) == sorted(t["ref"]["number"] for t in geo["terminals"])
    with pytest.raises(Error, match="stale-topology"):
        c.apply([terminal], 2)
    c.apply([c.set("8[cm]", "param", "wbb")], 2, "width")
    assert c.call("geometry", base=3)["topology"] != geo["topology"]


def test_tie_lost_and_tag_recycling(c):
    from copy import deepcopy
    geo = deepcopy(domain.geometry_at(.05)[0])
    i = geo.numbers["boundary"][0]
    sig = geo.signature("boundary", i)
    geo.numbers["boundary"].append(999)
    original = geo.signature
    geo.signature = lambda level, number: sig if number == 999 else original(level, number)
    for _ in range(2):
        with pytest.raises(Error, match="ambiguous"):
            domain.unique_match(geo, "boundary", sig)
        geo.numbers["boundary"].reverse()
    geo.numbers["boundary"].clear()
    with pytest.raises(Error, match="lost"):
        domain.unique_match(geo, "boundary", sig)
    copy = dict(op="duplicate", node=c.ids["pot1"])
    c.apply([copy])
    first = Client(c.service).ids["pot2"]
    c.apply([dict(op="delete", node=first)], 2, "delete")
    c.apply([copy], 3, "again")
    assert Client(c.service).ids["pot2"] != first
    with pytest.raises(Error, match="missing-node"):
        c.call("describe", node=first, base=4)


def test_two_writers_dedup_replay(c):
    def edit(i):
        try:
            return c.apply([c.set(f"{i}[K]")], key=str(i))["revision"]
        except Error as exc:
            return exc.code
    with concurrent.futures.ThreadPoolExecutor() as pool:
        assert set(pool.map(edit, [300, 301])) == {2, "stale"}
    result = c.call("undo", base=2, key="undo")
    assert result == c.call("undo", base=2, key="undo")
    with pytest.raises(Error, match="key-conflict"):
        c.call("undo", base=3, key="undo")
    assert [e["seq"] for e in c.call("events", after=0)["events"]] == [1, 2, 3]
    for _ in range(storage.WINDOW):
        c.service.grant(3)
    with pytest.raises(Error, match="snapshot-required"):
        c.call("events", after=1)
    assert not c.call("events", after=c.call("snapshot")["watermark"])["events"]


def test_agent_scope_and_takeover(c):
    token = c.service.grant(1)
    a = Client(c.service, c.service.agent(token))
    assert "runs" not in a.call("snapshot")
    changes = [a.set("305[K]")]
    assert a.call("preview", base=1, changes=changes) == c.call("preview", base=1, changes=changes)
    with pytest.raises(Error, match="forbidden"):
        a.apply(changes)
    with pytest.raises(Error, match="forbidden"):
        a.call("solve", base=1, study=c.ids["std1"], key="bad")
    p = a.apply(changes, op="propose")
    with pytest.raises(Error, match="budget"):
        a.apply(changes, key="again", op="propose")
    c.service.revoke(token)
    with pytest.raises(Error, match="forbidden"):
        a.call("snapshot")
    assert c.call("snapshot")["revision"] == 1
    # Revocation stops future agent actions. Human review survives.
    receipt = c.call("adopt", proposal=p["proposal"], plan=p["plan"], key="ok", base=1)
    assert receipt["revision"] == 2 and c.call("snapshot")["inputs"]["T0"]["si"] == 305
    a = Client(c.service, c.service.agent(c.service.grant(2)))
    p = a.apply(changes, base=2, op="propose")
    c.call("reject", proposal=p["proposal"], plan=p["plan"], base=2, key="no")
    with pytest.raises(Error, match="proposal-conflict"):
        c.call("adopt", proposal=p["proposal"], plan=p["plan"], base=2, key="late")


def test_ownership_relocation_and_fork(c, tmp_path):
    ws = c.service
    with pytest.raises(Error, match="writer-busy"):
        Service(ws.root)
    with ws.fork(tmp_path/"fork", 1) as fork:
        assert fork.project != ws.project and fork.lineage["project"] == ws.project
        assert Client(fork).ids == c.ids
    c.apply([c.set("310[K]")])
    with pytest.raises(Error, match="stale"):
        ws.export_copy(tmp_path/"x.esm", 1)
    ws.export_copy(tmp_path/"x.esm", 2)
    with pytest.raises(Error, match="destination-exists"):
        ws.export_copy(tmp_path/"x.esm", 2)
    ws.close()
    shutil.copytree(ws.root, tmp_path/"raw")
    with pytest.raises(Error, match="unverified-copy"):
        Service(tmp_path/"raw")
    ws.root.rename(tmp_path/"moved")
    with Service(tmp_path/"moved") as reopened:
        assert reopened.project == ws.project and Client(reopened).ids == c.ids
        (reopened.root/"writer.lock").unlink()
        with pytest.raises(Error, match="ownership-lost"):
            reopened.export_copy(tmp_path/"bad.esm", 2)


def archive(model, entries=()):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("model.json", json.dumps(model))
        for name, data in entries:
            z.writestr(name, data)
    return stream.getvalue()


@pytest.mark.parametrize("value,reason", [("310[K]", None), ("2[m]", "dimension"), ("missing", "unknown-symbol")])
def test_legacy_import_execution(tmp_path, value, reason):
    model = domain.reference()
    model.by_tag("init2").props["T0"] = value
    raw = dict(root=model.root.to_dict())
    with Service.import_copy(tmp_path/"opened", archive(raw)) as service:
        c = Client(service)
        assert c.call("describe", node=c.ids["init2"], base=1)["fields"][0]["value"] == value
        assert service.lineage["format"] == 1
        if reason:
            assert c.call("snapshot")["diagnostics"][0]["error"] == reason
            with pytest.raises(Error, match=reason):
                c.call("preflight", base=1)
            for operation in ("mesh", "solve"):
                with pytest.raises(Error, match=reason):
                    c.call(operation, base=1, study=c.ids["std1"], key=operation)
            assert c.call("snapshot")["runs"] == []
        rev = c.apply([c.set("20[degC]")])["revision"]
        assert c.call("preflight", base=rev)["inputs"]["T0"]["si"] == 293.15
        service.export_copy(tmp_path/"export.esm", rev)
        with Service.import_copy(tmp_path/"new", (tmp_path/"export.esm").read_bytes()) as fresh:
            assert fresh.project != service.project and fresh.lineage["format"] == 2
        native, work = project.load(str(tmp_path/"export.esm"))
        assert native.by_tag("init2").get("T0") == "20[degC]"
        project.discard_workdir(work)


def test_bad_archives_never_replace_project(c, tmp_path, monkeypatch):
    raw = domain.reference().to_dict()
    sym = zipfile.ZipInfo("manifest.json")
    sym.external_attr = stat.S_IFLNK << 16
    bad = [b"bad", b"0"*(ingest.LIMIT+1), archive(dict(raw, schema=17)), archive(dict(raw, root={}))]
    for name in ("../x", "/x", "Model.json", "assets/m.stp", "work/mesh.npz", sym):
        bad.append(archive(raw, [(name, "{}")]))
    bad.append(archive(raw, [("manifest.json", "1"*ingest.LIMIT)]))
    bad.append(archive(raw, [("manifest.json", '{"format":2,"files":{"work/m":{}}}')]))
    with pytest.warns(UserWarning):
        bad.append(archive(raw, [("model.json", "{}")]))
    model = domain.reference()
    model.by_tag("ext1").props["input"] = ["missing"]
    bad.append(archive(model.to_dict()))
    model.studies()[0].props["backend"] = "openfoam"
    bad.append(archive(model.to_dict()))
    for blob in bad:
        with pytest.raises(Error):
            Service.import_copy(tmp_path/"broken", blob)
        assert not (tmp_path/"broken").exists()
    monkeypatch.setattr(ingest.subprocess, "run", lambda *a, **kw: ingest.subprocess.CompletedProcess([], -9))
    with pytest.raises(Error, match="import-interrupted"):
        Service.import_copy(tmp_path/"broken", archive(raw))
    assert c.call("snapshot")["revision"] == 1


def test_atomic_save_and_inspection(c, tmp_path, monkeypatch):
    import os

    view = Service.inspect(c.service.root)
    assert view["read_only"] and view["model_hash"] == c.call("snapshot")["model_hash"]
    destination = tmp_path/"transfer.esm"

    def interrupted(*args):
        raise OSError("before link")

    with monkeypatch.context() as patch:
        patch.setattr(os, "link", interrupted)
        with pytest.raises(OSError, match="before link"):
            c.service.export_copy(destination, 1)
    assert not destination.exists() and Service.inspect(c.service.root) == view
    with c.service.tx() as db:
        db.execute("UPDATE revisions SET hash='broken'")
    with pytest.raises(Error, match="corrupt-revision"):
        Service.inspect(c.service.root)


def test_no_bypass_by_overwriting_bad_typed_edit(c):
    with pytest.raises(Error, match="duplicate-target"):
        c.apply([c.set("2[m]"), c.set("300[K]")])
