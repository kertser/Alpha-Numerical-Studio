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
    deadline = time.monotonic()+180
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
    a.size("5[mm]")
    assert a.call("run", run=solve["run"])["historical"]
    with pytest.raises(Error, match="stale-mesh"):
        a.call("compute", base=a.base, key=uid(), study=view["study"], mesh=mesh["run"])
