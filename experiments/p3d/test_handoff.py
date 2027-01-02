"""Final topology is projected without writing, and committed with the first edit."""
import math

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_handoff(tmp_path):
    project = tmp_path / "beam"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        stamp = a.build()["build"]
        view = a.call("science", base=a.base, final_build=stamp)
        assert view["pending_build"] == stamp and view["domains"] == [1]
        assert "k" not in view["required"] and "Cp" not in view["required"]
        assert not a.science()["ready"]
        change = dict(op="assign", kind="material", build=stamp, numbers=[1],
                      fields=dict(E="100[GPa]", nu="0.3", rho="7800[kg/m^3]"))
        request = dict(base=a.base, final_build=stamp, change=change)
        with pytest.raises(Error, match="missing-target"):
            a.call("model-preview", **dict(request, change=dict(change, numbers=[2])))
        plan = a.call("model-preview", **request)["plan"]
        assert not a.science()["ready"]
        a.call("model-commit", **request, key=uid(), plan=plan)
        a.refresh()
        assert "pending_build" not in a.science()
        with pytest.raises(Error, match="stale"):
            a.call("model-preview", **request)
    with Service(project) as service:
        a = Author(service)
        row = next(r for r in a.science()["rows"] if r["kind"] == "material")
        assert row["evaluated"]["E"]["si"] == 1e11
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert not a.science()["ready"]


def test_only_changed_solid_requires_review(tmp_path):
    with Service.blank(tmp_path / "two") as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block")
        second = a.insert("block", x="3[m]")
        a.prepare()
        a.assign("material", [1], library="Copper")
        a.assign("material", [2], library="Aluminum")
        with pytest.raises(Error, match="material-overlap"):
            a.assign("material", [1, 2], library="Copper")
        a.edit("configure", node=second, fields={"x": "4[m]"})
        assert not a.science()["ready"]
        stamp = a.build()["build"]
        view = a.call("science", base=a.base, final_build=stamp)
        materials = {r["label"]: r for r in view["rows"] if r["kind"] == "material"}
        assert materials["Aluminum"]["review"]["entities"] == [2]
        assert materials["Copper"]["selection"]["entities"] == [1]
        assert not materials["Copper"]["review"]


def test_named_replacement_and_topology(tmp_path):
    with Service.blank(tmp_path / "named") as service:
        a = Author(service)
        a.interface("ht")
        block = a.insert("block")
        first = a.build()
        a.edit("selection", name="Hot", build=first["build"], level="boundary", numbers=[1])
        a.prepare()
        temp = a.assign("ht.temperature", named="Hot", T0="310[K]")
        a.assign("material", [1], library="Copper")
        a.insert("block", x="3[m]")
        a.prepare()

        def temperature():
            return next(r for r in a.science()["rows"] if r["node"] == temp)

        assert temperature()["assignment"]["named"] == "Hot"
        a.edit("selection", name="Hot", build=a.build()["build"], level="boundary", numbers=[2])
        assert temperature()["review"]["named"] == "Hot"
        assert not temperature()["selection"]["entities"]
        a.assign("ht.temperature", node=temp, named="Hot", T0="310[K]")
        assert temperature()["selection"]["entities"] == [2]
        a.edit("configure", node=block, fields={"w": "2[m]"})
        a.prepare()
        assert temperature()["repairable"]
        repair = dict(kind="ht.temperature", build=a.shape["build"], node=temp, numbers=[3],
                      fields={"T0": "310[K]"})
        with pytest.raises(Error, match="stale-selection"):
            a.edit("assign", **repair, repair_named="Other")
        a.edit("assign", **repair, repair_named="Hot")
        assert temperature()["assignment"]["named"] == "Hot"
        assert a.science()["named"]["Hot"]["numbers"] == [3]
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert temperature()["review"]["entities"] == [2]


