"""Membrane and bending verification on the original shell meshes."""
import json
import struct

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import field_record, solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_pressurized_quarter_cylinder(tmp_path):
    project = tmp_path/"pressurized-shell"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("shell")
        a.insert("shellCylinder", r="250[mm]", h="600[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="2.5[mm]")
        a.assign("shell.pressure", [1], p="30[kPa]")
        for i, axis in enumerate("xyz"):
            number, = [edge["number"] for edge in a.shape["entities"]["boundary"]
                       if max(abs(edge["bounds"][i]), abs(edge["bounds"][i+3])) < 1e-8]
            a.edit("assign", build=a.shape["build"], kind="shell.symmetry", variant=axis, numbers=[number], fields={})
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        jobs = []
        for size in ("25[mm]", "15[mm]"):
            if jobs:
                a.size(size)
            mesh = run_job(a, "generate-mesh", component=view["component"])
            assert mesh["result"]["asset"]["family"] == "quadrilateral"
            assert mesh["result"]["asset"]["order"] == 1
            jobs.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))
    with Service(project) as service:
        errors = [check_archive(service, job) for job in jobs]
        assert errors[1] < errors[0]


def test_unloaded_rectangular_shell_modes(tmp_path):
    length, height, young, density = .6, .005, 70e9, 2700.
    project = tmp_path/"shell-modes"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="stationary")
        a.insert("rectangle", w="600[mm]", h="240[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="5[mm]")
        left, = (edge["number"] for edge in a.shape["entities"]["boundary"]
                 if max(abs(edge["bounds"][0]), abs(edge["bounds"][3])) < 1e-8)
        a.assign("shell.clamped", [left])
        load = a.assign("shell.pressure", [1], p="100[Pa]")
        a.size("15[mm]")
        science = a.science()
        mesh = run_job(a, "generate-mesh", component=science["component"])
        a.edit("change-study", study=science["study"], kind="eigen")
        assert any(item["code"] == "shell-modes-unloaded" for item in a.science()["issue_refs"].values())
        a.edit("remove-input", node=load)
        a.edit("configure-eigen", study=science["study"], modes=5, analysis="modal", shift="0[Hz]")
        science = a.science()
        assert not science["diagnostics"], science["diagnostics"]
        assert science["mesh"] == mesh["run"]
        job = run_job(a, "compute", study=science["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        frames = result["series"]
        frequencies = [item["source"]["quantity"]["frequency_Hz"] for item in frames]
        assert frequencies == sorted(set(frequencies)) and len(frequencies) == 5
        beta = 1.875104068711961
        expected = beta**2*np.sqrt(young*height**2/(12*density))/(2*np.pi*length**2)
        np.testing.assert_allclose(frequencies[0], expected, rtol=.001)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            tip = np.argmax(x)
            factor = (np.cosh(beta)+np.cos(beta))/(np.sinh(beta)+np.sin(beta))
            b = beta*x/length
            shape = np.cosh(b)-np.cos(b)-factor*(np.sinh(b)-np.sin(b))
            slope = np.sinh(b)+np.sin(b)-factor*(np.cosh(b)-np.cos(b))
            for i, frame in enumerate(frames):
                keys = ("shell_mode", "shell_director_mode")
                records, (translations, directors) = zip(*(field_record(sol, key, job["intent"]["component"], i,
                                                                        with_array=True) for key in keys), strict=True)
                assert list(records) == frame["fields"]
                for record in records:
                    assert record["unit"] == "a.u." and record["axes"]["mode"] == i+1
                assert not np.any(translations[x == 0]) and not np.any(directors[x == 0])
                if i == 0:
                    actual_shape = translations[:, 2]/translations[tip, 2]
                    actual_slope = directors[:, 0]/directors[tip, 0]
                    shape_error = float(np.max(np.abs(actual_shape-shape/shape[tip])))
                    slope_error = float(np.max(np.abs(actual_slope-slope/slope[tip])))
                    assert shape_error < .0003 and slope_error < .0005
        packet = render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=0,
                             deformation=dict(scale="auto", phase_deg=0, outline=True)))
        size, = struct.unpack_from("<I", packet)
        manifest = json.loads(packet[4:4+size])
        assert manifest["flatShell"] and manifest["nativeShellEdges"] and manifest["referenceLines"] > 0
        assert manifest["deformationField"] == "shell_mode"
        assert manifest["source"]["field_hash"] == frames[0]["source"]["field_hash"]
        print("Rectangular shell modes", job["run"], frequencies, expected, shape_error, slope_error, flush=True)


def check_archive(service, job):
    a = Author(service)
    result = a.call("run", run=job["run"])["result"]
    source = result["source"]
    blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        records = {row["name"]: row for row in result["fields"]}
        actual, radial = field_record(sol, "shell_radial_displacement", records["shell_radial_displacement"]["component"],
                                      with_array=True)
        assert actual == records["shell_radial_displacement"]
        xyz = sol.topo.nodes*sol.scale
        radius, length, modulus, thickness, pressure = .25, .60, 70e9, .0025, 30e3
        np.testing.assert_allclose(np.hypot(*xyz[:, :2].T), radius, atol=1e-12)
        expected = pressure*radius**2/(modulus*thickness)
        np.testing.assert_allclose(radial, expected, rtol=.005, atol=0)
        u = sol.arrays(0)["u"]
        np.testing.assert_allclose(u[:, 2], -.3*pressure*radius/(modulus*thickness)*xyz[:, 2],
                                   rtol=.005, atol=1e-10)
        assert xyz[:, 2].max() == length
    packet = render_data(service, Scene(version=1, op="scene", project=service.project, revision=job["revision"],
                         run=job["run"], artifact=source["artifact"],
                         evaluation=dict(field=actual["name"], checksum=actual["hash"],
                                         name=actual["name"], derived=False),
                         deformation=dict(scale=1000, phase_deg=0, outline=True)))
    header_size, = struct.unpack_from("<I", packet)
    manifest = json.loads(packet[4:4+header_size])
    assert manifest["curvedShell"] and manifest["referenceLines"] > 0
    assert manifest["source"]["evaluation"]["checksum"] == actual["hash"]
    print(job["run"], result["mesh"]["elements"], radial.min(), radial.max(), u[:, 2].min())
    return np.max(np.abs(radial - expected))


def test_clamped_rectangular_shell(tmp_path):
    length, width, thickness, young, pressure = .6, .24, .005, 70e9, 100.
    edge_force = 2000.
    project = tmp_path/"rectangular-shell"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="stationary")
        a.insert("rectangle", w="600[mm]", h="240[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="5[mm]")
        a.assign("shell.pressure", [1], p="100[Pa]")
        assert any(item["code"] == "shell-clamp-required" for item in a.science()["issue_refs"].values())
        left, = (edge["number"] for edge in a.shape["entities"]["boundary"]
                 if max(abs(edge["bounds"][0]), abs(edge["bounds"][3])) < 1e-8)
        right, = (edge["number"] for edge in a.shape["entities"]["boundary"]
                  if max(abs(edge["bounds"][0]-length), abs(edge["bounds"][3]-length)) < 1e-8)
        a.assign("shell.clamped", [left])
        a.assign("shell.edge_load", [right], qx="2000[N/m]", qy="0", qz="0")
        science = a.science()
        assert not science["diagnostics"], science["diagnostics"]
        jobs = []
        for size in ("30[mm]", "15[mm]"):
            a.size(size)
            mesh = run_job(a, "generate-mesh", component=science["component"])
            assert mesh["result"]["asset"]["family"] == "quadrilateral"
            jobs.append(run_job(a, "compute", study=science["study"], mesh=mesh["run"]))

    with Service(project) as service:
        a = Author(service)
        errors = []
        moment_errors = []
        for job in jobs:
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            blob = service.artifact(address)
            with solution_archive(blob, source) as sol:
                assert [row["name"] for row in result["fields"]] == [
                    "shell_displacement", "shell_normal_displacement", "shell_director_change",
                    "shell_membrane_force", "shell_bending_moment", "shell_top", "shell_bottom",
                ]
                record, normal = field_record(sol, "shell_normal_displacement", job["intent"]["component"], with_array=True)
                assert record == result["fields"][1]
                xyz = sol.topo.nodes*sol.scale
                x, y, z = xyz.T
                np.testing.assert_allclose([x.max(), y.max()], [length, width], atol=1e-12)
                assert not z.any()
                flexural = young*thickness**3/12
                bending = pressure*x**2*(6*length**2-4*length*x+x**2)/(24*flexural)
                shear = pressure*x*(length-x/2)/((5/6)*(young/2)*thickness)
                np.testing.assert_allclose(normal, bending+shear, atol=2e-6, rtol=0)
                errors.append(float(np.max(np.abs(normal-bending-shear))))
                native = sol.arrays(0)
                fixed = x == 0
                assert not native["u"][fixed].any() and not native["dnu"][fixed].any()
                np.testing.assert_allclose(native["u"][:, 0], edge_force*x/(young*thickness), atol=1e-12, rtol=0)
                recovered = {}
                for row in result["fields"][3:]:
                    recovered_record, values = field_record(sol, row["name"], job["intent"]["component"], with_array=True)
                    assert recovered_record == row
                    recovered[row["name"]] = values
                force = recovered["shell_membrane_force"]
                moment = recovered["shell_bending_moment"]
                top, bottom = recovered["shell_top"], recovered["shell_bottom"]
                np.testing.assert_allclose(force[:, 0], edge_force, atol=1e-5, rtol=0)
                np.testing.assert_allclose(force[:, 1:], 0., atol=1e-5, rtol=0)
                expected_moment = pressure*(length-x)**2/2
                moment_error = np.abs(moment[:, 0]-expected_moment)
                interior = (x > 0) & (x < length)
                assert moment_error.max() < .9 and moment_error[interior].max() < .026
                np.testing.assert_allclose(moment[:, 1:], 0., atol=1e-5, rtol=0)
                moment_errors.append(float(moment_error.max()))
                membrane_stress = edge_force/thickness
                bending_stress = 6*expected_moment/thickness**2
                np.testing.assert_allclose(top[interior, 0], (membrane_stress-bending_stress)[interior], atol=6300., rtol=0)
                np.testing.assert_allclose(bottom[interior, 0], (membrane_stress+bending_stress)[interior], atol=6300., rtol=0)
            packet = render_data(service, Scene(**address, op="scene", revision=job["revision"],
                                 evaluation=dict(field=record["name"], checksum=record["hash"],
                                                 name=record["name"], derived=False),
                                 deformation=dict(scale=20, phase_deg=0, outline=True)))
            size, = struct.unpack_from("<I", packet)
            manifest = json.loads(packet[4:4+size])
            assert manifest["flatShell"] and manifest["nativeShellEdges"] and manifest["referenceLines"] > 0
            assert manifest["source"]["evaluation"]["checksum"] == record["hash"]
            print("Rectangular shell", job["run"], "tip", normal.max(), "error", errors[-1],
                  "moment error", moment_errors[-1], "stress at the clamp", top[x == 0, 0].mean(),
                  bottom[x == 0, 0].mean(), flush=True)
        assert errors[1] < errors[0]
        assert moment_errors[1] < .55*moment_errors[0]


def check_shell_section(region, thickness, area, membrane, moment, *, harmonic=False, moment_atol=1.e-5):
    assert region["area_m2"] == pytest.approx(area)
    assert region["thickness_m"] == thickness
    assert region["resultants"]["shell_membrane_force"] == pytest.approx([membrane, 0., 0.], rel=.003, abs=.04)
    assert region["resultants"]["shell_bending_moment"] == pytest.approx([moment, 0., 0.], rel=.006, abs=moment_atol)
    expected = np.array([membrane/thickness, 0., 0.])
    bending = np.array([6*moment/thickness**2, 0., 0.])
    stress_atol = max(40., 6*moment_atol/thickness**2)
    assert region["resultants"]["shell_top"] == pytest.approx(expected-bending, rel=.006, abs=stress_atol)
    assert region["resultants"]["shell_bottom"] == pytest.approx(expected+bending, rel=.006, abs=stress_atol)
    if harmonic:
        for values in region["imag_resultants"].values():
            assert not any(values)


def test_harmonic_rectangular_shell_pressure(tmp_path):
    length, thickness, young, density, pressure = .6, .005, 70e9, 2700., 100.
    frequencies = (5., 9., 18.)
    project = tmp_path/"shell-pressure-response"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="freq")
        a.insert("rectangle", w="600[mm]", h="240[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="5[mm]")
        a.assign("shell.pressure", [1], p="100[Pa]")
        left, = (edge["number"] for edge in a.shape["entities"]["boundary"]
                 if max(abs(edge["bounds"][0]), abs(edge["bounds"][3])) < 1e-8)
        a.assign("shell.clamped", [left])
        a.size("15[mm]")
        science = a.science()
        a.edit("configure-frequency", study=science["study"], frequencies=[f"{f:g}[Hz]" for f in frequencies])
        science = a.science()
        assert not science["diagnostics"], science["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=science["component"])
        job = run_job(a, "compute", study=science["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        residual = result["criteria"]["relative_linear_residual"]
        assert len(residual["values"]) == len(frequencies)
        assert max(residual["values"]) < residual["tolerance"] <= 1e-7
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            tip = np.argmax(x)
            for i, (frame, frequency) in enumerate(zip(result["series"], frequencies, strict=True)):
                assert frame["source"]["quantity"]["frequency_Hz"] == frequency
                records, (translations, directors) = zip(*(field_record(sol, name, job["intent"]["component"], i,
                    with_array=True) for name in ("shell_displacement_phasor", "shell_director_phasor")), strict=True)
                assert list(records) == frame["fields"]
                assert records[0]["unit"] == "m" and records[1]["unit"] == "1"
                assert not translations[:, 3:].any() and not directors[:, 3:].any()
                assert not translations[x == 0].any() and not directors[x == 0].any()
                # Uniformly forced Euler–Bernoulli strip. The remaining constants impose
                # zero displacement and slope at x=0, and zero moment and shear at x=L.
                inertia = density*thickness*(2*np.pi*frequency)**2
                wave = (inertia/(young*thickness**3/12))**.25
                particular = -pressure/inertia
                k = wave*length
                c, s, ch, sh = np.cos(k), np.sin(k), np.cosh(k), np.sinh(k)
                coefficients = np.linalg.solve([[1, 0, 1, 0], [0, 1, 0, 1],
                    [ch, sh, -c, -s], [sh, ch, s, -c]], [-particular, 0, 0, 0])
                z = wave*x
                expected = particular+coefficients @ np.array([np.cosh(z), np.sinh(z), np.cos(z), np.sin(z)])
                slope = wave*(coefficients @ np.array([sh, ch, -s, c]))
                moment = young*thickness**3/12 * slope/length
                region, = frame["shell_sections"]
                check_shell_section(region, thickness, .6*.24, 0., moment, harmonic=True)
                error = float(np.max(np.abs(translations[:, 2]-expected)))
                assert error < 8e-7
                assert np.sign(translations[tip, 2]) == (1 if frequency < 11.42 else -1)
                print("Harmonic shell", job["run"], frequency, translations[tip, 2], error, flush=True)
        packet = render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=2,
                             deformation=dict(scale=10, phase_deg=180, outline=True)))
        size, = struct.unpack_from("<I", packet)
        manifest = json.loads(packet[4:4+size])
        assert manifest["flatShell"] and manifest["nativeShellEdges"] and manifest["referenceLines"] > 0
        assert manifest["deformationField"] == "shell_displacement_phasor"
        assert manifest["deformation"]["phase_deg"] == 180
        assert manifest["source"]["field_hash"] == result["series"][2]["source"]["field_hash"]


def test_polygon_shell_membrane(tmp_path):
    young, thickness, force = 70e9, .0012, 1000.
    project = tmp_path/"polygon-shell"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="stationary")
        a.insert("polygon", ptype="solid", xs="0[mm] 120[mm] 120[mm] 78[mm] 78[mm] 0[mm]",
                 ys="0[mm] 0[mm] 30[mm] 30[mm] 80[mm] 80[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="1.2[mm]")
        clamp, = [edge["number"] for edge in a.shape["entities"]["boundary"]
                  if max(abs(edge["bounds"][0]), abs(edge["bounds"][3])) < 1e-10]
        loaded = [edge["number"] for edge in a.shape["entities"]["boundary"]
                  if abs(edge["bounds"][0]-edge["bounds"][3]) < 1e-10 and edge["number"] != clamp]
        assert len(loaded) == 2
        a.assign("shell.clamped", [clamp])
        a.assign("shell.edge_load", loaded, qx="1000[N/m]", qy="0", qz="0")
        a.size("7[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["formulations"]["shell"]["element"] == "triangle3"
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["result"]["asset"]["family"] == "triangle"
        assert mesh["result"]["asset"]["order"] == 1
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            xyz = sol.topo.nodes*sol.scale
            np.testing.assert_allclose(sol.arrays(0)["u"][:, 0], force*xyz[:, 0]/(young*thickness), rtol=0, atol=1e-11)
            np.testing.assert_allclose(sol.arrays(0)["u"][:, 1:], 0., rtol=0, atol=1e-11)
            for name, expected in (("shell_membrane_force", force), ("shell_bending_moment", 0.),
                                   ("shell_top", force/thickness), ("shell_bottom", force/thickness)):
                record, value = field_record(sol, name, job["intent"]["component"], with_array=True)
                assert record == next(row for row in result["fields"] if row["name"] == name)
                np.testing.assert_allclose(value[:, 0], expected, rtol=1e-8, atol=1e-7)
                np.testing.assert_allclose(value[:, 1:], 0., rtol=0, atol=1e-7)
        measure = a.call("evaluate-analysis", spec=dict(kind="integral", level="domain", entities=[],
            revolved=False, source=dict(run=job["run"], artifact=source["artifact"], revision=source["revision"],
                                       mesh=record["mesh"], field=record["name"], name="xx",
                                       checksum=record["hash"], derived=True)))
        assert abs(measure["measure"]-.0075) < 1e-12
        packet = render_data(service, Scene(**address, op="scene", revision=job["revision"],
                             evaluation=dict(field=record["name"], checksum=record["hash"], name="xx", derived=True),
                             deformation=dict(scale="auto", phase_deg=0, outline=True)))
        size, = struct.unpack_from("<I", packet)
        manifest = json.loads(packet[4:4+size])
        assert manifest["flatShell"] and manifest["nativeShellEdges"] and manifest["elementFamily"] == "tri3"
        assert manifest["referenceLines"] > 0 and manifest["source"]["evaluation"]["checksum"] == record["hash"]
        print("Polygon shell membrane", job["run"], result["mesh"], measure["mean"], flush=True)


def test_shell_membrane_around_a_circular_cutout(tmp_path):
    length, width, radius = .160, .080, .005
    thickness, edge_force = .0012, 1200.
    project = tmp_path/"shell-cutout"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="stationary")
        blank = a.insert("rectangle", w="160[mm]", h="80[mm]", base="center")
        drill = a.insert("circle", r="5[mm]")
        a.insert("difference", input=[blank], tools=[drill])
        a.prepare()
        edges = a.shape["entities"]["boundary"]
        assert len(edges) == 8 and len(a.shape["entities"]["domain"]) == 1
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="1.2[mm]")
        for side in (-1, 1):
            x = side*length/2
            end, = [edge["number"] for edge in edges
                    if max(abs(edge["bounds"][i]-x) for i in (0, 3)) < 1e-9]
            if side < 0:
                a.assign("shell.clamped", [end])
            else:
                a.assign("shell.edge_load", [end], qx="1200[N/m]", qy="0", qz="0")
        runs = []
        for size, curvature in (("2.5[mm]", ".25"), ("1[mm]", ".08")):
            a.assign("mesh.size", hmax=size, hmin=size+"/2", hcurve=curvature)
            view = a.science()
            assert not view["diagnostics"], view["diagnostics"]
            assert view["formulations"]["shell"]["element"] == "triangle3"
            mesh = run_job(a, "generate-mesh", component=view["component"])
            assert mesh["result"]["asset"]["family"] == "triangle"
            runs.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))

    peaks, areas = [], []
    with Service(project) as service:
        a = Author(service)
        for job in runs:
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                xyz = sol.topo.nodes*sol.scale
                radial = np.linalg.norm(xyz[:, :2], axis=1)
                rim = np.isclose(radial, radius, rtol=0, atol=1e-10)
                assert np.all(radial >= radius-1e-10) and rim.sum() >= 16
                record, top = field_record(sol, "shell_top", job["intent"]["component"], with_array=True)
                _, bottom = field_record(sol, "shell_bottom", job["intent"]["component"], with_array=True)
                np.testing.assert_allclose(top, bottom, rtol=0, atol=.01)
                maximum = np.flatnonzero(rim)[np.argmax(top[rim, 0])]
                assert abs(xyz[maximum, 0]) < radius*.3
                peaks.append(top[maximum, 0]/(edge_force/thickness))
            integral = a.call("evaluate-analysis", spec=dict(kind="integral", level="domain", entities=[],
                              revolved=False, source=dict(run=job["run"], artifact=source["artifact"],
                                  revision=source["revision"], mesh=record["mesh"], field=record["name"], name="xx",
                                  checksum=record["hash"], derived=True)))
            full_area = length*width - np.pi*radius**2
            areas.append(integral["measure"]-full_area)
            print("Shell cutout", job["run"], peaks[-1], "area error", areas[-1], flush=True)
        profile = a.call("evaluate-analysis", spec=dict(kind="profile", start_m=[0., -.025, 0.],
                         end_m=[0., .025, 0.], count=101, source=dict(run=job["run"], artifact=source["artifact"],
                             revision=source["revision"], mesh=record["mesh"], field=record["name"], name="xx",
                             checksum=record["hash"], derived=True)))["primary"]
        assert "line_statistics" not in profile
        for sample in profile["samples"]:
            y = abs(sample["xyz_m"][1])
            if y < radius-1e-10:
                assert sample["value"] is None
            elif y > radius+1e-10:
                assert sample["value"] > 0
    # Kirsch's infinite-width result is three times the remote stress. The finite strip and
    # clamped end perturb that value, so qualify the local concentration together with refinement.
    assert abs(peaks[1]-3.) < .15
    assert abs(peaks[1]-3.) < abs(peaks[0]-3.)
    assert abs(areas[1]) < abs(areas[0]) < .02*np.pi*radius**2


