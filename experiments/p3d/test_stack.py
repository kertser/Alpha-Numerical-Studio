"""Supervised version of the extended solid-electrode series stack."""
import json
import math

import numpy as np
import pytest

from studio.engineering.contracts import Error
from web.scene import Scene, render_data

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from tests.test_electrochemistry import f


@pytest.mark.parametrize("law,terminal", [
    ("linear", "cd.epot"), ("bv", "cd.epot"), ("film_bv", "cd.epot"),
    ("linear", "cd.egnd"), ("linear", "cd.encd"),
])
def test_stack(tmp_path, law, terminal):
    path = tmp_path/"stack"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        metal = a.insert("rectangle", w="10[mm]", h="1[mm]", y="-1[mm]")
        bath = a.insert("rectangle", w="10[mm]", h="5[mm]")
        a.insert("union", input=[metal, bath])
        a.prepare()
        a.interface("stationary")
        edges = a.shape["entities"]["boundary"]
        bottom = min(edges, key=lambda b: b["bounds"][4])
        top = max(edges, key=lambda b: b["bounds"][1])
        shared, = [b["number"] for b in edges if len(b["up"]) == 2]
        a.assign("material", bottom["up"], sigma="1[S/m]")
        a.assign("material", top["up"], sigma="20[S/m]")
        a.assign("cd.electrode", bottom["up"])
        offset = -.5 if terminal == "cd.egnd" else 0.
        drive = {"cd.egnd": {}, "cd.epot": dict(phis0=".5[V]"), "cd.encd": dict(in_s="100[A/m^2]")}
        if law == "linear" and terminal == "cd.epot":
            with pytest.raises(Error, match="exterior-required"):
                a.assign("cd.epot", [shared], phis0=".5[V]")
            with pytest.raises(Error, match="internal-boundary-required"):
                a.assign("cd.ies", [top["number"]], Eeq="0", i0="20", aa=".5", ac=".5", T="298.15")
            wrong = a.assign(terminal, [top["number"]], **drive[terminal])
            assert any("exterior edge of the electrode" in d for d in a.science()["diagnostics"])
            a.assign(terminal, [bottom["number"]], node=wrong, **drive[terminal])
        else:
            a.assign(terminal, [bottom["number"]], **drive[terminal])
        a.assign("cd.pot", [top["number"]], phil0=str(offset))
        assert any("shared edges" in d for d in a.science()["diagnostics"])
        film = dict(Rfilm="5e-4[ohm*m^2]") if law == "film_bv" else {}
        a.edit("assign", kind="cd.ies", variant=law, numbers=[shared], build=a.shape["build"],
               fields=dict(Eeq="0", i0="20[A/m^2]", aa=".5", ac=".5", T="298.15[K]", **film))
        a.size("0.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        if terminal == "cd.epot" and law == "linear":
            a.edit("configure-coupling", study=view["study"], iterations=90, tolerance=1e-10, relaxation=.8)
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        if terminal == "cd.epot" and law == "linear":
            assert result["convergence"] == "converged"
            assert "Steady State Max Iterations = Integer 90" in result["deck"]
            assert "Steady State Convergence Tolerance = Real 1e-10" in result["deck"]
            assert "Steady State Relaxation Factor = Real 0.8" in result["deck"]
        resistance = .001+.005/20+(.0005 if film else 0)
        voltage = 100*(resistance+1/(20*f)) if terminal == "cd.encd" else .5
        expected = voltage/(resistance+1/(20*f))
        if law != "linear":
            lo, hi = 0., .5/resistance
            for _ in range(100):
                mid = (lo+hi)/2
                if 40*math.sinh(.5*f*(.5-resistance*mid)) > mid:
                    lo = mid
                else:
                    hi = mid
            expected = (lo+hi)/2
        print(law, expected*.01, result["electrodes"][0], flush=True)
        assert result["electrodes"][0]["current_A_per_m"] == pytest.approx(.01*expected, rel=1e-5)
        assert result["statistics"]["phis"]["phis"]["minimum"] == pytest.approx(offset+voltage-.001*expected, rel=1e-5)
        assert result["statistics"]["phil"]["phil"]["maximum"] == pytest.approx(offset+.005*expected/20, rel=1e-5)
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for field, edge in zip(result["fields"], (top, bottom), strict=True):
            name = field["name"]
            assert field["regions"] == edge["up"]
            query = dict(**addr, mesh=field["mesh"], field=name, checksum=field["hash"])
            a = Author(service)
            stats = a.call("nodal-statistics", **query)["statistics"][name]
            for k in ("minimum", "maximum"):
                assert stats[k]["value"] == result["statistics"][name][name][k]
                a.call("native-samples", **query, start=stats[k]["node"], count=1)
            other = "phil" if name == "phis" else "phis"
            node = result["statistics"][other][other]["min_node" if other == "phil" else "max_node"]
            with pytest.raises(Error, match="outside-field-domain"):
                a.call("native-samples", **query, start=node, count=1)
            evaluation = dict(field=name, checksum=field["hash"], name=name, derived=False)
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", **addr,
                                                evaluation=evaluation if name == "phis" else None))
            end = 4+int.from_bytes(packet[:4], "little")
            header = json.loads(packet[4:end])
            assert header["source"]["quantity"]["selection"] == f"domain {edge['up'][0]}"
            y = np.frombuffer(packet, dtype="<f8", count=3*header["points"], offset=end).reshape(-1, 3)[:, 1]
            assert (y.min(), y.max()) == pytest.approx((0, .005) if name == "phil" else (-.001, 0))


