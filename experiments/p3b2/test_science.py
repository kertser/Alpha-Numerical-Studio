import pytest

from experiments.p3b1.test_model import Editor
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


class Author(Editor):
    def science(self):
        return self.call("science", base=self.base)

    def prepare(self):
        self.shape = self.build()
        self.edit("prepare", build=self.shape["build"])

    def assign(self, kind, numbers=None, node=None, library=None, named=None, **fields):
        return self.edit("assign", build=self.shape["build"], kind=kind, numbers=numbers or [],
                         library=library, fields=fields, node=node, named=named)

    def interface(self, kind):
        return self.edit("interface", kind=kind)

    def size(self, h="10[mm]"):
        return self.assign("mesh.size", hmax=h, hmin=h+"/2", hcurve="0.2")

    def block(self):
        self.edit("component", dimension="3D")
        self.edit("parameters", rows=[dict(name="length", expr="100[mm]")])
        self.insert("block", w="length", d="20[mm]", h="10[mm]")
        self.prepare()

    def heat(self):
        self.block()
        self.interface("ht")
        self.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        for x, temp in [(0, "310[K]"), (.1, "290[K]")]:
            ids = [i["number"] for i in self.shape["entities"]["boundary"]
                   if abs(i["bounds"][0]-x) < 1e-10 and abs(i["bounds"][3]-x) < 1e-10]
            self.assign("ht.temperature", ids, T0=temp)
        self.size()
        self.interface("stationary")


@pytest.fixture
def author(tmp_path):
    with Service.blank(tmp_path/"new") as service:
        yield Author(service)


def test_author(author):
    a = author
    a.heat()
    assert a.science()["diagnostics"] == []
    with pytest.raises(Error, match="dimension"):
        a.assign("ht.temperature", [1], T0="2[m]")
    a.assign("ht.temperature", [1], T0="300[K]")
    assert "Conflict" in str(a.science()["diagnostics"])
    a.call("undo", base=a.base, key=uid())
    a.refresh()
    assert not a.science()["diagnostics"]
    a.edit("parameters", rows=[dict(name="length", expr="120[mm]")])
    assert a.science()["diagnostics"] == ["stale-geometry"]
    a.prepare()
    assert "Reassign" in str(a.science()["diagnostics"])
    view = a.science()
    issue = next(
        ref for index, ref in view["issue_refs"].items()
        if view["diagnostics"][int(index)].startswith("Reassign") and ref["code"] == "assignment-review"
    )
    assert issue["node"] in {row["node"] for row in view["rows"] if row.get("review")}
    assert issue["field"] == "selection"


def test_geometry_selection_changes_require_assignment_review_without_remeshing(author):
    a = author
    a.edit("component", dimension="2D")
    a.insert("rectangle", w="100[mm]", h="40[mm]")
    left = a.insert("boxsel", level="boundary", xmax="20[mm]")
    bottom = a.insert("boxsel", level="boundary", ymax="10[mm]")
    combined = a.insert("setsel", level="boundary", operation="union", sets=[left, bottom])
    a.edit("rename", node=combined, label="Heated edges")
    a.prepare()
    a.interface("ht")
    a.interface("stationary")
    a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
    a.size()
    name, = [key for key, value in a.science()["named"].items() if value["label"] == "Heated edges"]
    heat = a.assign("ht.temperature", named=name, T0="310[K]")
    before = a.science()
    mesh = run_job(a, "generate-mesh", component=before["component"])
    old = before["named"][name]["numbers"]
    a.edit("configure", node=combined, fields=dict(sets=[left], operation="union", level="boundary"))
    a.prepare()
    view = a.science()
    assert view["mesh"] == mesh["run"]
    assert view["inventory"] == before["inventory"] and len(view["named"][name]["numbers"]) == 1
    row, = [row for row in view["rows"] if row["node"] == heat]
    assert row["review"]["named"] == name and row["review"]["entities"] == old and not row["selection"]["entities"]
    a.assign("ht.temperature", named=name, node=heat, T0="310[K]")
    assert a.science()["diagnostics"] == []
    row, = [row for row in a.science()["rows"] if row["node"] == heat]
    assert row["selection"]["entities"] == view["named"][name]["numbers"]