def test_simply_supported_shell_bending_and_first_mode(tmp_path):
    length, h, young, nu, rho, pressure = .12, .0012, 70e9, .3, 2700., 100.
    rigidity = young*h**3/(12*(1-nu**2))
    shear = 5/6 * young/(2*(1+nu))*h
    project = tmp_path/"simply-supported-shell"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="stationary")
        a.insert("rectangle", w="120[mm]", h="120[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="1.2[mm]")
        load = a.assign("shell.pressure", [1], p="100[Pa]")
        restrained = []
        sliding = []
        for edge in a.shape["entities"]["boundary"]:
            if any(abs(edge["bounds"][axis])+abs(edge["bounds"][axis+3]) < 1e-10 for axis in (0, 1)):
                restrained.append(edge["number"])
            else:
                sliding.append(edge["number"])
        assert len(restrained) == len(sliding) == 2
        a.edit("assign", build=a.shape["build"], kind="shell.simple", variant="slip", numbers=sliding, fields={})
        assert any(row["code"] == "shell-restraint-required" for row in a.science()["issue_refs"].values())
        a.edit("assign", build=a.shape["build"], kind="shell.simple", variant="normal", numbers=restrained, fields={})
        a.size("3[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        static = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        a.edit("change-study", study=view["study"], kind="eigen")
        a.edit("remove-input", node=load)
        a.edit("configure-eigen", study=view["study"], modes=1, analysis="modal", shift="0[Hz]")
        assert a.science()["mesh"] == mesh["run"]
        modes = run_job(a, "compute", study=view["study"], mesh=mesh["run"])

    odd = np.arange(1, 60, 2)
    indices_x, indices_y = np.meshgrid(odd, odd, indexing="ij")
    x_modes, y_modes = indices_x.ravel(), indices_y.ravel()
    wave_squared = (np.pi/length)**2*(x_modes**2+y_modes**2)
    loaded = 16*pressure/(np.pi**2*x_modes*y_modes)
    amplitudes = loaded*(1/(rigidity*wave_squared**2) + 1/(shear*wave_squared))
    with Service(project) as service:
        for job in (static, modes):
            result = Author(service).call("run", run=job["run"])["result"]
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                x, y, _ = (sol.topo.nodes*sol.scale).T
                displacement = sol.arrays(0)["u"]
                director = sol.arrays(0)["dnu"]
                x_edges = np.isclose(x, 0., atol=1e-12) | np.isclose(x, length, atol=1e-12)
                y_edges = np.isclose(y, 0., atol=1e-12) | np.isclose(y, length, atol=1e-12)
                np.testing.assert_allclose(displacement[x_edges | y_edges, 2], 0., atol=1e-10)
                np.testing.assert_allclose(director[x_edges, 1], 0., atol=1e-10)
                np.testing.assert_allclose(director[y_edges, 0], 0., atol=1e-10)
                centre = np.argmin((x-length/2)**2+(y-length/2)**2)
                if job is static:
                    reference = (np.sin(np.pi*x[:, None]/length*x_modes) *
                                 np.sin(np.pi*y[:, None]/length*y_modes)) @ amplitudes
                    error = np.max(np.abs(displacement[:, 2]-reference))
                    assert error < .012*np.max(reference)
                    assert np.max(np.abs(director[x_edges, 0])) > 1e-5
                    print("Simply supported shell", job["run"], displacement[centre, 2], reference[centre],
                          "max deflection error", error, flush=True)
                else:
                    frequency = result["series"][0]["source"]["quantity"]["frequency_Hz"]
                    thin_plate = np.pi/length**2*np.sqrt(rigidity/(rho*h))
                    assert abs(frequency/thin_plate-1.) < .01
                    shape = np.sin(np.pi*x/length)*np.sin(np.pi*y/length)
                    np.testing.assert_allclose(displacement[:, 2]/displacement[centre, 2], shape, rtol=0, atol=.004)
                    print("Simply supported shell first mode", job["run"], frequency, thin_plate, flush=True)


def test_simply_supported_shell_linear_buckling(tmp_path):
    width, thickness, young, poisson, load = .12, .0012, 70e9, .3, 1000.
    project = tmp_path/"shell-buckling"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="eigen")
        a.insert("rectangle", w="120[mm]", h="120[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="1.2[mm]")
        edges = a.shape["entities"]["boundary"]
        fixed = [edge["number"] for edge in edges if any(
            max(abs(edge["bounds"][axis]), abs(edge["bounds"][axis+3])) < 1e-9 for axis in (0, 1))]
        a.edit("assign", build=a.shape["build"], kind="shell.simple", variant="normal", numbers=fixed, fields={})
        a.edit("assign", build=a.shape["build"], kind="shell.simple", variant="slip",
               numbers=sorted({edge["number"] for edge in edges}-set(fixed)), fields={})
        right, = (edge["number"] for edge in edges if max(abs(edge["bounds"][axis]-width) for axis in (0, 3)) < 1e-9)
        study = a.science()["study"]
        a.edit("configure-eigen", study=study, analysis="buckling", modes=4, shift="0[Hz]")
        assert any(row["code"] == "shell-buckling-load" for row in a.science()["issue_refs"].values())
        force = a.assign("shell.edge_load", [right], qx=f"{-load}[N/m]", qy="0[N/m]", qz="1[N/m]")
        assert any(row["code"] == "shell-buckling-plane" for row in a.science()["issue_refs"].values())
        a.size("3[mm]")
        a.assign("shell.edge_load", [right], node=force, qx=f"{-load}[N/m]", qy="0[N/m]", qz="0[N/m]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        compression = run_job(a, "compute", study=study, mesh=mesh)
        a.assign("shell.edge_load", [right], node=force, qx=f"{load}[N/m]", qy="0[N/m]", qz="0[N/m]")
        tension = run_job(a, "compute", study=study, mesh=mesh)

    rigidity = young*thickness**3/(12*(1-poisson**2))
    shapes = [(1, 1), (2, 1), (3, 1), (2, 2)]
    expected = np.array([np.pi**2*rigidity*(m*m+n*n)**2/(width**2*load*m*m) for m, n in shapes])
    with Service(project) as service:
        for sense, job in ((1, compression), (-1, tension)):
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            archive = service.artifact(address)
            frames = job["result"]["series"]
            np.testing.assert_allclose([row["source"]["quantity"]["load_factor"] for row in frames], sense*expected, rtol=.012)
            with solution_archive(archive, source) as sol:
                np.testing.assert_allclose(sol.meta["native_eigen"], -np.array(sol.meta["eigen"]), rtol=0, atol=0)
                x, y, _ = (sol.topo.nodes*sol.scale).T
                for i, (m, n) in enumerate(shapes):
                    fields = sol.arrays(i)
                    exact = np.sin(m*np.pi*x/width)*np.sin(n*np.pi*y/width)
                    actual = fields["u"][:, 2]
                    correlation = actual@exact/(np.linalg.norm(actual)*np.linalg.norm(exact))
                    assert abs(correlation) > .9999
                    np.testing.assert_allclose(fields["dnu"], np.cross(fields["theta"], [0., 0., 1.]))
                    assert frames[i]["source"]["quantity"].get("frequency_Hz") is None
            packet = render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=0,
                                 deformation=dict(scale="auto", phase_deg=0, outline=True)))
            size, = struct.unpack_from("<I", packet)
            manifest = json.loads(packet[4:4+size])
            assert manifest["deformationField"] == "shell_mode"
            assert manifest["source"]["field_hash"] == frames[0]["source"]["field_hash"]


def test_quarter_cylinder_axial_buckling(tmp_path):
    radius, length, thickness, young, poisson, load = .25, .6, .0025, 70e9, .3, 100_000.
    classical = young*thickness**2/(radius*np.sqrt(3*(1-poisson**2)))/load
    project = tmp_path/"cylindrical-shell-buckling"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="eigen")
        a.insert("shellCylinder", r="250[mm]", h="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="2.5[mm]")
        edges = a.shape["entities"]["boundary"]

        def edge_at(axis, coordinate):
            number, = (edge["number"] for edge in edges if
                       max(abs(edge["bounds"][i]-coordinate) for i in (axis, axis+3)) < 1e-7)
            return number

        for i, axis in enumerate("xy"):
            a.edit("assign", build=a.shape["build"], kind="shell.symmetry", variant=axis,
                   numbers=[edge_at(i, 0.)], fields={})
        study = a.science()["study"]
        a.edit("configure-eigen", study=study, analysis="buckling", modes=4, shift="0[Hz]")
        assert any(row["code"] == "shell-cylinder-diaphragms" for row in a.science()["issue_refs"].values())
        zmax = max(edge["bounds"][5] for edge in edges)
        fixed, free = edge_at(2, 0.), edge_at(2, zmax)
        for end, variant in ((fixed, "fixed"), (free, "free")):
            a.edit("assign", build=a.shape["build"], kind="shell.diaphragm", numbers=[end],
                   variant=variant, fields={})
        force = a.assign("shell.edge_load", [fixed], qx="0", qy="0", qz="-100000[N/m]")
        assert any(row["code"] == "shell-cylinder-load-end" for row in a.science()["issue_refs"].values())
        a.assign("shell.edge_load", [free], node=force, qx="0", qy="0", qz="-100000[N/m]")
        jobs = []
        for size in ("15[mm]", "10[mm]"):
            a.size(size)
            view = a.science()
            assert not view["diagnostics"], view["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=view["component"])
            assert mesh["result"]["asset"]["family"] == "quadrilateral"
            jobs.append(run_job(a, "compute", study=study, mesh=mesh["run"]))
        a.assign("shell.edge_load", [free], node=force, qx="0", qy="0", qz="100000[N/m]")
        jobs.append(run_job(a, "compute", study=study, mesh=mesh["run"]))

    spectra = []
    with Service(project) as service:
        for job in jobs:
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            series = job["result"]["series"]
            factors = np.array([entry["source"]["quantity"]["load_factor"] for entry in series])
            spectra.append(factors)
            assert all("frequency_Hz" not in entry["source"]["quantity"] for entry in series)
            with solution_archive(service.artifact(address), source) as sol:
                assert sol.meta["facet_shell_surface"] == "geom.shellCylinder"
                np.testing.assert_array_equal(factors, -np.array(sol.meta["native_eigen"]))
                coords = sol.topo.nodes*sol.scale
                x, y, z = coords.T
                r = np.hypot(x, y)
                np.testing.assert_allclose(r, radius, atol=1e-10)
                normals = np.column_stack((x/r, y/r, np.zeros(len(r))))
                at_ends = np.isclose(z, 0.) | np.isclose(z, length)
                for frame in range(len(factors)):
                    raw = sol.arrays(frame)
                    record, radial = field_record(sol, "shell_radial_mode", job["intent"]["component"],
                                                  frame, with_array=True)
                    np.testing.assert_allclose(radial, np.sum(raw["u"]*normals, axis=1), atol=1e-12)
                    np.testing.assert_allclose(raw["dnu"], np.cross(raw["theta"], normals), atol=1e-12)
                    assert record["axes"] == {"mode": frame+1, "load_factor": factors[frame]}
                    assert np.max(abs(radial[at_ends])) < 1e-10*np.max(abs(radial))
                    assert np.min(radial) < 0 < np.max(radial)
            packet = render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=0,
                                 deformation=dict(scale="auto", phase_deg=0, outline=True)))
            size, = struct.unpack_from("<I", packet)
            manifest = json.loads(packet[4:4+size])
            assert manifest["deformationField"] == "shell_mode"
            assert manifest["source"]["field_hash"] == series[0]["source"]["field_hash"]

    coarse, refined, reversed_load = spectra
    assert 0 < coarse[0] and 0 < refined[0]
    assert max(abs(coarse[0]/classical-1), abs(refined[0]/classical-1)) < .02
    np.testing.assert_allclose(refined, coarse, rtol=.03)
    np.testing.assert_allclose(reversed_load, -refined, rtol=1e-7)


