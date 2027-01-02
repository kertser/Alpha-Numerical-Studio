"""Stationary Timoshenko cantilever checks through the public Workbench authoring path."""
import json
import struct

import numpy as np

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import uid
from studio.engineering.service import Service
from web.scene import Scene, render_data


def manifest(packet):
    length, = struct.unpack_from("<I", packet)
    return json.loads(packet[4:4+length])


def test_cantilever(tmp_path):
    project = tmp_path/"cantilever"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("beam")
        a.insert("line", x1="600[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.fixed", [1])
        a.assign("beam.tip", [2], Fx="0", Fy="-1.5[N]", Fz="0", Mx="0", My="0", Mz="0")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]", J="5000[mm^4]", kappa="5/6", nx="0", ny="1", nz="0")
        a.size("12.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        mesh_packet = render_data(service, Scene(version=1, op="scene", project=service.project,
                                  revision=mesh["revision"], run=mesh["run"], artifact=mesh["result"]["artifact"]))
        assert manifest(mesh_packet)["elementFamily"] == "line2"
        assert manifest(mesh_packet)["lines"] == mesh["result"]["asset"]["elements"]
        assert mesh["result"]["asset"]["order"] == 1
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        beam = result["beam"]
        assert [f["unit"] for f in result["fields"][:2]] == ["m", "rad"]
        bending, = [field for field in result["fields"] if field["name"] == "beam_bending_3"]
        assert bending["unit"] == "N*m"
        source = result["source"]
        profile = Author(service).call("spatial-samples", run=job["run"], revision=job["revision"],
            artifact=source["artifact"], mesh=source["mesh_hash"], checksum=bending["hash"],
            field=bending["name"], name=bending["name"], derived=False, start_m=[0., 0., 0.], end_m=[.6, 0., 0.], count=3)
        np.testing.assert_allclose([sample["value"] for sample in profile["samples"]], [-.9, -.45, 0.], atol=1e-10)
        np.testing.assert_allclose(beam["force_N"], [0., 1.5, 0.], atol=1e-8)
        np.testing.assert_allclose(beam["moment_N_m"], [0., 0., .9], atol=1e-8)
        np.testing.assert_allclose(beam["tip_rotation_rad"], [0., 0., -1.5*.6**2/(2*70e9*5832e-12)], atol=1e-8)
        youngs, shear = 70e9, 70e9/(2*(1+.27))
        # Linear nodal rotation integrates the quadratic bending slope by trapezoids.
        # The finite-element tip correction is F L h² / (12 E I).
        h = .6/mesh["result"]["asset"]["elements"]
        deflection = -1.5*(.6**3/(3*youngs*5832e-12) + .6/((5/6)*shear*216e-6)
                           - .6*h*h/(12*youngs*5832e-12))
        np.testing.assert_allclose(beam["tip_displacement_m"], [0., deflection, 0.], atol=5e-11)
        address = dict(version=1, op="scene", project=service.project, revision=job["revision"],
                       run=job["run"], artifact=result["source"]["artifact"])
        base = manifest(render_data(service, Scene(**address)))
        moved = manifest(render_data(service, Scene(**address, deformation=dict(scale=200, phase_deg=0, outline=True))))
        assert base["points"] == mesh["result"]["asset"]["nodes"]
        assert moved["source"]["field_hash"] == base["source"]["field_hash"] == result["source"]["field_hash"]
        assert moved["referenceLines"] == base["lines"] == moved["lines"] // 2
        assert moved["deformationFactor"] == 200