def test_planar_ball_selection_keeps_compatible_mesh_and_reviewed_temperature(author):
    a = author
    a.edit("component", dimension="2D")
    a.insert("rectangle", w="100[mm]", h="40[mm]")
    disk = a.insert("ballsel", y="20[mm]", r="1[mm]")
    a.prepare()
    a.interface("ht")
    a.interface("stationary")
    a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
    a.size()
    view = a.science()
    selection, = [name for name, entry in view["named"].items() if entry["label"] == "Ball Selection 1"]
    assert len(view["named"][selection]["numbers"]) == 1
    condition = a.assign("ht.temperature", named=selection, T0="316[K]")
    mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
    solve = run_job(a, "compute", study=view["study"], mesh=mesh)
    a.edit("configure", node=disk, fields=dict(r="60[mm]"))
    a.prepare()
    view = a.science()
    assert view["mesh"] == mesh and len(view["named"][selection]["numbers"]) == 3
    row, = [row for row in view["rows"] if row["node"] == condition]
    assert row["review"]["named"] == selection and row["fields"]["T0"] == "316[K]"
    assert not row["selection"]["entities"]
    result = solve["result"]
    field, = [field for field in result["fields"] if field["name"] == "temperature"]
    address = dict(run=solve["run"], revision=solve["revision"], artifact=result["source"]["artifact"],
                   field=field["name"], mesh=field["mesh"], checksum=field["hash"])
    archived, = a.call("nodal-statistics", **address)["integration"]["named"]
    assert archived["label"] == "Ball Selection 1" and len(archived["numbers"]) == 1
    selected = dict(label=archived["label"], checksum=archived["checksum"])
    spec = dict(kind="integral", source=dict(address, name=field["name"], derived=False),
                level="boundary", entities=archived["numbers"], revolved=False, selection=selected)
    saved = a.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Original heated edge", spec=spec)
    restored, = a.call("analyses")["analyses"]
    assert saved["spec"] == restored["spec"]
    value = a.call("evaluate-analysis", spec=restored["spec"])
    assert value["named_selection"] == selected
    assert value["measure"] == pytest.approx(.04) and value["mean"] == pytest.approx(316.)
    with pytest.raises(Error, match="integration-named-selection"):
        a.call("evaluate-analysis", spec=dict(spec, entities=view["named"][selection]["numbers"]))


def test_guided_model_can_create_and_reopen_planar_physics_before_geometry(tmp_path):
    path = tmp_path/"guided"
    with Service.blank(path) as service:
        a = Author(service)
        catalogue = {record["dimension"]: record["options"] for record in a.science()["guided"]}
        assert any(option["interfaces"] == ["optics"] for option in catalogue["3D"])
        assert all(option["interfaces"] != ["optics"] for option in catalogue["2D"])
        with pytest.raises(Error, match="incompatible-guided-model"):
            a.edit("guided-model", dimension="2D", interfaces=["es"], study="time")
        a.edit("guided-model", dimension="2D", interfaces=["es"], study="stationary")
    with Service(path) as service:
        a = Author(service)
        assert not a.science()["ready"]
        assert not a.science().get("guided")
        assert {"physics.es", "study.stationary"} <= {node["kind"] for node in a.snap["nodes"]}
        a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        assert a.science()["ready"]
        assert a.science()["formulations"]["es"]["dimension"] == 2


def test_definitions(author):
    a = author
    a.block()
    f = a.edit("define", kind="func.analytic", name="grow", expression="x*length")
    assert a.call("sample", base=a.base, node=f, start="0", end="2", count=3)["y"] == [0, .1, .2]
    table = [dict(x="0[s]", y="300[K]"), dict(x="2[s]", y="310[K]")]
    g = a.edit("define", kind="func.interp", name="data", table=table)
    assert a.call("sample", base=a.base, node=g, start="0[s]", end="2[s]", count=3)["y"] == [300, 305, 310]
    with pytest.raises(Error, match="outside-table"):
        a.call("sample", base=a.base, node=g, start="0[s]", end="3[s]", count=3)
    a.edit("define", kind="variables", name="hot", expression="330[K]")
    a.interface("ht")
    a.assign("ht.temperature", [1], T0="hot")
    a.assign("material", [1], k="10[W/(m*K)]")
    assert "needs rho, Cp" in str(a.science()["diagnostics"])


def run_job(a, op, **kwargs):
    import time
    args = dict(base=a.base, key=uid(), **kwargs)
    receipt = a.call(op, **args)
    assert a.call(op, **args) == receipt
    deadline = time.monotonic()+600
    while time.monotonic() < deadline:
        row = a.call("run", run=receipt["run"])
        if row["status"] not in ("queued", "running"):
            assert row["status"] == "completed", (row["status"], row.get("failure"))
            return row
        time.sleep(.2)
    raise TimeoutError()