def test_deleted_neighbour_renumbers_only_unchanged_solid(tmp_path):
    project = tmp_path / "renumber"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("ht")
        first = a.insert("block")
        a.insert("block", x="3[m]")
        build = a.build()["build"]
        a.edit("selection", name="Heater", build=build, level="boundary", numbers=[7, 12])
        a.prepare()
        removed = a.assign("material", [1], library="Aluminum")
        kept = a.assign("material", [2], library="Copper")
        hot = a.assign("ht.temperature", named="Heater", T0="310[K]")
        a.edit("delete", node=first)
        a.prepare()
    with Service(project) as service:
        a = Author(service)
        view = a.science()
        rows = {r["node"]: r for r in view["rows"]}
        assert rows[removed]["review"]["entities"] == [1]
        assert not rows[removed]["selection"]["entities"]
        assert rows[kept]["selection"]["entities"] == [1]
        assert not rows[kept]["review"]
        assert rows[hot]["selection"]["entities"] == [1, 6]
        assert rows[hot]["assignment"]["named"] == "Heater"
        assert sorted(view["named"]["Heater"]["numbers"]) == [1, 6]
        a.edit("remove-input", node=removed)
        a.interface("stationary")
        a.shape = a.science()
        a.size("0.35[m]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        for value in job["result"]["values"].values():
            assert value == pytest.approx(310, abs=1e-6)


def test_retained_is_only_a_suggestion(tmp_path):
    from experiments.p3d.mixed import seed
    project = tmp_path/"mixed"
    seed(project)
    with Service(project) as service:
        a = Author(service)
        a.prepare()
        view = a.science()
        assert view["diagnostics"]
        pending = [r for r in view["rows"] if r["review"]]
        assert len(pending) == 2
        for row in pending:
            assert row["review"]["retained"] == [1]
            assert not row["assignment"] and not row["selection"]["entities"]
        a.edit("configure", node=a.ids["blk2"], fields={"w": "2[m]"})
        a.prepare()
        for row in a.science()["rows"]:
            if row["review"]:
                assert not row["review"].get("retained")


def test_split_preview_requires_complete_exterior_coverage():
    from studio.engineering.science import replacement_preview
    face = dict(bounds=[0, 0, 0, 1, 1, 0], measure=1, owners=["a"], up=[1], number=1)
    left = dict(face, bounds=[0, 0, 0, .5, 1, 0], measure=.5)
    right = dict(face, bounds=[.5, 0, 0, 1, 1, 0], measure=.5, number=7)
    assert replacement_preview(face, [left, right], "boundary") == [1, 7]
    for change in (dict(up=[1, 2]), dict(owners=["b"]), dict(measure=.49),
                   dict(bounds=[.6, 0, 0, 1.1, 1, 0])):
        assert not replacement_preview(face, [left, dict(right, **change)], "boundary")
    assert not replacement_preview(face, [left, right, right], "boundary")


def test_split_preview_is_invalidated_by_a_further_edit(tmp_path):
    from experiments.p3d.reassign import split
    project = tmp_path/"partition"
    split(project)
    with Service(project) as service:
        a = Author(service)
        a.prepare()
        assert a.science()["diagnostics"]
        a.edit("configure", node=a.ids["blk2"], fields={"x": "15[mm]", "w": "15[mm]"})
        a.prepare()
        pending = [r for r in a.science()["rows"] if r["review"]]
        assert len(pending) == 3
        assert all(not r["review"].get("preview") and not r["assignment"] for r in pending)


def test_two_material_bar(tmp_path):
    with Service.blank(tmp_path/"series") as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        second = a.insert("block", x="15[mm]", w="20[mm]", d="10[mm]", h="10[mm]")
        a.interface("stationary")
        a.prepare()
        assert "connected solid" in str(a.science()["diagnostics"])
        a.edit("configure", node=second, fields={"x": "10[mm]"})
        a.prepare()
        for domain in a.shape["entities"]["domain"]:
            modulus = "100[GPa]" if domain["bounds"][0] < .005 else "200[GPa]"
            a.assign("material", [domain["number"]], E=modulus, nu="0", rho="7800")
        faces = a.shape["entities"]["boundary"]
        ends = {x: next(b["number"] for b in faces if max(abs(b["bounds"][i]-x) for i in (0, 3)) < 1e-9)
                for x in (0, .03)}
        a.assign("solid.fixed", [ends[0]])
        a.assign("solid.bload", [ends[.03]], Fx="1[MPa]", Fy="0", Fz="0")
        a.size("2[mm]")
        info = a.science()
        assert not info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        result = run_job(a, "compute", study=info["study"], mesh=mesh["run"])["result"]
        stats = result["statistics"]
        expected = 1e6*(.01/1e11 + .02/2e11)
        assert stats["displacement"]["x"]["maximum"] == pytest.approx(expected, rel=1e-5)
        for extremum in ("minimum", "maximum"):
            assert stats["stress"]["xx"][extremum] == pytest.approx(1e6, rel=1e-4)


def test_three_layer_thermal_contacts(tmp_path):
    """An unheated middle layer conducts through two independent thermal contacts."""
    from studio.engineering.fields import solution_archive
    from studio.engineering.thermal import reaction_values

    with Service.blank(tmp_path / "thermal-stack") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        for x, length in ((0, 10), (10, 10), (20, 20)):
            a.insert("block", x=f"{x}[mm]", w=f"{length}[mm]", d="10[mm]", h="10[mm]")
        finalizer = next(node["node"] for node in a.snap["nodes"] if node["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        a.interface("ht")
        a.interface("stationary")
        a.size("2.5[mm]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for domain, k in zip(domains, (10, 20, 40), strict=True):
            a.assign("material", [domain["number"]], k=f"{k}[W/(m*K)]", rho="2000", Cp="1000")
        faces = {face["number"]: face for face in a.shape["entities"]["boundary"]}
        pairs = sorted(a.shape["pairs"], key=lambda pair: faces[pair["source"][0]]["bounds"][0])
        nodes = {node["pair_key"]: node["node"] for node in a.snap["nodes"] if node["kind"] == "pair.identity"}
        for pair, resistance, label in zip(pairs, (.0005, .0015), ("Hot joint", "Cold joint"), strict=True):
            node = nodes[pair["key"]]
            a.edit("rename", node=node, label=label)
            a.edit("configure", node=node, fields=dict(rth=f"{resistance}[m^2*K/W]"))
        left, right = [next(number for number, face in faces.items()
                            if max(abs(face["bounds"][i]-x) for i in (0, 3)) < 1e-8)
                       for x in (0., .04)]
        hot = a.assign("ht.temperature", [left], T0="340[K]")
        cold = a.assign("ht.temperature", [right], T0="300[K]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        contacts = {row["label"]: row for row in result["thermal_contacts"]}
        for label, limits in (("Hot joint", [325., 330.]), ("Cold joint", [305., 320.])):
            row = contacts[label]
            assert row["measure"] == pytest.approx(.0001)
            assert row["rate_unit"] == "W"
            # Independent meshes give a mortar-projected trace at each contact.
            # The integral nodal reactions below check conservation separately.
            assert abs(row["heat_rate"]) == pytest.approx(1., rel=2e-4)
            assert sorted([row["source_K"], row["destination_K"]]) == pytest.approx(limits, abs=.002)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            net = 0.
            for number, expected in ((left, 1.), (right, -1.)):
                load = reaction_values(sol, sol._node_mask("boundary", [number]), 0).sum()
                assert load == pytest.approx(expected, rel=1e-5)
                net += load
            assert net == pytest.approx(0., abs=2e-9)

        # Volumetric power and identical boundary ramps raise every point by 2 K/s.
        # The heat flux and jumps therefore remain constant while both traces warm.
        a.edit("change-study", study=info["study"], kind="time")
        for name, initial, boundary, node in (("hotRamp", 340, left, hot), ("coldRamp", 300, right, cold)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit="K", table=[dict(x="0[s]", y=f"{initial}[K]"), dict(x="2[s]", y=f"{initial+4}[K]")])
            a.assign("ht.temperature", [boundary], node=node, T0=f"{name}(t)")
        a.assign("ht.source", [domain["number"] for domain in domains], Q0="4e6[W/m^3]")
        a.edit("configure-time", study=info["study"], interval="1[s]", outputs=2, substeps=2,
               bdf="2", initial_temperature_run=job["run"])
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        timed = run_job(a, "compute", study=info["study"], mesh=mesh["run"])["result"]
        assert timed["convergence"] == "converged" and timed["source"]["mesh_hash"] == source["mesh_hash"]
        assert timed["initial_temperature"]["run"] == job["run"]
        for frame in timed["series"]:
            delta = 2 * frame["source"]["quantity"]["time_s"]
            assert frame["values"]["volume_mean"] == pytest.approx(result["values"]["volume_mean"] + delta, abs=.001)
            for row in frame["thermal_contacts"]:
                before = contacts[row["label"]]
                for field in ("source_K", "destination_K"):
                    assert row[field] == pytest.approx(before[field] + delta, abs=.002)
                assert row["heat_rate"] == pytest.approx(before["heat_rate"], rel=2e-4)
            assert frame["thermal_reaction"]["outward_W"] == pytest.approx(0., abs=2e-4)


def test_linear_elasticity_on_imported_step_domains(tmp_path):
    import numpy as np

    from experiments.p3b1.test_cad import upload
    from experiments.p3b1.test_imports import fixture

    path = tmp_path / "coupled-coupons.step"
    cad = fixture(path, "touching")
    with Service.blank(tmp_path / "coupled-coupons") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("import", file=upload(a, cad))
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        left, right = [row["number"] for row in domains]
        faces = a.shape["entities"]["boundary"]
        shared, = [row for row in faces if set(row["up"]) == {left, right}]
        assert shared["measure"] == pytest.approx(16e-6)
        a.assign("material", [left], E="100[GPa]", nu="0", rho="7800")
        a.assign("material", [right], E="200[GPa]", nu="0", rho="7800")
        start, end = [next(row["number"] for row in faces if np.allclose(row["bounds"][::3], x, atol=1e-9))
                      for x in (0., .008)]
        a.assign("solid.fixed", [start])
        a.edit("assign", kind="solid.bload", build=a.shape["build"], variant="total", numbers=[end],
               fields=dict(Ftx="16[N]", Fty="0", Ftz="0"))
        a.size("1.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        reaction, = result["support_reactions"]["values"]
        assert reaction["boundaries"] == [start]
        np.testing.assert_allclose(reaction["force_N"], [-16., 0., 0.], rtol=0, atol=1e-7)
        np.testing.assert_allclose(reaction["moment_N_m"], [0., -.032, .032], rtol=0, atol=1e-9)
        field = next(row for row in result["fields"] if row["name"] == "displacement")
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      field=field["name"], name="x", derived=False, checksum=field["hash"], mesh=field["mesh"])
        report = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=33,
                        start_m=[0., .002, .002], end_m=[.008, .002, .002]))
        samples = report["primary"]["samples"]
        expected = np.interp([row["distance_m"] for row in samples], [0., .004, .008], [0., 4e-8, 6e-8])
        np.testing.assert_allclose([row["value"] for row in samples], expected, atol=1e-12, rtol=0)
        for extremum in ("minimum", "maximum"):
            assert result["statistics"]["stress"]["xx"][extremum] == pytest.approx(1e6, rel=1e-5)
        stress = next(row for row in result["fields"] if row["name"] == "stress")
        source = dict(source, field="stress", name="xx", checksum=stress["hash"])
        integral = dict(kind="integral", source=source, level="boundary", entities=[shared["number"]], revolved=False)
        for side, sign in ((left, 1.), (right, -1.)):
            report = a.call("evaluate-analysis", spec=dict(integral, stress_domain=side))
            assert report["measure"] == pytest.approx(16e-6)
            resultant = report["resultant"]
            assert resultant["stress_domain"] == side
            np.testing.assert_allclose(resultant["force"], [16*sign, 0., 0.], atol=1e-7, rtol=0)
            np.testing.assert_allclose(resultant["moment"], [0., .032*sign, -.032*sign], atol=1e-9, rtol=0)
            assert report["source"]["evaluation"]["checksum"] == stress["hash"]
        centered = a.call("evaluate-analysis", spec=dict(integral, stress_domain=left, moment_origin_m=[.004, .002, .002]))
        np.testing.assert_allclose(centered["resultant"]["moment"], [0., 0., 0.], atol=1e-9, rtol=0)
        with pytest.raises(Error, match="traction-domain-side"):
            a.call("evaluate-analysis", spec=dict(integral, entities=[end], stress_domain=left))
        a.edit("change-study", study=view["study"], kind="time")
        assert a.science()["mesh"] == mesh["run"]


@pytest.mark.parametrize("layered", [False, True], ids=["single", "bonded"])
def test_dynamic_elasticity_reuses_one_imported_step_mesh(tmp_path, layered):
    import cmath
    import math

    import numpy as np

    from experiments.p3b1.test_cad import upload
    from studio.core import geometry

    length, side, modulus, density = .4, .02, 2.5e6, 1000.
    factors = (1., 2.) if layered else (1.,)
    segment = length/len(factors)
    step = tmp_path / "rod.step"
    with geometry.session("imported rod") as gmsh:
        for i in range(len(factors)):
            gmsh.model.occ.addBox(1e3*i*segment, 0, 0, 1e3*segment, 1e3*side, 1e3*side)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step))
    speed = math.sqrt(modulus / density)
    project = tmp_path / "imported-rod"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("import", file=upload(a, step.read_bytes()))
        a.prepare()
        a.interface("solid")
        a.interface("eigen")
        regions = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        domains = [row["number"] for row in regions]
        for domain, factor in zip(domains, factors, strict=True):
            a.assign("material", [domain], E=f"{modulus*factor}[Pa]", nu="0", rho=f"{density*factor}[kg/m^3]")
        faces = a.shape["entities"]["boundary"]
        start, end = [next(row["number"] for row in faces if np.allclose(row["bounds"][::3], x, atol=1e-9))
                      for x in (0., length)]
        a.assign("solid.fixed", [start])
        a.size("20[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-eigen", study=study, modes=2, shift="0[Hz]")
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["intent"]["isolated_import"]

        def solve():
            diagnostics = a.science()["diagnostics"]
            assert not diagnostics, diagnostics
            run = run_job(a, "compute", study=study, mesh=mesh["run"])
            assert run["result"]["source"]["mesh_hash"] == mesh["result"]["artifact"]
            return run

        modal = solve()
        bending = 1.875104**2 * speed * side / (2 * math.pi * math.sqrt(12) * length**2)
        if layered:
            def free_tip(frequency):
                inertia = (2*math.pi*frequency)**2 * length**4 / (speed**2 * side**2 / 12)
                transfer = np.eye(4)
                for factor in factors:
                    # Dimensionless cantilever state: deflection, rotation, moment and shear.
                    generator = [[0, 1, 0, 0], [0, 0, 1/factor, 0], [0, 0, 0, 1], [factor*inertia, 0, 0, 0]]
                    roots, basis = np.linalg.eig(generator)
                    step_matrix = (basis*np.exp(roots*segment/length)) @ np.linalg.inv(basis)
                    transfer = step_matrix @ transfer
                return np.linalg.det(transfer[2:, 2:]).real

            lower, upper = .4*bending, 1.4*bending
            assert free_tip(lower) > 0 > free_tip(upper)
            for _ in range(36):
                mid = (lower+upper)/2
                if free_tip(mid) > 0:
                    lower = mid
                else:
                    upper = mid
            bending = (lower+upper)/2
        modes = [row["source"]["quantity"]["frequency_Hz"] for row in modal["result"]["series"]]
        print("STEP frequencies", modes, "beam reference", bending)
        assert modes == pytest.approx([bending, bending], rel=.025)
        a.edit("configure-eigen", study=study, modes=2, shift="0", analysis="buckling")
        assert any(ref["code"] == "import-meshing-requires-supported-study" for ref in a.science()["issue_refs"].values())

        a.edit("change-study", study=study, kind="freq")
        a.edit("configure-frequency", study=study, frequencies=["8[Hz]", "22[Hz]"])
        load = a.assign("solid.bload", [end], Fx="300[Pa]", Fy="0", Fz="0")
        damping = a.assign("solid.damp", domains, alpha="8[1/s]", beta=".0001[s]")
        harmonic = solve()

        def source(run, index, name, expression, derived=False):
            frame = run["result"]["series"][index]
            field = next(row for row in frame["fields"] if row["name"] == name)
            return dict(run=run["run"], revision=run["revision"], artifact=run["result"]["source"]["artifact"],
                        mesh=field["mesh"], checksum=field["hash"], field=name, frame=index,
                        name=expression, derived=derived)

        probe = [length, side / 2, side / 2]
        response = a.call("evaluate-analysis", spec=dict(kind="profile", history_axis="frequency",
                          source=source(harmonic, 0, "displacement_phasor", "Magnitude", True),
                          start_m=probe, phasor_view="polar", phasor="phase", phasor_axis="x"))
        for sample, frequency in zip(response["samples"], [8, 22], strict=True):
            omega = 2 * math.pi * frequency
            stiffness = modulus * (1 + 1j * omega * .0001)
            wavenumber = cmath.sqrt(density * (omega**2 - 8j * omega) / stiffness)
            transfer = np.eye(2, dtype=complex)
            c, s = cmath.cos(wavenumber*segment), cmath.sin(wavenumber*segment)
            for factor in factors:
                impedance = stiffness*wavenumber*factor
                transfer = np.array([[c, s/impedance], [-s*impedance, c]]) @ transfer
            expected = 300 * transfer[0, 1] / transfer[1, 1]
            measured = complex(sample["complex"]["real"], sample["complex"]["imaginary"])
            print("STEP harmonic relative error", frequency, abs(measured - expected) / abs(expected))
            assert measured == pytest.approx(expected, rel=.003)

        a.edit("change-study", study=study, kind="time")
        a.assign("solid.damp", domains, node=damping, alpha="0", beta="0")
        times = [0., .0042, .0084, .012]
        loads = [0., 300., 175., -75.]
        a.edit("define", kind="func.interp", name="stepDrive", argument="time", argument_unit="s", output_unit="Pa",
               table=[dict(x=f"{t}[s]", y=f"{value}[Pa]") for t, value in zip(times, loads, strict=True)])
        a.assign("solid.bload", [end], node=load, Fx="stepDrive(t)", Fy="0", Fz="0")
        a.edit("configure-dynamics", study=study, interval="3[ms]", outputs=4, substeps=12)
        transient = solve()
        schedule, = transient["result"]["load_schedules"]
        np.testing.assert_allclose(schedule["samples"], np.column_stack((times, loads)))

        def drive_integral(time):
            if time <= 0:
                return 0.
            samples = [t for t in times if t < time] + [time]
            return np.trapezoid(np.interp(samples, times, loads), samples)

        for index, frame in enumerate(transient["result"]["series"]):
            time = frame["source"]["quantity"]["time_s"]
            # The right layer's reflected wave returns to the driving face
            # after one round trip. The fixed-end reflection arrives later.
            reflection = (factors[-1]-factors[0])/sum(factors) if layered else 0.
            expected = (drive_integral(time) + 2*reflection*drive_integral(time-2*segment/speed)) / (
                density*speed*factors[-1])
            result = a.call("spatial-samples", **source(transient, index, "displacement", "x"), start_m=probe)
            measured = result["samples"][0]["value"]
            print("STEP transient displacement error (m)", time, abs(measured - expected))
            assert measured == pytest.approx(expected, abs=.8e-6)
    with Service(project) as service:
        a = Author(service)
        for run in (modal, harmonic, transient):
            stored = a.call("run", run=run["run"])["result"]
            assert stored["source"] == run["result"]["source"]
        a.edit("change-study", study=study, kind="freq")
        assert a.science()["frequency"] == ["8[Hz]", "22[Hz]"]
        a.edit("change-study", study=study, kind="time")
        assert a.science()["time"]["substeps"] == 12


def test_translation_suggestions_require_one_common_exterior_match():
    from studio.engineering.science import boundary_preview

    def inventory(xs):
        faces = [dict(number=i+1, owners=["extrusion"], bounds=[x,0,0,x,1,1], measure=1,
                      up=[1], down=[i+1]) for i,x in enumerate(xs)]
        edges = [dict(number=i+1, owners=["extrusion"], bounds=[x,0,0,x,1,0], measure=1,
                      up=[i+1]) for i,x in enumerate(xs)]
        return dict(boundary=faces, edge=edges)

    before = inventory([0, 2])
    after = inventory([5, 3])
    assert boundary_preview(before, after, [1,2]) == ([1,2], [3.,0.,0.])
    assert boundary_preview(before, after, [1]) is None
    for update in (dict(owners=["other"]), dict(up=[1,2]), dict(measure=.9)):
        changed = inventory([5, 3])
        changed["boundary"][0].update(update)
        assert boundary_preview(before, changed, [1,2]) is None
    assert boundary_preview(before, inventory([3,5,7]), [1,2]) is None


@pytest.mark.parametrize('direction', ('radial', 'axial'))
def test_revolved_thermal_contact_resistance(tmp_path, direction):
    from studio.engineering.fields import solution_archive
    from studio.engineering.thermal import reaction_measure, reaction_values

    radial = direction == 'radial'
    with Service.blank(tmp_path / f'{direction}-annular-contact') as service:
        a = Author(service)
        a.edit('component', dimension='2Daxi')
        a.insert('rectangle', x='20[mm]', w='10[mm]', h='20[mm]')
        a.insert('rectangle', **(dict(x='30[mm]', w='15[mm]', h='20[mm]') if radial else
                                 dict(x='20[mm]', w='10[mm]', y='20[mm]', h='15[mm]')))
        finalizer = next(node['node'] for node in a.snap['nodes'] if node['kind'] == 'geom.finalize')
        a.edit('configure', node=finalizer, fields=dict(action='none'))
        a.prepare()
        a.interface('ht')
        a.interface('stationary')
        a.size('1.2[mm]')
        axis = 0 if radial else 1
        domains = sorted(a.shape['entities']['domain'], key=lambda row: row['bounds'][axis])
        for domain, k in zip(domains, (10, 20), strict=True):
            a.assign('material', [domain['number']], k=f'{k}[W/(m*K)]', rho='2000', Cp='1000')
        pair, = [node['node'] for node in a.snap['nodes'] if node['kind'] == 'pair.identity']
        resistance = .0015
        a.edit('configure', node=pair, fields=dict(rth=f'{resistance}[m^2*K/W]'))
        faces = a.shape['entities']['boundary']
        clamps = []
        clamp_features = []
        for coordinate, temperature in zip((.02, .045) if radial else (0., .035), (340, 300), strict=True):
            boundary, = [face['number'] for face in faces if all(
                abs(face['bounds'][i]-coordinate) < 1e-8 for i in (axis, axis+3))]
            clamp_features.append(a.assign('ht.temperature', [boundary], T0=f'{temperature}[K]'))
            clamps.append(boundary)
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])['run']
        stationary = run_job(a, 'compute', study=view['study'], mesh=mesh)
        if radial:
            area = math.tau*.03*.02
            hot_solid = math.log(.03/.02)/(math.tau*.02*10)
            cold_solid = math.log(.045/.03)/(math.tau*.02*20)
        else:
            area = math.pi*(.03**2-.02**2)
            hot_solid, cold_solid = .02/(area*10), .015/(area*20)
        power = 40/(hot_solid + resistance/area + cold_solid)
        result = stationary['result']
        contact, = result['thermal_contacts']
        assert contact['revolved'] and contact['rate_unit'] == 'W'
        assert contact['measure'] == pytest.approx(area, rel=1e-7)
        print(direction, 'contact', contact['heat_rate'], 'reference', power)
        assert abs(contact['heat_rate']) == pytest.approx(power, rel=.002)
        assert sorted([contact['source_K'], contact['destination_K']]) == pytest.approx(
            [300+power*cold_solid, 340-power*hot_solid], abs=.03)
        source = result['source']
        blob = service.artifact(dict(version=1, project=service.project, run=stationary['run'], artifact=source['artifact']))
        with solution_archive(blob, source) as sol:
            _, _, factor = reaction_measure(sol)
            rates = [factor*reaction_values(sol, sol._node_mask('boundary', [boundary]), 0).sum()
                     for boundary in clamps]
        assert rates == pytest.approx([power, -power], rel=.002)
        assert sum(rates) == pytest.approx(0, abs=power*1e-6)

        if radial:
            a.edit('change-study', study=view['study'], kind='time')
            for name, start, boundary, node in zip(('hotRamp', 'coldRamp'), (340, 300), clamps, clamp_features, strict=True):
                a.edit('define', kind='func.interp', name=name, argument='time', argument_unit='s', output_unit='K',
                       table=[dict(x='0[s]', y=f'{start}[K]'), dict(x='2[s]', y=f'{start+4}[K]')])
                a.assign('ht.temperature', [boundary], node=node, T0=f'{name}(t)')
            a.assign('ht.source', [domain['number'] for domain in domains], Q0='4e6[W/m^3]')
            a.edit('configure-time', study=view['study'], interval='1[s]', outputs=2, substeps=2,
                   bdf='2', initial_temperature_run=stationary['run'])
            timed = run_job(a, 'compute', study=view['study'], mesh=mesh)['result']
            assert timed['source']['mesh_hash'] == source['mesh_hash']
            for frame in timed['series']:
                delta = 2*frame['source']['quantity']['time_s']
                row, = frame['thermal_contacts']
                assert row['revolved'] and row['rate_unit'] == 'W'
                for side in ('source_K', 'destination_K'):
                    assert row[side] == pytest.approx(contact[side]+delta, abs=.002)
                assert row['heat_rate'] == pytest.approx(contact['heat_rate'], rel=2e-4)
                assert frame['thermal_reaction']['outward_W'] == pytest.approx(0., abs=2e-4)