def test_transient_rectangular_shell_ramp(tmp_path):
    length, young, thickness, density, pressure, ramp = .6, 70e9, .005, 2700., 100., .04
    project = tmp_path/"shell-pressure-ramp"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="time")
        a.insert("rectangle", w="600[mm]", h="240[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="5[mm]")
        a.edit("define", kind="func.interp", name="pressureRamp", argument="time", argument_unit="s",
               output_unit="Pa", table=[dict(x="0[s]", y="0[Pa]"), dict(x="40[ms]", y="100[Pa]"),
                                        dict(x="80[ms]", y="100[Pa]")])
        a.assign("shell.pressure", [1], p="pressureRamp(t)")
        left, = (edge["number"] for edge in a.shape["entities"]["boundary"]
                 if max(abs(edge["bounds"][0]), abs(edge["bounds"][3])) < 1e-8)
        a.assign("shell.clamped", [left])
        a.size("15[mm]")
        view = a.science()
        a.edit("change-study", study=view["study"], kind="stationary")
        assert any(row["code"] == "shell-pressure-time-study" for row in a.science()["issue_refs"].values())
        a.edit("change-study", study=view["study"], kind="time")
        a.edit("configure-dynamics", study=view["study"], interval="10[ms]", outputs=9, substeps=10)
        assert any(row["code"] == "shell-pressure-time-coverage" for row in a.science()["issue_refs"].values())
        a.edit("configure-dynamics", study=view["study"], interval="10[ms]", outputs=8, substeps=10)
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        residual = result["criteria"]["relative_linear_residual"]
        assert len(residual["values"]) == 80 and max(residual["values"]) < residual["tolerance"] <= 1e-7
        schedule, = result["load_schedules"]
        assert schedule["field"] == "Normal pressure" and schedule["unit"] == "Pa"
        assert schedule["samples"] == [[0., 0.], [.04, 100.], [.08, 100.]]
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(address)
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            # Orthogonal cantilever eigenfunctions for the distributed load.
            abscissas, weights = np.polynomial.legendre.leggauss(48)
            abscissas, weights = (abscissas+1)/2, weights/2
            def eigenfunction(beta, fraction):
                scale = np.sinh(beta)+np.sin(beta)
                sigma = (np.cosh(beta)+np.cos(beta))/scale
                delta = (-np.exp(-beta)+np.sin(beta)-np.cos(beta))/scale
                z = beta*fraction
                return (delta*np.exp(z)+(1+sigma)*np.exp(-z))/2-np.cos(z)+sigma*np.sin(z)

            def tip_slope(beta):
                scale = np.sinh(beta)+np.sin(beta)
                sigma = (np.cosh(beta)+np.cos(beta))/scale
                delta = (-np.exp(-beta)+np.sin(beta)-np.cos(beta))/scale
                return beta/length*((delta*np.exp(beta)-(1+sigma)*np.exp(-beta))/2
                                    +np.sin(beta)+sigma*np.cos(beta))

            modes = []
            for mode in range(16):
                beta = (mode+.5)*np.pi
                for _ in range(10):
                    beta -= (np.cos(beta)+1/np.cosh(beta))/(-np.sin(beta)-np.sinh(beta)/np.cosh(beta)**2)
                omega = (beta/length)**2*np.sqrt(young*thickness**2/(12*density))
                basis = eigenfunction(beta, abscissas)
                acceleration = pressure/(density*thickness)*(weights @ basis)/(weights @ (basis**2))
                modes.append((omega, acceleration*eigenfunction(beta, x/length), acceleration*tip_slope(beta)))
            assert len(result["series"]) == 8
            errors = []
            for i, frame in enumerate(result["series"]):
                t = (i+1)*.01
                assert abs(frame["source"]["quantity"]["time_s"]-t) < 1e-15
                record, displacement = field_record(sol, "shell_normal_displacement", job["intent"]["component"],
                                                    i, with_array=True)
                assert record == frame["fields"][1]
                delay = max(t-ramp, 0.)
                factors = [(t-delay-(np.sin(omega*t)-np.sin(omega*delay))/omega)/(ramp*omega**2)
                           for omega, _, _ in modes]
                expected = sum(factor*acceleration for factor, (_, acceleration, _) in zip(factors, modes, strict=True))
                slope = sum(factor*tip for factor, (_, _, tip) in zip(factors, modes, strict=True))
                region, = frame["shell_sections"]
                check_shell_section(region, thickness, .6*.24, 0., young*thickness**3/12*slope/length,
                                    moment_atol=.005)
                errors.append(float(np.max(np.abs(displacement-expected))))
                assert not displacement[x == 0].any()
                print("Transient shell", job["run"], t, displacement[np.argmax(x)], errors[-1], flush=True)
            assert max(errors) < 6e-6
        packet = render_data(service, Scene(**address, op="scene", revision=job["revision"], frame=3,
                             deformation=dict(scale="auto", phase_deg=0, outline=True)))
        size, = struct.unpack_from("<I", packet)
        manifest = json.loads(packet[4:4+size])
        assert manifest["flatShell"] and manifest["deformationField"] == "shell_displacement"
        assert manifest["source"]["field_hash"] == result["series"][3]["source"]["field_hash"]


def test_quarter_cylinder_breathing(tmp_path):
    radius, thickness, young, density, pressure = .25, .0025, 70e9, 2700., 30e3
    angular = np.sqrt(young/density)/radius
    compliance = radius**2/(young*thickness)
    project = tmp_path/"cylindrical-shell-dynamics"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study="eigen")
        a.insert("shellCylinder", r="250[mm]", h="600[mm]")
        a.prepare()
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700[kg/m^3]")
        a.assign("shell.section", h="2.5[mm]")
        for i, axis in enumerate("xyz"):
            number, = [edge["number"] for edge in a.shape["entities"]["boundary"]
                       if max(abs(edge["bounds"][i]), abs(edge["bounds"][i+3])) < 1e-8]
            a.edit("assign", build=a.shape["build"], kind="shell.symmetry", variant=axis, numbers=[number], fields={})
        a.size("15[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-eigen", study=study, modes=8, analysis="modal", shift="3240[Hz]")
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert not a.science()["diagnostics"]
        modal = run_job(a, "compute", study=study, mesh=mesh["run"])
        a.edit("change-study", study=study, kind="freq")
        load = a.assign("shell.pressure", [1], p="30[kPa]")
        a.edit("configure-frequency", study=study, frequencies=["1000[Hz]", "2000[Hz]", "4000[Hz]"])
        assert not a.science()["diagnostics"] and a.science()["mesh"] == mesh["run"]
        harmonic = run_job(a, "compute", study=study, mesh=mesh["run"])
        a.edit("change-study", study=study, kind="time")
        a.edit("configure-dynamics", study=study, interval="25[us]", outputs=8, substeps=10)
        a.edit("define", kind="func.interp", name="breathingRamp", argument="time", argument_unit="s",
               output_unit="Pa", table=[dict(x="0[s]", y="0[Pa]"), dict(x="100[us]", y="30[kPa]"),
                                        dict(x="200[us]", y="30[kPa]")])
        a.assign("shell.pressure", [1], node=load, p="breathingRamp(t)")
        assert not a.science()["diagnostics"] and a.science()["mesh"] == mesh["run"]
        transient = run_job(a, "compute", study=study, mesh=mesh["run"])

    check_quarter_cylinder_dynamics(project, (modal, harmonic, transient), mesh["result"]["artifact"],
                                    radius, angular, pressure, compliance)