def test_native(author):
    a = author
    a.heat()
    view = a.science()
    mesh = run_job(a, "generate-mesh", component=view["component"])
    solve = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    result = solve["result"]
    assert abs(result["values"]["volume_mean"]-300) < 1e-5
    assert result["convergence"] == "converged", result["criteria"]
    assert result["source"]["mesh_hash"] == mesh["result"]["artifact"]
    assert solve["intent"]["output_schedule"] == view["output_schedule"] == dict(kind="stationary", count=1)
    temperature = next(field for field in result["fields"] if field["name"] == "temperature")
    address = dict(run=solve["run"], revision=solve["revision"], artifact=result["source"]["artifact"],
                   mesh=temperature["mesh"], checksum=temperature["hash"],
                   field="temperature", name="temperature", derived=False)
    spec = dict(kind="profile", source=address, reference=address,
                start_m=[-.03, .01, .005], end_m=[.13, .01, .005], count=5)
    saved_args = dict(analysis=uid(), key=uid(), previous=0, title="Temperature profile", spec=spec)
    saved = a.call("save-analysis", **saved_args)
    assert a.call("save-analysis", **saved_args) == saved
    with pytest.raises(Error, match="stale-analysis"):
        a.call("save-analysis", **dict(saved_args, key=uid()))
    assert a.call("snapshot")["revision"] == a.base
    a.size("5[mm]")
    assert a.call("run", run=solve["run"])["historical"]
    assert a.call("analyses")["analyses"] == [saved]
    profile = a.call("evaluate-analysis", spec=saved["spec"])
    assert profile["coverage"] == 3
    assert profile["comparison"][0]["difference"] is None
    assert profile["comparison"][-1]["relative_percent"] is None
    middle = profile["comparison"][2]
    assert middle["a"] == pytest.approx(300)
    assert middle["difference"] == middle["relative_percent"] == 0
    a.call("remove-analysis", analysis=saved["analysis"], previous=saved["version"], key=uid())
    assert a.call("analyses")["analyses"] == []
    with pytest.raises(Error, match="stale-mesh"):
        a.call("compute", base=a.base, key=uid(), study=view["study"], mesh=mesh["run"])


def test_named_scope_and_incomplete(author):
    from copy import deepcopy
    from studio.engineering import science, domain
    from studio.engineering.storage import load

    a = author
    a.block()
    build = a.build()
    a.edit("selection", name="Hot", build=build["build"], level="boundary", numbers=[1])
    a.prepare()
    a.interface("ht")
    with pytest.raises(Error, match="missing-target"):
        a.assign("ht.temperature", [91], T0="310[K]")
    with pytest.raises(Error, match="stale-selection"):
        a.assign("material", named="Hot", library="Copper")
    with pytest.raises(Error, match="stale-topology"):
        a.edit("assign", kind="material", build=build["build"], numbers=[1], library="Copper")
    a.assign("ht.temperature", named="Hot", T0="310[K]")
    a.assign("material", [1], library="Copper", k="12[W/(m*K)]")
    a.size()
    a.assign("local.size", [1], hmax="7[mm]")
    view = a.science()
    with pytest.raises(Error, match="incomplete-model"):
        a.call("compute", base=a.base, key=uid(), study=uid(), mesh=uid())
    with pytest.raises(Error, match="malformed"):
        a.edit("interface", kind="unknown-study")
    with pytest.raises(Error, match="unsupported-combination"):
        a.edit("interface", kind="eigen")
    with a.s.tx(False) as db:
        _, state = load(db)
    m = domain.model_at(state)
    assert m.by_tag("temp1").selection.entities == [1]
    assert m.by_tag("mat1").meta["source"]["overrides"] == ["k"]
    scope = deepcopy(state["science"])
    scope["entities"]["boundary"][1]["signature"] = scope["entities"]["boundary"][0]["signature"]
    from studio.engineering.contracts import Assignment
    bad = Assignment(op="assign", kind="ht.temperature", build=scope["source"]["build"], numbers=[1])
    with pytest.raises(Error, match="ambiguous-selection"):
        science.members(state, scope, bad, "boundary")
    a.interface("stationary")
    with a.s.tx(False) as db:
        _, state = load(db)
    m = domain.model_at(state)
    m.studies()[0].props["backend"] = "openfoam"
    assert "Incompatible study or backend" in science.issues(state, m)
    a.edit("forget", name="Hot")
    with pytest.raises(Error, match="stale-selection"):
        a.assign("ht.temperature", named="Hot", T0="300[K]")
    assert next(r for r in a.science()["rows"] if r["kind"] == "ht.temperature")["selection"]["entities"] == [1]


