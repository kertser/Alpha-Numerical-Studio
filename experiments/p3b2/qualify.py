"""Run from a fresh disposable directory. All authoring goes through Service."""
import json
import sys
import time
from pathlib import Path

import numpy as np

from experiments.p3b1.test_cad import busbar, compare
from studio.core import builder, meshing, sif, tutorial_busbar
from studio.core.results import Solution
from studio.engineering import domain, evidence
from studio.engineering.contracts import digest
from studio.engineering.service import Service

from .test_science import Author, run_job


class Timed(Author):
    def __init__(self, service):
        self.samples = {}
        self.seen = set()
        super().__init__(service)

    def call(self, op, **kw):
        start = time.monotonic()
        result = super().call(op, **kw)
        if "key" in kw:
            if kw["key"] in self.seen:
                op += "-replay"
            self.seen.add(kw["key"])
        self.samples.setdefault(op, []).append(1000*(time.monotonic()-start))
        return result

    def solve(self):
        info = self.science()
        assert not info["diagnostics"], info["diagnostics"]
        start = time.monotonic()
        mesh = run_job(self, "generate-mesh", component=info["component"])
        middle = time.monotonic()
        row = run_job(self, "compute", mesh=mesh["run"], study=info["study"])
        result = row["result"]
        assert result["convergence"] == "converged" and not result["diagnostics"], result["diagnostics"]
        assert result["source"]["mesh_hash"] == mesh["result"]["artifact"]
        self.last = self.s.root/row["attempt"]/"std1"/"sol_0_0"
        return dict(values=result["values"], source=result["source"], stats=mesh["result"]["stats"],
                    mesh_s=middle-start, solve_s=time.monotonic()-middle, convergence=result["convergence"],
                    observed=result["criteria"]["observed"], runtime=row["intent"]["implementation"],
                    profile=row["intent"]["profile"])


def heat(a):
    a.heat()
    rows = []
    for h in [10, 5, 2.5]:
        if rows:
            a.size(f"{h}[mm]")
        row = a.solve()
        sol = Solution(str(a.last))
        x = sol.topo.nodes[:, 0]*sol.scale
        err = abs(sol.evaluate("T", 0)-(310-200*x)).max()
        power = []
        for end, normal in [(0, -1), (.1, 1)]:
            ids = [i for i, blocks in sol.topo.bnd.items() if np.allclose(x[blocks[0][1]], end)]
            assert len(ids) == 1
            power.append(float(normal*sol.integrate("ht.tfluxx", 0, "boundary", ids)))
        row.update(max_error_K=float(err), outward_W=power, net_W=sum(power), h_mm=h)
        print(h, err, power, flush=True)
        assert err < 1e-5 and abs(power[0]+.4) < 1e-5 and abs(power[1]-.4) < 1e-5 and abs(sum(power)) < 1e-5
        rows.append(row)
    assert all(x["stats"]["elements"] < y["stats"]["elements"] for x, y in zip(rows, rows[1:]))
    assert np.ptp([r["outward_W"][1] for r in rows]) < 1e-5
    return rows


def resize(a, width):
    a.edit("parameters", rows=[dict(name=k, expr=f"{width}[mm]" if k == "wbb" else v)
                               for k, v, _ in tutorial_busbar.PARAMS])
    # Reconfirm each sketch corner and face support against its actual rebuilt prefix.
    for n in a.snap["nodes"]:
        if n["support"]:
            seq = [v["node"] for v in a.snap["nodes"] if v["parent"] == n["parent"]]
            scene = a.build(seq[seq.index(n["node"])-1])
            a.edit("configure", node=n["node"], fields={}, support=scene["build"])
    a.prepare()


def normalized(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("!")]


