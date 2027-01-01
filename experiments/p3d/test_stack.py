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
        a = Author(service)
        fields = {field["name"]: field for field in result["fields"]}
        for name, sign in (("electrode_current", 1.), ("electrolyte_current", -1.)):
            record = fields[name]
            origin = dict(**addr, field=name, mesh=record["mesh"], checksum=record["hash"], name="y", derived=False)
            flux = a.call("evaluate-analysis", spec=dict(kind="integral", source=origin, level="boundary", entities=[shared], revolved=False))
            assert flux["outward"]["unit"] == "A/m"
            assert flux["outward"]["value"] == pytest.approx(sign*.01*expected, rel=.002)
        for name, edge in (("phil", top), ("phis", bottom)):
            field = fields[name]
            assert field["regions"] == edge["up"]
            query = dict(**addr, mesh=field["mesh"], field=name, checksum=field["hash"])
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


def test_spatial_step_electrode(tmp_path):
    """Analytical nonlinear interfacial current with distinct solid and liquid potentials."""
    from experiments.p3b1.test_cad import upload
    from studio.core import geometry

    model = tmp_path/"electrode-cell.step"
    with geometry.session("STEP electrode cell") as gmsh:
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        gmsh.model.occ.addBox(0, 0, -1, 10, 7, 1)
        gmsh.model.occ.addBox(0, 0, 0, 10, 7, 5)
        gmsh.model.occ.synchronize()
        gmsh.write(str(model))
    with Service.blank(tmp_path/"electrode") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.interface("cd")
        a.insert("import", file=upload(a, model.read_bytes()))
        a.prepare()
        a.interface("stationary")
        faces = a.shape["entities"]["boundary"]
        bottom, = [face for face in faces if np.allclose(face["bounds"][2::3], -.001)]
        top, = [face for face in faces if np.allclose(face["bounds"][2::3], .005)]
        shared, = [face for face in faces if len(face["up"]) == 2]
        metal, = bottom["up"]
        electrolyte, = top["up"]
        assert shared["measure"] == pytest.approx(7e-5)
        a.assign("material", [metal], sigma="1[S/m]")
        a.assign("material", [electrolyte], sigma="20[S/m]")
        a.assign("cd.electrode", [metal])
        a.assign("cd.epot", [bottom["number"]], phis0=".3[V]")
        a.assign("cd.pot", [top["number"]], phil0="0[V]")
        assert any("shared faces" in problem for problem in a.science()["diagnostics"])
        a.edit("assign", kind="cd.ies", variant="bv", numbers=[shared["number"]], build=a.shape["build"],
               fields=dict(Eeq="0", i0="20[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        a.size("2.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        run = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        verify_spatial_step_electrode(a, run, bottom, top, shared)
        materials = {tuple(row["selection"]["entities"]): row["node"]
                     for row in view["rows"] if row["kind"] == "material"}
        a.interface("ht")
        a.interface("mp.ech")
        for face, sigma in ((bottom, "1[S/m]"), (top, "20[S/m]")):
            domains = face["up"]
            a.assign("material", domains, node=materials[tuple(domains)], sigma=sigma,
                     k="1[W/(m*K)]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        a.assign("ht.temperature", [bottom["number"], top["number"]], T0="293.15[K]")
        a.edit("assign", kind="mp.ech", variant="stack", build=a.shape["build"], fields={})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["mesh"] == mesh["run"]
        assert view["coupling"] == dict(minimum=60, iterations=120, tolerance=1e-9, relaxation=.35)
        a.edit("configure-solver", study=view["study"], interface="cd", nonlinear=1e-11)
        heated = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        verify_spatial_heated_stack(a, heated, shared["measure"])


def verify_spatial_step_electrode(a, run, bottom, top, shared):
    from studio.engineering.fields import solution_archive

    service = a.s
    metal, = bottom["up"]
    electrolyte, = top["up"]
    result = run["result"]
    assert result["convergence"] == "converged"

    # The two bulk resistances and Butler–Volmer overpotential add to the voltage.
    resistance = .001 + .005/20
    lower, upper = 0., .3/resistance
    for _ in range(80):
        trial = .5*(lower+upper)
        drop = resistance*trial + 2/f*math.asinh(trial/40)
        if drop > .3:
            upper = trial
        else:
            lower = trial
    density = (lower+upper)/2
    current = density*shared["measure"]
    interface, = result["electrodes"]
    assert interface["current_A"] == pytest.approx(current, rel=1e-5)
    assert "current_A_per_m" not in interface
    source = result["source"]
    blob = service.artifact(dict(version=1, project=service.project, run=run["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        for field, domain in (("phil", electrolyte), ("phis", metal)):
            definition = next(item for item in result["fields"] if item["name"] == field)
            assert definition["regions"] == [domain]
            region = sol._node_mask("domain", [domain])
            z = sol.topo.nodes[region, 2]*sol.scale
            exact = density*(.005-z)/20 if field == "phil" else .3-density*(z+.001)
            np.testing.assert_allclose(sol.evaluate(field, 0)[region], exact, rtol=0, atol=2e-7)
        for field, face, sign in (("phis loads", bottom, 1), ("phil loads", top, -1)):
            mask = sol._node_mask("boundary", [face["number"]])
            reaction = float(sol.arrays(0)[field][mask].sum())
            assert reaction == pytest.approx(sign*current, rel=1e-5)
    for field, domain, sign in (("electrode_current", metal, 1), ("electrolyte_current", electrolyte, -1)):
        record = next(entry for entry in result["fields"] if entry["name"] == field)
        assert record["regions"] == [domain]
        evaluation = dict(field=field, name="z", checksum=record["hash"], derived=False)
        address = dict(run=run["run"], revision=run["revision"], artifact=source["artifact"])
        report = a.call("evaluate-analysis", spec=dict(kind="integral", level="boundary", entities=[shared["number"]],
                        source=dict(address, mesh=record["mesh"], **evaluation), revolved=False))
        assert report["outward"] == {"value": pytest.approx(sign*current, rel=1e-5), "unit": "A"}
        packet = render_data(service, Scene(version=1, project=service.project, op="scene", **address,
                                            evaluation=evaluation, cut=dict(normal=[0, 1, 0], position=.5)))
        header = 4+int.from_bytes(packet[:4], "little")
        metadata = json.loads(packet[4:header])
        xyz = np.frombuffer(packet, "<f8", count=3*metadata["points"], offset=header).reshape(-1, 3)
        assert metadata["domain3D"] == domain
        assert xyz[:, 2].min() == pytest.approx(-.001 if sign > 0 else 0.)
        assert xyz[:, 2].max() == pytest.approx(0. if sign > 0 else .005)
    print("Three-dimensional electrode current", interface["current_A"], "reference", current)


def verify_spatial_heated_stack(a, run, area):
    from studio.engineering.fields import solution_archive

    result = run["result"]
    assert result["convergence"] == "converged"
    current = result["electrodes"][0]["current_A"]
    density = current/area
    metal_span, liquid_span = .001, .005
    length = metal_span + liquid_span
    solid_joule, liquid_joule = density**2, density**2/20
    overpotential = 2/f*math.asinh(density/40)
    surface_heat = density*overpotential
    expected_heat = area*(solid_joule*metal_span+liquid_joule*liquid_span+surface_heat)
    assert expected_heat == pytest.approx(.3*current, rel=1e-6)
    assert result["thermal_reaction"]["outward_W"] == pytest.approx(expected_heat, rel=1e-4)
    budget = result["electrochemical_heat"]
    assert budget["unit"] == "W"
    for key, reference in (("electrode", solid_joule*metal_span), ("electrolyte", liquid_joule*liquid_span),
                           ("activation", surface_heat)):
        assert budget[key] == pytest.approx(reference*area, rel=1e-5)
    assert budget["generated"] == pytest.approx(expected_heat, rel=1e-5)
    source = result["source"]
    blob = a.s.artifact(dict(version=1, project=a.s.project, run=run["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        x = sol.topo.nodes[:, 2]*sol.scale + metal_span
        beyond = np.maximum(0, x-metal_span)
        # Continuous temperature with a negative slope jump of q_interface / k.
        gradient = (.5*solid_joule*length**2+.5*(liquid_joule-solid_joule)*liquid_span**2
                    + surface_heat*liquid_span)/length
        expected = 293.15+gradient*x-.5*solid_joule*x**2-.5*(liquid_joule-solid_joule)*beyond**2-surface_heat*beyond
        temperature = sol.evaluate("T", 0)
        np.testing.assert_allclose(temperature, expected, rtol=0, atol=2e-4)
    print("Stack heat balance", expected_heat, result["thermal_reaction"]["outward_W"],
          "maximum temperature error", float(np.max(abs(temperature-expected))))


@pytest.mark.parametrize("heated", [False, True], ids=["current", "heated"])
def test_revolved_electrode_stack(tmp_path, heated):
    """Two concentric phases with distinct radial potential drops and a kinetic jump."""
    length, inner, interface, outer = .01, .01, .02, .04
    metal_sigma, liquid_sigma, exchange = 10., 20., 20.
    voltage = .25
    area = 2*math.pi*interface*length
    metal_r = math.log(interface/inner)/(2*math.pi*length*metal_sigma)
    liquid_r = math.log(outer/interface)/(2*math.pi*length*liquid_sigma)
    series_r = metal_r + liquid_r
    lo, hi = 0., voltage/series_r
    for _ in range(60):
        mid = (lo+hi)/2
        if 2*exchange*area*math.sinh(.5*f*(voltage-series_r*mid)) > mid:
            lo = mid
        else:
            hi = mid
    bv_current = (lo+hi)/2

    with Service.blank(tmp_path/"annular-stack") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("cd")
        if heated:
            a.interface("ht")
            a.interface("mp.ech")
        a.interface("stationary")
        for lo, hi in ((inner, interface), (interface, outer)):
            a.insert("rectangle", x=f"{lo}[m]", w=f"{hi-lo}[m]", h=f"{length}[m]")
        a.prepare()
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        solid, liquid = [domain["number"] for domain in domains]
        thermal = dict(k="0.1[W/(m*K)]", rho="1000", Cp="800") if heated else {}
        a.assign("material", [solid], sigma=f"{metal_sigma}[S/m]", **thermal)
        a.assign("material", [liquid], sigma=f"{liquid_sigma}[S/m]", **thermal)
        a.assign("cd.electrode", [solid])
        edges = a.shape["entities"]["boundary"]

        def edge_at(radius):
            edge, = [row["number"] for row in edges if np.allclose(row["bounds"][::3], radius, atol=1e-9)]
            return edge

        feed, shared, return_edge = map(edge_at, (inner, interface, outer))
        terminal = a.assign("cd.epot", [feed], phis0=f"{voltage}[V]")
        a.assign("cd.pot", [return_edge], phil0="0[V]")
        conditions = dict(Eeq="0[V]", i0=f"{exchange}[A/m^2]", aa=".5", ac=".5", T="298.15[K]")
        reaction = a.edit("assign", kind="cd.ies", build=a.shape["build"], numbers=[shared],
                          variant="bv" if heated else "linear", fields=conditions)
        if heated:
            a.edit("assign", kind="mp.ech", variant="stack", build=a.shape["build"], fields={})
            a.assign("ht.temperature", [feed, return_edge], T0="300[K]")
        a.size(".9[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]

        def verify(expected, applied):
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            assert result["electrode_geometry"] == "2Daxi"
            surface, = result["electrodes"]
            assert surface["current_A"] == pytest.approx(expected, rel=.001)
            stretch = result["statistics"]
            assert stretch["phis"]["phis"]["minimum"] == pytest.approx(applied-expected*metal_r, abs=.0003)
            assert stretch["phil"]["phil"]["maximum"] == pytest.approx(expected*liquid_r, abs=.0003)
            fields = {field["name"]: field for field in result["fields"]}
            assert fields.keys() >= {"phis", "phil", "electrode_current", "electrolyte_current"}
            for phase, domain, sign in (("electrode_current", solid, 1.), ("electrolyte_current", liquid, -1.)):
                record = fields[phase]
                assert record["unit"] == "A/m^2" and record["regions"] == [domain]
                origin = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                              field=phase, mesh=record["mesh"], checksum=record["hash"], name="x", derived=False)
                flux = a.call("evaluate-analysis", spec=dict(kind="integral", source=origin,
                              level="boundary", entities=[shared], revolved=True))
                assert flux["measure"] == pytest.approx(area)
                assert flux["outward"]["unit"] == "A"
                assert flux["outward"]["value"] == pytest.approx(sign*expected, rel=.002)
            return job

        if heated:
            verify_revolved_stack_heating(a, verify(bv_current, voltage), bv_current, voltage,
                                           resistance=(metal_r, liquid_r), geometry=(length, inner, interface, outer))
            return
        linear_current = voltage/(series_r+1/(exchange*f*area))
        verify(linear_current, voltage)
        a.edit("assign", kind="cd.ies", node=reaction, build=a.shape["build"], numbers=[shared],
               variant="bv", fields=conditions)
        verify(bv_current, voltage)
        a.edit("remove-input", node=terminal)
        a.assign("cd.encd", [feed], in_s=f"{linear_current/(2*math.pi*inner*length)}[A/m^2]")
        a.edit("assign", kind="cd.ies", node=reaction, build=a.shape["build"], numbers=[shared],
               variant="linear", fields=conditions)
        verify(linear_current, voltage)



def verify_revolved_stack_heating(a, job, current, voltage, *, resistance, geometry):
    from studio.engineering.fields import solution_archive

    result = job["result"]
    metal_r, liquid_r = resistance
    length, inside, interface, outside = geometry
    expected_heat = dict(electrode=current**2*metal_r, electrolyte=current**2*liquid_r,
                         activation=current*(voltage-current*(metal_r+liquid_r)), generated=current*voltage)
    heat = result["electrochemical_heat"]
    assert heat["unit"] == "W"
    for key, expected in expected_heat.items():
        assert heat[key] == pytest.approx(expected, rel=.003)
    assert result["thermal_reaction"]["outward_W"] == pytest.approx(expected_heat["generated"], rel=.005)

    source = result["source"]
    address = dict(version=1, project=a.s.project, run=job["run"], artifact=source["artifact"])
    with solution_archive(a.s.artifact(address), source) as sol:
        # In x = log(r/r_inner), bulk losses give piecewise constant curvature.
        # Interface heat gives a downward slope jump on the shared radius.
        x = np.log(sol.topo.nodes[:, 0]*sol.scale/inside)
        shared, end = np.log(np.array([interface, outside])/inside)
        radial_weight = 2*math.pi*length
        a_s = expected_heat["electrode"]/(.1*radial_weight*shared)
        a_l = expected_heat["electrolyte"]/(.1*radial_weight*(end-shared))
        jump = expected_heat["activation"]/(.1*radial_weight)
        span = end-shared
        slope = (.5*a_s*end**2 + .5*(a_l-a_s)*span**2 + jump*span)/end
        beyond = np.maximum(0., x-shared)
        temperature = 300. + slope*x - .5*a_s*x*x - .5*(a_l-a_s)*beyond*beyond - jump*beyond
        np.testing.assert_allclose(sol.arrays(0)["temperature"], temperature, atol=.003, rtol=0)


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