def test_bad_connectivity_and_field():
    from types import SimpleNamespace
    import numpy as np
    from studio.engineering import fields, native
    from studio.engineering.contracts import digest

    bad = np.arange(10)[None, :]
    mesh = SimpleNamespace(nodes=np.zeros((10, 3)), sdim=3, order=2, bulk={1: [(11, bad)]}, bnd={},
                           geometry=SimpleNamespace(numbers={"domain": [1], "boundary": []}))
    for index in (-1, 1, 10):
        bad[0, 0] = index
        with pytest.raises(Error, match="invalid-connectivity"):
            native.validate(mesh)
    samples = np.arange(3, dtype=float)
    record = dict(name="pressure", unit="Pa", components=[], association="point", alias="p",
                  hash=digest(samples.tobytes()))
    fields.validate(record, samples, 3)
    for change in (dict(unit="K"), dict(association="face"), dict(hash="0"*64)):
        with pytest.raises(Error, match="field-mismatch"):
            fields.validate({**record, **change}, samples, 3)


def test_cancel_and_recover(author, monkeypatch):
    from studio.engineering import jobs
    a = author
    a.block()
    a.size()
    launch = jobs.dispatch

    def stop_before_start(root, receipt, fds):
        a.call("stop", run=receipt["run"], key=uid())
        launch(root, receipt, fds)

    monkeypatch.setattr(jobs, "dispatch", stop_before_start)
    receipt = a.call("generate-mesh", component=a.ids["comp1"], base=a.base, key=uid())
    root = a.s.root
    a.s.close()
    import time
    with Service(root) as reopened:
        b = Author(reopened)
        for _ in range(150):
            job = b.call("run", run=receipt["run"])
            if job["status"] not in jobs.ACTIVE:
                break
            time.sleep(.2)
        assert job["status"] == "cancelled" and job["stop_requested"] and not b.science()["mesh"]


def test_independent_mesh(author):
    from web.scene import Scene, render_data

    a = author
    a.block()
    a.size()
    job = run_job(a, "generate-mesh", component=a.ids["comp1"])
    result = job["result"]
    assert result["asset"]["native"] == result["artifact"] and result["asset"]["order"] == 2
    req = dict(version=1, project=a.s.project, op="scene", revision=a.base, run=job["run"], artifact=result["artifact"])
    a.edit("clear-mesh", node=a.ids["mesh1"])
    assert not a.science()["mesh"]
    a.call("undo", base=a.base, key=uid())
    a.refresh()
    assert a.science()["mesh"] == job["run"]
    assert len(render_data(a.s, Scene(**req))) > len(render_data(a.s, Scene(**req, worst=0)))
    with a.s.tx() as db:
        db.execute("UPDATE jobs SET artifact=? WHERE run=?", (b"bad", job["run"]))
    with pytest.raises(Error, match="integrity"):
        a.call("run", run=job["run"])
    with pytest.raises(Error, match="unavailable"):
        a.s.artifact(dict(version=1, project=a.s.project, run=job["run"], artifact=result["artifact"]))


def test_disconnected_solids(author):
    a = author
    a.edit("component", dimension="3D")
    a.insert("block")
    a.insert("block", x="2[m]")
    a.prepare()
    air = a.assign("material", [1, 2], library="Air")
    a.interface("ht")
    a.interface("ec")
    a.interface("mp.jh")
    a.interface("stationary")
    with pytest.raises(Error, match="unsupported-library"):
        a.assign("material", [1, 2], library="Air")
    assert any(issue["node"] == air and issue["field"] == "sigma"
               for issue in a.science()["issue_refs"].values())
    a.assign("material", [1, 2], node=air, library="Copper")
    faces = {i: [f["number"] for f in a.shape["entities"]["boundary"] if f["up"] == [i]] for i in (1, 2)}
    a.assign("ht.temperature", faces[1][:1], T0="310[K]")
    a.assign("ec.ground", faces[1][:1])
    a.assign("ec.pot", faces[1][1:2], V0="0.01[V]")
    issues = a.science()["diagnostics"]
    assert len(issues) == 2 and all("[2]" in p for p in issues)
    a.assign("ht.temperature", faces[2][:1], T0="290[K]")
    a.assign("ec.ground", faces[2][:1])
    assert not a.science()["diagnostics"]