@pytest.mark.parametrize("dimension", ("2D", "2Daxi", "3D"))
def test_paired_electrical_contact_resistance(tmp_path, dimension):
    import numpy as np
    from studio.engineering.electric import contact_ohmic_power
    from studio.engineering.fields import solution_archive

    revolved = dimension == "2Daxi"
    spatial = dimension == "3D"
    conductivity = (10., 20.)
    contact_resistance = .0015
    with Service.blank(tmp_path/"electrical-contact") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if revolved:
            a.insert("rectangle", x="20[mm]", w="10[mm]", h="20[mm]")
            a.insert("rectangle", x="30[mm]", w="15[mm]", h="20[mm]")
            limits = (.02, .045)
            area = math.tau*.03*.02
            bulk = [math.log(1.5)/(math.tau*.02*value) for value in conductivity]
        else:
            shape = "block" if spatial else "rectangle"
            cross_section = dict(h="10[mm]", **({"d": "10[mm]"} if spatial else {}))
            a.insert(shape, w="10[mm]", **cross_section)
            a.insert(shape, x="10[mm]", w="20[mm]", **cross_section)
            limits = (0., .03)
            area = .0001 if spatial else .01
            bulk = [length/(area*value) for length, value in zip((.01, .02), conductivity, strict=True)]
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        a.interface("ec")
        a.interface("stationary")
        a.size("1.6[mm]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for body, value in zip(domains, conductivity, strict=True):
            a.assign("material", [body["number"]], sigma=f"{value}[S/m]")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        with pytest.raises(Error, match="invalid-electrical-resistance"):
            a.edit("configure", node=pair, fields=dict(electrical_resistance="-1[ohm*m^2]"))
        a.edit("configure", node=pair, fields=dict(electrical_resistance=f"{contact_resistance}[ohm*m^2]"))
        electrodes = []
        for at, voltage in zip(limits, (1, 0), strict=True):
            boundary, = (row["number"] for row in a.shape["entities"]["boundary"]
                         if all(abs(row["bounds"][i]-at) < 1e-9 for i in (0, 3)))
            if voltage:
                a.assign("ec.pot", [boundary], V0="1[V]")
            else:
                a.assign("ec.ground", [boundary])
            electrodes.append(boundary)
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])["run"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh)
        result = job["result"]
        contact, = result["electrical_contacts"]
        expected = 1/(sum(bulk)+contact_resistance/area)
        assert contact["current_unit"] == ("A" if spatial or revolved else "A/m")
        assert bool(contact.get("revolved")) == revolved
        assert contact["measure"] == pytest.approx(area, rel=1e-7)
        assert abs(contact["current"]) == pytest.approx(expected, rel=2e-4)
        assert abs(contact["current_density_A_m2"]) == pytest.approx(expected/area, rel=2e-4)
        assert sorted((contact["source_V"], contact["destination_V"])) == pytest.approx(
            [expected*bulk[1], 1-expected*bulk[0]], abs=2e-5)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            native = sol.arrays(0)["potential loads"]
            if revolved:
                native = native*(math.tau/sol.meta["axial_current_factor"])
            terminal_currents = [float(native[sol._node_mask("boundary", [boundary])].sum())
                                 for boundary in electrodes]
            if dimension == "2D":
                owners = {face["number"]: face["up"][0] for face in a.shape["entities"]["boundary"]}
                selected = sol._node_mask("domain", [owners[contact["source"][0]]])
                y = sol.topo.nodes[:, 1]*sol.scale
                varying = np.where(selected, .4+.24*(y/.01-.5), 0.)
                losses = contact_ohmic_power(sol, varying, [contact], owners)
                expected_loss = area/contact_resistance*(.4**2+.24**2/12)
                assert losses[contact["pair"]] == pytest.approx(expected_loss, rel=1e-10)
        assert terminal_currents == pytest.approx([expected, -expected], rel=2e-4)
        assert abs(sum(terminal_currents)) < expected*1e-7
        balance = result["electrical_balance"]
        assert balance["contact_power"][contact["pair"]] == pytest.approx(expected**2*contact_resistance/area,
                                                                         rel=2e-4)
        contact_sides = [row for row in balance["boundaries"]
                         if row["boundary"] in contact["source"] + contact["destination"]]
        assert len(contact_sides) == 2 and all(row["neighbor"] for row in contact_sides)
        assert sorted(row["outward"] for row in contact_sides) == pytest.approx([-expected, expected], rel=.003)
        assert abs(balance["exterior_outward"]) < expected*.003
        print(dimension, contact, terminal_currents, flush=True)

        if dimension == "2D":
            a.edit("configure", node=pair, fields=dict(electrical_resistance="0[ohm*m^2]"))
            perfect = run_job(a, "compute", study=info["study"], mesh=mesh)
            assert "electrical_contacts" not in perfect["result"]
            assert perfect["result"]["source"]["mesh_hash"] == source["mesh_hash"]
            address = dict(version=1, project=service.project, run=perfect["run"],
                           artifact=perfect["result"]["source"]["artifact"])
            with solution_archive(service.artifact(address), perfect["result"]["source"]) as sol:
                mask = sol._node_mask("boundary", contact["source"] + contact["destination"])
                np.testing.assert_allclose(sol.arrays(0)["potential"][mask], .5, atol=1e-7)