def test_two_section_beam_axial_extension_and_torsion(tmp_path):
    from studio.engineering.fields import field_record, solution_archive

    project = tmp_path/"two-section-beam"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="40[mm]")
        a.insert("line", x0="40[mm]", x1="120[mm]")
        a.prepare()
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        for domain, young, poisson in zip(domains, (70, 100), (.27, .25), strict=True):
            a.assign("material", [domain["number"]], E=f"{young}[GPa]", nu=str(poisson), rho="2700[kg/m^3]")
        a.assign("beam.section", A="100[mm^2]", I2="833[mm^4]", I3="833[mm^4]", J="1406[mm^4]",
                 kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.segment_section", [domains[1]["number"]], A="40[mm^2]", I2="290[mm^4]", I3="250[mm^4]",
                 J="270[mm^4]", kappa="5/6")
        ends = [item for item in a.shape["entities"]["boundary"] if len(item["up"]) == 1]
        root, tip = [item["number"] for item in sorted(ends, key=lambda row: row["bounds"][0])]
        a.assign("beam.fixed", [root])
        a.assign("beam.tip", [tip], Fx="10[N]", Fy="0", Fz="0", Mx="0.003[N*m]", My="0", Mz="0")
        a.size("4[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])

    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        report = result["beam"]
        assert (report["clamp"], report["tip"]) == (root, tip)
        sections = report["sections"]
        np.testing.assert_allclose([(row["start_m"], row["end_m"], row["area_m2"], row["torsion_m4"])
                                    for row in sections], [(0., .04, 100e-6, 1406e-12), (.04, .12, 40e-6, 270e-12)])
        assert sections[0]["section"] != sections[1]["section"]
        np.testing.assert_allclose(report["force_N"], [-10., 0., 0.], atol=1e-7)
        np.testing.assert_allclose(report["moment_N_m"], [-.003, 0., 0.], atol=1e-9)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            assert np.count_nonzero(np.isclose(x, .04)) == 1
            l1, l2 = np.minimum(x, .04), np.maximum(x-.04, 0.)
            u = 10*(l1/(70e9*100e-6) + l2/(100e9*40e-6))
            spin = .003*(l1/(70e9/(2*1.27)*1406e-12) + l2/(100e9/(2*1.25)*270e-12))
            deflection = field_record(sol, "beam_displacement", job["intent"]["component"], with_array=True)[1]
            rotation = field_record(sol, "beam_rotation", job["intent"]["component"], with_array=True)[1]
            np.testing.assert_allclose(deflection[:, 0], u, rtol=0, atol=1e-11)
            np.testing.assert_allclose(rotation[:, 0], spin, rtol=0, atol=1e-10)
            np.testing.assert_allclose(deflection[:, 1:], 0., atol=1e-11)
            np.testing.assert_allclose(rotation[:, 1:], 0., atol=1e-10)
        for field, value in (("beam_axial_force", 10.), ("beam_torque", .003)):
            record, = (row for row in result["fields"] if row["name"] == field)
            address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], mesh=record["mesh"],
                           checksum=record["hash"], field=field, name=field, derived=False)
            profile = a.call("spatial-samples", **address, start_m=[0., 0., 0.], end_m=[.12, 0., 0.], count=25)
            np.testing.assert_allclose([row["value"] for row in profile["samples"]], value, atol=1e-9)
        print("Two-section beam", job["run"], report["tip_displacement_m"][0], report["tip_rotation_rad"][0], flush=True)


