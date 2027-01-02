"""Verify open and engaged mortar contact against the axial solution."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


@pytest.mark.parametrize("size,loads", [("1.6[mm]", (-.0001, .0001)), ("0.8[mm]", (-.0001,))])
def test_planar_frictionless_contact(tmp_path, size, loads):
    with Service.blank(tmp_path/"planar-frictionless-contact") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.insert("rectangle", x="10[mm]", w="20[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none"})
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        for domain, modulus in zip(
                sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0]), (2, 1), strict=True):
            a.assign("material", [domain["number"]], E=f"{modulus}[MPa]", nu=".25", rho="1000[kg/m^3]")
        a.size(size)

        def faces(axis, coordinate):
            return [row["number"] for row in a.shape["entities"]["boundary"]
                    if np.allclose(row["bounds"][axis::3], coordinate, atol=1e-10, rtol=0)]

        a.edit("assign", kind="solid.disp", variant="x", build=a.shape["build"],
               numbers=faces(0, 0), fields={"ux": "0[m]"})
        drive = mesh = None
        for distance in loads:
            drive = a.edit("assign", kind="solid.disp", variant="x", node=drive,
                           build=a.shape["build"], numbers=faces(0, .03), fields={"ux": f"{distance}[m]"})
            if mesh is None:
                view = a.science()
                assert any(row.get("code") == "structural-contact-restraints" for row in view["issue_refs"].values())
                a.edit("assign", kind="solid.disp", variant="y", build=a.shape["build"],
                       numbers=faces(1, 0)+faces(1, .01), fields={"uy": "0[m]"})
                view = a.science()
                assert not view["diagnostics"], view["diagnostics"]
                mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            assert job["result"]["convergence"] == "converged"
            contact, = job["result"]["mechanical_contacts"]
            pressure = max(0., -distance/(.01/2.4e6+.02/1.2e6))
            assert contact["length_m"] == pytest.approx(.01)
            assert contact["mean_pressure_Pa"] == pytest.approx(pressure, abs=1e-5)
            assert contact["compressive_force_N_per_m"] == pytest.approx(.01*pressure, abs=1e-7)
            assert contact["status"] == ("engaged" if pressure else "open")
            for key in ("minimum_gap_m", "maximum_gap_m"):
                assert contact[key] == pytest.approx(max(0., distance), abs=1e-9)
            assert contact["active_nodes"] == (contact["nodes"] if pressure else 0)
            source = job["result"]["source"]
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], pair=contact["pair"])
            profile = a.call("mechanical-contact-profile", **query)
            assert profile["mesh_hash"] == source["mesh_hash"] and profile["inputs"] == contact["inputs"]
            assert profile["axis"] == "y" and profile["edge"] == contact["source"][0]
            samples = profile["samples"]
            assert samples[0]["coordinate_m"] == 0 and samples[-1]["coordinate_m"] == pytest.approx(.01)
            assert sum(row["weight_m"]*row["pressure_Pa"] for row in samples) == pytest.approx(
                contact["compressive_force_N_per_m"])
            assert [row["gap_m"] for row in samples] == pytest.approx([max(0., distance)]*len(samples), abs=1e-9)
            with pytest.raises(Error, match="analysis-source-changed"):
                a.call("mechanical-contact-profile", **dict(query, artifact="0"*64))
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                arrays = sol.arrays(0)
                for key, name in (("gap", "distance"), ("pressure", "normalload"), ("weight", "weight"),
                                  ("active", "active"), ("contact_load", "load")):
                    assert contact["inputs"][key] == digest(
                        arrays["displacement contact "+name].astype("<f8").tobytes())
                support_force = [arrays["displacement loads"][sol._node_mask("boundary", ids), 0].sum()
                                 for ids in (faces(0, 0), faces(0, .03))]
                force = contact["compressive_force_N_per_m"]
                assert support_force == pytest.approx([force, -force], rel=1e-7, abs=1e-7)
            print(distance, contact["status"], contact["compressive_force_N_per_m"],
                  contact["minimum_gap_m"], job["run"], flush=True)


def test_spatial_frictionless_contact(tmp_path):
    project = tmp_path/"spatial-frictionless-contact"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        a.insert("block", x="10[mm]", w="20[mm]", d="10[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none"})
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        for region, modulus in zip(sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0]), (2, 1), strict=True):
            a.assign("material", [region["number"]], E=f"{modulus}[MPa]", nu=".25", rho="1000[kg/m^3]")
        a.size("2.5[mm]")

        def side(axis, position):
            return [face["number"] for face in a.shape["entities"]["boundary"]
                    if np.allclose(face["bounds"][axis::3], position, atol=1e-10, rtol=0)]

        def prescribe(axis, numbers, value, node=None):
            return a.edit("assign", kind="solid.disp", variant=axis, node=node,
                          build=a.shape["build"], numbers=numbers, fields={"u"+axis: value})

        prescribe("x", side(0, 0), "0[m]")
        drive = prescribe("x", side(0, .03), "-100[um]")
        assert "structural-contact-restraints" in str(a.science()["issue_refs"])
        prescribe("y", side(1, 0)+side(1, .01), "0[m]")
        prescribe("z", side(2, 0)+side(2, .01), "0[m]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["result"]["asset"]["family"] == "hexahedron"
        assert mesh["result"]["asset"]["elements"] == 192
        closed = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        prescribe("x", side(0, .03), "100[um]", node=drive)
        opened = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        support_faces = [side(0, position) for position in (0, .03)]
    with Service(project) as service:
        a = Author(service)
        for job, expected_force in ((closed, .48), (opened, 0.)):
            result = a.call("run", run=job["run"])["result"]
            report, = result["mechanical_contacts"]
            assert result["convergence"] == "converged"
            assert report["area_m2"] == pytest.approx(.0001)
            assert report["compressive_force_N"] == pytest.approx(expected_force, abs=1e-8)
            assert report["mean_pressure_Pa"] == pytest.approx(expected_force/.0001, abs=1e-5)
            assert report["status"] == ("engaged" if expected_force else "open")
            assert report["minimum_gap_m"] == pytest.approx(0. if expected_force else 100e-6, abs=1e-9)
            source = result["source"]
            face = a.call("mechanical-contact-profile", run=job["run"], revision=job["revision"],
                          artifact=source["artifact"], pair=report["pair"])
            assert face["axes"] == ["y", "z"] and face["inputs"] == report["inputs"]
            assert len(face["samples"]) == 25 and len(face["cells"]) == 16
            assert sum(row["weight_m2"]*row["pressure_Pa"] for row in face["samples"]) == pytest.approx(expected_force)
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                loads = sol.arrays(0)["displacement loads"][:, 0]
                forces = [loads[sol._node_mask("boundary", faces)].sum() for faces in support_faces]
                assert forces == pytest.approx([expected_force, -expected_force], abs=1e-8)
            print(report["status"], report["compressive_force_N"], report["minimum_gap_m"], job["run"], flush=True)


def test_spatial_initial_clearance(tmp_path):
    project = tmp_path/"assembly-with-clearance"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        a.insert("block", x="10.05[mm]", w="20[mm]", d="10[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none", "max_contact_gap": "75[um]"})
        a.prepare()
        pair, = a.shape["pairs"]
        assert pair["initial_clearance_m"] == pytest.approx(50e-6, abs=1e-12)
        a.interface("solid")
        a.interface("stationary")
        for region, modulus in zip(sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0]), (2, 1), strict=True):
            a.assign("material", [region["number"]], E=f"{modulus}[MPa]", nu=".25", rho="1000[kg/m^3]")
        a.size("2.5[mm]")

        def side(axis, position):
            return [face["number"] for face in a.shape["entities"]["boundary"]
                    if np.allclose(face["bounds"][axis::3], position, atol=1e-10, rtol=0)]

        def prescribe(axis, numbers, value, node=None):
            return a.edit("assign", kind="solid.disp", variant=axis, node=node,
                          build=a.shape["build"], numbers=numbers, fields={"u"+axis: value})

        support, driven = side(0, 0), side(0, .03005)
        prescribe("x", support, "0[m]")
        drive = prescribe("x", driven, "-25[um]")
        prescribe("y", side(1, 0)+side(1, .01), "0[m]")
        prescribe("z", side(2, 0)+side(2, .01), "0[m]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        opened = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        prescribe("x", driven, "-100[um]", node=drive)
        closed = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        for job, gap, force in ((opened, 25e-6, 0.), (closed, 0., .24)):
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            report, = result["mechanical_contacts"]
            assert report["initial_clearance_m"] == pytest.approx(50e-6, abs=1e-12)
            assert report["status"] == ("engaged" if force else "open")
            assert report["minimum_gap_m"] == pytest.approx(gap, abs=1e-9)
            assert report["maximum_gap_m"] == pytest.approx(gap, abs=1e-9)
            assert report["compressive_force_N"] == pytest.approx(force, abs=1e-8)
            assert report["mean_pressure_Pa"] == pytest.approx(force/.0001, abs=1e-4)
            source = result["source"]
            face = a.call("mechanical-contact-profile", run=job["run"], revision=job["revision"],
                          artifact=source["artifact"], pair=report["pair"])
            assert face["inputs"] == report["inputs"]
            assert sum(sample["weight_m2"]*sample["pressure_Pa"] for sample in face["samples"]) == pytest.approx(force)
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                loads = sol.arrays(0)["displacement loads"][:, 0]
                forces = [loads[sol._node_mask("boundary", faces)].sum() for faces in (support, driven)]
                assert forces == pytest.approx([force, -force], abs=1e-8)
            print(job["run"], report["initial_clearance_m"], gap, force, flush=True)
        assert opened["result"]["source"]["mesh_hash"] == closed["result"]["source"]["mesh_hash"]


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_steady_sliding_contact(tmp_path, dimension):
    path = tmp_path/"sliding-contact"
    spatial = dimension == "3D"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        cross = dict(d="10[mm]", h="10[mm]") if spatial else dict(h="10[mm]")
        kind = "block" if spatial else "rectangle"
        a.insert(kind, w="10[mm]", **cross)
        a.insert(kind, x="10[mm]", w="20[mm]", **cross)
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none"})
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        for region, modulus in zip(sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0]), (2, 1), strict=True):
            a.assign("material", [region["number"]], E=f"{modulus}[MPa]", nu="0", rho="1000[kg/m^3]")
        a.size("1.25[mm]" if spatial else "1[mm]")
        left, right = ([face["number"] for face in a.shape["entities"]["boundary"]
                        if np.allclose(face["bounds"][::3], x, atol=1e-10, rtol=0)] for x in (0., .03))
        a.assign("solid.fixed", left)
        imposed = dict(ux="-100[um]", uy="0", **({"uz": "0"} if spatial else {}))
        variant = "xyz" if spatial else "xy"
        drive = a.edit("assign", kind="solid.disp", variant=variant, build=a.shape["build"], numbers=right, fields=imposed)
        pair, = (n["node"] for n in a.snap["nodes"] if n["kind"] == "pair.identity")
        a.edit("configure", node=pair, fields=dict(sliding_friction=".08", slide_x="1", slide_y="0"))
        assert any(item["code"] == "sliding-contact-direction" for item in a.science()["issue_refs"].values())
        a.edit("configure", node=pair, fields=dict(slide_x="0", slide_y="1"))
        science = a.science()
        assert not science["diagnostics"], science["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=science["component"])
        forward = run_job(a, "compute", study=science["study"], mesh=mesh["run"])
        a.edit("configure", node=pair, fields=dict(slide_y="-1"))
        reverse = run_job(a, "compute", study=science["study"], mesh=mesh["run"])
        a.edit("assign", kind="solid.disp", variant=variant, node=drive, build=a.shape["build"], numbers=right,
               fields=dict(imposed, ux="100[um]"))
        opened = run_job(a, "compute", study=science["study"], mesh=mesh["run"])

    with Service(path) as service:
        a = Author(service)
        force_key = "compressive_force_N" if spatial else "compressive_force_N_per_m"
        weight_key = "weight_m2" if spatial else "weight_m"
        loaded = []
        for job, sign in ((forward, 1), (reverse, -1), (opened, 0)):
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            report, = result["mechanical_contacts"]
            assert report["sliding"]["coefficient"] == .08
            assert report["sliding"]["direction"] == [0., 1. if sign > 0 else -1., 0.]
            force = report[force_key]
            shear = report["sliding"]["resistance"]
            assert force == pytest.approx((.4 if spatial else 40.) if sign else 0., rel=.005, abs=1e-8)
            assert shear == pytest.approx(.08*force, rel=.001, abs=1e-8)
            source = result["source"]
            profile = a.call("mechanical-contact-profile", run=job["run"], revision=job["revision"],
                             artifact=source["artifact"], pair=report["pair"])
            assert profile["inputs"]["shear"] == report["inputs"]["shear"]
            assert sum(sample["shear_Pa"]*sample[weight_key] for sample in profile["samples"]) == pytest.approx(shear)
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                loads = sol.arrays(0)["displacement loads"]
                reactions = [loads[sol._node_mask("boundary", face), 1].sum() for face in (left,right)]
                assert reactions[0] == pytest.approx(-reactions[1], rel=.002, abs=1e-8)
                assert reactions[0] == pytest.approx(sign*shear, rel=.04, abs=1e-8)
                loaded.append(reactions[0])
            print(dimension, job["run"], force, shear, reactions, flush=True)
        assert loaded[0] == pytest.approx(-loaded[1], rel=.002)


def authored_contact_in_shear(a, dimension, mode, *, clearance_um=0.):
    spatial = dimension == "3D"
    a.edit("component", dimension=dimension)
    cross = dict(d="10[mm]", h="10[mm]") if spatial else dict(h="10[mm]")
    kind = "block" if spatial else "rectangle"
    a.insert(kind, w="10[mm]", **cross)
    a.insert(kind, x=f"{10+clearance_um/1000:g}[mm]", w="20[mm]", **cross)
    finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
    finalize = dict(action="none")
    if clearance_um:
        finalize["max_contact_gap"] = f"{1.5*clearance_um:g}[um]"
    a.edit("configure", node=finalizer, fields=finalize)
    a.prepare()
    a.interface("solid")
    a.interface("stationary")
    for region, modulus in zip(sorted(a.shape["entities"]["domain"], key=lambda d: d["bounds"][0]), (2, 1), strict=True):
        a.assign("material", [region["number"]], E=f"{modulus}[MPa]", nu="0", rho="1000[kg/m^3]")
    boundaries = a.shape["entities"]["boundary"]
    left, right = ([face["number"] for face in boundaries if np.allclose(face["bounds"][::3], x, atol=1e-10)]
                   for x in (0., .03+clearance_um*1e-6))
    a.assign("solid.fixed", left)
    imposed = dict(ux="-25[um]" if clearance_um else "-100[um]",
                   uy="0" if clearance_um else "-1[um]", **({"uz": "0"} if spatial else {}))
    variant = "xyz" if spatial else "xy"
    tip = a.edit("assign", kind="solid.disp", variant=variant, build=a.shape["build"], numbers=right, fields=imposed)
    sides = []
    for y, shear in ((0., 20.), (.01, -20.)):
        faces = [face["number"] for face in boundaries if np.allclose(face["bounds"][1::3], y, atol=1e-10)]
        side = a.assign("solid.bload", faces, Fx=f"{0. if clearance_um else shear}[Pa]",
                        Fy="0", **({"Fz": "0"} if spatial else {}))
        sides.append((side, faces))
    pair, = [node["node"] for node in a.snap["nodes"] if node["kind"] == "pair.identity"]
    a.edit("configure", node=pair, fields=dict(tangential_contact=mode, sliding_friction=".08"))
    a.size("1.25[mm]" if spatial else "1[mm]")
    view = a.science()
    a.edit("configure-solver", study=view["study"], interface="solid", nonlinear=1e-12)
    view = a.science()
    assert not view["diagnostics"], view["diagnostics"]
    mesh = run_job(a, "generate-mesh", component=view["component"])
    return view, mesh, tip, right, variant, imposed, sides


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_sticking_contact_under_axial_and_shear_load(tmp_path, dimension):
    spatial = dimension == "3D"
    path = tmp_path/"sticking-contact"
    with Service.blank(path) as service:
        a = Author(service)
        view, mesh, tip, right, variant, imposed, _ = authored_contact_in_shear(a, dimension, "sticking")
        closed = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        a.edit("assign", kind="solid.disp", variant=variant, node=tip, build=a.shape["build"], numbers=right,
               fields=dict(imposed, ux="100[um]"))
        opened = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        scale = .0001 if spatial else .01
        for job, eng in ((closed, True), (opened, False)):
            result = a.call("run", run=job["run"])["result"]
            report, = result["mechanical_contacts"]
            assert report["status"] == ("engaged" if eng else "open")
            force = report["compressive_force_N" if spatial else "compressive_force_N_per_m"]
            assert force == pytest.approx(4000.*scale if eng else 0., abs=1e-8)
            stick = report["sticking"]
            assert stick["nodes"] == (report["nodes"] if eng else 0)
            assert stick["maximum_tangential_jump_m"] < 1e-11
            assert stick["resultant"] == pytest.approx(20.*scale if eng else 0., abs=1e-8)
            assert stick["integrated_shear"] == pytest.approx(20.*scale if eng else 0., abs=1e-8)
            source = result["source"]
            profile = a.call("mechanical-contact-profile", run=job["run"], revision=job["revision"],
                             artifact=source["artifact"], pair=report["pair"])
            assert profile["inputs"]["stick"] == report["inputs"]["stick"]
            assert all((row["stick"] == 1) == eng for row in profile["samples"])
            if eng:
                np.testing.assert_allclose([row["shear_Pa"] for row in profile["samples"]], 20., atol=1e-5)
                blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
                with solution_archive(blob, source) as sol:
                    x = sol.topo.nodes[:, 0]*sol.scale
                    compliance = np.minimum(x, .01)/2e6 + np.maximum(x-.01, 0.)/1e6
                    u = sol.arrays(0)["displacement"]
                    np.testing.assert_allclose(u[:, 0], -4000.*compliance, atol=5e-11)
                    np.testing.assert_allclose(u[:, 1], -40.*compliance, atol=5e-11)
            print("Sticking contact", dimension, job["run"], report["status"], force, stick, flush=True)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_automatic_coulomb_contact(tmp_path, dimension):
    import io
    import zipfile

    with Service.blank(tmp_path/"automatic-coulomb-contact") as service:
        a = Author(service)
        spatial = dimension == "3D"
        view, mesh, tip, right, variant, initial, sides = authored_contact_in_shear(a, dimension, "coulomb")
        def solve(ux, uy):
            a.edit("assign", kind="solid.disp", variant=variant, node=tip, build=a.shape["build"], numbers=right,
                   fields=dict(initial, ux=ux, uy=uy))
            return run_job(a, "compute", study=view["study"], mesh=mesh["run"])

        sticking = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        open_contact = solve("100[um]", "-1[um]")
        for (node, faces), shear in zip(sides, (320., -320.), strict=True):
            a.edit("assign", kind="solid.bload", node=node, build=a.shape["build"], numbers=faces,
                   fields=dict(Fx=f"{shear}[Pa]", Fy="0", **({"Fz": "0"} if spatial else {})))
        if not spatial:
            with pytest.raises(AssertionError, match="mixed sticking and sliding zones"):
                solve("-100[um]", "-100[um]")
            pair, = [node["node"] for node in a.snap["nodes"] if node["kind"] == "pair.identity"]
            a.edit("configure", node=pair, fields=dict(sliding_friction=".01"))
            for (node, faces), shear in zip(sides, (40., -40.), strict=True):
                a.edit("assign", kind="solid.bload", node=node, build=a.shape["build"], numbers=faces,
                       fields=dict(Fx=f"{shear}[Pa]", Fy="0"))
        sliding = solve("-100[um]", "-100[um]" if spatial else "-50[um]")

        for job, mode in ((sticking, "stick"), (open_contact, "open"), (sliding, "slide")):
            result = a.call("run", run=job["run"])["result"]
            contact, = result["mechanical_contacts"]
            selection = contact["coulomb"]
            coefficient = .01 if not spatial and mode == "slide" else .08
            assert selection["regime"] == mode and selection["coefficient"] == coefficient
            if mode != "slide":
                assert "sliding" not in contact
                force = .002 if spatial else .2
                assert contact["sticking"]["resultant"] == pytest.approx(force if mode == "stick" else 0., abs=1e-8)
                continue
            assert selection["minimum_cone_excess_Pa"] > 0.
            np.testing.assert_allclose(contact["sliding"]["direction"], [0., 1., 0.], atol=1e-9)
            compression = contact["compressive_force_N" if spatial else "compressive_force_N_per_m"]
            assert compression == pytest.approx(.4 if spatial else 40., rel=.005)
            assert contact["sliding"]["resistance"] == pytest.approx(coefficient*compression, rel=1e-6)
            for name in ("minimum_slip_m", "maximum_slip_m"):
                assert selection[name] == pytest.approx(84e-6 if spatial else 48e-6, rel=.05)
            source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                for filename, key in (("contact-stick-trial.vtu", "stick_trial_sha256"),
                                      ("contact-free-trial.vtu", "free_trial_sha256")):
                    assert digest(archive.read("work/std1/sol_0_0/"+filename)) == selection[key]
            print("Automatic Coulomb contact", job["run"], selection, flush=True)


@pytest.mark.parametrize("mode", ["sticking", "coulomb"])
def test_spatial_contact_closes_initial_clearance_in_shear(tmp_path, mode):
    with Service.blank(tmp_path/(mode+"-clearance")) as service:
        a = Author(service)
        view, mesh, tip, right, variant, initial, sides = authored_contact_in_shear(
            a, "3D", mode, clearance_um=50.)
        opened = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        for (node, faces), shear in zip(sides, (20., -20.), strict=True):
            a.edit("assign", kind="solid.bload", node=node, build=a.shape["build"], numbers=faces,
                   fields=dict(Fx=f"{shear}[Pa]", Fy="0", Fz="0"))
        a.edit("assign", kind="solid.disp", variant=variant, node=tip, build=a.shape["build"], numbers=right,
               fields=dict(initial, ux="-100[um]", uy="-1[um]"))
        closed = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        for job, engaged in ((opened, False), (closed, True)):
            result = a.call("run", run=job["run"])["result"]
            pair, = result["mechanical_contacts"]
            assert pair["initial_clearance_m"] == pytest.approx(50e-6, abs=1e-12)
            assert pair["status"] == ("engaged" if engaged else "open")
            for key in ("minimum_gap_m", "maximum_gap_m"):
                assert pair[key] == pytest.approx(0. if engaged else 25e-6, abs=1e-9)
            assert pair["compressive_force_N"] == pytest.approx(.2 if engaged else 0., abs=1e-8)
            stick = pair["sticking"]
            assert stick["nodes"] == (pair["nodes"] if engaged else 0)
            assert stick["resultant"] == pytest.approx(.002 if engaged else 0., abs=1e-8)
            assert stick["maximum_tangential_jump_m"] < 1e-11
            print("Sticking clearance", job["run"], pair["status"], pair["minimum_gap_m"],
                  pair["compressive_force_N"], stick, flush=True)
        assert opened["result"]["source"]["mesh_hash"] == closed["result"]["source"]["mesh_hash"]
        if mode == "coulomb":
            for (node, faces), shear in zip(sides, (160., -160.), strict=True):
                a.edit("assign", kind="solid.bload", node=node, build=a.shape["build"], numbers=faces,
                       fields=dict(Fx=f"{shear}[Pa]", Fy="0", Fz="0"))
            a.edit("assign", kind="solid.disp", variant=variant, node=tip, build=a.shape["build"], numbers=right,
                   fields=dict(initial, ux="-100[um]", uy="-50[um]"))
            slid = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            pair, = slid["result"]["mechanical_contacts"]
            assert pair["initial_clearance_m"] == pytest.approx(50e-6, abs=1e-12)
            assert pair["status"] == "engaged" and pair["coulomb"]["regime"] == "slide"
            assert pair["compressive_force_N"] == pytest.approx(.2, rel=.005)
            assert pair["sliding"]["resistance"] == pytest.approx(.08*pair["compressive_force_N"], rel=1e-6)
            assert pair["coulomb"]["minimum_slip_m"] == pytest.approx(42e-6, rel=.05)
            assert pair["coulomb"]["maximum_slip_m"] == pytest.approx(42e-6, rel=.05)
            assert slid["result"]["source"]["mesh_hash"] == closed["result"]["source"]["mesh_hash"]
            print("Coulomb clearance", slid["run"], pair["compressive_force_N"], pair["coulomb"], flush=True)