@pytest.mark.parametrize("dimension", ("2D", "2Daxi", "3D"))
def test_stationary_contact_conductivity_feedback(tmp_path, dimension):
    import numpy as np
    from studio.engineering.fields import solution_archive

    spatial, revolved = dimension == "3D", dimension == "2Daxi"
    voltage, resistance = 1.15, .00015
    half_length = .03*np.log(1.5) if revolved else .01
    area = math.tau*.03*.01 if revolved else .0001 if spatial else .01
    lower, upper = (.02, .045) if revolved else (0., .02)

    # Use electric potential as the independent variable on each half.
    # Heat conservation gives the same temperature law in x and in the transformed radial coordinate.
    def profile(current_density):
        v = np.linspace(0., (voltage-current_density*resistance)/2, 32769)
        ratio = np.exp(-.8*v*(voltage-v))
        return v, ratio, 80*ratio

    lo, hi = 0., voltage/resistance
    for _ in range(55):
        current_density = (lo+hi)/2
        v, _, conductivity = profile(current_density)
        if np.trapezoid(conductivity, v) > current_density*half_length:
            lo = current_density
        else:
            hi = current_density
    v, ratio, conductivity = profile(current_density)
    distance = np.r_[0., np.cumsum((conductivity[1:]+conductivity[:-1])*np.diff(v)/(2*current_density))]
    expected_current = area*current_density
    expected_power = area*current_density**2*resistance

    with Service.blank(tmp_path/"conductivity-feedback") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for interface in ("ht", "ec", "mp.jh", "stationary"):
            a.interface(interface)
        if revolved:
            a.insert("rectangle", x="20[mm]", w="10[mm]", h="10[mm]")
            a.insert("rectangle", x="30[mm]", w="15[mm]", h="10[mm]")
        else:
            shape = "block" if spatial else "rectangle"
            section = dict(h="10[mm]", **({"d": "10[mm]"} if spatial else {}))
            a.insert(shape, w="10[mm]", **section)
            a.insert(shape, x="10[mm]", w="10[mm]", **section)
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(electrical_resistance=f"{resistance}[ohm*m^2]"))
        a.edit("define", kind="func.interp", name="jointSigma", argument="temperature", argument_unit="K",
               output_unit="S/m", table=[dict(x="280[K]", y="112[S/m]"), dict(x="345[K]", y="8[S/m]")])
        a.assign("material", [1, 2], k="1[W/(m*K)]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]", sigma="jointSigma(T)")
        a.assign("ht.init", T0="300[K]")
        left, right = (next(row["number"] for row in a.shape["entities"]["boundary"]
                            if max(abs(row["bounds"][axis]-x) for axis in (0, 3)) < 1e-9) for x in (lower, upper))
        a.assign("ec.ground", [left])
        a.assign("ec.pot", [right], V0=f"{voltage}[V]")
        a.assign("ht.temperature", [left, right], T0="300[K]")
        a.size("2[mm]" if spatial else ".45[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        heat, contact = result["contact_joule_heat"], result["electrical_contacts"][0]
        suffix = "W" if revolved or spatial else "W_per_m"
        assert abs(contact["current"]) == pytest.approx(expected_current, rel=.002)
        assert heat["total_"+suffix] == pytest.approx(expected_power, rel=.002)
        assert heat["outward_"+suffix] == pytest.approx(voltage*expected_current, rel=.002)
        assert abs(heat["residual_"+suffix]) < .0001*expected_power
        feedback, source = heat["conductivity_feedback"], result["source"]
        assert feedback["iterations"] >= 3 and feedback["initial_contact_power"] > 1.05*heat["total_"+suffix]
        assert feedback["maximum_potential_change_V"] <= feedback["potential_tolerance_V"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            path = (.03*np.minimum(np.log(x/lower), np.log(upper/x)) if revolved else np.minimum(x, upper-x))
            true_v = np.interp(path, distance, v)
            true_T = np.interp(path, distance, 300+50*(1-ratio))
            left_body = sol._node_mask("domain", [1])
            np.testing.assert_allclose(sol.arrays(0)["potential"], np.where(left_body, true_v, voltage-true_v), atol=.0005)
            np.testing.assert_allclose(sol.evaluate("T", 0), true_T, rtol=0, atol=.02)
            trace = sol.meta["contact_conductivity_feedback"]["history"]
            assert trace[-1]["potential_sha256"] == heat["potential_sha256"]
            assert trace[-2]["potential_sha256"] == heat["precursor_sha256"]
        print("Conductivity feedback", dimension, job["run"], heat, flush=True)


@pytest.mark.parametrize("dimension", ("2D", "2Daxi", "3D"))
def test_joule_heating_through_paired_thermal_contact(tmp_path, dimension):
    import numpy as np
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    revolved = dimension == "2Daxi"
    spatial = dimension == "3D"
    axis = 1 if revolved else 0
    area = math.pi*(.03**2-.02**2) if revolved else .0001 if spatial else .01
    with Service.blank(tmp_path/"joule-contact") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if revolved:
            a.insert("rectangle", x="20[mm]", w="10[mm]", h="10[mm]")
            a.insert("rectangle", x="20[mm]", y="10[mm]", w="10[mm]", h="20[mm]")
        else:
            shape = "block" if spatial else "rectangle"
            cross_section = {"h": "10[mm]", **({"d": "10[mm]"} if spatial else {})}
            a.insert(shape, w="10[mm]", **cross_section)
            a.insert(shape, x="10[mm]", w="20[mm]", **cross_section)
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        a.interface("ec")
        a.interface("ht")
        a.interface("mp.jh")
        a.interface("stationary")
        a.size("2.5[mm]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][axis])
        for body, sigma, k in zip(domains, (10, 20), (6, 12), strict=True):
            a.assign("material", [body["number"]], sigma=f"{sigma}[S/m]", k=f"{k}[W/(m*K)]",
                     rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        inlet, outlet = (next(item["number"] for item in a.shape["entities"]["boundary"]
                              if all(abs(item["bounds"][i]-x) < 1e-9 for i in (axis, axis+3))) for x in (0., .03))
        drive = a.assign("ec.pot", [inlet], V0="2[V]")
        a.assign("ec.ground", [outlet])
        hot = a.assign("ht.temperature", [inlet], T0="302[K]")
        cold = a.assign("ht.temperature", [outlet], T0="300[K]")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".0015[ohm*m^2]"))
        view = a.science()
        mesh = None
        if not spatial:
            assert not view["diagnostics"], view["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=view["component"])
            joint = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = joint["result"]
            current_density = 2/(.001+.001+.0015)
            expected = area*.0015*current_density**2
            contact_heat = result["contact_joule_heat"]
            suffix = "W" if revolved else "W_per_m"
            assert contact_heat["partition"] == "equal" and contact_heat["revolved"] == revolved
            assert contact_heat["total_"+suffix] == pytest.approx(expected, rel=1e-6)
            assert contact_heat["outward_"+suffix] == pytest.approx(2*current_density*area, rel=1e-6)
            assert abs(contact_heat["residual_"+suffix]) < 1e-6
            joint_source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=joint["run"],
                                         artifact=joint_source["artifact"]))
            with solution_archive(blob, joint_source) as sol:
                raw = sol.arrays(0)
                assert contact_heat["potential_sha256"] == digest(raw["potential"].astype("<f8").tobytes())
                assert sol.meta["contact_joule_heat"][0]["flux_density_W_m2"][0] == pytest.approx(expected/area)
                reaction = raw["temperature loads"]*(math.tau if revolved else 1.)
                assert [-reaction[sol._node_mask("boundary", [face])].sum() for face in (inlet, outlet)
                        ] == pytest.approx([196.42857143*area, 946.42857143*area], rel=1e-6)
            print("Resistive joint", joint["run"], contact_heat, flush=True)

            if not revolved:
                with pytest.raises(Error, match="invalid-contact-heat-fraction"):
                    a.edit("configure", node=pair, fields={"source_heat_fraction": "1.1"})
                a.edit("configure", node=pair, fields={"source_heat_fraction": ".25"})
                divided = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
                division = divided["result"]["contact_joule_heat"]
                assert division["partition"] == "prescribed" and division["pairs"][0]["source_fraction"] == .25
                assert division["total_W_per_m"] == pytest.approx(expected, rel=1e-7)
                assert division["outward_W_per_m"] == pytest.approx(contact_heat["outward_W_per_m"], rel=1e-7)
                assert division["potential_sha256"] == contact_heat["potential_sha256"]
                divided_source = divided["result"]["source"]
                divided_address = dict(version=1, project=service.project, run=divided["run"],
                                       artifact=divided_source["artifact"])
                with solution_archive(service.artifact(divided_address), divided_source) as sol:
                    reaction = sol.arrays(0)["temperature loads"]
                    assert [-reaction[sol._node_mask("boundary", [face])].sum() for face in (inlet, outlet)
                            ] == pytest.approx([1.5051020408, 9.9234693878], rel=1e-6)
                print("Prescribed partition", divided["run"], division, flush=True)
                a.edit("configure", node=pair, fields={"source_heat_fraction": ".5"})

                # Bilinear potentials give a nonuniform normal current and a quadratic joint source.
                a.assign("ec.pot", [inlet], node=drive, V0="2[V]*(1+y/20[mm])")
                voltage_sides = []
                for edge in a.shape["entities"]["boundary"]:
                    x0, y0, _, x1, y1, _ = edge["bounds"]
                    if y0 == y1 and x0 != x1:
                        base = "(1-x/35[mm])" if x0 < .009 else "((30[mm]-x)/70[mm])"
                        factor = 1+y0/.02
                        voltage_sides.append(a.assign("ec.pot", [edge["number"]], V0=f"{2*factor:.17g}[V]*{base}"))
                assert len(voltage_sides) == 4
                nonuniform = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
                spread = nonuniform["result"]["contact_joule_heat"]
                integral = .01*(1+.5+.25/3)
                analytic_contact = current_density**2*.0015*integral
                assert spread["total_W_per_m"] == pytest.approx(analytic_contact, rel=.004)
                normal_bulk = current_density**2*.002*integral
                tangent_bulk = .01*50**2*sum(
                    sigma*length*(v0*v0+v0*v1+v1*v1)/3 for sigma, length, v0, v1 in
                    ((10., .01, 2., 10/7), (20., .02, 4/7, 0.)))
                assert nonuniform["result"]["bulk_joule_heat"]["generated"] == pytest.approx(
                    normal_bulk+tangent_bulk, rel=.002)
                assert spread["outward_W_per_m"] == pytest.approx(
                    analytic_contact+normal_bulk+tangent_bulk, rel=1.5e-4)
                assert abs(spread["residual_W_per_m"]) < 3e-4
                print("Graded contact", nonuniform["run"], spread, flush=True)
                for node in voltage_sides:
                    a.edit("remove-input", node=node)
                a.assign("ec.pot", [inlet], node=drive, V0="2[V]")
        else:
            assert not view["diagnostics"], view["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=view["component"])
            joint = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = joint["result"]
            current_density = 2/(.001+.001+.0015)
            expected = area*.0015*current_density**2
            contact_heat = result["contact_joule_heat"]
            assert contact_heat["spatial"] and not contact_heat["revolved"]
            assert contact_heat["partition"] == "equal"
            assert contact_heat["total_W"] == pytest.approx(expected, rel=2e-4)
            assert contact_heat["outward_W"] == pytest.approx(2*current_density*area, rel=2e-4)
            assert abs(contact_heat["residual_W"]) < 1e-5
            joint_source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=joint["run"],
                                         artifact=joint_source["artifact"]))
            with solution_archive(blob, joint_source) as sol:
                raw = sol.arrays(0)
                assert contact_heat["potential_sha256"] == digest(raw["potential"].astype("<f8").tobytes())
                transfer = sol.meta["contact_joule_heat"][0]
                assert transfer["area_m2"] == pytest.approx(area)
                jump, *nonconstant = transfer["jump_coefficients_V"]
                assert jump**2/.0015 == pytest.approx(expected/area, rel=.001)
                assert nonconstant == pytest.approx([0]*5, abs=5e-4)
                assert transfer["maximum_trace_error_V"] < .001
                reaction = raw["temperature loads"]
                assert [-reaction[sol._node_mask("boundary", [face])].sum() for face in (inlet, outlet)
                        ] == pytest.approx([196.42857143*area, 946.42857143*area], rel=2e-4)
            print("Uniform spatial joint", joint["run"], contact_heat, flush=True)

            # Manufacture a solution that varies in both directions on the contact rectangle.
            a.assign("ec.pot", [inlet], node=drive, V0="2[V]*(1+y/20[mm]+z/40[mm])")
            lateral = []
            for face in a.shape["entities"]["boundary"]:
                x0, y0, z0, x1, y1, z1 = face["bounds"]
                if x1-x0 <= 1e-9:
                    continue
                if abs(y1-y0) < 1e-9:
                    factor = f"({1+y0/.02:.16g}+z/40[mm])"
                elif abs(z1-z0) < 1e-9:
                    factor = f"({1+z0/.04:.16g}+y/20[mm])"
                else:
                    continue
                base = "(1-x/35[mm])" if x0 < .009 else "(30[mm]-x)/70[mm]"
                shape = f"{factor}*({base})"
                lateral.append((face["number"], shape, a.assign("ec.pot", [face["number"]], V0=f"2[V]*{shape}")))
            assert len(lateral) == 8
            a.size("1.25[mm]")
            graded_mesh = run_job(a, "generate-mesh", component=view["component"])
            nonuniform = run_job(a, "compute", study=view["study"], mesh=graded_mesh["run"])
            spread = nonuniform["result"]["contact_joule_heat"]
            a1, a2 = .50, .25
            integral = area*(1+a1+a2 + (a1*a1+a2*a2)/3 + a1*a2/2)
            analytic_contact = current_density**2*.0015*integral
            normal_bulk = current_density**2*.002*integral
            tangent_bulk = area*(50**2+25**2)*sum(
                sigma*length*(v0*v0+v0*v1+v1*v1)/3 for sigma, length, v0, v1 in
                ((10., .01, 2., 10/7), (20., .02, 4/7, 0.)))
            assert spread["total_W"] == pytest.approx(analytic_contact, rel=.002)
            assert spread["outward_W"] == pytest.approx(analytic_contact+normal_bulk+tangent_bulk, rel=.002)
            assert abs(spread["residual_W"]) < 1e-6
            assert spread["pairs"][0]["maximum_trace_error_V"] < .01
            print("Two-coordinate graded joint", nonuniform["run"], spread, flush=True)
            for _, _, node in lateral:
                a.edit("remove-input", node=node)
            a.assign("ec.pot", [inlet], node=drive, V0="2[V]")
            a.size("2.5[mm]")
        a.edit("configure", node=pair, fields=dict(electrical_resistance="0[ohm*m^2]"))
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        contact, = result["thermal_contacts"]
        assert contact["heat_rate"] == pytest.approx(375*area, rel=3e-4)
        assert contact["source_K"] - contact["destination_K"] == pytest.approx(.75, abs=2e-4)
        unit = "W" if spatial or revolved else "W/m"
        reaction = "outward_W" if unit == "W" else "outward_W_per_m"
        assert result["thermal_reaction"][reaction] == pytest.approx(2000*area, rel=2e-5)
        power = result["bulk_joule_heat"]
        assert power["unit"] == unit
        assert [row["power"] for row in power["domains"]] == pytest.approx([1000*area]*2, rel=2e-5)
        assert power["generated"] == pytest.approx(result["thermal_reaction"][reaction], rel=1e-7)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            nodes = sol.topo.nodes*sol.scale
            arrays = sol.arrays(0)
            assert digest(arrays["joule heating"].astype("<f8").tobytes()) == power["checksum"]
            for body, sigma, k, heat in zip(domains, (10, 20), (6, 12), (1e5, 5e4), strict=True):
                mask = sol._node_mask("domain", [body["number"]])
                if sigma == 10:
                    x = nodes[mask, axis]
                    analytical_T = 302 + 625*x/k - heat*x**2/(2*k)
                    analytical_V = 2 - 1000*x/sigma
                else:
                    x = .03 - nodes[mask, axis]
                    analytical_T = 300 + 1375*x/k - heat*x**2/(2*k)
                    analytical_V = 1000*x/sigma
                np.testing.assert_allclose(arrays["temperature"][mask], analytical_T, atol=.0015, rtol=0)
                np.testing.assert_allclose(arrays["potential"][mask], analytical_V, atol=.002, rtol=0)
            print(dimension, contact, power, result["thermal_reaction"], flush=True)

        a.edit("change-study", study=view["study"], kind="time")
        for name, initial, boundary, node in (("hotRamp", 302, inlet, hot), ("coldRamp", 300, outlet, cold)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit="K", table=[dict(x="0[s]", y=f"{initial}[K]"), dict(x="2[s]", y=f"{initial+4}[K]")])
            a.assign("ht.temperature", [boundary], node=node, T0=f"{name}(t)")
        a.assign("ht.source", [domain["number"] for domain in domains], Q0="2e6[W/m^3]")
        a.edit("configure-time", study=view["study"], interval="1[s]", outputs=2, substeps=2,
               bdf="2", initial_temperature_run=job["run"])
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        transient = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        timed = transient["result"]
        assert timed["convergence"] == "converged" and timed["source"]["mesh_hash"] == source["mesh_hash"]
        assert timed["initial_temperature"]["run"] == job["run"]
        timed_blob = service.artifact(dict(version=1, project=service.project, run=transient["run"],
                                           artifact=timed["source"]["artifact"]))
        with solution_archive(blob, source) as stationary, solution_archive(timed_blob, timed["source"]) as sol:
            for i, frame in enumerate(timed["series"]):
                dt = frame["source"]["quantity"]["time_s"]
                assert dt == i+1
                arrays, before = sol.arrays(i), stationary.arrays(0)
                np.testing.assert_allclose(arrays["temperature"], before["temperature"]+2*dt, atol=.002, rtol=0)
                np.testing.assert_allclose(arrays["potential"], before["potential"], atol=1e-7, rtol=0)
                row, = frame["thermal_contacts"]
                for field in ("source_K", "destination_K"):
                    assert row[field] == pytest.approx(contact[field]+2*dt, abs=.002)
                assert row["heat_rate"] == pytest.approx(contact["heat_rate"], rel=3e-4)
                generated = frame["bulk_joule_heat"]
                assert generated["unit"] == unit
                assert [row["power"] for row in generated["domains"]] == pytest.approx([1000*area]*2, rel=2e-5)
                assert generated["generated"] == pytest.approx(frame["thermal_reaction"][reaction], rel=2e-5)
                assert generated["checksum"] == digest(arrays["joule heating"].astype("<f8").tobytes())
                print(dimension, dt, float(np.max(np.abs(arrays["temperature"]-before["temperature"]-2*dt))),
                      row["heat_rate"], generated["generated"], frame["thermal_reaction"][reaction], flush=True)

        if dimension in ("2D", "3D"):
            total_key = "total_W" if spatial else "total_W_per_m"
            a.edit("configure", node=pair, fields={"electrical_resistance": ".0015[ohm*m^2]"})
            a.edit("configure-time", study=view["study"], interval="1[s]", outputs=2, substeps=2,
                   bdf="2", initial_temperature_run=joint["run"])
            a.edit("define", kind="func.interp", name="driveRamp", argument="time", argument_unit="s", output_unit="V",
                   table=[dict(x="0[s]", y="2[V]"), dict(x="2[s]", y="3[V]")])
            a.assign("ec.pot", [inlet], node=drive, V0="driveRamp(t)")
            side = next(face["number"] for face in a.shape["entities"]["boundary"]
                        if abs(face["bounds"][1]) < 1e-10 and abs(face["bounds"][4]) < 1e-10)
            bias = a.assign("ec.pot", [side], V0="1[V]")
            assert any(row["code"] == "contact-joule-time-drive" for row in a.science()["issue_refs"].values())
            a.edit("remove-input", node=bias)
            initial_run, thermal_mesh = (nonuniform, graded_mesh) if spatial else (joint, mesh)
            initial_result = initial_run["result"]
            initial_source = initial_result["source"]
            initial_contact = initial_result["contact_joule_heat"]
            scheduled_lateral = []
            if spatial:
                a.size("1.25[mm]")
                a.assign("ec.pot", [inlet], node=drive, V0="driveRamp(t)*(1+y/20[mm]+z/40[mm])")
                for face, shape, _ in lateral:
                    scheduled_lateral.append(a.assign("ec.pot", [face], V0=f"driveRamp(t)*({shape})"))
            a.edit("configure-time", study=view["study"], interval="1[s]", outputs=2, substeps=1,
                   bdf="2", initial_temperature_run=initial_run["run"])
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            scheduled = run_job(a, "compute", study=view["study"], mesh=thermal_mesh["run"])
            result = scheduled["result"]
            for frame, voltage in zip(result["series"], (2.5, 3.), strict=True):
                heat = frame["contact_joule_heat"]
                assert heat["voltage_V"] == voltage and heat["reference_voltage_V"] == 3.
                assert heat["voltage_table"] == "driveRamp"
                assert heat[total_key] == pytest.approx(initial_contact[total_key]*(voltage/2)**2, rel=1e-7)
                assert heat["potential_sha256"] == next(f["hash"] for f in frame["fields"] if f["name"] == "potential")
                assert heat["potential_sha256"] != initial_contact["potential_sha256"]
                if spatial:
                    assert heat[total_key] == pytest.approx(analytic_contact*(voltage/2)**2, rel=.002)
            print("Scheduled contact voltage", scheduled["run"], [row["contact_joule_heat"] for row in result["series"]])
            from studio.engineering import quadrature
            scheduled_blob = service.artifact(dict(version=1, project=service.project, run=scheduled["run"],
                                                   artifact=result["source"]["artifact"]))
            with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                        run=initial_run["run"], artifact=initial_source["artifact"])),
                                  initial_source) as initial, solution_archive(scheduled_blob, result["source"]) as evolved:
                groups = [group for block in evolved.topo.bulk.values() for group in block]
                xyz = evolved.topo.nodes*evolved.scale
                start_temperature = initial.arrays(0)["temperature"]
                stored = [0.] + [1e6*quadrature.integrate(xyz, groups, evolved.arrays(i)["temperature"] -
                                                         start_temperature, False)[0] for i in range(2)]
                heat_capacity_rate = (stored[1], (3*stored[2]-4*stored[1]+stored[0])/2)
                volume = quadrature.integrate(xyz, groups, np.ones(len(xyz)), False)[1]
                for frame, rate in zip(result["series"], heat_capacity_rate, strict=True):
                    inward = (2e6*volume + frame["bulk_joule_heat"]["generated"]
                              + frame["contact_joule_heat"][total_key])
                    outward = frame["thermal_reaction"][reaction]
                    assert inward-outward == pytest.approx(rate, abs=2e-8 if spatial else 2e-4)
            if spatial:
                for node in scheduled_lateral:
                    a.edit("remove-input", node=node)
                a.size("2.5[mm]")
            a.edit("configure-time", study=view["study"], interval="1[s]", outputs=2, substeps=2,
                   bdf="2", initial_temperature_run=joint["run"])
            a.assign("ec.pot", [inlet], node=drive, V0="2[V]")
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            follow = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            resumed = follow["result"]
            assert resumed["convergence"] == "converged"
            assert resumed["initial_temperature"]["run"] == joint["run"]
            assert resumed["source"]["mesh_hash"] == joint_source["mesh_hash"]
            addr = dict(version=1, project=service.project, run=follow["run"], artifact=resumed["source"]["artifact"])
            ref_addr = dict(addr, run=joint["run"], artifact=joint_source["artifact"])
            with solution_archive(service.artifact(addr), resumed["source"]) as sol, solution_archive(
                    service.artifact(ref_addr), joint_source) as before:
                for i, frame in enumerate(resumed["series"]):
                    dt = frame["source"]["quantity"]["time_s"]
                    assert dt == i+1
                    arrays = sol.arrays(i)
                    heat = frame["contact_joule_heat"]
                    assert heat[total_key] == pytest.approx(contact_heat[total_key], rel=1e-7)
                    assert heat["potential_sha256"] == digest(arrays["potential"].astype("<f8").tobytes())
                    error = float(np.max(np.abs(arrays["temperature"]-before.arrays(0)["temperature"]-2*dt)))
                    assert error < .002
                    print("Transient resistive contact", follow["run"], dt, heat[total_key], error, flush=True)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_current_driven_transient_contact_joule_heating(tmp_path, dimension):
    spatial = dimension == "3D"
    shape = "block" if spatial else "rectangle"
    section = dict(d="12[mm]", h="8[mm]") if spatial else dict(h="12[mm]")
    project = tmp_path/"current-driven-joint"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.insert(shape, w="8[mm]", **section)
        a.insert(shape, x="8[mm]", w="16[mm]", **section)
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        for kind in ("ec", "ht", "mp.jh", "time"):
            a.interface(kind)
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for body, sigma, k in zip(domains, (16, 32), (8, 16), strict=True):
            a.assign("material", [body["number"]], sigma=f"{sigma}[S/m]", k=f"{k}[W/(m*K)]",
                     rho="2000[kg/m^3]", Cp="800[J/(kg*K)]")
        inlet, outlet = (next(face["number"] for face in a.shape["entities"]["boundary"]
                              if all(abs(face["bounds"][i]-x) < 1e-9 for i in (0, 3))) for x in (0., .024))
        for face in (inlet, outlet):
            a.assign("ht.temperature", [face], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        a.assign("ec.ground", [outlet])
        a.edit("define", kind="func.interp", name="driveCurrent", argument="time", argument_unit="s", output_unit="A/m^2",
               table=[dict(x=f"{time}[s]", y=f"{current}[A/m^2]") for time, current in enumerate((0., 1000., -1500., 0.))])
        a.assign("ec.ncd", [inlet], Jn="driveCurrent(t)")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".001[ohm*m^2]",
                                                   source_heat_fraction=".65"))
        a.size("2[mm]")
        view = a.science()
        a.edit("configure-time", study=view["study"], interval="1[s]", outputs=3, substeps=1, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    check_current_driven_joint(project, job["run"], spatial)


def check_current_driven_joint(project, run, spatial):
    import numpy as np
    from studio.engineering import quadrature
    from studio.engineering.fields import solution_archive

    area = .012*.008 if spatial else .012
    resistance, capacity = .001, 1.6e6
    # Use the existing spatial mortar tolerances for independent meshes.
    power_tolerance = 2e-4 if spatial else 2e-5
    potential_tolerance = .002 if spatial else 1e-5
    with Service(project) as service:
        result = Author(service).call("run", run=run)["result"]
        assert result["convergence"] == "converged"
        schedule, = result["electrical_schedules"]
        assert schedule["field"] == "Inward current density" and schedule["unit"] == "A/m^2"
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=run, artifact=source["artifact"]))
        suffix = "W" if spatial else "W_per_m"
        with solution_archive(blob, source) as sol:
            xyz = sol.topo.nodes*sol.scale
            domains = sorted(sol.topo.bulk, key=lambda domain: xyz[sol._node_mask("domain", [domain]), 0].min())
            groups = [group for domain in sol.topo.bulk.values() for group in domain]
            storage = [0.]
            for i, (frame, current) in enumerate(zip(result["series"], (1000., -1500., 0.), strict=True)):
                heat = frame["contact_joule_heat"]
                bulk = frame["bulk_joule_heat"]
                outward = frame["thermal_reaction"]["outward_"+suffix]
                assert heat["current_density_table"] == "driveCurrent"
                assert heat["current_density_A_m2"] == current and heat["reference_current_density_A_m2"] == -1500.
                assert heat["total_"+suffix] == pytest.approx(area*resistance*current**2, rel=power_tolerance, abs=1e-12)
                assert bulk["generated"] == pytest.approx(area*(.008/16+.016/32)*current**2, rel=power_tolerance, abs=1e-12)
                assert heat["pairs"][0]["source_fraction"] == .65
                assert heat["potential_sha256"] == next(row["hash"] for row in frame["fields"] if row["name"] == "potential")
                native = sol.arrays(i)
                for n, domain in enumerate(domains):
                    mask = sol._node_mask("domain", [domain])
                    x = xyz[mask, 0]
                    reference = (resistance+.016/32+(.008-x)/16) if n == 0 else (.024-x)/32
                    np.testing.assert_allclose(native["potential"][mask], current*reference, atol=potential_tolerance, rtol=0)
                storage.append(capacity*quadrature.integrate(xyz, groups, native["temperature"]-300, False)[0])
                rate = storage[1] if i == 0 else (3*storage[i+1]-4*storage[i]+storage[i-1])/2
                assert bulk["generated"]+heat["total_"+suffix] == pytest.approx(outward+rate, abs=1e-8)
                print("Scheduled contact current", run, current, heat["total_"+suffix],
                      bulk["generated"], outward, rate, flush=True)