def test_oblique_axial_force_and_torque(tmp_path):
    project = tmp_path/"oblique"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="360[mm]", z1="480[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.fixed", [1])
        # Both the force and couple follow the beam axis (three-four-five direction).
        a.assign("beam.tip", [2], Fx="3[N]", Fy="0", Fz="4[N]", Mx="0.12[N*m]", My="0", Mz="0.16[N*m]")
        section = dict(A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]", J="5000[mm^4]", kappa="5/6")
        a.assign("beam.section", **section, nx=".6", ny="0", nz=".8")
        assert "across the beam" in str(a.science()["diagnostics"])
        # A nonparallel reference with an axial component must be projected before Elmer.
        a.assign("beam.section", **section, nx="1", ny="1", nz="0")
        a.size("30[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        beam = job["result"]["beam"]
        axis = np.array([.6, 0., .8])
        np.testing.assert_allclose(beam["force_N"], -5*axis, atol=1e-8)
        np.testing.assert_allclose(beam["moment_N_m"], -.2*axis, atol=1e-8)
        np.testing.assert_allclose(beam["tip_displacement_m"], 5*.6/(70e9*216e-6)*axis, atol=1e-11)
        np.testing.assert_allclose(beam["tip_rotation_rad"], .2*.6/((70e9/(2*(1+.27)))*5e-9)*axis, atol=1e-11)


def test_uniform_line_load_on_cantilever(tmp_path):
    length, youngs, inertia, area, kappa = .6, 70e9, 5832e-12, 216e-6, 5/6
    shear = youngs/(2*(1+.27))
    axial, transverse, tip_force = 4., -10., -1.5
    project = tmp_path/"line-load"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]",
                 J="5000[mm^4]", kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [1])
        a.assign("beam.line_load", [1], qx="4[N/m]", qy="-10[N/m]", qz="0")
        runs = []
        for size in ("25[mm]", "6.25[mm]"):
            a.size(size)
            view = a.science()
            assert not view["diagnostics"], view["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=view["component"])
            runs.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))
        a.assign("beam.tip", [2], Fx="0", Fy="-1.5[N]", Fz="0", Mx="0", My="0", Mz="0")
        runs.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))
    with Service(project) as service:
        errors = []
        for i, job in enumerate(runs):
            tip = tip_force if i == 2 else 0.
            results = Author(service).call("run", run=job["run"])["result"]
            beam = results["beam"]
            np.testing.assert_allclose(beam["line_load_N_m"], [axial, transverse, 0.], atol=1e-12)
            np.testing.assert_allclose(beam["line_force_N"], [axial*length, transverse*length, 0.], atol=1e-12)
            np.testing.assert_allclose(beam["line_moment_N_m"], [0., 0., transverse*length**2/2], atol=1e-12)
            np.testing.assert_allclose(beam["force_N"], [-axial*length, -transverse*length-tip, 0.], atol=1e-8)
            np.testing.assert_allclose(beam["moment_N_m"], [0., 0., -transverse*length**2/2-tip*length], atol=1e-8)
            extension = axial*length**2/(2*youngs*area)
            deflection = transverse*(length**4/(8*youngs*inertia) + length**2/(2*kappa*shear*area))
            deflection += tip*(length**3/(3*youngs*inertia) + length/(kappa*shear*area))
            slope = transverse*length**3/(6*youngs*inertia) + tip*length**2/(2*youngs*inertia)
            np.testing.assert_allclose(beam["tip_displacement_m"], [extension, deflection, 0.], rtol=.001, atol=1e-11)
            np.testing.assert_allclose(beam["tip_rotation_rad"], [0., 0., slope], rtol=.001, atol=1e-11)
            errors.append(abs(beam["tip_displacement_m"][1]-deflection))
            print(job["run"], beam["tip_displacement_m"], beam["tip_rotation_rad"], errors[-1], flush=True)
        assert errors[1] < .15*errors[0]


def test_segment_line_loads_on_a_cantilever(tmp_path):
    project = tmp_path/"segment-line-loads"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        for start, end in ((0, 40), (40, 80), (80, 120)):
            a.insert("line", x0=f"{start}[mm]", x1=f"{end}[mm]")
        a.prepare()
        domains = [row["number"] for row in sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])]
        root = min(a.shape["entities"]["boundary"], key=lambda row: row["bounds"][0])["number"]
        a.assign("material", domains, E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="100[mm^2]", I2="833[mm^4]", I3="833[mm^4]", J="1406[mm^4]",
                 kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [root])
        a.assign("beam.line_load", domains[:1], qx="30[N/m]", qy="-12[N/m]", qz="0")
        a.assign("beam.line_load", domains[2:], qx="-20[N/m]", qy="18[N/m]", qz="0")
        a.assign("beam.line_load", domains[:2], qx="3[N/m]", qy="0", qz="0")
        assert any(issue["code"] == "beam-line-load-overlap" for issue in a.science()["issue_refs"].values())
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        a.size("1[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])

    qualify_segment_line_loads(project, job["run"], domains)


def qualify_segment_line_loads(project, run, domains):
    from studio.engineering.fields import field_record, solution_archive

    loads = ((0., .04, 30., -12.), (.08, .12, -20., 18.))

    def exact(x):
        n, v, m = (np.zeros_like(x) for _ in range(3))
        for start, end, qx, qy in loads:
            lower, upper = np.maximum(start-x, 0.), np.maximum(end-x, 0.)
            n += qx*(upper-lower)
            v += qy*(upper-lower)
            m += qy/2*(upper**2-lower**2)
        return n, v, m

    with Service(project) as service:
        job = Author(service).call("run", run=run)
        result = job["result"]
        report = result["beam"]
        assert [row["domain"] for row in report["line_loads"]] == [domains[0], domains[2]]
        assert "line_load_N_m" not in report
        np.testing.assert_allclose(report["force_N"], [-.4, -.24, 0.], atol=1e-8)
        np.testing.assert_allclose(report["moment_N_m"], [0., 0., -.0624], atol=1e-8)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source, beam_report=report) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            for field, expected in zip(("beam_axial_force", "beam_shear_2", "beam_bending_3"), exact(x), strict=True):
                record, data = field_record(sol, field, job["intent"]["component"], with_array=True)
                original, = [row for row in result["fields"] if row["name"] == field]
                assert record["hash"] == original["hash"]
                np.testing.assert_allclose(data, expected, atol=1e-10)
            young, area, inertia = 70e9, 100e-6, 833e-12
            shear = (5/6)*young/(2*(1+.27))*area
            def deflection_at(end):
                ux = uy = 0.
                knots = [0., min(.04, end), min(.08, end), end]
                for a, b in zip(knots[:-1], knots[1:], strict=True):
                    xi = (a+b)/2 + (b-a)/2*np.array([-1., 1.])/np.sqrt(3.)
                    axial, transverse, moment = exact(xi)
                    ux += (b-a)/2*np.sum(axial)/(young*area)
                    uy += (b-a)/2*np.sum((end-xi)*moment/(young*inertia) + transverse/shear)
                return ux, uy
            expected = np.array([deflection_at(end) for end in x])
            displacement = field_record(sol, "beam_displacement", job["intent"]["component"], with_array=True)[1]
            np.testing.assert_allclose(displacement[:, 0], expected[:, 0], atol=2e-13, rtol=0)
            np.testing.assert_allclose(displacement[:, 1], expected[:, 1], atol=2e-10, rtol=0)
        print("Segment line loads", job["run"], report["tip_displacement_m"], report["force_N"],
              report["moment_N_m"], flush=True)