def reference(a, width):
    m = tutorial_busbar.build_model()
    m.by_tag("param").props["table"][3]["expr"] = f"{width}[mm]"
    geo, contacts = domain.geometry_at(width*.001)
    tutorial_busbar.setup_physics(m, geo, contacts)
    for level in ("domain", "boundary", "edge", "point"):
        assert [i["signature"] for i in a.shape["entities"][level]] == [geo.signature(level, i)
                                                                        for i in geo.numbers[level]]
    mesh = meshing.build_mesh(m)
    st = m.studies()[0]
    deck = sif.build_sif(m, st, builder.study_steps(st)[0], mesh.geometry, len(mesh.nodes), save_restart=True).text
    actual = (a.last/"case.sif").read_text()
    assert geo.count("domain") == 7
    assert normalized(deck) == normalized(actual), [(x, y) for x, y in zip(normalized(deck), normalized(actual))
                                                    if x != y][:6]
    topo = Solution(str(a.last)).topo
    np.testing.assert_array_equal(mesh.nodes, topo.nodes)
    for kind in ("bulk", "bnd"):
        expected, found = getattr(mesh, kind), getattr(topo, kind)
        assert expected.keys() == found.keys()
        for region, blocks in expected.items():
            assert len(blocks) == len(found[region]) == 1 and blocks[0][0] == found[region][0][0]
            np.testing.assert_array_equal(blocks[0][1], found[region][0][1])
    return digest(normalized(deck))


def coupled_points(a):
    pinned = json.loads((Path(__file__).parents[1]/"p2/evidence/hardening-sweep.json").read_text())["series"]
    a.shape = busbar(a)
    compare(a, a.shape)
    a.edit("prepare", build=a.shape["build"])
    a.interface("ec")
    a.interface("ht")
    a.interface("mp.jh")
    rows = []
    old = [None]*5
    for width, mean in zip(evidence.WIDTHS, pinned["volume_mean_K"]):
        if rows:
            resize(a, width)
        geo, (left, right, top) = domain.geometry_at(width*.001)
        assert [i["signature"] for i in a.shape["entities"]["boundary"]] == [
            geo.signature("boundary", i) for i in geo.numbers["boundary"]]
        ext = [i for i in geo.exterior_boundaries() if i not in [left, right, top]]
        copper = max(a.shape["entities"]["domain"], key=lambda item: item["measure"])["number"]
        old = [a.assign("material", [copper], old[0], "Copper"),
               a.assign("material", [i for i in geo.numbers["domain"] if i != copper], old[1], "Titanium beta-21S"),
               a.assign("ec.pot", [top], old[2], V0="Vtot"), a.assign("ec.ground", [left, right], old[3]),
               a.assign("ht.heatflux", ext, old[4], h="htc", Text="293.15[K]")]
        if not rows:
            a.assign("mesh.size", hmax="mh", hmin="mh-mh/3", hcurve="0.2")
            a.interface("stationary")
        row = a.solve()
        row.update(width_mm=width, reference_deck=reference(a, width), pinned_mean_K=mean,
                   difference_K=row["values"]["volume_mean"]-mean)
        print(width, row["values"], row["difference_K"], flush=True)
        if rows:
            original = a.call("run", run=rows[0]["source"]["run"])
            assert original["historical"] and original["result"]["values"] == rows[0]["values"]
        (a.s.root/f"{width}.json").write_text(json.dumps(row, indent=2)+"\n")
        rows.append(row)
        yield row


def coupled(a):
    rows = list(coupled_points(a))
    first = rows[0]["values"]
    assert len(rows) == 6 and first["maximum"] > 300 and first["maximum"]-first["minimum"] < 10
    assert all(r["stats"]["elements"] and len(r["observed"]) >= 2 for r in rows)
    assert all(r["values"]["volume_mean"] > s["values"]["volume_mean"] for r, s in zip(rows, rows[1:]))
    return rows


def qualify(folder, case):
    with Service.blank(folder) as service:
        a = Timed(service)
        rows = {"heat": heat, "coupled": coupled}[case](a)
        timing = {k: dict(count=len(v), median=float(np.median(v)), p95=float(np.percentile(v, 95)))
                  for k, v in a.samples.items()}
    start = time.monotonic()
    with Service(folder) as service:
        assert Author(service).base == a.base
        elapsed = time.monotonic()-start
    data = dict(case=case, rows=rows, command_ms=timing, reopen_s=elapsed, physical_validation="unknown")
    (folder/"qualification.json").write_text(json.dumps(data, indent=2)+"\n")


if __name__ == "__main__":
    qualify(Path(sys.argv[1]), sys.argv[2])