@pytest.mark.parametrize("dimension,external_heat,tabulated,radiation", [
    ("2D", False, False, False), ("3D", False, False, False),
    ("2D", True, False, False), ("3D", True, False, False),
    ("2D", True, True, False), ("3D", False, True, False),
    ("2D", True, True, True), ("3D", True, False, True),
], ids=["2D", "3D", "2D-external-heat", "3D-external-heat", "2D-tabulated-capacity", "3D-tabulated-capacity",
        "2D-radiative-capacity", "3D-radiative"])
def test_two_terminal_transient_contact_joule_heating(tmp_path, dimension, external_heat, tabulated, radiation):
    import numpy as np
    from studio.engineering import quadrature
    from studio.engineering.fields import solution_archive

    spatial = dimension == "3D"
    shape = "block" if spatial else "rectangle"
    section = dict(d="12[mm]", h="8[mm]") if spatial else dict(h="12[mm]")
    project = tmp_path/"two-terminal-contact"
    programs = {
        "supply": ((0., .5), (1., 3.), (2., 2.), (3., -1.), (4., 0.)),
        "returnBus": ((0., .5), (1.5, 2.), (3., 2.), (4., 0.)),
    }
    wall_flux = (0., 50., 20., -35., 75.)
    coefficient = (25., 30., 35., 40., 50.)
    ambient = (300., 296., 297., 298., 304.)
    source_power_density = (0., 5000., -4000., 6000., 10000.)
    emissivity = (0., .5, .55, .75, .6)
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.insert(shape, w="8[mm]", **section)
        a.insert(shape, x="8[mm]", w="16[mm]", **section)
        finalizer, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        for kind in ("ec", "ht", "mp.jh", "time"):
            a.interface(kind)
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        if tabulated:
            a.edit("define", kind="func.interp", name="padCp", argument="temperature", argument_unit="K",
                   output_unit="J/(kg*K)", table=[dict(x="297[K]", y="200[J/(kg*K)]"),
                                                    dict(x="305[K]", y="1800[J/(kg*K)]")])
        for body, sigma, k in zip(domains, (16, 32), (8, 16), strict=True):
            a.assign("material", [body["number"]], sigma=f"{sigma}[S/m]", k=f"{k}[W/(m*K)]",
                     rho="2000[kg/m^3]", Cp="padCp(T)" if tabulated and sigma == 16 else "800[J/(kg*K)]")
        inlet, outlet = (next(face["number"] for face in a.shape["entities"]["boundary"]
                              if all(abs(face["bounds"][i]-x) < 1e-9 for i in (0, 3))) for x in (0., .024))
        for face in (inlet, outlet):
            a.assign("ht.temperature", [face], T0="300[K]")
        if external_heat:
            cool, heat_faces = ([face["number"] for face in a.shape["entities"]["boundary"]
                                if all(abs(face["bounds"][i]-y) < 1e-9 for i in (1, 4))]
                               for y in (0., .012))
            assert len(cool) == len(heat_faces) == 2
            for name, unit, samples in (
                ("wallPulse", "W/m^2", wall_flux),
                ("emissivity", "1", emissivity) if radiation else ("film", "W/(m^2*K)", coefficient),
                ("airTemperature", "K", ambient), ("heaterCore", "W/m^3", source_power_density),
            ):
                a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                       output_unit=unit, table=[dict(x=f"{time}[s]", y=f"{value}[{unit}]")
                                                for time, value in enumerate(samples)])
            a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=heat_faces,
                   variant="general", fields=dict(q0="wallPulse(t)"))
            if radiation:
                a.assign("ht.radiation", cool, eps="emissivity(t)", Tamb="airTemperature(t)")
            else:
                a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=cool,
                       variant="convective", fields=dict(h="film(t)", Text="airTemperature(t)"))
            a.assign("ht.source", [domains[0]["number"]], Q0="heaterCore(t)")
        a.assign("ht.init", T0="300[K]")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".001[ohm*m^2]",
                                                   source_heat_fraction=".65"))
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
        for (terminal, table), face in zip(programs.items(), (inlet, outlet), strict=True):
            a.edit("define", kind="func.interp", name=terminal, argument="time", argument_unit="s", output_unit="V",
                   table=[dict(x=f"{time}[s]", y=f"{level}[V]") for time, level in table])
            a.assign("ec.pot", [face], V0=f"{terminal}(t)")
            if face == inlet:
                assert any(row["code"] == "contact-joule-time-drive" for row in a.science()["issue_refs"].values())
        a.size("2[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])

    area = .012*.008 if spatial else .012
    absolute_potential_error = .002 if spatial else 1e-5
    relative_power_error = 2e-4 if spatial else 2e-5
    suffix = "W" if spatial else "W_per_m"
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert {row["table"] for row in result["electrical_schedules"]} == set(programs)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            xyz = sol.topo.nodes*sol.scale
            domains = sorted(sol.topo.bulk, key=lambda domain: xyz[sol._node_mask("domain", [domain]), 0].min())
            groups = [group for domain in sol.topo.bulk.values() for group in domain]
            if external_heat:
                cool_groups = [group for boundary in cool for group in sol.topo.bnd[boundary]]
                heated_groups = [group for boundary in heat_faces for group in sol.topo.bnd[boundary]]
                prescribed = sol._node_mask("boundary", [inlet, outlet]).astype(float)
                heated_overlap = quadrature.integrate(xyz, heated_groups, prescribed, False)[0]
            stored = [0.]
            temperatures = [np.full(len(xyz), 300.)]
            for i, frame in enumerate(result["series"]):
                a_volts, b_volts = [float(np.interp(i+1, *np.asarray(table).T)) for table in programs.values()]
                current = (a_volts-b_volts)/.002
                heat, bulk = frame["contact_joule_heat"], frame["bulk_joule_heat"]
                assert heat["voltage_V"] == a_volts-b_volts
                assert heat["reference_voltage_V"] == -3.
                assert [(row["table"], row["voltage_V"]) for row in heat["voltage_terminals"]] == [
                    ("supply", a_volts), ("returnBus", b_volts)]
                assert heat["total_"+suffix] == pytest.approx(area*.001*current**2, rel=relative_power_error, abs=1e-12)
                assert bulk["generated"] == pytest.approx(area*.001*current**2, rel=relative_power_error, abs=1e-12)
                native = sol.arrays(i)
                for index, domain in enumerate(domains):
                    mask = sol._node_mask("domain", [domain])
                    x = xyz[mask, 0]
                    from_return = .0015+(.008-x)/16 if index == 0 else (.024-x)/32
                    np.testing.assert_allclose(native["potential"][mask], b_volts+current*from_return,
                                               atol=absolute_potential_error, rtol=0)
                current_temperature = native["temperature"]
                delta = current_temperature-300
                physical_energy = 1.6e6*quadrature.integrate(xyz, groups, delta, False)[0]
                if tabulated:
                    physical_energy += 2.e5*quadrature.integrate(xyz, sol.topo.bulk[domains[0]], delta**2, False)[0]
                stored.append(physical_energy)
                enthalpy_rate = stored[1] if i == 0 else (3*stored[i+1]-4*stored[i]+stored[i-1])/2
                if tabulated:
                    derivative = current_temperature-temperatures[-1] if i == 0 else (
                        1.5*(current_temperature-temperatures[-1])-.5*(temperatures[-1]-temperatures[-2]))
                    rate = 1.6e6*quadrature.integrate(xyz, groups, derivative, False)[0]
                    rate += 4.e5*sum(float(np.sum(measure*(delta[ids] @ shape.T)*(derivative[ids] @ shape.T)))
                                     for ids, measure, shape in quadrature.weighted_basis(
                                         xyz, sol.topo.bulk[domains[0]], False, product=True, native_mass=True))
                    temperatures.append(current_temperature)
                else:
                    rate = enthalpy_rate
                temperature_outward = frame["thermal_reaction"]["outward_"+suffix]
                outward, volumetric, inward, convective, radiative = temperature_outward, 0., 0., 0., 0.
                if external_heat:
                    inward = wall_flux[i+1]*.024*(.008 if spatial else 1.)
                    difference = native["temperature"]-ambient[i+1]
                    film_integral, area_cool = quadrature.integrate(xyz, cool_groups, difference, False)
                    assert area_cool == pytest.approx(.024*(.008 if spatial else 1.))
                    shared = -wall_flux[i+1]*heated_overlap
                    if radiation:
                        for ids, measure, basis in quadrature.weighted_basis(xyz, cool_groups, False,
                                                                           native_boundary=True):
                            surface = current_temperature[ids]
                            # Newton boundary residual at the native surface quadrature points.
                            temperature_q = surface @ basis.T
                            correction = (surface**3 @ basis.T)*4*temperature_q - 3*(surface**4 @ basis.T)
                            power = measure*emissivity[i+1]*5.670374419e-8*(correction-ambient[i+1]**4)
                            radiative += float(power.sum())
                            shared += float(np.sum(power*(prescribed[ids] @ basis.T)))
                        assert radiative < 0. if i == 3 else radiative > 0.
                    else:
                        convective = coefficient[i+1]*film_integral
                        overlap = sum(float(np.sum(measure*(prescribed[ids] @ shape.T)*(difference[ids] @ shape.T)))
                                      for ids, measure, shape in quadrature.weighted_basis(xyz, cool_groups, False))
                        shared += coefficient[i+1]*overlap
                    temperature_outward -= shared
                    volumetric = source_power_density[i+1]*.008*area
                    outward = temperature_outward+convective+radiative-inward
                assert bulk["generated"]+heat["total_"+suffix]+volumetric == pytest.approx(outward+rate, abs=1e-8)
                energy = frame["contact_thermal_energy"]
                assert energy["reference_time_s"] == 1. and energy["bdf"] == 2 and energy["substeps"] == 1
                assert energy["stored"] == pytest.approx(stored[i+1]-stored[1], abs=1e-9)
                assert energy["energy_unit"] == ("J" if spatial else "J/m")
                assert energy["temperature_sha256"] == next(row["hash"] for row in frame["fields"] if row["name"] == "temperature")
                if tabulated:
                    assert energy["storage_method"] == "tabulated_heat_capacity"
                if i >= 2:
                    assert energy["storage_rate"] == pytest.approx(rate, abs=1e-9)
                    if tabulated:
                        assert energy["enthalpy_rate"] == pytest.approx(enthalpy_rate, abs=1e-9)
                        assert abs(rate-enthalpy_rate) > 1e-7
                        print("Tabulated contact capacity", job["run"], dimension, i+1, energy, flush=True)
                    assert energy["balance"]["outward"] == pytest.approx(outward, abs=1e-11)
                    assert energy["balance"]["volumetric"] == pytest.approx(volumetric, abs=1e-12)
                    if external_heat:
                        assert energy["balance"]["temperature_outward"] == pytest.approx(temperature_outward, abs=1e-12)
                        assert energy["balance"]["prescribed_inward"] == pytest.approx(inward, abs=1e-12)
                        assert energy["balance"]["convective_outward"] == pytest.approx(convective, abs=1e-12)
                        if radiation:
                            assert energy["balance"]["radiative_outward"] == pytest.approx(radiative, abs=1e-12)
                        assert energy["balance"]["shared_surface_outward"] == pytest.approx(shared, abs=1e-12)
                    assert energy["balance"]["contact_joule"] == heat["total_"+suffix]
                    assert energy["balance"]["bulk_joule"] == bulk["generated"]
                    assert abs(energy["balance"]["residual"]) < 1e-8
                else:
                    assert energy["storage_rate"] is None and "balance" not in energy
                print("Two-terminal contact", dimension, job["run"], a_volts, b_volts,
                      heat["total_"+suffix], bulk["generated"], outward, rate, energy.get("balance"), flush=True)


def test_contact_heat_rate_requires_native_bdf_history():
    from studio.engineering.thermal import archived_bdf_rate

    assert archived_bdf_rate([0., 3.], .5, 1, 1) == 6.
    assert archived_bdf_rate([1., 4., 9.], 1., 2, 1) == 6.
    assert archived_bdf_rate([1., 4.], 1., 2, 1) is None
    assert archived_bdf_rate([1., 4., 9.], 1., 2, 2) is None


def test_radial_resistive_contact_joule_heating(tmp_path):
    inner, joint, outer, height = .02, .03, .045, .02
    contact_resistance = .0015
    area = math.tau*joint*height
    resistance = [math.log(end/start)/(math.tau*height*sigma)
                  for start, end, sigma in ((inner, joint, 10.), (joint, outer, 20.))]
    current = 2/(sum(resistance)+contact_resistance/area)
    with Service.blank(tmp_path/"radial-joule-contact") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", x="20[mm]", w="10[mm]", h="20[mm]")
        a.insert("rectangle", x="30[mm]", w="15[mm]", h="20[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none"})
        a.prepare()
        a.interface("ec")
        a.interface("ht")
        a.interface("mp.jh")
        a.interface("stationary")
        a.size("2[mm]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for body, sigma, k in zip(domains, (10, 20), (6, 12), strict=True):
            a.assign("material", [body["number"]], sigma=f"{sigma}[S/m]", k=f"{k}[W/(m*K)]",
                     rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        left, right = (next(edge["number"] for edge in a.shape["entities"]["boundary"]
                            if all(abs(edge["bounds"][axis]-radius)<1e-9 for axis in (0, 3)))
                       for radius in (inner, outer))
        a.assign("ec.pot", [left], V0="2[V]")
        a.assign("ec.ground", [right])
        a.assign("ht.temperature", [left, right], T0="300[K]")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields={"rth": ".002[m^2*K/W]", "electrical_resistance": ".0015[ohm*m^2]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        electrical, = result["electrical_contacts"]
        assert electrical["current"] == pytest.approx(current, rel=2e-5)
        assert electrical["measure"] == pytest.approx(area)
        heat = result["contact_joule_heat"]
        assert heat["revolved"] and heat["total_W"] == pytest.approx(current**2*contact_resistance/area, rel=5e-5)
        assert result["bulk_joule_heat"]["generated"] == pytest.approx(current**2*sum(resistance), rel=5e-4)
        assert heat["outward_W"] == pytest.approx(current*2, rel=5e-5)
        assert abs(heat["residual_W"]) < 2.5e-4*heat["outward_W"]
        print("Radial contact heating", job["run"], heat, flush=True)


def test_graded_planar_transient_contact_heat(tmp_path):
    import numpy as np
    from studio.engineering.fields import solution_archive

    length, height = .030, .010
    resistance = .0015
    levels = (1.5, -2.5, 0., 3.)
    with Service.blank(tmp_path/"graded-planar-transient-contact") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.insert("rectangle", x="10[mm]", w="20[mm]", h="10[mm]")
        finalizer, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        for kind in ("ec", "ht", "mp.jh", "time"):
            a.interface(kind)
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for domain, sigma in zip(domains, (10, 20), strict=True):
            a.assign("material", [domain["number"]], sigma=f"{sigma}[S/m]", k="8[W/(m*K)]",
                     rho="2000[kg/m^3]", Cp="800[J/(kg*K)]")
        edges = a.shape["entities"]["boundary"]
        left, right = (next(row["number"] for row in edges if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, atol=1e-9, rtol=0)) for x in (0., length))
        for side in (left, right):
            a.assign("ht.temperature", [side], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".0015[ohm*m^2]",
                                                   source_heat_fraction=".7"))
        a.edit("define", kind="func.interp", name="gradedDrive", argument="time", argument_unit="s",
               output_unit="V", table=[dict(x=f"{time}[s]", y=f"{level}[V]")
                                       for time, level in enumerate((0., *levels))])
        a.assign("ec.ground", [right])
        a.assign("ec.pot", [left], V0="gradedDrive(t)*(1+y/20[mm])")
        for edge in edges:
            x0, y0, _, x1, y1, _ = edge["bounds"]
            if abs(y0-y1) < 1e-9 and x1-x0 > 1e-9:
                base = "1-x/35[mm]" if x0 < .009 else "(30[mm]-x)/70[mm]"
                a.assign("ec.pot", [edge["number"]], V0=f"gradedDrive(t)*(({1+y0/.02:g})*({base}))")
        a.size(".8[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert len(result["electrical_schedules"]) == 5
        assert {law["table"] for law in result["electrical_schedules"]} == {"gradedDrive"}
        assert {law["spatial_multiplier"] for law in result["electrical_schedules"]}.issuperset({"1+y/20[mm]"})
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x, y = (sol.topo.nodes*sol.scale)[:, :2].T
            first = sol._node_mask("domain", [domains[0]["number"]])
            voltage_shape = np.where(first, 1.-x/.035, (length-x)/.070)*(1.+y/.020)
            power_at_one_volt = height*(1+.5+.25/3)*resistance/(.001+.001+resistance)**2
            for i, (frame, level) in enumerate(zip(result["series"], levels, strict=True)):
                heat = frame["contact_joule_heat"]
                pair_heat, = heat["pairs"]
                assert heat["reference_voltage_V"] == 3. and heat["voltage_V"] == level
                assert pair_heat["source_fraction"] == .7
                assert pair_heat["maximum_trace_error_V"] < .004
                assert heat["total_W_per_m"] == pytest.approx(power_at_one_volt*level**2, rel=.003, abs=1e-10)
                native = sol.arrays(i)["potential"]
                np.testing.assert_allclose(native, level*voltage_shape, atol=.004, rtol=0)
                assert heat["potential_sha256"] == next(row["hash"] for row in frame["fields"]
                                                        if row["name"] == "potential")
                energy = frame["contact_thermal_energy"]
                if i >= 2:
                    assert abs(energy["balance"]["residual"]) < 1e-8
                print("Graded planar transient", job["run"], level, heat["total_W_per_m"],
                      pair_heat["maximum_trace_error_V"], energy.get("balance"), flush=True)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_independent_transient_contact_voltages(tmp_path, dimension):
    import numpy as np
    from studio.core.contact_joule import independent_voltage_samples
    from studio.engineering.fields import solution_archive

    with pytest.raises(ValueError, match="independently varying"):
        independent_voltage_samples(["a", "b"], {"a": [(0, 0), (1, 1), (2, 1)],
                                                   "b": [(0, 0), (1, 2), (2, 0)]}, end=1.)
    length, height, sigma, resistance = .010, .020, 10., .0015
    spatial = dimension == "3D"
    with Service.blank(tmp_path/"independent-contact-voltage") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for x in ("0[mm]", "10[mm]"):
            if spatial:
                a.insert("block", x=x, w="10[mm]", d="20[mm]", h="20[mm]")
            else:
                a.insert("rectangle", x=x, w="10[mm]", h="20[mm]")
        finalizer, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        for kind in ("ec", "ht", "mp.jh", "time"):
            a.interface(kind)
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        a.assign("material", [row["number"] for row in domains], sigma="10[S/m]", k="8[W/(m*K)]",
                 rho="2000[kg/m^3]", Cp="800[J/(kg*K)]")
        left, right = (next(row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, atol=1e-9, rtol=0)) for x in (0., 2*length))
        a.assign("ht.temperature", [left, right], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
        if spatial:
            for interface in ("ec", "ht"):
                a.edit("configure-solver", study=study, interface=interface, linear="iterative",
                       tolerance=1e-14 if interface == "ht" else 1e-12)
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".0015[ohm*m^2]",
                                                   source_heat_fraction=".7"))
        for name, values in (("leftBias", [(0, 0), (1, 2), (2, 1), (4, -1)]),
                             ("rightBias", [(0, 0), (1, -1), (3, 3), (4, 0)])):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit="V", table=[dict(x=f"{time}[s]", y=f"{level}[V]") for time, level in values])
        a.assign("ec.pot", [left], V0="leftBias(t)*(1+0.5*cos(pi*y/20[mm]))")
        a.assign("ec.pot", [right], V0="rightBias(t)*(1+0.3*cos(pi*z/20[mm]))" if spatial else "rightBias(t)")
        a.size("1.3[mm]" if spatial else ".75[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert {law["table"] for law in result["electrical_schedules"]} == {"leftBias", "rightBias"}
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        k = np.pi/height
        admittance = sigma*k/np.tanh(k*length)
        with solution_archive(blob, source) as sol:
            x, y, z = (sol.topo.nodes*sol.scale).T
            first = sol._node_mask("domain", [domains[0]["number"]])
            for i, (frame, (a_v, b_v)) in enumerate(zip(result["series"], [(2., -1.), (1., 1.), (0., 3.), (-1., 0.)],
                                                       strict=True)):
                heat = frame["contact_joule_heat"]
                pair_heat, = heat["pairs"]
                assert heat["voltage_programs"] == [dict(table="leftBias", voltage_V=a_v),
                                                     dict(table="rightBias", voltage_V=b_v)]
                assert pair_heat["source_fraction"] == .7
                assert pair_heat["maximum_relative_trace_error"] < .005
                j0 = (a_v-b_v)/(2*length/sigma+resistance)
                voltage = np.where(first, a_v-j0*x/sigma, b_v+j0*(2*length-x)/sigma)
                squared_current = j0**2
                modes = [(y, .5*a_v, 0.)]
                if spatial:
                    modes.append((z, 0., .3*b_v))
                for axis, left_level, right_level in modes:
                    jk = (left_level-right_level)/np.cosh(k*length)/(resistance+2/admittance)
                    face_left = left_level/np.cosh(k*length)-jk/admittance
                    face_right = right_level/np.cosh(k*length)+jk/admittance
                    sine = np.where(first, left_level*np.sinh(k*(length-x))+face_left*np.sinh(k*x),
                                    face_right*np.sinh(k*(2*length-x))+right_level*np.sinh(k*(x-length)))
                    voltage += sine*np.cos(k*axis)/np.sinh(k*length)
                    squared_current += jk**2/2
                potential = sol.arrays(i)["potential"]
                if spatial:
                    # The separate tetrahedral meshes have a weak mortar trace.
                    # Bound the full nodal error and resolve the smaller bulk error separately.
                    bulk = ~np.isclose(x, length, atol=1e-12, rtol=0.)
                    np.testing.assert_allclose(potential, voltage, atol=.003, rtol=0)
                    np.testing.assert_allclose(potential[bulk], voltage[bulk], atol=.001, rtol=0)
                    assert np.sqrt(np.mean((potential-voltage)**2)) < .00025
                else:
                    np.testing.assert_allclose(potential, voltage, atol=.0003, rtol=0)
                measure = height**2 if spatial else height
                power = measure*resistance*squared_current
                suffix = "W" if spatial else "W_per_m"
                assert heat["total_"+suffix] == pytest.approx(power, rel=.002)
                if spatial:
                    assert pair_heat["area_m2"] == pytest.approx(measure)
                assert heat["potential_sha256"] == next(row["hash"] for row in frame["fields"] if row["name"] == "potential")
                energy = frame["contact_thermal_energy"]
                if i >= 2:
                    assert abs(energy["balance"]["residual"]) < 1e-8
                print("Independent contact programs", job["run"], dimension, a_v, b_v, heat["total_"+suffix], power,
                      pair_heat["maximum_relative_trace_error"], energy.get("balance"), flush=True)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_mixed_current_and_voltage_contact_programs(tmp_path, dimension):
    import numpy as np
    from studio.engineering.fields import solution_archive

    spatial = dimension == "3D"
    length = .005 if spatial else .010
    height, depth, sigma, resistance = .020, .008, 10., .0015
    with Service.blank(tmp_path/"mixed-contact-drives") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for x in ("0[mm]", f"{length}[m]"):
            if spatial:
                a.insert("block", x=x, w=f"{length}[m]", d="20[mm]", h="8[mm]")
            else:
                a.insert("rectangle", x=x, w="10[mm]", h="20[mm]")
        finalizer, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        for kind in ("ec", "ht", "mp.jh", "time"):
            a.interface(kind)
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        a.assign("material", [row["number"] for row in domains], sigma="10[S/m]", k="8[W/(m*K)]",
                 rho="2000[kg/m^3]", Cp="800[J/(kg*K)]")
        left, right = (next(row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, atol=1e-9, rtol=0)) for x in (0., 2*length))
        a.assign("ht.temperature", [left, right], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
        pair, = (row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(rth=".002[m^2*K/W]", electrical_resistance=".0015[ohm*m^2]",
                                                   source_heat_fraction=".65"))
        voltage, current = [0., 1.5, 1., 0., -.5], [0., 800., 0., -1250., 500.]
        for name, unit, levels in (("electrodeBias", "V", voltage), ("inwardDrive", "A/m^2", current)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x=f"{t}[s]", y=f"{value}[{unit}]")
                                            for t, value in enumerate(levels)])
        a.assign("ec.pot", [left], V0="electrodeBias(t)*(1+0.4*cos(pi*y/20[mm]))")
        a.assign("ec.ncd", [right], Jn="inwardDrive(t)")
        if spatial:
            for interface in ("ec", "ht"):
                a.edit("configure-solver", study=study, interface=interface, linear="iterative",
                       tolerance=1e-14 if interface == "ht" else 1e-12)
        a.size(".8[mm]" if spatial else ".65[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert {row["table"]: row["unit"] for row in result["electrical_schedules"]} == {
            "electrodeBias": "V", "inwardDrive": "A/m^2"}
        assert result["electrical_contacts"] == result["series"][-1]["electrical_contacts"]
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        measure, unit = (height*depth, "W") if spatial else (height, "W_per_m")
        k = np.pi/height
        kl = k*length
        from_voltage = sigma*k/np.tanh(kl)
        from_current = sigma*k*np.tanh(kl)
        with solution_archive(blob, source) as sol:
            x, y, _ = (sol.topo.nodes*sol.scale).T
            first = sol._node_mask("domain", [domains[0]["number"]])
            if spatial:
                face, = sol.meta["contact_joule_heat"]
                assert face["tangent_axes"] == [1, 2]
                samples = np.linspace(0., 1., 41)
                y_face, z_face = (axis.ravel() for axis in np.meshgrid(samples, samples))
                powers = [(i, degree-i) for degree in range(6) for i in range(degree+1)]
                face_basis = np.column_stack([y_face**i*z_face**j for i, j in powers])
                scale = np.max(np.abs([voltage, current]), axis=1)
            for i, (frame, bias, inward) in enumerate(zip(result["series"], voltage[1:], current[1:], strict=True)):
                heat = frame["contact_joule_heat"]
                assert heat["drive_programs"] == [dict(table="electrodeBias", quantity="voltage_V", value=bias),
                                                   dict(table="inwardDrive", quantity="current_density_A_m2", value=inward)]
                contact, = frame["electrical_contacts"]
                assert contact["current_density_A_m2"] == pytest.approx(-inward, abs=.05)
                assert contact["current"] == pytest.approx(-inward*measure, abs=.05*measure)
                assert contact["source_V"] == pytest.approx(bias+inward*length/sigma, abs=.0001)
                assert contact["destination_V"] == pytest.approx(bias+inward*(length/sigma+resistance), abs=.0001)
                region, = heat["pairs"]
                assert region["source_fraction"] == .65
                assert region["maximum_relative_trace_error"] < (.02 if spatial else .001)
                if spatial:
                    assert region["area_m2"] == pytest.approx(measure)
                left_mode = .4*bias
                mode_current = left_mode/np.cosh(kl)/(resistance+1/from_voltage+1/from_current)
                first_face = left_mode/np.cosh(kl)-mode_current/from_voltage
                second_face = mode_current/from_current
                modal = np.where(first,
                                 (left_mode*np.sinh(k*(length-x))+first_face*np.sinh(k*x))/np.sinh(kl),
                                 second_face*np.cosh(k*(2*length-x))/np.cosh(kl))
                analytical = bias+inward*x/sigma+np.where(first, 0., inward*resistance)+modal*np.cos(k*y)
                numerical = sol.arrays(i)["potential"]
                np.testing.assert_allclose(numerical, analytical, rtol=0., atol=.003 if spatial else .00025)
                if spatial:
                    assert np.sqrt(np.mean((numerical-analytical)**2)) < .00025
                    # Check the applied polynomial against the independent local
                    # jump, separately from the native mortar trace error bound.
                    jump = resistance*(-inward+mode_current*np.cos(np.pi*y_face))
                    amplitudes = np.array([bias, inward])/scale
                    for side in face["jump_coefficients"]:
                        np.testing.assert_allclose(face_basis @ side @ amplitudes, jump,
                                                   rtol=0., atol=.001*np.max(abs(jump)))
                power = measure*resistance*(inward**2+mode_current**2/2)
                assert heat["total_"+unit] == pytest.approx(power, rel=.002)
                assert heat["potential_sha256"] == next(row["hash"] for row in frame["fields"] if row["name"] == "potential")
                energy = frame["contact_thermal_energy"].get("balance")
                if i >= 2:
                    assert abs(energy["residual"]) < 1e-8
                print("Mixed contact programs", job["run"], dimension, bias, inward, heat["total_"+unit], power,
                      region["maximum_relative_trace_error"], energy, flush=True)