def test_fork_requires_local_review(author, tmp_path):
    a = author
    a.heat()
    with a.s.fork(tmp_path/"copy", a.base) as fork:
        b = Author(fork)
        assert not b.science()["ready"]
        b.prepare()
        assert sum("Reassign" in issue for issue in b.science()["diagnostics"]) == 3
        assert not b.science()["runs"]
    assert not a.science()["diagnostics"]


def test_owner_quantities_and_catalogue(author):
    a = author
    a.block()
    a.interface("ht")
    a.interface("ec")
    for kind, key, expr, expected in [
            ("ht.temperature", "T0", "310", 310), ("ht.temperature", "T0", "25[degC]", 298.15),
            ("ht.temperature", "T0", "-10[degC]", 263.15), ("ec.pot", "V0", "20[mV]", .02),
            ("local.size", "hmax", "0.005[m]", .005)]:
        node = a.assign(kind, [1], **{key: expr})
        row = next(r for r in a.science()["rows"] if r["node"] == node)
        assert row["evaluated"][key]["si"] == pytest.approx(expected)
    for wrong in ("1+2", "1[m]", "length", "sin(1)", "1[K]+1[m]"):
        with pytest.raises(Error):
            a.assign("ht.temperature", [1], T0=wrong)
    info = a.science()
    assert len([m for m in info["catalogue"] if m["assignable"]]) == 12
    assert info["materials"]["Copper"]["k"] == "400"
    assert {p["kind"] for p in info["physics"] if p["admitted"]} == {"ht", "ec", "mp.jh"}
    assert all(not p["admitted"] for p in info["physics"] if p["status"] != "Available")
    assert "sqrt()" in {s["name"] for s in info["symbols"]}


@pytest.mark.parametrize("physics", ["heat", "joule"])
def test_wizard_is_atomic(author, physics):
    a = author
    a.edit("component", dimension="3D")
    a.insert("block")
    shape = a.build()
    before = a.base
    a.edit("wizard", physics=physics, stationary=True, build=shape["build"])
    assert a.base == before+1
    view = a.science()
    assert view["study"] and view["ready"]
    assert ("mp.jh" in {row["kind"] for row in view["rows"]}) == (physics == "joule")
    a.call("undo", base=a.base, key=uid())
    a.refresh()
    assert not a.science()["ready"]


def test_owner_display_units(author):
    def switch(expr, source, target):
        return author.call("display-value", base=author.base, expression=expr,
                           source_unit=source, target_unit=target)["expression"]
    assert float(switch("310", "K", "degC")) == pytest.approx(36.85)
    assert switch("depth", "m", "mm") == "depth"
    assert switch("0.005[m]", "m", "mm") == "0.005[m]"
    assert switch("0.005", "m", "mm") == "5"
    assert switch("20", "mV", "V") == "0.02"
    assert switch("-1", "MPa", "N/m^2") == "-1000000"
    with pytest.raises(Error, match="dimension"):
        switch("1", "K", "m")


def test_published_functions_have_real_model_time_evaluation(author):
    import math
    from studio.engineering import definitions, modeling
    symbols = author.science()["symbols"]
    functions = [s["name"][:-2] for s in symbols if s["name"].endswith("()")]
    assert set(functions) == set(modeling.UNARY)
    for name in functions:
        expression = f"{name}(0.5)"
        expected = (abs if name == "abs" else getattr(math, name))(.5)
        assert modeling.expression(expression, {}, {}, "arg") == pytest.approx(expected)
        assert definitions.scalar(expression, ({}, {}))[0] == pytest.approx(expected)
    for text in ["exp(1[m])", "sin(1[s])", "f(1)", "sqrt(-1)", "tanh(" * 32 + "1" + ")" * 32]:
        with pytest.raises(Error):
            definitions.scalar(text, ({}, {}))


def test_pending_physics(author):
    a = author
    assert any(i["kind"] == "ht" for i in a.science()["interfaces"])
    a.interface("ht")
    assert not a.science()["ready"]
    assert not any(i["kind"] == "ht" for i in a.science()["interfaces"])
    a.insert("block", w="1[m]", d="1[m]", h="1[m]")
    a.prepare()
    assert any(item["kind"] == "ht.temperature" for item in a.science()["assignments"])