def check_quarter_cylinder_dynamics(project, jobs, mesh_hash, radius, angular, pressure, compliance):
    with Service(project) as service:
        a = Author(service)
        for job in jobs:
            result = a.call("run", run=job["run"])["result"]
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            blob = service.artifact(address)
            assert source["mesh_hash"] == mesh_hash
            study_kind = source["quantity"]["study"]
            if study_kind != "eigen":
                assert result["convergence"] == "converged"
                residuals = result["criteria"]["relative_linear_residual"]["values"]
                assert len(residuals) == (3 if study_kind == "freq" else 80)
            breathing = []
            with solution_archive(blob, source) as sol:
                normal = sol.topo.nodes[:, :2]*sol.scale/radius
                for index, frame in enumerate(result["series"]):
                    if study_kind == "eigen":
                        values = sol.arrays(index)["u"]
                        radial = np.sum(normal*values[:, :2], axis=1)
                        participation = abs(radial.mean())/np.sqrt(np.mean(np.sum(values**2, axis=1)))
                        if participation > .99:
                            breathing.append(index)
                            frequency = frame["source"]["quantity"]["frequency_Hz"]
                            np.testing.assert_allclose(frequency, angular/(2*np.pi), rtol=.001)
                            np.testing.assert_allclose(radial/radial.mean(), 1, atol=.002)
                            print("Breathing mode", job["run"], index+1, frequency, flush=True)
                    elif study_kind == "freq":
                        values = sol.arrays(index)["u"]
                        radial = np.sum(normal*values[:, :2], axis=1)
                        frequency = frame["source"]["quantity"]["frequency_Hz"]
                        expected = pressure*compliance/(1-((2*np.pi*frequency)/angular)**2)
                        np.testing.assert_allclose(radial, expected, rtol=.003)
                        assert not sol.arrays(index)["u im"].any()
                        print("Harmonic breathing", job["run"], frequency, radial.mean(), flush=True)
                    else:
                        record, radial = field_record(sol, "shell_radial_displacement", job["intent"]["component"],
                                                      index, with_array=True)
                        assert record == frame["fields"][1]
                        t = frame["source"]["quantity"]["time_s"]
                        ramp = .0001
                        delay = max(t-ramp, 0.)
                        expected = pressure*compliance*((t-delay)-(np.sin(angular*t)-np.sin(angular*delay))/angular)/ramp
                        np.testing.assert_allclose(radial, expected, atol=8e-8, rtol=0)
                        print("Transient breathing", job["run"], t, radial.mean(), flush=True)
            if study_kind == "eigen":
                index, = breathing
            else:
                index = 0
            packet = render_data(service, Scene(**address, op="scene", revision=source["revision"], frame=index,
                                 deformation=dict(scale="auto", phase_deg=180 if study_kind == "freq" else 0, outline=True)))
            size, = struct.unpack_from("<I", packet)
            manifest = json.loads(packet[4:4+size])
            assert manifest["curvedShell"] and manifest["nativeShellEdges"] and manifest["referenceLines"] > 0
            assert manifest["source"]["quantity"]["study"] == study_kind
            assert manifest["source"]["field_hash"] == result["series"][index]["source"]["field_hash"]