def test_terminal_effect(tmp_path):
    """Side-fed resistive strip from the extended Wagner–Tobias benchmark."""
    from studio.engineering.fields import solution_archive

    path = tmp_path/"strip"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        metal = a.insert("rectangle", w="50[mm]", h="0.5[mm]", y="-0.5[mm]")
        bath = a.insert("rectangle", w="50[mm]", h="5[mm]")
        a.insert("union", input=[metal, bath])
        a.prepare()
        a.interface("stationary")
        edges = a.shape["entities"]["boundary"]
        top = max(edges, key=lambda b: b["bounds"][1])
        feed, = [b for b in edges if b["bounds"][3] < 1e-7 and b["bounds"][4] < 1e-7]
        shared, = [b["number"] for b in edges if len(b["up"]) == 2]
        a.assign("material", feed["up"], sigma="40[S/m]")
        a.assign("material", top["up"], sigma="10[S/m]")
        a.assign("cd.electrode", feed["up"])
        a.assign("cd.epot", [feed["number"]], phis0="1[V]")
        a.assign("cd.pot", [top["number"]], phil0="0")
        a.edit("assign", kind="cd.ies", variant="linear", numbers=[shared], build=a.shape["build"],
               fields=dict(Eeq="0", i0="25[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.size("1[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x, y = sol.topo.nodes[:, :2].T*sol.scale
            interface = np.abs(y) < 1e-9
            xs = x[interface]
            measured = sol.evaluate("cd.phis", 0)[interface]
            kappa = 1/math.sqrt(40*.0005*(.005/10+1/(25*f)))
            expected = np.cosh(kappa*(.05-xs))/math.cosh(kappa*.05)
            error = max(abs(measured-expected))
            print(error, measured[xs.argmin()], measured[xs.argmax()])
            assert error < .025
            assert measured[xs.argmin()] > 1.25*measured[xs.argmax()]


def test_stack_heating(tmp_path):
    """BV stack from extended, opposite ends cooled, electrolyte Joule heat only."""
    from studio.engineering.fields import solution_archive

    path = tmp_path/"heated"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.interface("ht")
        metal = a.insert("rectangle", w="10[mm]", h="1[mm]", y="-1[mm]")
        bath = a.insert("rectangle", w="10[mm]", h="5[mm]")
        a.insert("union", input=[metal, bath])
        a.prepare()
        a.interface("stationary")
        a.interface("mp.ech")
        a.edit("configure-solver", study=a.science()["study"], interface="cd", nonlinear=1e-11)
        edges = a.shape["entities"]["boundary"]
        bottom = min(edges, key=lambda b: b["bounds"][4])
        top = max(edges, key=lambda b: b["bounds"][1])
        shared, = [b["number"] for b in edges if len(b["up"]) == 2]
        for edge, sigma in [(bottom, "10[S/m]"), (top, "20[S/m]")]:
            a.assign("material", edge["up"], sigma=sigma, k="1[W/(m*K)]", rho="1000", Cp="4180")
        a.assign("cd.electrode", bottom["up"])
        a.assign("cd.epot", [bottom["number"]], phis0="1.5[V]")
        a.assign("cd.pot", [top["number"]], phil0="0")
        a.edit("assign", kind="cd.ies", variant="bv", numbers=[shared], build=a.shape["build"],
               fields=dict(Eeq="0", i0="20[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.assign("ht.temperature", [bottom["number"], top["number"]], T0="293.15[K]")
        assert any("activation" in d for d in a.science()["diagnostics"])
        a.edit("assign", kind="mp.ech", variant="electrolyte", build=a.shape["build"], fields={})
        a.size("0.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["coupling"] == dict(minimum=60, iterations=60, tolerance=1e-9, relaxation=1.)
        with pytest.raises(Error, match="coupling-iteration-minimum"):
            a.edit("configure-coupling", study=view["study"], iterations=59, tolerance=1e-9, relaxation=.9)
        a.edit("configure-coupling", study=view["study"], iterations=80, tolerance=1e-9, relaxation=1)
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        assert Author(service).science()["coupling"] == dict(minimum=60, iterations=80, tolerance=1e-9, relaxation=1)
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            assert sol.meta["convergence"]["ss_maxit"] == 80
            # Current from the series resistance and symmetric Butler–Volmer relation.
            lo, hi = 0., 1.5/.00035
            for _ in range(100):
                mid = (lo+hi)/2
                if 40*math.sinh(.5*f*(1.5-.00035*mid)) > mid:
                    lo = mid
                else:
                    hi = mid
            q = mid**2/20
            y = sol.topo.nodes[:, 1]*sol.scale
            # Piecewise linear / quadratic with continuous flux at the shared edge.
            rise = .5*q*(.005**2*(y+.001)/.006-np.maximum(0, y)**2)
            measured = sol.evaluate("T", 0)
            print(result["electrodes"], mid*.01, measured.max(), 293.15+rise.max(),
                  max(abs(measured-293.15-rise))/rise.max(), result["convergence"])
            assert result["convergence"] == "converged"
            assert result["electrodes"][0]["current_A_per_m"] == pytest.approx(.01*mid, rel=1e-5)
            assert max(abs(measured-293.15-rise))/rise.max() < .001
            assert measured.max() > 293.25
        field, = [r for r in result["fields"] if r["name"] == "electrolyte_heat"]
        assert field["regions"] == top["up"]
        query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"])
        stats = Author(service).call("nodal-statistics", **query, mesh=field["mesh"],
                                    field=field["name"], checksum=field["hash"])["statistics"][field["name"]]
        assert stats["derived"]
        packet = render_data(service, Scene(version=1, project=service.project, op="scene", **query,
                                            evaluation=stats["source"]["evaluation"]))
        header = json.loads(packet[4:4+int.from_bytes(packet[:4], "little")])
        assert header["source"] == stats["source"]
        assert result["statistics"]["electrolyte_heat"]["electrolyte_heat"]["minimum"] == pytest.approx(q, rel=.001)
