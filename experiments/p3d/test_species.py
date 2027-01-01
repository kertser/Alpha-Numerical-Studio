"""Independent diffusion and advection, species lifecycle and reaction controls."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service
from web.scene import Scene, render_data


def channel_reference(x, time, initial, inlet, outlet, diffusivity, velocity, length=.1):
    """Dirichlet eigenfunction solution after the two reservoirs are connected."""
    rate = velocity / diffusivity

    def steady(positions):
        return inlet + (outlet-inlet)*np.expm1(rate*positions)/np.expm1(rate*length)

    if time is None:
        return steady(x)
    quadrature_points, weights = np.polynomial.legendre.leggauss(96)
    positions = (quadrature_points + 1)*length/2
    wavenumbers = np.pi*np.arange(1, 49)/length
    half_rate = .5*rate
    modes = np.sin(np.outer(wavenumbers, positions))
    amplitudes = modes @ (weights*(initial-steady(positions))*np.exp(-half_rate*positions))
    decay = np.exp(-diffusivity*(wavenumbers**2 + half_rate**2)*time)
    return steady(x) + np.exp(half_rate*x)*(np.sin(np.outer(x,wavenumbers)) @ (amplitudes*decay))


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_two_species_advected_by_computed_flow(tmp_path, dimension):
    with Service.blank(tmp_path / "advected-tracers") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        revolved = dimension == "2Daxi"
        axial = 1 if revolved else 0
        a.interface("spf")
        a.interface("tds")
        a.interface("stationary")
        assert a.science()["add_second_species"]
        a.edit("interface", kind="tds", second_species=True)
        if revolved:
            a.insert("rectangle", x="2.5[mm]", w="10[mm]", h="40[mm]")
        elif dimension == "2D":
            a.insert("rectangle", w="40[mm]", h="10[mm]")
        else:
            a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        view = a.science()
        study = view["study"]
        first, second = [item["node"] for item in view["species"]]
        transport = next(item for item in view["assignments"] if item["kind"] == "tds.tp")
        assert [item["key"] for item in transport["variants"]] == ["flow_supg"]
        a.assign("material", [1], rho="1000", mu=".01")
        initial_flow = dict(ux="0" if revolved else ".002", uy=".002" if revolved else "0", p0="1")
        if dimension == "3D":
            initial_flow["uz"] = "0"
        a.assign("spf.init", **initial_flow)
        faces = a.shape["entities"]["boundary"]
        start, end = [next(face["number"] for face in faces if np.allclose(face["bounds"][axial::3], x, atol=1e-9))
                      for x in (0., .04)]
        a.assign("spf.inlet", [start], U0=".002")
        a.assign("spf.outlet", [end], p0="1[Pa]")
        walls = [face["number"] for face in faces if face["number"] not in (start, end)]
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=walls, variant="slip")
        settings = [(4, 3, 8, 4e-5, .002), (5, 9, 2, 1.6e-4, .002)]

        def assign(owner, kind, numbers=(), variant=None, **values):
            a.edit("assign", kind=kind, build=a.shape["build"], species_interface=owner, numbers=list(numbers),
                   variant=variant, fields=values)

        for owner, (initial, inlet, outlet, diffusivity, _) in zip((first, second), settings, strict=True):
            assign(owner, "tds.tp", D=f"{diffusivity}[m^2/s]", variant="flow_supg")
            assign(owner, "tds.init", c0=str(initial))
            assign(owner, "tds.conc", [start], c0=str(inlet))
            assign(owner, "tds.conc", [end], c0=str(outlet))
        a.size("4[mm]" if dimension == "3D" else "1[mm]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]

        def verify(job, frame=None):
            output = job["result"]["series"][frame] if frame is not None else job["result"]
            source = output["source"]
            fields = {record["name"]: record for record in output["fields"]}
            for name, config in zip(("concentration", "concentration_c2"), settings, strict=True):
                record = fields[name]
                query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], frame=frame,
                             mesh=record["mesh"], field=name, checksum=record["hash"], name=name, derived=False)
                z = .005 if dimension == "3D" else 0
                inlet_point, outlet_point = ([.0075, 0, 0], [.0075, .04, 0]) if revolved else (
                    [0, .005, z], [.04, .005, z])
                report = a.call("evaluate-analysis", spec=dict(kind="profile", source=query, count=33,
                                start_m=inlet_point, end_m=outlet_point))
                points = report["primary"]["samples"]
                x = np.array([point["distance_m"] for point in points])
                numeric = np.array([point["value"] for point in points])
                expected = channel_reference(x, source["quantity"].get("time_s"), *config, length=.04)
                print(f"{name} at {source['quantity'].get('time_s')} s: {max(abs(numeric-expected)):.8g} mol/m^3")
                np.testing.assert_allclose(numeric, expected, atol=.01 if frame is not None else .004, rtol=0)
            velocity = output["statistics"]["velocity"]["xy"[axial]]
            assert velocity["minimum"] == pytest.approx(.002, abs=1e-8)
            assert velocity["maximum"] == pytest.approx(.002, abs=1e-8)
            if dimension != "3D":
                balance = output["elmer_balance"]
                expected_flow = .002 * (np.pi*(.0125**2-.0025**2) if revolved else .01)
                assert balance["unit"] == ("m^3/s" if revolved else "m^2/s")
                for boundary, flow, concentrations in [(start, -expected_flow, (3, 9)),
                                                        (end, expected_flow, (8, 2))]:
                    port, = [row for row in balance["boundaries"] if row["boundary"] == boundary]
                    assert port["outward"] == pytest.approx(flow, rel=5e-6)
                    for key, field, concentration in zip(("c", "c2"), ("concentration", "concentration_c2"),
                                                         concentrations, strict=True):
                        assert port["species"][key]["mixed_mol_m3"] == pytest.approx(concentration)
                        assert port["species"][key]["advective"] == pytest.approx(flow*concentration, rel=5e-6)
                        assert balance["inputs"][field+"_sha256"] == fields[field]["hash"]

        stationary = run_job(a, "compute", study=study, mesh=mesh)
        verify(stationary)
        assert a.science()["study_alternative"]["kind"] == "time"
        a.edit("change-study", study=study, kind="time")
        a.edit("configure-time", study=study, interval="4[s]", outputs=4, substeps=10, bdf="2")
        transient = run_job(a, "compute", study=study, mesh=mesh)
        for frame in range(4):
            verify(transient, frame)
        if dimension != "3D":
            archive = {key: transient["result"]["source"][key] for key in ("run", "revision", "artifact")}
            report = a.call("evaluate-analysis", spec=dict(kind="section-port", source=archive, boundary=end,
                            quantity="mixed-c2"))
            assert report["section_port"]["species"] == ["c", "c2"]
            assert report["section_port"]["unit"] == "mol/m^3"
            for sample, output in zip(report["samples"], transient["result"]["series"], strict=True):
                assert sample["value"] == pytest.approx(2)
                assert sample["section_inputs"] == output["elmer_balance"]["inputs"]
        verify_computed_flow_lifecycle(a, first, second, transient)


def verify_computed_flow_lifecycle(a, first, second, transient):
    before = a.science()
    flow = next(row["node"] for row in before["rows"] if row["kind"] == "physics.spf")
    authored = {row["species_interface"]: row["fields"]["D"] for row in before["rows"] if row["kind"] == "tds.tp"}
    a.edit("remove-input", node=flow)
    view = a.science()
    laws = [row for row in view["rows"] if row["kind"] == "tds.tp"]
    assert [row["variant"] for row in laws] == ["supg", "supg"]
    assert all(row["evaluated"] is None and row["fields"]["D"] == authored[row["species_interface"]] for row in laws)
    assert view["time"]["outputs"] == 4
    assert any(item["kind"] == "spf" for item in view["interfaces"])
    a.interface("spf")
    a.edit("remove-input", node=first)
    surviving, = [row for row in a.science()["rows"] if row["kind"] == "tds.tp"]
    assert surviving["species_interface"] == second and surviving["fields"]["D"] == authored[second]
    assert a.call("run", run=transient["run"])["result"]["series"] == transient["result"]["series"]


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_independent_species_with_prescribed_transport_velocity(tmp_path, dimension):
    with Service.blank(tmp_path / "countercurrent-tracers") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="100[mm]", h="20[mm]")
        else:
            a.insert("block", w="100[mm]", d="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("tds")
        a.edit("interface", kind="tds", second_species=True)
        a.interface("stationary")
        view = a.science()
        x_faces = [[row["number"] for row in a.shape["entities"]["boundary"]
                    if np.allclose([row["bounds"][0], row["bounds"][3]], x, atol=1e-9)] for x in (0, .1)]
        settings = [(5, 3, 10, 1e-4, .003), (7, 11, 4, 4e-4, -.008)]

        def assign(owner, kind, ids=None, **values):
            a.edit("assign", kind=kind, build=a.shape["build"], species_interface=owner, numbers=ids or [], fields=values)

        for item, (_, left, right, diffusivity, velocity) in zip(view["species"], settings, strict=True):
            owner = item["node"]
            vector = dict(ux=f"{velocity}[m/s]", uy="0")
            if dimension == "3D":
                vector["uz"] = "0"
            assign(owner, "tds.tp", D=f"{diffusivity}[m^2/s]", **vector)
            for ids, concentration in zip(x_faces, [left, right], strict=True):
                assign(owner, "tds.conc", ids, c0=str(concentration))
        a.size("5[mm]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        study = view["study"]

        def verify(job, frame):
            output = job["result"]["series"][frame] if frame is not None else job["result"]
            source = output["source"]
            for record, config in zip(output["fields"], settings, strict=True):
                query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], frame=frame,
                             mesh=record["mesh"], field=record["name"], checksum=record["hash"],
                             name=record["name"], derived=False)
                z = 0 if dimension == "2D" else .005
                report = a.call("evaluate-analysis", spec=dict(kind="profile", source=query, count=41,
                                start_m=[0, .01, z], end_m=[.1, .01, z]))
                points = report["primary"]["samples"]
                x = np.array([point["distance_m"] for point in points])
                numeric = [point["value"] for point in points]
                expected = channel_reference(x, source["quantity"].get("time_s"), *config)
                np.testing.assert_allclose(numeric, expected, atol=.023 if frame is not None else .003, rtol=0)

        stationary = run_job(a, "compute", study=study, mesh=mesh["run"])
        verify(stationary, None)
        a.edit("change-study", study=study, kind="time")
        for item, (initial, *_) in zip(view["species"], settings, strict=True):
            assign(item["node"], "tds.init", c0=str(initial))
        a.edit("configure-time", study=study, interval="5[s]", outputs=4, substeps=20, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        transient = run_job(a, "compute", study=study, mesh=mesh["run"])
        for frame in range(4):
            verify(transient, frame)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_independent_dissolved_species(tmp_path, dimension):
    """The same boundary holds different concentrations and the two flux laws use distinct diffusivities."""
    project = tmp_path/"two-tracers"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="100[mm]", h="20[mm]")
        else:
            a.insert("block", w="100[mm]", d="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("tds")
        a.edit("interface", kind="tds", second_species=True)
        a.interface("stationary")
        view = a.science()
        first, second = (item["node"] for item in view["species"])
        assert [item["symbol"] for item in view["species"]] == ["c", "c2"]
        assert view["study_alternative"]["kind"] == "time"
        with pytest.raises(Error, match="independent-species-study-required"):
            a.edit("interface", kind="tds", second_species=True)
        left, right = ([row["number"] for row in a.shape["entities"]["boundary"]
                        if np.allclose([row["bounds"][0], row["bounds"][3]], x, atol=1e-8)]
                       for x in (0, .1))

        def set_input(owner, kind, numbers=None, **fields):
            return a.edit("assign", kind=kind, build=a.shape["build"], species_interface=owner,
                          numbers=numbers or [], fields=fields)

        with pytest.raises(Error, match="species-interface-required"):
            a.assign("tds.conc", left, c0="3")
        for owner, diffusivity, fixed, flux in ((first, .0001, 3, .002), (second, .0004, 7, -.004)):
            velocities = dict(ux="0", uy="0")
            if dimension == "3D":
                velocities["uz"] = "0"
            set_input(owner, "tds.tp", D=str(diffusivity), **velocities)
            set_input(owner, "tds.conc", left, c0=str(fixed))
            set_input(owner, "tds.flux", right, N0=str(flux))
        first_bc = next(r["node"] for r in a.science()["rows"]
                        if r["kind"] == "tds.conc" and r["species_interface"] == first)
        with pytest.raises(Error, match="species-interface-required"):
            a.edit("assign", kind="tds.conc", node=first_bc, build=a.shape["build"],
                   species_interface=second, numbers=left, fields=dict(c0="2"))
        a.edit("configure-solver", study=view["study"], interface="tds", species_interface=second,
               linear="direct")
        assert {s["species_interface"]: s["linear"] for s in a.science()["settings"]} == {
            first: "auto", second: "direct"}
        a.size("15[mm]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        archived = job["result"]
        assert [f["name"] for f in archived["fields"]] == ["concentration", "concentration_c2"]
        for field, intercept, slope in zip(archived["fields"], (3, 7), (20, -10), strict=True):
            assert field["unit"] == "mol/m^3"
            query = dict(run=job["run"], revision=job["revision"], artifact=archived["source"]["artifact"],
                         mesh=field["mesh"], field=field["name"], checksum=field["hash"])
            total = a.call("nodal-statistics", **query)["total"]
            for start in range(0, total, 1024):
                data = a.call("native-samples", **query, start=start, count=min(total-start, 1024))
                rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
                np.testing.assert_allclose(rows[:, 3], intercept+slope*rows[:, 0], atol=1e-8, rtol=0)
            src = dict(query, name=field["name"], derived=False)
            integrated = a.call("evaluate-analysis", spec=dict(
                kind="integral", source=src, revolved=False, level="domain", entities=[]))
            assert integrated["mean"] == pytest.approx(intercept+.05*slope, abs=1e-8)
        spatial = dimension == "3D"
        grid_spec = dict(kind="cartesian-grid", dimension=3 if spatial else 2, source=src,
                         minimum_m=[-.01, -.005, -.0025 if spatial else 0],
                         maximum_m=[.11, .025, .0125 if spatial else 0], counts=[7, 4, 4 if spatial else 1])
        sampled = a.call("evaluate-analysis", spec=grid_spec)
        axis_x, axis_y, axis_z = sampled["axes_m"]
        expected = [7-10*x if 0 <= x <= .1 and 0 <= y <= .02 and 0 <= z <= .01 else None
                    for x in axis_x for y in axis_y for z in axis_z]
        assert sampled["inside"] == (20 if spatial else 10)
        for observed, wanted in zip(sampled["values"], expected, strict=True):
            assert observed is None if wanted is None else observed == pytest.approx(wanted, abs=1e-8)
        assert sampled["sample_hash"] == digest({"axes_m": sampled["axes_m"], "values": sampled["values"]})
        with pytest.raises(Error, match="analysis-grid-range"):
            a.call("evaluate-analysis", spec=dict(grid_spec, counts=[65, 65, 65]))
        if dimension == "2D":
            a.edit("disable", node=first)
            assert a.science()["solve_scope"]["active_id"] == second
            isolated = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            isolated_field, = isolated["result"]["fields"]
            assert isolated_field["name"] == "concentration_c2"
            assert isolated_field["hash"] == archived["fields"][1]["hash"]
            a.edit("enable", node=first)
            a.edit("remove-input", node=first)
            remaining = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            remaining_field, = remaining["result"]["fields"]
            assert remaining_field["name"] == "concentration"
            statistics = remaining["result"]["statistics"]["concentration"]["concentration"]
            assert statistics["minimum"] == pytest.approx(6, abs=1e-8)
            archived_after = a.call("run", run=job["run"])["result"]
            assert archived_after["fields"] == archived["fields"]

            def source(packet, field):
                return dict(run=packet["run"], revision=packet["revision"], artifact=packet["result"]["source"]["artifact"],
                            mesh=field["mesh"], field=field["name"], name=field["name"], checksum=field["hash"], derived=False)

            initial_c2 = source(job, archived["fields"][1])
            isolated_c2 = source(isolated, isolated_field)
            references = a.call("analysis-references", source=initial_c2, identical_mesh=True)["references"]
            assert [row["source"] for row in references] == [isolated_c2]
            same = a.call("evaluate-analysis", spec=dict(kind="field-difference", source=initial_c2, reference=isolated_c2))
            assert same["minimum"]["value"] == same["maximum"]["value"] == 0
            initial_c = source(job, archived["fields"][0])
            promoted_c = source(remaining, remaining_field)
            assert a.call("analysis-references", source=initial_c, identical_mesh=True)["references"] == []
            with pytest.raises(Error, match="analysis-comparison-basis"):
                a.call("evaluate-analysis", spec=dict(kind="field-difference", source=initial_c, reference=promoted_c))


def test_diffusion(tmp_path):
    project = tmp_path/"channel"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="1[m]", d="0.1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.size("0.05[m]")
        a.assign("tds.init", c0="0")
        a.assign("tds.conc", [1], c0="1[mol/m^3]")
        end = a.assign("tds.conc", [6], c0="0")
        with pytest.raises(Error, match="dimension"):
            a.assign("tds.tp", D="1[m/s]", ux="0", uy="0", uz="0")
        tp = a.assign("tds.tp", D="1e-6[m^2/s]", ux="0", uy="0", uz="0")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert not view["required"]
        mesh = run_job(a, "generate-mesh", component=view["component"])

        def solve():
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            return run_job(a, "compute", study=view["study"], mesh=mesh["run"])

        first = solve()
        # c = 1-x, velocity u in +x, R = u dc/dx
        a.assign("tds.tp", node=tp, D="1e-6", ux="1e-6", uy="0", uz="0")
        reaction = a.assign("tds.reac", [1], k="0", R0="-1e-6")
        forced = solve()
        a.assign("tds.reac", [1], node=reaction, k="1e-6[1/s]", R0="1e-6")
        assert any("Galerkin" in d for d in a.science()["diagnostics"])
        a.edit("assign", node=tp, kind="tds.tp", build=a.shape["build"], variant="galerkin",
               fields=dict(D="1e-6", ux="0", uy="0", uz="0"))
        a.assign("tds.conc", [6], node=end, c0="1")
        reacted = solve()
    with Service(project) as service:
        a = Author(service)
        for job in (first, forced, reacted):
            result = a.call("run", run=job["run"])["result"]
            field, = result["fields"]
            assert field["unit"] == "mol/m^3"
            addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
            query = dict(**addr, mesh=field["mesh"], field="concentration", checksum=field["hash"])
            stats = a.call("nodal-statistics", **query)
            total = stats["total"]
            if job is first:
                # A D Δc / L on the archived first revision after later edits.
                rates = stats["ports"]
                assert rates["unit"] == "mol/s"
                np.testing.assert_allclose([p["outward"] for p in rates["rows"]], [-1e-8, 1e-8], rtol=1e-5)
            else:
                assert stats["ports"] is None
            errors = []
            for start in range(0, total, 1024):
                data = a.call("native-samples", **query, start=start, count=min(1024, total-start))
                rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
                expected = 1 if job is reacted else 1-rows[:, 0]
                errors.append(np.max(abs(rows[:, 3]-expected)))
            print(max(errors), flush=True)
            assert max(errors) < 1e-6
            assert field["hash"].encode() in render_data(service, Scene(version=1, project=service.project, op="scene", **addr))


def test_fluxes(tmp_path):
    with Service.blank(tmp_path/"transfer") as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="1[m]", d="0.1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.size("0.08[m]")
        tp = a.assign("tds.tp", D="1e-6", ux="0", uy="0", uz="0")
        a.assign("tds.conc", [1], c0="1")
        a.assign("tds.sym", [2])
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        def profile(slope):
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            field, = result["fields"]
            query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                         mesh=field["mesh"], field="concentration", checksum=field["hash"])
            total = a.call("nodal-statistics", **query)["total"]
            for start in range(0, total, 1024):
                packet = a.call("native-samples", **query, start=start, count=min(1024, total-start))
                rows = np.frombuffer(base64.b64decode(packet["binary"]), dtype="<f8").reshape(-1, 4)
                error = np.max(np.abs(rows[:, 3]-(1+slope*rows[:, 0])))
                print(slope, error, flush=True)
                assert error < 1e-6
        flux = a.assign("tds.flux", [6], N0="1e-6[mol/(m^2*s)]")
        profile(1)
        # D dc/dx = kc (cb - c(L)), kc = D/L and cb = 2.
        a.edit("assign", node=flux, build=a.shape["build"], kind="tds.flux", numbers=[6],
               variant="mt", fields=dict(kc="1e-6[m/s]", cb="2"))
        profile(.5)
        a.edit("remove-input", node=flux)
        a.assign("tds.tp", node=tp, D="1e-6", ux="1e-5", uy="0", uz="0")
        a.assign("tds.outflow", [6])
        profile(0)


@pytest.mark.parametrize("scheme,first", [("flow_supg", "spf"), ("flow_galerkin", "tds")])
def test_flow_transport(tmp_path, scheme, first):
    """A uniform inlet and slip walls give u=.001. R=u dc/dx balances c=1-25x."""
    project = tmp_path/"transport"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface(first)
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        build = a.shape["build"]
        if first == "tds":
            with pytest.raises(Error, match="flow-interface-required"):
                a.edit("assign", kind="tds.tp", build=build, variant=scheme, fields={"D":"1e-5"})
        a.interface("tds" if first == "spf" else "spf")
        a.edit("configure-flow", formulation="stokes")
        a.assign("material", [1], rho="1000", mu="0.01")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=build, numbers=[2,3,4,5], variant="slip")
        a.assign("tds.conc", [1], c0="1")
        a.assign("tds.conc", [6], c0="0")
        a.assign("tds.reac", [1], k="0", R0="-0.025[mol/(m^3*s)]")
        a.size("5[mm]")
        a.interface("stationary")
        assert "computed velocity" in str(a.science()["diagnostics"])
        a.edit("assign", kind="tds.tp", build=build, variant=scheme, fields={"D":"1e-5[m^2/s]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        for end in ("minimum", "maximum"):
            assert result["statistics"]["velocity"]["x"][end] == pytest.approx(.001, rel=1e-6)
        field = result["fields"][0]
        assert field["unit"] == "mol/m^3"
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="concentration", checksum=field["hash"])
        for boundary, sign, concentration in [(1, -1, 1.), (6, 1, 0.)]:
            spec = dict(kind="integral", level="boundary", entities=[boundary], revolved=False,
                        source=dict(query, name="concentration", derived=False))
            port = a.call("evaluate-analysis", spec=spec)["port"]
            assert port["outward_m3_s"] == pytest.approx(sign*1e-7, rel=1e-6)
            assert port["mixed_mol_m3"] == pytest.approx(concentration, abs=1e-6)
            assert port["advective_mol_s"] == pytest.approx(sign*1e-7*concentration, abs=1e-13)
        total = a.call("nodal-statistics", **query)["total"]
        for start in range(0, total, 1024):
            data = a.call("native-samples", **query, start=start, count=min(1024, total-start))
            rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
            error = np.max(abs(rows[:, 3]-(1-25*rows[:, 0])))
            print(scheme, error)
            assert error < 1e-6


@pytest.mark.parametrize("scheme", ["supg", "galerkin"])
@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_diffusion_section(tmp_path, dimension, scheme):
    from studio.engineering.fields import solution_archive
    path = tmp_path/"diffusion"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("tds")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("0.5[mm]")
        a.edit("assign", kind="tds.tp", variant=scheme, build=a.shape["build"],
               fields=dict(D="1e-5[m^2/s]", ux="0", uy="0"))
        a.assign("tds.conc", [1], c0="1[mol/m^3]")
        a.assign("tds.conc", [4], c0="0")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale/.01
            expected = 1-np.log(x)/np.log(2) if dimension == "2Daxi" else 2-x
            error = np.max(abs(sol.arrays(0)["concentration"]-expected))
            print(dimension, scheme, error, flush=True)
            assert error < (1e-5 if dimension == "2Daxi" else 1e-6)


@pytest.mark.parametrize("scheme", ["supg", "galerkin"])
def test_annular_flux(tmp_path, scheme):
    from studio.engineering.fields import solution_archive
    with Service.blank(tmp_path/"annulus") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("tds")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("0.5[mm]")
        a.edit("assign", kind="tds.tp", variant=scheme, build=a.shape["build"],
               fields=dict(D="1e-5[m^2/s]", ux="0", uy="0"))
        a.assign("tds.conc", [1], c0="1[mol/m^3]")
        info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        # D dc/dr = j at r=b, c=1+j*b/D*ln(r/a).
        flux = None
        for kind, fields, factor in [
                ("general", dict(N0="0.0005[mol/(m^2*s)]"), 1.),
                ("mt", dict(kc="0.0005[m/s]", cb="2[mol/m^3]"), 1/(1+np.log(2)))]:
            flux = a.edit("assign", node=flux, build=a.shape["build"], kind="tds.flux", numbers=[4],
                          variant=kind, fields=fields)
            job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
            source = job["result"]["source"]
            addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(addr), source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale/.01
                err = np.max(abs(sol.arrays(0)["concentration"]-(1+factor*np.log(x))))
                print(scheme, kind, err, flush=True)
                assert err < 1e-5


def test_first_order_conversion_of_two_dissolved_species(tmp_path):
    with Service.blank(tmp_path/'conversion') as service:
        a = Author(service)
        a.edit('component', dimension='2D')
        a.insert('rectangle', w='20[mm]', h='10[mm]')
        a.prepare()
        a.interface('tds')
        a.edit('interface', kind='tds', second_species=True)
        a.interface('time')
        a.edit('parameters', rows=[dict(name='c', expr='17[mol/m^3]')])
        a.prepare()
        first, second = (item['node'] for item in a.science()['species'])

        def assign(owner, kind, fields, *, variant=None, numbers=()):
            return a.edit('assign', kind=kind, build=a.shape['build'], species_interface=owner,
                          fields=fields, variant=variant, numbers=list(numbers))

        for owner, initial in ((first, 2.), (second, .4)):
            assign(owner, 'tds.tp', dict(D='1e-5[m^2/s]', ux='0[m/s]', uy='0[m/s]'), variant='supg')
            assign(owner, 'tds.init', dict(c0=f'{initial}[mol/m^3]'))
        with pytest.raises(Error, match='species-conversion-requires-pair'):
            assign(first, 'tds.reac', dict(k='0.8[1/s]'), variant='conversion', numbers=[1])
        assign(second, 'tds.reac', dict(k='0.8[1/s]'), variant='conversion', numbers=[1])
        a.size('2.5[mm]')
        study = a.science()['study']
        a.edit('configure-time', study=study, interval='250[ms]', outputs=4, substeps=10, bdf='2')
        view = a.science()
        assert [row['transport'] for row in view['species']] == ['galerkin', 'supg']
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        job = run_job(a, 'compute', study=study, mesh=mesh['run'])
        result = job['result']
        previous, current = 2., 2./1.02
        times, expected = [], []
        for step in range(2, 41):
            previous, current = current, (4*current-previous)/(3+.04)
            if step % 10 == 0:
                times.append(step*.025)
                expected.append(current)
        report = result['species_conversion']
        assert report['domain'] == 1 and report['amount_unit'] == 'mol/m'
        assert report['rate_s_inv'] == .8
        assert len(report['samples']) == 4
        for index, (frame, time, precursor) in enumerate(zip(result['series'], times, expected, strict=True)):
            assert frame['source']['quantity']['time_s'] == pytest.approx(time)
            sample = report['samples'][index]
            assert sample['time_s'] == pytest.approx(time)
            assert sample['precursor'] == pytest.approx(.0002*precursor, abs=4e-11)
            assert sample['total'] == pytest.approx(.00048, abs=4e-11)
            assert sample['rate'] == pytest.approx(.8*sample['precursor'])
            assert [sample['precursor_sha256'], sample['product_sha256']] == [row['hash'] for row in frame['fields']]
            for field, value in zip(frame['fields'], (precursor, 2.4-precursor), strict=True):
                spec = dict(run=job['run'], revision=job['revision'], artifact=result['source']['artifact'],
                            mesh=field['mesh'], field=field['name'], checksum=field['hash'],
                            name=field['name'], frame=index, derived=False)
                profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=spec, count=3,
                                 start_m=[.005, .005, 0], end_m=[.015, .005, 0]))
                assert [point['value'] for point in profile['primary']['samples']] == pytest.approx([value]*3, abs=2e-7)
        assert expected[-1] == pytest.approx(2*np.exp(-.8), abs=.0005)
        archive_fields = [row['hash'] for row in result['fields']]
        a.edit('disable', node=first)
        assert any('Enable' in message for message in a.science()['diagnostics'])
        assert not a.science().get('solve_scope')
        a.edit('enable', node=first)
        a.edit('remove-input', node=first)
        assert not any(row['kind'] == 'tds.reac' for row in a.science()['rows'])
        assert [row['hash'] for row in a.call('run', run=job['run'])['result']['fields']] == archive_fields


def test_stationary_spatial_species_conversion(tmp_path):
    from tools.tutorial_models import author

    with Service.blank(tmp_path/'conversion-3d') as service:
        author(service, 'tracer-conversion')
        a = Author(service)
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        x = np.linspace(0., .02, 11)

        def solve(rate):
            job = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
            result = job['result']
            report = result['species_conversion']
            assert report['rate_s_inv'] == rate and report['amount_unit'] == 'mol'
            sample, = report['samples']
            assert sample['total'] == pytest.approx(3e-6, abs=1e-9)
            records = []
            for field in result['fields']:
                address = dict(run=job['run'], revision=job['revision'], artifact=result['source']['artifact'],
                               mesh=field['mesh'], field=field['name'], checksum=field['hash'], name=field['name'],
                               derived=False)
                profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=address, count=len(x),
                                 start_m=[0., .005, .005], end_m=[.02, .005, .005]))
                records.append([point['value'] for point in profile['primary']['samples']])
            scale = np.sqrt(rate/1e-5)
            first_reference = (2*np.sinh(scale*(.02-x)) + .5*np.sinh(scale*x))/np.sinh(scale*.02)
            np.testing.assert_allclose(records[0], first_reference, atol=.005, rtol=0)
            np.testing.assert_allclose(np.sum(records, axis=0), 2.4-90*x, atol=.005, rtol=0)
            return records[0][5], job

        centre, original = solve(.8)
        a.edit('parameters', rows=[dict(name='conversionRate', expr='0.4[1/s]'),
                                   dict(name='molarDiffusivity', expr='1e-5[m^2/s]')])
        relaxed, updated = solve(.4)
        assert relaxed > centre
        assert updated['result']['source']['mesh_hash'] == original['result']['source']['mesh_hash']


def test_revolved_species_conversion(tmp_path):
    from studio.engineering.fields import solution_archive

    inner, outer, height, diffusion, rate = .01, .03, .01, 1e-5, .8
    volume = np.pi*(outer**2-inner**2)*height
    with Service.blank(tmp_path/'annular-conversion') as service:
        a = Author(service)
        a.edit('component', dimension='2Daxi')
        a.insert('rectangle', x='10[mm]', w='20[mm]', h='10[mm]')
        a.prepare()
        a.interface('tds')
        a.edit('interface', kind='tds', second_species=True)
        a.interface('stationary')
        first, second = (item['node'] for item in a.science()['species'])
        constraints = []
        for owner, inner_value, outer_value in ((first, 2., .5), (second, .4, .1)):
            a.edit('assign', kind='tds.tp', variant='supg', build=a.shape['build'], species_interface=owner,
                   fields=dict(D='1e-5[m^2/s]', ux='0', uy='0'))
            for radius, value in ((inner, inner_value), (outer, outer_value)):
                edge, = [row['number'] for row in a.shape['entities']['boundary']
                         if np.allclose([row['bounds'][0], row['bounds'][3]], radius, atol=1e-9)]
                constraints.append(a.edit('assign', kind='tds.conc', build=a.shape['build'], species_interface=owner,
                                          numbers=[edge], fields=dict(c0=f'{value}[mol/m^3]')))
        a.edit('assign', kind='tds.reac', variant='conversion', build=a.shape['build'], species_interface=second,
               numbers=[1], fields=dict(k='0.8[1/s]'))
        a.size('1[mm]')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        static = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
        source = static['result']['source']
        report = static['result']['species_conversion']
        assert report['revolved'] and report['amount_unit'] == 'mol'
        addr = dict(version=1, project=service.project, run=static['run'], artifact=source['artifact'])
        with solution_archive(service.artifact(addr), source) as sol:
            radius = sol.topo.nodes[:, 0]*sol.scale
            scale = np.sqrt(rate/diffusion)
            limits = scale*np.array([inner, outer])
            # K0(x) = integral_0^infty exp(-x cosh(t)) dt. For x >= 2.8
            # the tail after t = 8 vanishes at double precision.
            abscissas, weights = np.polynomial.legendre.leggauss(64)
            cosh = np.cosh(4*(abscissas+1))

            def k0(x):
                return 4*np.exp(-x[:, None]*cosh[None, :]) @ weights

            alpha, beta = np.linalg.solve(np.c_[np.i0(limits), k0(limits)], [2., .5])
            radial = alpha*np.i0(scale*radius)+beta*k0(scale*radius)
            concentration = sol.arrays(0)
            precursor = concentration['concentration']
            product = concentration['concentration_c2']
            total = 2.4-1.8*np.log(radius/inner)/np.log(outer/inner)
            print('radial conversion',np.max(abs(precursor-radial)),np.max(abs(precursor+product-total)))
            np.testing.assert_allclose(precursor, radial, atol=.001, rtol=0)
            np.testing.assert_allclose(precursor+product, total, atol=3e-5, rtol=0)
        for node in constraints:
            a.edit('remove-input', node=node)
        a.edit('change-study', study=view['study'], kind='time')
        for owner, value in ((first, 2.), (second, .4)):
            a.edit('assign', kind='tds.init', build=a.shape['build'], species_interface=owner,
                   fields=dict(c0=f'{value}[mol/m^3]'))
        a.edit('configure-time', study=view['study'], interval='250[ms]', outputs=4, substeps=10, bdf='2')
        time = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
        result = time['result']
        assert result['source']['mesh_hash'] == source['mesh_hash']
        final = result['species_conversion']
        assert final['revolved'] and final['amount_unit'] == 'mol'
        for frame, sample in zip(result['series'], final['samples'], strict=True):
            assert sample['total'] == pytest.approx(2.4*volume, abs=2e-12)
            assert sample['rate'] == pytest.approx(rate*sample['precursor'])
            assert [sample['precursor_sha256'], sample['product_sha256']] == [field['hash'] for field in frame['fields']]
        assert final['samples'][-1]['precursor'] == pytest.approx(2.*volume*np.exp(-rate), rel=.0004)
        print('revolved conversion at 1 s', final['samples'][-1])


@pytest.mark.parametrize('dimension', ['2D', '2Daxi', '3D'])
def test_computed_flow_carries_converting_species(tmp_path, dimension):
    revolved = dimension == '2Daxi'
    axial = 1 if revolved else 0
    velocity, diffusivity, length, decay = .002, 4e-5, .04, .8
    with Service.blank(tmp_path/'reacting-channel') as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        a.interface('spf')
        a.interface('tds')
        a.interface('stationary')
        a.edit('interface', kind='tds', second_species=True)
        if revolved:
            a.insert('rectangle', x='2.5[mm]', w='10[mm]', h='40[mm]')
        elif dimension == '2D':
            a.insert('rectangle', w='40[mm]', h='10[mm]')
        else:
            a.insert('block', w='40[mm]', d='10[mm]', h='10[mm]')
        a.prepare()
        a.assign('material', [1], rho='1000', mu='.01')
        initial = dict(ux='0' if revolved else '.002', uy='.002' if revolved else '0', p0='1')
        if dimension == '3D':
            initial['uz'] = '0'
        a.assign('spf.init', **initial)
        faces = a.shape['entities']['boundary']
        inlet, outlet = [next(face['number'] for face in faces
                              if np.allclose(face['bounds'][axial::3], x, atol=1e-9))
                         for x in (0., length)]
        a.assign('spf.inlet', [inlet], U0='.002')
        a.assign('spf.outlet', [outlet], p0='1[Pa]')
        walls = [face['number'] for face in faces if face['number'] not in (inlet, outlet)]
        a.edit('assign', kind='spf.wall', build=a.shape['build'], numbers=walls, variant='slip')
        first, second = (item['node'] for item in a.science()['species'])

        def assign(owner, kind, *, variant=None, numbers=(), **fields):
            return a.edit('assign', kind=kind, build=a.shape['build'], species_interface=owner,
                          fields=fields, variant=variant, numbers=list(numbers))

        for owner, feed, exit_value, initial in ((first, 2., .5, .6), (second, .4, .1, .2)):
            assign(owner, 'tds.tp', variant='flow_supg', D='4e-5[m^2/s]')
            assign(owner, 'tds.conc', numbers=[inlet], c0=str(feed))
            assign(owner, 'tds.conc', numbers=[outlet], c0=str(exit_value))
            assign(owner, 'tds.init', c0=str(initial))
        assign(second, 'tds.reac', variant='conversion', numbers=[1], k='0.8[1/s]')
        a.size('2.5[mm]' if dimension == '3D' else '1[mm]')
        view = a.science()
        assert [row['transport'] for row in view['species']] == ['flow_galerkin', 'flow_supg']
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])

        def reference(x, t=None):
            adv = velocity/(2*diffusivity)
            alpha = np.sqrt(adv**2+decay/diffusivity)

            def steady(y):
                profile = 2.*np.sinh(alpha*(length-y))+.5*np.exp(-adv*length)*np.sinh(alpha*y)
                return np.exp(adv*y)*profile/np.sinh(alpha*length)

            c = steady(x)
            total = channel_reference(x, t, .8, 2.4, .6, diffusivity, velocity, length)
            if t is not None:
                points = np.linspace(0, length, 2049)
                modes = np.pi*np.arange(1, 65)/length
                weights = 2/length*np.trapezoid(
                    (.6-steady(points))*np.exp(-adv*points)*np.sin(modes[:, None]*points), points, axis=1)
                decay_factor = np.exp(-(diffusivity*(modes**2+adv**2)+decay)*t)
                c += np.exp(adv*x)*((weights*decay_factor) @ np.sin(modes[:, None]*x))
            return c, total - c

        def verify(job, frame=None):
            result = job['result']
            output = result if frame is None else result['series'][frame]
            time = output['source']['quantity'].get('time_s')
            records = {row['name']: row for row in output['fields']}
            sample = result['species_conversion']['samples'][frame if frame is not None else 0]
            assert sample['rate'] == pytest.approx(decay*sample['precursor'])
            assert [sample['precursor_sha256'], sample['product_sha256']] == [
                records[name]['hash'] for name in ('concentration', 'concentration_c2')]
            if revolved:
                field = 'y'
                assert result['species_conversion']['revolved']
                start, end = [.0075, 0., 0.], [.0075, length, 0.]
            else:
                field = 'x'
                z = .005 if dimension == '3D' else 0.
                start, end = [0., .005, z], [length, .005, z]
            assert output['statistics']['velocity'][field]['minimum'] == pytest.approx(velocity, abs=1e-8)
            for i, name in enumerate(('concentration','concentration_c2')):
                record = records[name]
                source = dict(run=job['run'], revision=job['revision'], artifact=result['source']['artifact'],
                              frame=frame, mesh=record['mesh'], checksum=record['hash'], field=name,
                              name=name, derived=False)
                response = a.call('evaluate-analysis', spec=dict(kind='profile',source=source, count=33,
                                  start_m=start, end_m=end))
                points = response['primary']['samples']
                values = np.array([point['value'] for point in points])
                expected = reference(np.array([point['distance_m'] for point in points]), time)[i]
                print(dimension, time, name, max(abs(values-expected)))
                np.testing.assert_allclose(values, expected, atol=.004, rtol=0)

        stationary = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
        verify(stationary)
        if revolved:
            a.edit('change-study', study=view['study'], kind='time')
            a.edit('configure-time', study=view['study'], interval='2[s]', outputs=2, substeps=20, bdf='2')
            timed = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
            assert timed['result']['source']['mesh_hash'] == stationary['result']['source']['mesh_hash']
            for frame in range(2):
                verify(timed, frame)