def test_unloaded_beam_modes(tmp_path):
    from studio.engineering.fields import field_record, solution_archive

    length, youngs, density, area = .6, 70e9, 2700., 216e-6
    i2, i3, torsional = 2592e-12, 5832e-12, 5000e-12
    project = tmp_path/"beam-modes"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]", J="5000[mm^4]",
                 kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [1])
        load = a.assign("beam.line_load", [1], qx="0", qy="-10[N/m]", qz="0")
        a.size("12.5[mm]")
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        a.edit("change-study", study=view["study"], kind="eigen")
        assert "unloaded beam modes" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=load)
        a.edit("configure-eigen", study=view["study"], modes=8, analysis="modal", shift="0[Hz]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["mesh"] == mesh["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        frames = result["series"]
        frequencies = [frame["source"]["quantity"]["frequency_Hz"] for frame in frames]
        analytical = [root**2*np.sqrt(youngs*i/(density*area))/(2*np.pi*length**2)
                      for root in (1.875104068711961, 4.694091132974175) for i in (i2, i3)]
        np.testing.assert_allclose(frequencies[:4], analytical, rtol=.006)
        assert sorted(frequencies) == frequencies
        twist, = [i for i, frame in enumerate(frames) if frame.get("beam_translation_negligible")]
        shear = youngs/(2*(1+.27))
        np.testing.assert_allclose(frequencies[twist], np.sqrt(shear*torsional/(density*(i2+i3)))/(4*length), rtol=.0001)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as archive:
            coordinates = archive.topo.nodes[:, 0]*archive.scale
            clamp, tip = np.argmin(coordinates), np.argmax(coordinates)
            for index, lateral in ((0, 2), (1, 1), (twist, None)):
                records, values = zip(*(field_record(archive, key, job["intent"]["component"], index, with_array=True)
                                        for key in ("beam_mode", "beam_rotation_mode")), strict=True)
                assert list(records) == frames[index]["fields"]
                assert all(record["unit"] == "a.u." for record in records)
                translation, rotation = values
                np.testing.assert_array_equal(translation[clamp], np.zeros(3))
                np.testing.assert_array_equal(rotation[clamp], np.zeros(3))
                if lateral is None:
                    exact = np.sin(np.pi*coordinates/(2*length))
                    np.testing.assert_allclose(rotation[:, 0]/rotation[tip, 0], exact, atol=1e-9)
                    assert np.linalg.norm(translation) < 1e-8*length*np.linalg.norm(rotation)
                else:
                    assert np.argmax(np.abs(translation[tip])) == lateral
                    assert np.abs(translation[tip, lateral]) == np.abs(translation[:, lateral]).max()
        scene = dict(address, op="scene", revision=job["revision"])
        bent = manifest(render_data(service, Scene(**scene, frame=0, deformation=dict(scale="auto", phase_deg=0, outline=True))))
        twisted = manifest(render_data(service, Scene(**scene, frame=twist)))
        assert bent["elementFamily"] == "line2" and bent["referenceLines"] > 0
        assert bent["deformationField"] == "beam_mode"
        assert "deformationField" not in twisted
        assert twisted["source"]["field_hash"] == frames[twist]["source"]["field_hash"]
        print(job["run"], frequencies, "torsion mode", twist+1, flush=True)


def test_harmonic_beam(tmp_path):
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    length, young, density = .6, 70e9, 2700.
    area, inertia2, inertia3, torsional = 216e-6, 2592e-12, 5832e-12, 5000e-12
    shear = young/(2*(1+.27))
    force, transverse, moment = 5., -1.5, .2
    frequencies = (12, 32, 48, 700, 1400)
    path = tmp_path/"harmonic-beam"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]",
                 J="5000[mm^4]", kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [1])
        a.assign("beam.tip", [2], Fx="5[N]", Fy="-1.5[N]", Fz="0", Mx=".2[N*m]", My="0", Mz="0")
        a.size("6.25[mm]")
        study = a.science()["study"]
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])
        a.edit("change-study", study=study, kind="freq")
        a.edit("configure-frequency", study=study, frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        job = run_job(a, "compute", study=study, mesh=mesh["run"])

    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        assert source["mesh_hash"] == mesh["result"]["artifact"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            axis = sol.topo.nodes[:, 0]*sol.scale
            tip = np.argmax(axis)
            for i, (frame, frequency) in enumerate(zip(result["series"], frequencies, strict=True)):
                assert frame["source"]["quantity"]["frequency_Hz"] == frequency
                raw = sol.arrays(i)
                for variable, name, unit in (("u", "beam_displacement_phasor", "m"),
                                             ("theta", "beam_rotation_phasor", "rad")):
                    field = next(f for f in frame["fields"] if f["name"] == name)
                    native = np.column_stack((raw[variable], raw[variable+" im"]))
                    assert field["unit"] == unit and field["hash"] == digest(native.astype("<f8").tobytes())
                    assert not native[:, 3:].any()
                angular = 2*np.pi*frequency
                k_axial = angular*np.sqrt(density/young)
                k_torsion = angular*np.sqrt(density*(inertia2+inertia3)/(shear*torsional))
                axial = force*np.sin(k_axial*axis)/(young*area*k_axial*np.cos(k_axial*length))
                torsion = moment*np.sin(k_torsion*axis)/(shear*torsional*k_torsion*np.cos(k_torsion*length))
                np.testing.assert_allclose(raw["u"][:, 0], axial, rtol=.002, atol=2e-10)
                np.testing.assert_allclose(raw["theta"][:, 0], torsion, rtol=.004, atol=2e-8)
                if i < 3:
                    rigidity = young*inertia3
                    wavenumber = (density*area*angular**2/rigidity)**.25
                    s = wavenumber*length
                    bending = transverse*(np.cosh(s)*np.sin(s)-np.sinh(s)*np.cos(s))/(
                        rigidity*wavenumber**3*(1+np.cosh(s)*np.cos(s)))
                    np.testing.assert_allclose(raw["u"][tip, 1], bending, rtol=.015)
                print("Harmonic beam", frequency, raw["u"][tip].tolist(), raw["theta"][tip].tolist(), flush=True)

        address.update(op="scene", revision=job["revision"], frame=1)
        base = manifest(render_data(service, Scene(**address)))
        phase = manifest(render_data(service, Scene(
            **address, deformation=dict(scale=200, phase_deg=180, outline=True))))
        assert base["source"]["field_hash"] == phase["source"]["field_hash"] == result["series"][1]["source"]["field_hash"]
        assert phase["deformationField"] == "beam_displacement_phasor" and phase["referenceLines"] == base["lines"]
        assert phase["deformation"] == dict(scale=200, phase_deg=180, outline=True)
        print("Harmonic beam archive", job["run"], source["artifact"], flush=True)


def test_transient_beam_wave(tmp_path):
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    length, young, density, area = .6, 70e9, 2700., 216e-6
    c = np.sqrt(young/density)
    polar_area = (2592+5832)*1e-12
    torsion_speed = np.sqrt((young/(2*(1+.27)))*5000e-12/(density*polar_area))
    interval, outputs = 25e-6, 8
    path = tmp_path/"beam-wave"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        a.insert("line", x1="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]",
                 J="5000[mm^4]", kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [1])
        a.size("6.25[mm]")
        first = a.science()
        mesh = run_job(a, "generate-mesh", component=first["component"])
        study = first["study"]
        a.edit("change-study", study=study, kind="time")
        a.edit("configure-dynamics", study=study, interval="25e-6[s]", outputs=outputs, substeps=25)
        for name, unit, peak in (("tipRamp", "N", 10), ("lineRamp", "N/m", 8), ("twistRamp", "N*m", .2)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x="0[s]", y=f"0[{unit}]"), dict(x="2e-4[s]", y=f"{peak}[{unit}]")])
        a.assign("beam.tip", [2], Fx="tipRamp(t)", Fy="0", Fz="0", Mx="twistRamp(t)", My="0", Mz="0")
        a.assign("beam.line_load", [1], qx="lineRamp(t)", qy="0", qz="0")
        a.edit("change-study", study=study, kind="stationary")
        assert {row["code"] for row in a.science()["issue_refs"].values()} == {"structural-time-study"}
        a.edit("change-study", study=study, kind="time")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        job = run_job(a, "compute", study=study, mesh=mesh["run"])

    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert {row["table"]: row["unit"] for row in result["load_schedules"]} == {
            "tipRamp": "N", "lineRamp": "N/m", "twistRamp": "N*m",
        }
        source = result["source"]
        assert source["mesh_hash"] == mesh["result"]["artifact"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        times = interval*np.arange(1,outputs+1)
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            axis = sol.topo.nodes[:,0]*sol.scale
            tip = np.argmax(axis)
            for i, (frame, time) in enumerate(zip(result["series"], times, strict=True)):
                np.testing.assert_allclose(frame["source"]["quantity"]["time_s"], time, rtol=1e-14)
                data = sol.arrays(i)
                displacement = data["u"]
                # The time window ends before the reflected tip-force wave reaches the tip.
                # A uniform force per length has a cubic free response. Reflect its
                # clamp correction at the free tip to keep the axial traction zero there.
                from_tip = np.maximum(time-(length-axis)/c, 0.)
                from_clamp = np.maximum(time-(length+axis)/c, 0.)
                imposed = (10/times[-1])*(from_tip**2-from_clamp**2)/(2*density*area*c)
                line = (8/times[-1])*(time**3 - np.maximum(time-axis/c, 0.)**3
                                       - np.maximum(time-(2*length-axis)/c, 0.)**3)/(6*density*area)
                np.testing.assert_allclose(displacement[:, 0], imposed+line, atol=1e-10, rtol=0)
                twist = (.2/times[-1])*np.maximum(time-(length-axis)/torsion_speed, 0.)**2/(
                    2*density*polar_area*torsion_speed)
                np.testing.assert_allclose(data["theta"][:, 0], twist, atol=4e-7, rtol=0)
                assert not displacement[:, 1:].any() and not data["theta"][:, 1:].any()
                for name, vector in (("beam_displacement", displacement), ("beam_rotation", data["theta"])):
                    field = next(f for f in frame["fields"] if f["name"] == name)
                    assert field["hash"] == digest(vector.astype("<f8").tobytes())
                print("Beam wave", time, displacement[tip, 0], (imposed+line)[tip],
                      float(np.max(np.abs(displacement[:, 0]-imposed-line))), data["theta"][tip, 0], twist[tip],
                      float(np.max(np.abs(data["theta"][:, 0]-twist))), flush=True)
        render = manifest(render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=outputs-1,
                                    deformation=dict(scale="auto", outline=True))))
        assert render["deformationField"] == "beam_displacement"
        assert render["source"]["field_hash"] == result["series"][-1]["source"]["field_hash"]
        print("Saved beam wave", job["run"], source["artifact"], flush=True)