def prepare_segmented_shell(a, study):
    a.edit("guided-model", dimension="2Dsurf", interfaces=["shell"], study=study)
    first = a.insert("rectangle", w="20[mm]", h="10[mm]")
    second = a.insert("rectangle", x="20[mm]", w="40[mm]", h="10[mm]")
    a.insert("union", input=[first, second], interior=True)
    a.prepare()
    domains = [row["number"] for row in sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])]
    left, right = ([row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(
        [row["bounds"][0], row["bounds"][3]], coordinate, rtol=0, atol=1e-8)] for coordinate in (0., .06))
    shared, = [row["number"] for row in a.shape["entities"]["boundary"] if len(row["up"]) == 2]
    assert len(domains) == 2 and len(left) == len(right) == 1
    a.assign("material", domains, E="70[GPa]", nu="0", rho="2700[kg/m^3]")
    a.assign("shell.section", h="1[mm]")
    a.assign("shell.local_section", [domains[1]], h="2[mm]")
    a.assign("shell.clamped", left)
    a.size("1[mm]")
    return domains, right, shared


def test_segmented_shell_with_distinct_thickness(tmp_path):
    with Service.blank(tmp_path/"segmented-shell") as service:
        a = Author(service)
        domains, right, shared = prepare_segmented_shell(a, "stationary")
        with pytest.raises(Error, match="exterior-required"):
            a.assign("shell.edge_load", [shared], qx="1000[N/m]", qy="0", qz="0")
        load = a.assign("shell.edge_load", right, qx="1000[N/m]", qy="0", qz="0")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert [row["domain"] for row in result["shell_sections"]] == domains
        for row, thickness, area in zip(result["shell_sections"], (.001, .002), (.0002, .0004), strict=True):
            assert row["thickness_m"] == thickness
            assert row["area_m2"] == pytest.approx(area)
            resultants = row["resultants"]
            np.testing.assert_allclose(resultants["shell_membrane_force"], [1000., 0., 0.], atol=1e-8, rtol=0)
            np.testing.assert_allclose(resultants["shell_bending_moment"], 0., atol=1e-9, rtol=0)
            for face in ("shell_top", "shell_bottom"):
                np.testing.assert_allclose(resultants[face], [1000./thickness, 0., 0.], atol=1e-5, rtol=0)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            displacement = sol.arrays(0)["u"]
            expected = (1000/70e9)*(np.minimum(x, .02)/.001+np.maximum(x-.02, 0.)/.002)
            np.testing.assert_allclose(displacement[:, 0], expected, atol=2e-10, rtol=0)
            np.testing.assert_allclose(displacement[:, 1:], 0., atol=1e-10, rtol=0)
            interface = sol._node_mask("domain", domains[:1]) & sol._node_mask("domain", domains[1:])
            assert interface.sum() > 2
            np.testing.assert_allclose(x[interface], .02, atol=1e-9, rtol=0)
            print("Segmented shell", job["run"], displacement[x.argmax(), 0],
                  float(max(abs(displacement[:, 0]-expected))), flush=True)

        a.assign("shell.edge_load", right, node=load, qx="0", qy="0", qz="10[N/m]")
        bending = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        assert bending["result"]["convergence"] == "converged"
        for row, thickness, expected in zip(bending["result"]["shell_sections"], (.001, .002), (.5, .2), strict=True):
            regional = row["resultants"]
            np.testing.assert_allclose(regional["shell_membrane_force"], 0., atol=1e-8, rtol=0)
            np.testing.assert_allclose(regional["shell_bending_moment"][0], expected, rtol=.01)
            stress = 6*expected/thickness**2
            np.testing.assert_allclose(regional["shell_top"][0], -stress, rtol=.01)
            np.testing.assert_allclose(regional["shell_bottom"][0], stress, rtol=.01)
        print("Regional shell bending", bending["run"], flush=True)

        a.edit("remove-input", node=load)
        a.edit("change-study", study=view["study"], kind="eigen")
        # Match the displacement and the axial force at the interface. With A2/A1=2
        # and lengths l and 2l, the first axial root solves cot(k*l) = 2*tan(2*k*l).
        k = np.arctan(1/np.sqrt(5))/.02
        expected_frequency = k*np.sqrt(70e9/2700)/(2*np.pi)
        a.edit("configure-eigen", study=view["study"], modes=1, analysis="modal",
               shift=f"{expected_frequency*.999:.12g}[Hz]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mode = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        mode_result = mode["result"]
        assert mode_result["convergence"] == "converged"
        assert [row["thickness_m"] for row in mode_result["shell_sections"]] == [.001, .002]
        mode_frame, = mode_result["series"]
        frequency = mode_frame["source"]["quantity"]["frequency_Hz"]
        np.testing.assert_allclose(frequency, expected_frequency, rtol=5e-5)
        source = mode_result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=mode["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            field, displacement = field_record(sol, "shell_mode", mode["intent"]["component"], 0, with_array=True)
            _, directors = field_record(sol, "shell_director_mode", mode["intent"]["component"], 0, with_array=True)
            assert field == mode_frame["fields"][0]
            tip = displacement[x.argmax(), 0]
            expected_shape = np.where(x <= .02, np.sin(k*x)*np.cos(k*.04)/np.sin(k*.02), np.cos(k*(.06-x)))
            np.testing.assert_allclose(displacement[:, 0]/tip, expected_shape, atol=1e-4, rtol=0)
            np.testing.assert_allclose(displacement[:, 1:]/tip, 0., atol=1e-4, rtol=0)
            np.testing.assert_allclose(directors/tip, 0., atol=1e-6, rtol=0)
        print("Segmented shell axial mode", mode["run"], frequency, expected_frequency, flush=True)


def test_forced_dynamic_response_of_segmented_shell(tmp_path):
    young, density = 70e9, 2700.
    length, join = .06, .02
    first_thickness, second_thickness = .001, .002
    speed = np.sqrt(young/density)
    force, ramp = 1000., 10e-6
    project = tmp_path/"forced-segmented-shell"
    with Service.blank(project) as service:
        a = Author(service)
        _, right, _ = prepare_segmented_shell(a, "freq")
        load = a.assign("shell.edge_load", right, qx="1000[N/m]", qy="0", qz="0")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=["4000[Hz]", "21000[Hz]"])
        mesh = run_job(a, "generate-mesh", component=view["component"])
        harmonic = run_job(a, "compute", study=view["study"], mesh=mesh["run"])

        a.edit("change-study", study=view["study"], kind="time")
        a.edit("define", kind="func.interp", name="edgeRamp", argument="time", argument_unit="s",
               output_unit="N/m", table=[dict(x="0[us]", y="0[N/m]"), dict(x="10[us]", y="1000[N/m]")])
        a.assign("shell.edge_load", right, node=load, qx="edgeRamp(t)", qy="0", qz="0")
        a.edit("configure-dynamics", study=view["study"], interval="2[us]", outputs=6, substeps=20)
        assert any(issue["code"] == "shell-edge-load-time-coverage" for issue in a.science()["issue_refs"].values())
        a.edit("configure-dynamics", study=view["study"], interval="2[us]", outputs=5, substeps=20)
        transient = run_job(a, "compute", study=view["study"], mesh=mesh["run"])

    with Service(project) as service:
        a = Author(service)
        for name, job in (("shell_displacement_phasor", harmonic), ("shell_displacement", transient)):
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            assert [row["thickness_m"] for row in result["shell_sections"]] == [first_thickness, second_thickness]
            source = result["source"]
            assert source["mesh_hash"] == mesh["result"]["artifact"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            with solution_archive(blob, source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale
                tips, errors = [], []
                for i, frame in enumerate(result["series"]):
                    record, displacement = field_record(sol, name, job["intent"]["component"], i, with_array=True)
                    assert record == frame["fields"][0]
                    quantity = frame["source"]["quantity"]
                    if job is harmonic:
                        k = 2*np.pi*quantity["frequency_Hz"]/speed
                        # Continuity of displacement and axial force, with the loaded-end force prescribed.
                        p, q = k*join, k*(length-join)
                        end = -force/(young*second_thickness*k)
                        left, rightward = np.linalg.solve(
                            [[np.sin(p), -np.cos(q)], [first_thickness*np.cos(p), -second_thickness*np.sin(q)]],
                            [end*np.sin(q), -second_thickness*end*np.cos(q)])
                        expected = np.where(x <= join, left*np.sin(k*x),
                                            rightward*np.cos(k*(length-x))+end*np.sin(k*(length-x)))
                        edge_values = [0., left*np.sin(p), rightward]
                        atol = 3e-10
                    else:
                        time = quantity["time_s"]
                        # Before any return from the clamp or tip, continuity gives reflection 1/3 and transmission 4/3.
                        incoming = np.maximum(time-(length-x)/speed, 0.)**2
                        reflected = np.maximum(time-(length+x-2*join)/speed, 0.)**2
                        wave = np.where(x <= join, 4*incoming/3, incoming+reflected/3)
                        expected = force*wave/(2*ramp*density*second_thickness*speed)
                        wave_scale = force/(2*ramp*density*second_thickness*speed)
                        edge_values = [0., wave_scale*4/3*max(time-(length-join)/speed, 0.)**2,
                                       wave_scale*(time**2+max(time-2*(length-join)/speed, 0.)**2/3)]
                        atol = 6e-11
                    np.testing.assert_allclose(displacement[:, 0], expected, atol=atol, rtol=0)
                    np.testing.assert_allclose(displacement[:, 1:], 0., atol=atol, rtol=0)
                    widths = (join, length-join)
                    for region, thickness, width, delta in zip(frame["shell_sections"],
                            (first_thickness, second_thickness), widths, np.diff(edge_values), strict=True):
                        membrane = young*thickness*delta/width
                        check_shell_section(region, thickness, width*.01, membrane, 0., harmonic=job is harmonic)
                    tips.append(float(displacement[x.argmax(), 0]))
                    errors.append(float(max(abs(displacement[:, 0]-expected))))
                if job is harmonic:
                    assert tips[0] > 0. > tips[1]
                else:
                    schedule, = result["load_schedules"]
                    assert schedule["field"] == "X edge force per length" and schedule["unit"] == "N/m"
                    np.testing.assert_allclose(schedule["samples"], [[0., 0.], [ramp, force]])
                print("Forced segmented shell", job["run"], name, tips, max(errors), flush=True)