@pytest.mark.parametrize("transverse", [False, True])
def test_stationary_joint_resistance_temperature_law(tmp_path, transverse):
    import numpy as np
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    width, length = .01, .02
    sigma, k = 80., 1.
    base_resistance, slope = .00015, .0000075
    with Service.blank(tmp_path/"contact-resistance-law") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        for interface in ("ht", "ec", "mp.jh", "stationary"):
            a.interface(interface)
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        pair, = [row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity"]
        a.edit("define", kind="func.interp", name="jointResistance", argument="temperature", argument_unit="K",
               output_unit="ohm*m^2", table=[dict(x=f"{t}[K]", y=f"{base_resistance+slope*(t-300):.12g}[ohm*m^2]")
                                            for t in (295, 345)])
        a.edit("configure", node=pair, fields=dict(electrical_resistance="jointResistance(T)"))
        a.assign("material", [1, 2], k=f"{k}[W/(m*K)]", sigma=f"{sigma}[S/m]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        boundaries = a.shape["entities"]["boundary"]
        left, right = [next(face["number"] for face in boundaries if np.allclose(face["bounds"][::3], x, atol=1e-9))
                       for x in (0., length)]
        a.assign("ec.ground", [left])
        if transverse:
            current_density = 10.
            for y, temperature in ((0., 300.), (width, 340.)):
                sides = [face["number"] for face in boundaries if np.allclose(face["bounds"][1::3], y, atol=1e-9)]
                a.assign("ht.temperature", sides, T0=f"{temperature}[K]")
            # These harmonic potentials have a uniform normal current on both sides.
            # The destination's tangential gradient gives the exact prescribed jump
            # for a thermal field linear across the width in the low-power limit.
            for region, expr in ((1, "-.125[V/m]*x"), (2, "-.125[V/m]*x-.0015[V]-.3[V/m]*y")):
                sides = [face["number"] for face in boundaries if face["up"] == [region]
                         and not np.allclose(face["bounds"][::3], length/2, atol=1e-9)
                         and face["number"] != left]
                a.assign("ec.pot", sides, V0=expr)
            expected_power = width*current_density**2*(base_resistance+slope*20)
        else:
            voltage = 1.15
            a.assign("ec.pot", [right], V0=f"{voltage}[V]")
            a.assign("ht.temperature", [left, right], T0="300[K]")
            lo, hi = 300., 345.
            for _ in range(55):
                center = (lo+hi)/2
                resistance = base_resistance+slope*(center-300.)
                current_density = voltage/(length/sigma+resistance)
                rise = current_density**2*((length/2)**2/sigma + resistance*length/2)/(2*k)
                if 300+rise > center:
                    lo = center
                else:
                    hi = center
            expected_power = width*current_density**2*resistance
        a.size(".24[mm]" if transverse else ".45[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        contact, = result["electrical_contacts"]
        heat, source = result["contact_joule_heat"], result["source"]
        law = contact["resistance_result"]
        assert law["table"] == "jointResistance"
        assert abs(contact["current"]) == pytest.approx(width*current_density, rel=.002)
        assert heat["total_W_per_m"] == pytest.approx(expected_power, rel=.002)
        assert result["electrical_balance"]["contact_power"][contact["pair"]] == pytest.approx(
            heat["total_W_per_m"], rel=1e-7, abs=1e-10)
        assert heat["conductivity_feedback"]["maximum_temperature_change_K"] <= heat["conductivity_feedback"]["temperature_tolerance_K"]
        if transverse:
            direct = heat["contact_heat_at_prescribed_W_per_m"]
            assert 0 < direct < .02*expected_power
            assert heat["outward_W_per_m"] == pytest.approx(result["thermal_reaction"]["outward_W_per_m"]+direct)
            assert abs(heat["residual_W_per_m"]) < 1e-8
        else:
            assert contact["resistance_ohm_m2"] == pytest.approx(resistance, rel=.002)
            assert heat["outward_W_per_m"] == pytest.approx(voltage*width*current_density, rel=.002)
            assert abs(heat["residual_W_per_m"]) < .0001*expected_power
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            temperature = sol.evaluate("T", 0)
            x, y, _ = (sol.topo.nodes*sol.scale).T
            native_left = sol._node_mask("domain", [1])
            if transverse:
                exact_potential = -.125*x-np.where(native_left, 0., .0015+.3*y)
                np.testing.assert_allclose(temperature, 300+4000*y, atol=.0003, rtol=0.)
                np.testing.assert_allclose(law["resistance_range_ohm_m2"], [.00015,.00045], atol=2e-9, rtol=0.)
                corner_power = 0.
                for edge in contact["source"]+contact["destination"]:
                    for end, end_resistance in ((0., .00015), (width, .00045)):
                        length_at_end, = [np.ptp(y[cell]) for _, cells in sol.topo.bnd[edge]
                                          for cell in cells if np.isclose(y[cell], end).any()]
                        corner_power += .5*length_at_end*current_density**2*end_resistance/6
                assert direct == pytest.approx(corner_power, rel=.002)
            else:
                distance = np.minimum(x, length-x)
                exact_potential = np.where(native_left, current_density*x/sigma, voltage-current_density*(length-x)/sigma)
                exact_temperature = 300+current_density**2*(distance*(length-distance)/sigma+resistance*distance)/(2*k)
                np.testing.assert_allclose(temperature, exact_temperature, atol=.015, rtol=0.)
            np.testing.assert_allclose(sol.arrays(0)["potential"], exact_potential,
                                       atol=1e-6 if transverse else .0004, rtol=0.)
            assert digest(temperature.astype("<f8").tobytes()) == heat["conductivity_feedback"]["temperature_sha256"]
        print("Joint resistance temperature law", transverse, job["run"], contact, heat["conductivity_feedback"], flush=True)


@pytest.mark.parametrize("transverse", [False, True])
def test_revolved_joint_resistance_temperature_law(tmp_path, transverse):
    import numpy as np
    from studio.engineering.fields import solution_archive

    lower, joint, upper = .02, .03, .045
    height, sigma, conductivity = .01, 80., 1.
    base, slope = .00015, .0000075
    angle_height = math.tau*height
    log_half = np.log(joint/lower)
    log_depth = np.log(upper/lower)
    project = tmp_path/"revolved-joint-resistance"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        for interface in ("ht", "ec", "mp.jh", "stationary"):
            a.interface(interface)
        if transverse:
            a.insert("rectangle", x="20[mm]", w="25[mm]", h="10[mm]")
            a.insert("rectangle", x="20[mm]", y="10[mm]", w="25[mm]", h="10[mm]")
        else:
            a.insert("rectangle", x="20[mm]", w="10[mm]", h="10[mm]")
            a.insert("rectangle", x="30[mm]", w="15[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        pair, = [row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity"]
        a.edit("define", kind="func.interp", name="ringResistance", argument="temperature", argument_unit="K",
               output_unit="ohm*m^2", table=[dict(x=f"{t}[K]", y=f"{base+slope*(t-300):.12g}[ohm*m^2]")
                                            for t in (295, 345)])
        a.edit("configure", node=pair, fields=dict(electrical_resistance="ringResistance(T)"))
        a.assign("material", [1, 2], k="1[W/(m*K)]", sigma="80[S/m]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        boundaries = a.shape["entities"]["boundary"]

        def at(edge, axis, coordinate):
            return np.allclose(edge["bounds"][axis::3], coordinate, atol=1e-9)

        if transverse:
            density = 8.
            area = np.pi*(upper**2-lower**2)
            for radius, temperature in ((lower, 300.), (upper, 340.)):
                a.assign("ht.temperature", [edge["number"] for edge in boundaries if at(edge, 0, radius)],
                         T0=f"{temperature}[K]")
            ground, = [edge["number"] for edge in boundaries if at(edge, 1, 0.)]
            a.assign("ec.ground", [ground])
            axial_voltage = f"-{density/sigma}[V/m]*y"
            temperature_shape = "log((x+sqrt(x*x+1[um]*1[um]))/40[mm])/log(2.25)"
            jump = f"{density*base}[V]+{density*slope*40}[V]*{temperature_shape}"
            for region, expression in ((1, axial_voltage), (2, f"{axial_voltage}-({jump})")):
                sides = [edge["number"] for edge in boundaries if edge["up"] == [region]
                         and not at(edge, 1, height) and edge["number"] != ground]
                a.assign("ec.pot", sides, V0=expression)
            average_log = (upper**2*log_depth)/(upper**2-lower**2)-.5
            resistance = base+slope*40*average_log/log_depth
            current = area*density
        else:
            area = angle_height*joint
            voltage = 1.15
            left, right = ([edge["number"] for edge in boundaries if at(edge, 0, x)]
                           for x in (lower, upper))
            a.assign("ec.ground", left)
            a.assign("ec.pot", right, V0="1.15[V]")
            a.assign("ht.temperature", left+right, T0="300[K]")
            lo, hi = 300., 345.
            for _ in range(55):
                center = (lo+hi)/2
                resistance = base+slope*(center-300.)
                current = voltage/(log_depth/(angle_height*sigma)+resistance/area)
                rise = (current/angle_height)**2*(log_half**2/sigma+(resistance/joint)*log_half)/(2*conductivity)
                if 300+rise > center:
                    lo = center
                else:
                    hi = center
            density = current/area
        a.size(".35[mm]" if transverse else ".45[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        contact, = result["electrical_contacts"]
        heat = result["contact_joule_heat"]
        assert contact["current_unit"] == "A"
        assert contact["measure"] == pytest.approx(area)
        assert abs(contact["current"]) == pytest.approx(current, rel=.002)
        assert contact["resistance_ohm_m2"] == pytest.approx(resistance, rel=.002)
        assert heat["total_W"] == pytest.approx(area*density**2*resistance, rel=.002)
        assert result["electrical_balance"]["contact_power"][contact["pair"]] == pytest.approx(heat["total_W"], rel=2e-7)
        assert abs(heat["residual_W"]) < (.00001 if transverse else .0001)
        if transverse:
            assert 0 < heat["contact_heat_at_prescribed_W"] < .02*heat["total_W"]
            assert heat["outward_W"] == pytest.approx(result["thermal_reaction"]["outward_W"]+heat["contact_heat_at_prescribed_W"])
        else:
            assert heat["outward_W"] == pytest.approx(voltage*current, rel=.002)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            r, z, _ = (sol.topo.nodes*sol.scale).T
            first = sol._node_mask("domain", [1])
            potential = sol.arrays(0)["potential"]
            if transverse:
                temperature = 300+40*np.log(r/lower)/log_depth
                exact_v = -density*z/sigma-np.where(first, 0., density*(base+slope*(temperature-300.)))
                points, weights = np.polynomial.legendre.leggauss(3)
                s = (points+1)/2
                clamp_heat = 0.
                for edge in contact["source"]+contact["destination"]:
                    for kind, cells in sol.topo.bnd[edge]:
                        assert kind == 8
                        for cell in cells:
                            lo, hi = r[cell].min(), r[cell].max()
                            radius = lo+(hi-lo)*s
                            local = base+slope*40*np.log(radius/lower)/log_depth
                            if np.isclose(lo, lower):
                                clamp_heat += math.tau*(hi-lo)/4*(weights @ (radius*density**2*local*2*(s-.5)*(s-1)))
                            if np.isclose(hi, upper):
                                clamp_heat += math.tau*(hi-lo)/4*(weights @ (radius*density**2*local*2*s*(s-.5)))
                assert heat["contact_heat_at_prescribed_W"] == pytest.approx(clamp_heat, rel=.003)
            else:
                distance = np.where(first, np.log(r/lower), np.log(upper/r))
                temperature = 300+(current/angle_height)**2*((2*log_half*distance-distance**2)/sigma
                                                            +(resistance/joint)*distance)/(2*conductivity)
                exact_v = np.where(first, current*distance/(angle_height*sigma),
                                   voltage-current*distance/(angle_height*sigma))
            np.testing.assert_allclose(sol.arrays(0)["temperature"], temperature,
                                       atol=.0003 if transverse else .002, rtol=0.)
            np.testing.assert_allclose(potential, exact_v, atol=.000005 if transverse else .00015, rtol=0.)
        print("Revolved joint resistance", transverse, job["run"], contact["current"],
              contact["resistance_ohm_m2"], heat["total_W"], heat["residual_W"], flush=True)


def test_spatial_joint_resistance_temperature_gradient(tmp_path):
    import numpy as np
    from studio.engineering.fields import solution_archive

    width, length = .01, .02
    sigma, density = 80., 8.
    base, slope = .00015, .0000015
    area = width**2
    bulk_gradient = density/sigma
    expected_power = area*density**2*(base+slope*20.)
    with Service.blank(tmp_path/"spatial-joint-resistance") as service:
        a = Author(service)
        for interface in ("ht", "ec", "mp.jh", "stationary"):
            a.interface(interface)
        a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        a.insert("block", x="10[mm]", w="10[mm]", d="10[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        pair, = [row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity"]
        a.edit("define", kind="func.interp", name="jointResistance", argument="temperature", argument_unit="K",
               output_unit="ohm*m^2", table=[dict(x=f"{t}[K]", y=f"{base+slope*(t-300):.12g}[ohm*m^2]")
                                            for t in (295, 310, 325, 345)])
        a.edit("configure", node=pair, fields=dict(electrical_resistance="jointResistance(T)"))
        a.assign("material", [1, 2], k="1[W/(m*K)]", sigma="80[S/m]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        boundaries = a.shape["entities"]["boundary"]
        for y, temperature in ((0., 300.), (width, 340.)):
            sides = [face["number"] for face in boundaries if np.allclose(face["bounds"][1::3], y, atol=1e-9)]
            a.assign("ht.temperature", sides, T0=f"{temperature}[K]")
        ground, = [face["number"] for face in boundaries if np.allclose(face["bounds"][::3], 0., atol=1e-9)]
        a.assign("ec.ground", [ground])
        prefix = f"-{bulk_gradient}[V/m]*x"
        jump = f"{density*base}[V]+{density*slope*4000}[V/m]*y"
        for region, voltage in ((1, prefix), (2, f"{prefix}-({jump})")):
            faces = [face["number"] for face in boundaries if face["up"] == [region] and face["number"] != ground
                     and not np.allclose(face["bounds"][::3], length/2, atol=1e-9)]
            a.assign("ec.pot", faces, V0=voltage)
        a.size(".9[mm]")
        view = a.science()
        for interface in ("ec", "ht"):
            a.edit("configure-solver", study=view["study"], interface=interface, linear="iterative",
                   tolerance=1e-14 if interface == "ht" else 1e-12)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        contact, = result["electrical_contacts"]
        heat = result["contact_joule_heat"]
        detail, = heat["pairs"]
        assert contact["current_unit"] == "A"
        assert contact["measure"] == pytest.approx(area)
        assert contact["current"] == pytest.approx(area*density, rel=.003)
        assert detail["maximum_relative_flux_error"] < .01
        assert heat["total_W"] == pytest.approx(expected_power, rel=.003)
        assert result["electrical_balance"]["contact_power"][contact["pair"]] == pytest.approx(heat["total_W"], rel=1e-7)
        assert abs(heat["residual_W"]) < 1e-8
        assert heat["contact_heat_at_prescribed_W"] > 0
        assert heat["outward_W"] == pytest.approx(result["thermal_reaction"]["outward_W"]+heat["contact_heat_at_prescribed_W"])
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            xyz = sol.topo.nodes*sol.scale
            x, y, _ = xyz.T
            first = sol._node_mask("domain", [1])
            expected_temperature = 300+4000*y
            expected_potential = -bulk_gradient*x-np.where(first, 0., density*(base+slope*(expected_temperature-300.)))
            np.testing.assert_allclose(sol.arrays(0)["temperature"], expected_temperature, atol=.0003, rtol=0.)
            np.testing.assert_allclose(sol.arrays(0)["potential"], expected_potential, atol=5e-6, rtol=0.)
            clamp_power = 0.
            for boundary in contact["source"]+contact["destination"]:
                for kind, cells in sol.topo.bnd[boundary]:
                    assert kind == 9
                    coordinates = xyz[cells]
                    a1, a2 = coordinates[:, 1]-coordinates[:, 0], coordinates[:, 2]-coordinates[:, 0]
                    triangle_area = .5*np.linalg.norm(np.cross(a1, a2), axis=1)
                    heat_at_corners = density**2*(base+slope*4000*coordinates[:, :3, 1])
                    heat_sum = heat_at_corners.sum(axis=1)[:, None]
                    # Closed-form integrals of a linear heat flux against each
                    # quadratic nodal basis over a triangle.
                    corner = (3*heat_at_corners-heat_sum)/60
                    midpoint = (2*heat_sum-heat_at_corners[:, [2, 0, 1]])/15
                    clamped = np.isclose(coordinates[:, :, 1], 0.) | np.isclose(coordinates[:, :, 1], width)
                    clamp_power += .5*float(triangle_area @ np.sum(np.column_stack((corner, midpoint))*clamped, axis=1))
            assert heat["contact_heat_at_prescribed_W"] == pytest.approx(clamp_power, rel=.01)
        print("Spatial joint resistance", job["run"], contact["current"], heat["total_W"],
              heat["contact_heat_at_prescribed_W"], heat["residual_W"], detail["maximum_relative_flux_error"], flush=True)


def test_transient_joint_resistance_with_native_current(tmp_path):
    import numpy as np
    from studio.engineering.fields import solution_archive

    half_length, width = .01, .01
    conductivity, sigma, capacity = 1., 80., 1e6
    voltage, ambient, base, slope = 1.15, 300., .00015, .0000075
    interval, count = .25, 64
    with Service.blank(tmp_path/"transient-joint-feedback") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        for interface in ("ht", "ec", "mp.jh", "time"):
            a.interface(interface)
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields=dict(action="none"))
        a.prepare()
        pair, = [row["node"] for row in a.snap["nodes"] if row["kind"] == "pair.identity"]
        a.edit("define", kind="func.interp", name="jointResistance", argument="temperature", argument_unit="K",
               output_unit="ohm*m^2", table=[dict(x=f"{t}[K]", y=f"{base+slope*(t-ambient):.12g}[ohm*m^2]")
                                            for t in (295, 345)])
        a.edit("configure", node=pair, fields=dict(electrical_resistance="jointResistance(T)"))
        a.assign("material", [1, 2], k="1[W/(m*K)]", sigma="80[S/m]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        faces = a.shape["entities"]["boundary"]
        left, right = [next(face["number"] for face in faces if np.allclose(face["bounds"][::3], x, atol=1e-9))
                       for x in (0., 2*half_length)]
        a.assign("ec.ground", [left])
        a.assign("ec.pot", [right], V0="1.15[V]")
        a.assign("ht.temperature", [left, right], T0="300[K]")
        a.size(".55[mm]")
        view = a.science()
        a.edit("configure-time", study=view["study"], interval="0.25[s]", outputs=count, substeps=1, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        reference = contact_feedback_slab_reference(half_length, conductivity, sigma, capacity, voltage,
                                                    ambient, base, slope, interval, count)
        assert len(result["series"]) == count
        max_temperature_error = np.zeros(len(reference))
        balances = 0
        max_balance = 0.
        with solution_archive(service.artifact(address), source) as sol:
            for index, (frame, (temperature, density, flux)) in enumerate(zip(result["series"], reference, strict=True)):
                heat = frame["contact_joule_heat"]
                contact, = frame["electrical_contacts"]
                assert heat["native_current_feedback"]
                assert contact["resistance_result"]["table"] == "jointResistance"
                assert abs(contact["current"]) == pytest.approx(width*density, rel=.003)
                assert heat["total_W_per_m"] == pytest.approx(width*flux, rel=.006)
                assert heat["potential_sha256"] == next(field["hash"] for field in frame["fields"]
                                                       if field["name"] == "potential")
                if balance := frame["contact_thermal_energy"].get("balance"):
                    balances += 1
                    max_balance = max(max_balance, abs(balance["residual"]))
                contact_nodes = np.unique(np.concatenate([cells.ravel() for number in contact["source"]
                                                          for _, cells in sol.topo.bnd[number]]))
                actual = sol.arrays(index)["temperature"][contact_nodes]
                max_temperature_error[index] = np.max(abs(actual-temperature))
        assert max_temperature_error.max() < .055
        assert max_temperature_error[7:].max() < .003
        assert balances == count-2
        assert max_balance < .0001
        print("Transient contact feedback",job["run"], max_temperature_error.max(),
              max_temperature_error[7:].max(), max_balance, heat["total_W_per_m"], flush=True)


def contact_feedback_slab_reference(length, conductivity, sigma, capacity, voltage,
                                    ambient, base, slope, interval, outputs):
    """Mirrored finite-volume half-slab with independent electrical and contact-heat iteration."""
    import numpy as np

    cells = 144
    spacing = length/cells
    substeps = 10
    dt = interval/substeps
    off_diagonal = -conductivity/spacing**2
    transient = capacity/dt
    clamp = np.zeros(cells)
    clamp[0] = -2*off_diagonal*ambient
    contact_face = np.zeros(cells)
    contact_face[-1] = 1/spacing

    def diagonal(a0):
        values = np.full(cells, a0*transient-2*off_diagonal)
        values[0] -= off_diagonal
        values[-1] += off_diagonal
        for cell in range(1, cells):
            values[cell] -= off_diagonal**2/values[cell-1]
        return values

    def solve(diag, rhs):
        out = rhs.copy()
        for cell in range(1, cells):
            out[cell] -= off_diagonal*out[cell-1]/diag[cell-1]
        out[-1] /= diag[-1]
        for cell in range(cells-2, -1, -1):
            out[cell] = (out[cell]-off_diagonal*out[cell+1])/diag[cell]
        return out

    operators = [(d, solve(d, np.ones(cells)), solve(d, contact_face)) for d in (diagonal(1), diagonal(1.5))]
    old = older = np.full(cells, ambient)
    reference = []
    for step in range(outputs*substeps):
        diag, bulk, contact = operators[bool(step)]
        history = old if step == 0 else 2*old-.5*older
        baseline = solve(diag, clamp+transient*history)
        lo, hi = ambient, ambient+30
        for _ in range(40):
            estimate = (lo+hi)/2
            resistance = base+slope*(estimate-ambient)
            current = voltage/(2*length/sigma+resistance)
            flux = .5*current**2*resistance
            profile = baseline+current**2/sigma*bulk+flux*contact
            if profile[-1]+flux*spacing/(2*conductivity) > estimate:
                lo = estimate
            else:
                hi = estimate
        older, old = old, profile
        if (step+1) % substeps == 0:
            reference.append((estimate, current, 2*flux))
    return reference