def test_dynamic_line_loads_on_separate_beam_segments(tmp_path):
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    length, young, density, area = .6, 70e9, 2700., 216e-6
    speed = np.sqrt(young/density)
    intervals = ((.15, .25, 10000.), (.35, .45, -16000.))
    interval, outputs = 3e-6, 4
    duration = interval*outputs
    frequencies = (400., 1600.)
    with Service.blank(tmp_path/"dynamic-segment-line-loads") as service:
        a = Author(service)
        a.edit("guided-model", dimension="1D", interfaces=["beam"], study="stationary")
        breaks = (0, 150, 250, 350, 450, 600)
        for start, end in zip(breaks[:-1], breaks[1:], strict=True):
            a.insert("line", x0=f"{start}[mm]", x1=f"{end}[mm]")
        a.prepare()
        domains = [row["number"] for row in sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])]
        root = min(a.shape["entities"]["boundary"], key=lambda row: row["bounds"][0])["number"]
        a.assign("material", domains, E="70[GPa]", nu=".27", rho="2700[kg/m^3]")
        a.assign("beam.section", A="216[mm^2]", I2="2592[mm^4]", I3="5832[mm^4]",
                 J="5000[mm^4]", kappa="5/6", nx="0", ny="1", nz="0")
        a.assign("beam.fixed", [root])
        loads = []
        for domain, (_, _, peak) in zip(domains[1::2], intervals, strict=True):
            loads.append(a.assign("beam.line_load", [domain], qx=f"{peak:g}[N/m]", qy="0", qz="0"))
        a.size("1[mm]")
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        study = view["study"]
        a.edit("change-study", study=study, kind="freq")
        a.edit("configure-frequency", study=study, frequencies=[f"{value:g}[Hz]" for value in frequencies])
        assert not a.science()["diagnostics"]
        harmonic = run_job(a, "compute", study=study, mesh=mesh["run"])

        a.edit("change-study", study=study, kind="time")
        a.edit("configure-dynamics", study=study, interval="3[us]", outputs=outputs, substeps=12)
        for i, (node, domain, (_, _, peak)) in enumerate(zip(loads, domains[1::2], intervals, strict=True), 1):
            name = f"loadRamp{i}"
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit="N/m", table=[dict(x="0[s]", y="0[N/m]"),
                                            dict(x="12[us]", y=f"{peak:g}[N/m]")])
            a.edit("assign", node=node, kind="beam.line_load", build=a.shape["build"], numbers=[domain],
                   fields=dict(qx=f"{name}(t)", qy="0", qz="0"))
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        transient = run_job(a, "compute", study=study, mesh=mesh["run"])

        by_case = ((harmonic, "frequency_Hz", frequencies), (transient, "time_s", interval*np.arange(1, outputs+1)))
        for job, coordinate, values in by_case:
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            assert source["mesh_hash"] == mesh["result"]["artifact"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            with solution_archive(blob, source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale
                for frame, (saved, value) in enumerate(zip(result["series"], values, strict=True)):
                    np.testing.assert_allclose(saved["source"]["quantity"][coordinate], value)
                    raw = sol.arrays(frame)
                    expected = np.zeros_like(x)
                    if coordinate == "frequency_Hz":
                        k = 2*np.pi*value/speed
                        for left, right, peak in intervals:
                            # Axial Green function with zero displacement at the clamp and zero free-end force.
                            split = np.clip(x, left, right)
                            force_left = np.cos(k*(length-x))*(np.cos(k*left)-np.cos(k*split))
                            force_right = np.sin(k*x)*(np.sin(k*(length-split))-np.sin(k*(length-right)))
                            expected += peak*(force_left+force_right)/(young*area*k*k*np.cos(k*length))
                        native = np.column_stack((raw["u"], raw["u im"]))
                        field_name = "beam_displacement_phasor"
                        tolerances = dict(rtol=5e-4, atol=2e-10)
                    else:
                        # D'Alembert integral of a linear ramp over each loaded interval before end reflections.
                        for left, right, peak in intervals:
                            distances = np.subtract([left, right], x[:, None])
                            primitive = np.sign(distances)*(value**3-np.maximum(value-abs(distances)/speed, 0.)**3)
                            expected += peak*np.diff(primitive, axis=1)[:, 0]/(12*duration*density*area)
                        native = raw["u"]
                        field_name = "beam_displacement"
                        tolerances = dict(rtol=.005, atol=1.5e-9)
                    np.testing.assert_allclose(native[:, 0], expected, **tolerances)
                    assert not native[:, 1:].any() and not raw["theta"].any()
                    field = next(item for item in saved["fields"] if item["name"] == field_name)
                    assert field["hash"] == digest(native.astype("<f8").tobytes())
                    print("Segment line load", job["run"], coordinate, value,
                          float(max(abs(native[:, 0]-expected))), flush=True)
        schedules = transient["result"]["load_schedules"]
        assert {row["table"]: (row["entities"], row["samples"][-1][1]) for row in schedules} == {
            "loadRamp1": ([domains[1]], 10000.), "loadRamp2": ([domains[3]], -16000.),
        }
