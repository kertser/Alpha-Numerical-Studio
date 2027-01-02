"""Solve the editable engineering lessons and check their native Elmer fields."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from tools.tutorial_models import TUTORIALS, author


def field(project, name, frame=1):
    from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
    from vtkmodules.util.numpy_support import vtk_to_numpy

    source, = project.glob(f"*/std1/sol_0_0/results/case_t{frame:04d}.vtu")
    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(source))
    reader.Update()
    grid = reader.GetOutput()
    xyz = vtk_to_numpy(grid.GetPoints().GetData())
    values = vtk_to_numpy(grid.GetPointData().GetArray(name))
    assert np.isfinite(values).all()
    return grid, xyz, values


def check_sink(project):
    grid, xyz, temp = field(project, "temperature")
    length = power = 0.
    for i in range(grid.GetNumberOfCells()):
        if grid.GetCellType(i) != 21:  # VTK_QUADRATIC_EDGE
            continue
        edge = grid.GetCell(i)
        a, b, c = (edge.GetPointId(j) for j in range(3))
        if abs(xyz[c, 1]) < 1e-9:  # heated base
            continue
        dl = np.linalg.norm(xyz[b] - xyz[a])
        length += dl
        power += 40 * dl * ((temp[a] + temp[b] + 4 * temp[c]) / 6 - 293.15)
    assert length == pytest.approx(.300)
    assert power == pytest.approx(480., rel=1e-5)


def check_bracket(project):
    _, xyz, u = field(project, "displacement")
    tip = u[np.isclose(xyz[:, 0], .12), 1]
    assert tip.mean() == pytest.approx(-2.10e-6, rel=.02)
    for y in (.015, .065):
        fixed = np.isclose(np.hypot(xyz[:, 0] - .012, xyz[:, 1] - y), .005)
        assert fixed.sum() > 4 and np.abs(u[fixed]).max() < 1e-10


def verify_instrument_fork(editor, job):
    series = job["result"]["series"]
    peak = 4

    def sample(field, name, start, frame, **settings):
        dataset = series[frame]
        descriptor = next(row for row in dataset["fields"] if row["name"] == field)
        source = dict(run=job["run"], artifact=dataset["source"]["artifact"], revision=job["revision"],
                      frame=frame, field=field, name=name, derived=True, mesh=descriptor["mesh"],
                      checksum=descriptor["hash"])
        return editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, start_m=start, **settings))

    pad = [.050, 0., .0012]
    response = dict(history_axis="frequency", phasor="amplitude", phasor_axis="z")
    motion = sample("displacement_phasor", "z amplitude", pad, peak, **response)["samples"]
    acceleration = sample("solid_acceleration_phasor", "z amplitude", pad, peak, **response)["samples"]
    frequencies = [row["coordinate"] for row in motion]
    assert frequencies == [250, 380, 450, 475, 485, 495, 510, 550, 620]
    assert max(motion, key=lambda row: row["value"])["frame"] == peak
    assert motion[peak]["value"] == pytest.approx(80e-6, rel=.08)
    assert acceleration[peak]["value"] == pytest.approx(739., rel=.08)
    assert motion[1]["complex"]["phase"] > -10 and motion[-1]["complex"]["phase"] < -165
    for displacement, derived in zip(motion, acceleration, strict=True):
        omega = 2*np.pi*displacement["coordinate"]
        u = displacement["complex"]
        a = derived["complex"]
        assert complex(a["real"], a["imaginary"]) == pytest.approx(-omega**2*complex(u["real"], u["imaginary"]), rel=1e-10)
    stress = sample("elastic_stress_phasor", "Peak elastic von Mises stress", [.0115, .0085, .0024],
                    peak, end_m=[.032, .0085, .0024], count=65)["primary"]["samples"]
    assert all(row["value"] is not None for row in stress)
    assert stress[0]["value"] == pytest.approx(7.55e6, rel=.1)
    assert stress[-1]["value"] < .65*stress[0]["value"]


def test_instrument_fork(tmp_path):
    with Service.blank(tmp_path/"instrument-fork") as service:
        author(service, "instrument-fork")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_instrument_fork(editor, job)


def test_vibrating_cover(tmp_path):
    with Service.blank(tmp_path/"vibrating-cover") as service:
        author(service, "vibrating-cover")
        editor = Author(service)
        view = editor.science()
        study = view["study"]
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        modal = run_job(editor, "compute", study=study, mesh=mesh["run"])
        modes = modal["result"]["series"]
        assert len(modes) == 4
        first = modes[0]["source"]["quantity"]["frequency_Hz"]
        expected = 1.875104068711961**2*np.sqrt(70e9*.001**2/(12*2700))/(2*np.pi*.120**2)
        assert first == pytest.approx(expected, rel=.03)
        editor.edit("change-study", study=study, kind="freq")
        editor.shape = {"build": editor.science()["build"]}
        editor.assign("shell.pressure", [1], p="30[Pa]")
        editor.edit("configure-frequency", study=study, frequencies=["25[Hz]", "45[Hz]", "90[Hz]"])
        assert editor.science()["mesh"] == mesh["run"]

        def response():
            job = run_job(editor, "compute", study=study, mesh=mesh["run"])
            result = job["result"]
            base = result["source"]
            field = result["series"][0]["fields"][0]
            assert result["convergence"] == "converged"
            assert base["mesh_hash"] == modal["result"]["source"]["mesh_hash"]
            source = dict(run=job["run"], artifact=base["artifact"], revision=job["revision"], frame=0,
                          field=field["name"], mesh=field["mesh"], checksum=field["hash"], name="Re z", derived=False)
            report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                                 history_axis="frequency", phasor="real", phasor_axis="z", start_m=[.120, .024, 0]))
            assert [row["coordinate"] for row in report["samples"]] == [25., 45., 90.]
            values = np.array([row["value"] for row in report["samples"]])
            assert values[1] > values[0] > 0 > values[2]
            print("Cover response", job["run"], values.tolist(), flush=True)
            return values

        original = response()
        editor.edit("parameters", rows=[dict(name="coverThickness", expr="1.2[mm]")])
        assert editor.science()["mesh"] == mesh["run"]
        thicker = response()
        factor = (1-(45/first)**2)/(1.2**3*(1-(45/(1.2*first))**2))
        assert thicker[1]/original[1] == pytest.approx(factor, rel=.08)
        print("Cover first mode", modal["run"], first, flush=True)


def verify_pulse_latch(editor, job):
    result = job["result"]
    frames = result["series"]
    assert len(frames) == 16
    data = frames[0]
    field = next(f for f in data["fields"] if f["name"] == "displacement")
    source = dict(run=job["run"], revision=job["revision"], artifact=data["source"]["artifact"],
                  field=field["name"], mesh=field["mesh"], checksum=field["hash"], frame=0, name="z", derived=False)
    report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, history_axis="time",
                         start_m=[.042, .001, .0011], probes_m=[[.023, -.0005, .0011], [.008, 0, .0011]]))
    tab = report["samples"]
    minimum = min(tab, key=lambda point: point["value"])
    assert minimum["coordinate"] == pytest.approx(.0004)
    assert minimum["value"] == pytest.approx(-83.34e-6, rel=.04)
    assert tab[7]["value"] == pytest.approx(50.53e-6, rel=.04)
    flexure, pad = report["probes"]
    assert flexure["samples"][1]["value"] == pytest.approx(-19.34e-6, rel=.04)
    assert abs(pad["samples"][1]["value"]) < 1e-6
    pulse, = result["load_schedules"]
    assert pulse["label"] == "Actuator pulse" and pulse["field"] == "Z total force" and pulse["unit"] == "N"
    np.testing.assert_allclose(pulse["samples"], [[0, 0], [.0003, -2], [.0005, -2], [.0008, 0], [.0032, 0]])
    assert all(point["value"] is not None for item in [report, flexure, pad] for point in item["samples"])


def test_pulse_latch(tmp_path):
    with Service.blank(tmp_path / "pulse-latch") as service:
        author(service, "pulse-latch")
        editor = Author(service)
        view = editor.science()
        fixed = next(row for row in view["rows"] if row["label"] == "Fixed mounting bores")
        shape = editor.build()
        numbers = fixed["selection"]["entities"]
        bore_area = sum(shape["entities"]["boundary"][number-1]["measure"] for number in numbers)
        assert bore_area == pytest.approx(4*np.pi*.0017*.0022, rel=1e-6)
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        verify_pulse_latch(editor, run_job(editor, "compute", study=view["study"], mesh=mesh["run"]))


def test_sleeve_pulse(tmp_path):
    with Service.blank(tmp_path / "sleeve-pulse") as service:
        author(service, "sleeve-pulse")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])["run"]
        knots = np.array([0., .004, .006, .010, .012])
        pressure = np.array([0., 300., 300., 0., 0.])

        def solve(amplitude):
            job = run_job(editor, "compute", study=view["study"], mesh=mesh)
            assert job["result"]["convergence"] == "converged"
            source = job["result"]["source"]
            field = next(f for f in job["result"]["fields"] if f["name"] == "displacement")
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], mesh=field["mesh"],
                         checksum=field["hash"], field="displacement", name="y", frame=field["frame"], derived=False)
            report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=query, history_axis="time",
                                 start_m=[.015, .4, 0.], probes_m=[[.015, .2, 0.]]))
            assert report["source"]["mesh_hash"] == source["mesh_hash"]
            values = []
            for delay, probe in zip((0., .004), [report, *report["probes"]], strict=True):
                trace = []
                for reading in probe["samples"]:
                    arrival = max(0., reading["coordinate"]-delay)
                    times = np.r_[knots[knots < arrival], arrival]
                    target = np.trapezoid(np.interp(times, knots, pressure), times)/50_000*amplitude
                    assert reading["value"] == pytest.approx(target, abs=.16e-6)
                    trace.append(reading["value"])
                values.append(trace)
            print("Sleeve pulse final travel", np.array(values)[:, -1])
            return np.array(values)

        baseline = solve(1.)
        editor.edit("parameters", rows=[dict(name="sleeveLength", expr="0.4[m]"), dict(name="boreRadius", expr="10[mm]"),
                                        dict(name="wall", expr="0.01[m]"), dict(name="peakTraction", expr="150[Pa]")])
        reduced = solve(.5)
        assert np.allclose(reduced, baseline/2, atol=1e-10, rtol=0)


def check_link(project):
    _, xyz, temp = field(project, "temperature")
    _, _, potential = field(project, "potential")
    assert potential[np.isclose(xyz[:, 0], .14)] == pytest.approx(.02)
    assert temp.max() == pytest.approx(307.25, abs=1e-3)
    # With constant material properties and insulated side walls, the
    # potential-temperature relation holds even around the bores.
    rise = 58e6 * potential * (.02 - potential) / (2 * 400)
    np.testing.assert_allclose(temp - 300, rise, rtol=0, atol=1e-3)


def check_splitter(project):
    _, xyz, v = field(project, "velocity")

    def flux(x, centre, width):
        mask = np.isclose(xyz[:, 0], x) & (np.abs(xyz[:, 1] - centre) <= width/2 + 1e-9)
        y = xyz[mask, 1]
        order = np.argsort(y)
        u = v[mask, 0][order]
        assert len(u) >= 10 and np.ptp(y) == pytest.approx(width)
        # Exact signed integral of the linear edge interpolant.
        return np.dot(np.diff(y[order]), (u[1:] + u[:-1])/2)

    inlet = flux(0., 0., .012)
    upper, lower = (flux(.18, y, .006) for y in (.030, -.030))
    assert upper == pytest.approx(lower, rel=.002)
    assert upper + lower == pytest.approx(inlet, rel=.002)
    assert inlet == pytest.approx(1.94e-4, rel=.02)


def check_bushing(project):
    _, xyz, voltage = field(project, "potential")
    r, z, _ = xyz.T
    assert voltage[np.isclose(r, .010)] == pytest.approx(10000.)
    assert voltage[np.isclose(r, .054)] == pytest.approx(0.)
    # Compare the nearly cylindrical centre to the long-coax limit.
    centre = np.abs(z) < .005
    assert centre.sum() > 100
    limit = 10000 * np.log(.040 / r[centre]) / np.log(4)
    np.testing.assert_allclose(voltage[centre], limit, rtol=0, atol=3)
    end = (np.abs(z) > .080) & (np.abs(r - .02) < .0005)
    assert end.sum() > 5 and voltage[end].mean() > 5300


def check_silencer(project):
    for frame, freq in enumerate((100, 200, 286, 350, 450, 572, 650), 1):
        _, xyz, p = field(project, "pressure wave", frame)
        amplitude = np.linalg.norm(p[:, :2], axis=1)

        def section(length, area_ratio):
            phase = 2 * np.pi * freq * length / 343.2
            c, s = np.cos(phase), 1j * np.sin(phase)
            return np.array([[c, s / area_ratio], [s * area_ratio, c]])

        # Plane waves with a matched load. The 2D solution also includes
        # evanescent modes at the two area changes.
        pair = section(.15, 1) @ section(.30, 3) @ section(.15, 1) @ [1, 1]
        assert amplitude[xyz[:, 0] < 1e-9] == pytest.approx(1.)
        assert amplitude[xyz[:, 0] > .599999].mean() == pytest.approx(1 / abs(pair[0]), rel=.08)


def verify_silencer_history(editor, job):
    series = editor.call("run", run=job["run"])["result"]["series"]
    frame = series[0]

    def response(key, name, **options):
        field = next(f for f in frame["fields"] if f["name"] == key)
        source = dict(run=job["run"], revision=frame["source"]["revision"], artifact=frame["source"]["artifact"],
                      field=key, name=name, derived=True, frame=0, mesh=field["mesh"], checksum=field["hash"])
        spec = dict(kind="profile", source=source, start_m=[.58, 0, 0], history_axis="frequency", **options)
        reading = editor.call("evaluate-analysis", spec=spec)
        samples = reading["samples"]
        if options.get("probes_m"):
            upstream, outlet = reading["probes"]
            assert upstream["xyz_m"] == options["probes_m"][0]
            for left, right in zip(samples, outlet["samples"], strict=True):
                assert right["value"] == pytest.approx(left["value"], rel=.004)
                assert right["value"] == right["complex"]["amplitude"]
        assert [s["coordinate"] for s in samples] == [100, 200, 286, 350, 450, 572, 650]
        return np.array([s["value"] for s in samples])

    pressure = response("acoustic_phasor", "Magnitude")
    active = response("active_intensity", "x")
    reactive = response("reactive_intensity", "x")
    velocity = response("acoustic_velocity", "x amplitude", phasor="amplitude", phasor_axis="x",
                        probes_m=[[.02, 0, 0], [.58, .001, 0]])
    impedance = 1.204 * 343.2
    np.testing.assert_allclose(velocity, pressure / impedance, rtol=.003)
    np.testing.assert_allclose(active, pressure**2 / (2 * impedance), rtol=.003)
    assert np.max(abs(reactive / active)) < .001

    # Independent mesh selections by physical position. The signed axial
    # components agree for a rigid, lossless chamber with a matched exit.
    field = next(f for f in series[5]["fields"] if f["name"] == "active_intensity")
    address = dict(run=job["run"], revision=frame["source"]["revision"], artifact=frame["source"]["artifact"],
                   field=field["name"], frame=5, mesh=field["mesh"], checksum=field["hash"])
    scope = editor.call("nodal-statistics", **address)["integration"]
    assert set(map(int, scope["edges_m"])) == set(scope["boundary"])
    for x in (0., .6):
        port, = [key for key, (lo, hi) in scope["bounds_m"]["boundary"].items()
                 if np.allclose([lo[0], hi[0]], x)]
        assert np.allclose(np.asarray(scope["edges_m"][port])[:, ::2], x)
        spec = dict(kind="integral", source=dict(address, name="x", derived=True),
                    level="boundary", entities=[int(port)], revolved=False)
        report = editor.call("evaluate-analysis", spec=spec)
        assert report["measure"] == pytest.approx(.04)
        assert report["integral_unit"] == "W/m"
        assert report["integral"] == pytest.approx(.04 * active[5], rel=.003)


@pytest.mark.parametrize("key,check", [("heat-sink", check_sink), ("bracket", check_bracket),
                                       ("silencer", check_silencer), ("copper-link", check_link),
                                       ("bushing", check_bushing), ("splitter", check_splitter)])
def test_engineering_lesson(tmp_path, key, check):
    project = tmp_path / key
    assert TUTORIALS[key].category == "Engineering tutorials"
    with Service.blank(project) as service:
        author(service, key)
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        if key == "heat-sink":
            verify_meridian(service, job, axial=False)
        if key == "splitter":
            verify_velocity(service, job)
        if key == "silencer":
            verify_silencer_history(editor, job)
        check(project)


def test_silencer_chamber_sweep(tmp_path):
    import time

    with Service.blank(tmp_path/"silencer") as service:
        author(service, "silencer")
        a = Author(service)
        study = a.science()["study"]
        measurements = []
        for index, area_ratio in enumerate((3., 2.)):
            if index == 1:
                received = a.call("solve-sweep-case", base=a.base, key=uid(), study=study, case=index)
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    failed = a.call("run", run=received["run"])
                    if failed["status"] not in ("queued", "running"):
                        break
                    time.sleep(.2)
                assert failed["status"] == "failed" and failed["failure"]["code"] == "sweep-assignment-review"
                review = a.call("sweep-review", run=received["run"])
                boundaries = review["build"]["entities"]["boundary"]
                selections = {}
                for row in review["rows"]:
                    if row["kind"] == "material":
                        entity, = review["build"]["entities"]["domain"]
                    else:
                        x = {"acpr.pressure": 0., "acpr.pwr": .6}[row["kind"]]
                        entity, = [edge for edge in boundaries if np.allclose([edge["bounds"][0], edge["bounds"][3]], x)]
                    selections[row["node"]] = [entity["number"]]
                assert set(row["kind"] for row in review["rows"]) == {"material", "acpr.pressure", "acpr.pwr"}
                assert a.call("save-sweep-repair", base=a.base, key=uid(), run=received["run"],
                              previous=0, selections=selections) == {"case": 1, "version": 1}
            job = run_job(a, "solve-sweep-case", study=study, case=index)
            frame = job["result"]["series"][2]
            field = next(item for item in frame["fields"] if item["name"] == "acoustic_phasor")
            source = dict(run=job["run"], revision=frame["source"]["revision"], artifact=frame["source"]["artifact"],
                          frame=2, mesh=field["mesh"], field="acoustic_phasor",
                          checksum=field["hash"], name="Magnitude", derived=True)
            measured = a.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                              start_m=[.58, 0., 0.]))["primary"]["samples"][0]["value"]
            def section(length, ratio):
                phase = 2 * np.pi * 286 * length / 343.2
                c, s = np.cos(phase), 1j * np.sin(phase)
                return np.array([[c, s / ratio], [s * ratio, c]])
            transfer = section(.15, 1) @ section(.3, area_ratio) @ section(.15, 1) @ [1, 1]
            assert measured == pytest.approx(1 / abs(transfer[0]), rel=.08)
            measurements.append(measured)
        assert measurements[1] > measurements[0] + .1
        report = a.call("sweep-response", study=study, revision=a.base, frequency_Hz=286)
        assert [point["source"]["quantity"]["frame"] for point in report["points"]] == [2, 2]
        assert [point["parameters"]["chamberHalfHeight"] for point in report["points"]] == ["60[mm]", "40[mm]"]
        assert [point["repair"] for point in report["points"]] == [0, 1]
        assert all(point["measures"] for point in report["points"])
        probe = dict(field="acoustic_phasor", quantity="amplitude", xyz_m=[.58, 0., 0.])
        address = dict(study=study, revision=a.base, frequency_Hz=286)
        probed = a.call("sweep-response", **address, probe=probe)
        for expected, point in zip(measurements, probed["points"], strict=True):
            value = point["measures"][-1]
            assert value["name"] == "Acoustic pressure · amplitude · Point probe" and value["unit"] == "Pa"
            assert value["value"] == pytest.approx(expected, rel=1e-3)
            result = a.call("run", run=point["run"])["result"]["series"][2]
            assert point["probe_checksum"] == result["fields"][0]["hash"]
            assert point["probe_mesh"] == result["source"]["mesh_hash"]
        outside = a.call("sweep-response", **address, probe=dict(probe, xyz_m=[.3, .055, 0.]))["points"]
        assert outside[0]["measures"][-1]["name"].endswith(" · Point probe")
        assert outside[1]["probe_issue"] == "outside-mesh"
        assert all(not value["name"].endswith(" · Point probe") for value in outside[1]["measures"])
        with pytest.raises(Error, match="sweep-probe-plane"):
            a.call("sweep-response", **address, probe=dict(probe, xyz_m=[.3, 0., .005]))
        print("Silencer outlet amplitudes at 286 Hz (Pa):", measurements)


def test_clamped_thermal_joint(tmp_path):
    from studio.engineering.thermal import reaction_values

    project = tmp_path/"clamped-thermal-joint"
    with Service.blank(project) as service:
        author(service, "clamped-thermal-joint")
        a = Author(service)
        info = a.science()
        pair, = [node for node in a.snap["nodes"] if node["kind"] == "pair.identity"]
        fixed = {row["label"]: row["selection"]["entities"] for row in info["rows"]
                 if row["kind"] == "ht.temperature"}
        mesh = run_job(a, "generate-mesh", component=info["component"])["run"]
        reports = []
        for resistance in (2e-4, 1e-4):
            if reports:
                a.edit("configure", node=pair["node"], fields=dict(rth=f"{resistance}[m^2*K/W]"))
            job = run_job(a, "compute", study=info["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            report, = result["thermal_contacts"]
            assert report["resistance_m2K_W"] == resistance
            assert report["rate_unit"] == "W/m" and report["measure"] == pytest.approx(.008)
            assert 293.15 < report["destination_K"] < report["source_K"] < 333.15
            source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            with solution_archive(blob, source) as solution:
                for label, sign in (("Module face", 1), ("Cold rail pads", -1)):
                    mask = solution._node_mask("boundary", fixed[label])
                    reaction = reaction_values(solution, mask, 0).sum()
                    assert reaction == pytest.approx(sign * report["heat_rate"], rel=.002)
            reports.append(report)
        assert reports[1]["heat_rate"] > reports[0]["heat_rate"]
        jump = [r["source_K"] - r["destination_K"] for r in reports]
        assert jump[0] > jump[1]
        print("Contact rates (W/m)", [r["heat_rate"] for r in reports], "Temperature jumps (K)", jump)


def test_laminated_spreader(tmp_path):
    with Service.blank(tmp_path/"laminated-spreader") as service:
        author(service, "laminated-spreader")
        a = Author(service)
        view = a.science()
        material = next(row for row in view["rows"] if row["kind"] == "material")
        tabs = next(row for row in view["rows"] if row["label"] == "Cooling tabs")
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        extrema = []
        archives = []
        for direction in ("original", "rotated"):
            if direction == "rotated":
                a.edit("assign", kind="material", node=material["node"], build=view["build"],
                       numbers=[1], fields=material["values"], conductivity_mode="directional",
                       conductivity_orientation=dict(z_deg=90))
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            temperature = next(record for record in result["fields"] if record["name"] == "temperature")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          mesh=temperature["mesh"], field=temperature["name"], name=temperature["name"],
                          checksum=temperature["hash"], derived=False)
            mean = a.call("evaluate-analysis", spec=dict(kind="integral", source=source, level="boundary",
                                                        entities=tabs["selection"]["entities"],
                                                        revolved=False))
            assert mean["measure"] == pytest.approx(.012)
            assert mean["mean"] == pytest.approx(318.15, abs=.025)
            profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=81,
                                                           start_m=[0, .006, 0], end_m=[.048, .006, 0]))["primary"]
            samples = [row["value"] for row in profile["samples"]]
            assert all(value is not None for value in samples)
            assert samples[0] > samples[-1]
            extrema.append(result["statistics"]["temperature"]["temperature"]["maximum"])
            with solution_archive(service.artifact(dict(version=1, project=service.project, run=job["run"],
                                                        artifact=source["artifact"])), result["source"]) as solution:
                archives.append((source, solution.evaluate("T", 0)))
        assert extrema[1] - extrema[0] > 5.
        (primary, original), (reference, exchanged) = archives
        assert primary["mesh"] == reference["mesh"]
        candidates = a.call("analysis-references", source=primary, identical_mesh=True)["references"]
        assert [candidate["source"] for candidate in candidates] == [reference]
        spec = dict(kind="field-difference", source=primary, reference=reference)
        difference = a.call("evaluate-analysis", spec=spec)
        numerical = exchanged - original
        assert difference["difference_hash"] == digest(numerical.astype("<f8").tobytes())
        assert difference["count"] == len(numerical)
        assert difference["minimum"]["value"] == numerical.min()
        assert difference["maximum"]["value"] == numerical.max()
        with pytest.raises(Error, match="analysis-field-unavailable"):
            a.call("evaluate-analysis", spec=dict(spec, reference=dict(reference, mesh="0"*64)))
        print("Laminated spreader peak temperatures (K):", extrema)
        heating = next(row for row in a.science()["rows"] if row["label"] == "Power module contact")
        a.edit("assign", kind="ht.heatflux", node=heating["node"], build=view["build"], variant="general",
               numbers=heating["selection"]["entities"], fields=dict(q0="0[W/m^2]"))
        a.edit("change-study", study=view["study"], kind="time")
        a.edit("configure-time", study=view["study"], interval="8[s]", outputs=5, substeps=4, bdf="2",
               initial_temperature_run=reference["run"])
        cooled = run_job(a, "compute", study=view["study"], mesh=mesh)["result"]
        assert cooled["initial_temperature"]["field_hash"] == reference["checksum"]
        mean = [frame["values"]["volume_mean"] for frame in cooled["series"]]
        print("Laminated spreader cooldown means (K):", mean)
        assert 293.15 < mean[-1] < mean[0] < 330.6
        assert all(b < a for a, b in zip(mean, mean[1:]))


def test_offset_light_guide(tmp_path):
    """Two neutral spectral bands, independent detector and energy balance checks."""
    with Service.blank(tmp_path/"light-guide") as service:
        author(service, "light-guide")
        editor = Author(service)
        info = editor.science()
        job = run_job(editor, "trace-rays", study=info["study"])
        report = job["result"]["optical"]
        balance = report["balance"]
        assert abs(balance["closure_W"]) < 1e-10
        assert balance["numerically_lost_W"] == balance["event_limited_W"] == 0
        assert balance["volume_absorbed_W"] == pytest.approx(0., abs=1e-12)
        reading, = report["detectors"]
        assert reading["area_m2"] == pytest.approx(.012 * .008)
        assert reading["power"] == pytest.approx(.622, abs=.006)
        assert reading["power"] + balance["surface_absorbed_W"] == pytest.approx(1., abs=1e-10)
        source = dict(run=job["run"], artifact=job["result"]["artifact"])
        spectrum = editor.call("optical-spectrum", **source, detector=0)
        assert spectrum["wavelengths_nm"] == [450, 630]
        np.testing.assert_allclose(report["emitted_W"], [.6, .4], atol=1e-10, rtol=0)
        efficiency = np.array(spectrum["band_W"]) / report["emitted_W"]
        sigma = np.array(spectrum["band_se_W"]) / report["emitted_W"]
        assert abs(efficiency[0] - efficiency[1]) < 5 * sum(sigma)
        volume = editor.call("optical-volume", **source, quantity="fluence_rate")
        assert volume["shape"] == [80, 33, 8]
        rate = np.reshape(volume["mean"], volume["shape"])
        assert rate[1, 3, 4] > 0 and rate[78, 27, 4] > 0
        assert rate[1, 27, 4] == rate[78, 3, 4] == 0
        check_optical_surface(service, job, reading, spectrum)
        # Follow the last exercise. Rebuild against the changed parameter table
        # and verify that the same detector and material assignments survive.
        editor.edit("parameters", rows=[dict(name="rise", expr="20[mm]"), dict(name="wallReflectance", expr="0.85")])
        editor.prepare()
        updated = editor.science()
        assert not updated["diagnostics"]
        second = run_job(editor, "trace-rays", study=updated["study"])["result"]["optical"]
        dimmer, = second["detectors"]
        assert dimmer["area_m2"] == pytest.approx(reading["area_m2"])
        assert dimmer["power"] == pytest.approx(.311, abs=.006)
        assert abs(second["balance"]["closure_W"]) < 1e-10
        # The earlier sealed spectrum is still accessible from the new revision.
        assert editor.call("optical-spectrum", **source, detector=0) == spectrum


def test_led_condenser(tmp_path):
    """Compare the editable condenser against its index-matched optical limit."""
    with Service.blank(tmp_path/"led-condenser") as service:
        author(service, "led-condenser")
        editor = Author(service)
        view = editor.science()
        study = view["study"]
        assert len(view["domains"]) == 2
        job = run_job(editor, "trace-rays", study=study)
        result = job["result"]["optical"]
        reading, entrance = result["detectors"]
        assert reading["area_m2"] == pytest.approx(.0025 * .006)
        assert .79 < reading["power"] < .86
        assert entrance["label"] == "Lens entrance · net +X"
        assert reading["power"] < entrance["power"] < 1.
        assert abs(result["balance"]["closure_W"]) < 1e-10
        source = dict(run=job["run"], artifact=job["result"]["artifact"])
        bands = editor.call("optical-spectrum", **source, detector=0)
        assert bands["wavelengths_nm"] == [450, 630]
        assert bands["band_W"] == pytest.approx([.489, .334], abs=.025)
        crossing = editor.call("optical-spectrum", **source, detector=1)
        assert crossing["exterior"] is False and crossing["axis"] == [1., 0., 0.]
        assert sum(crossing["band_W"]) == pytest.approx(entrance["power"])
        verify_condenser_paths(editor, source, result, bands)
        optical = editor.call("optical-media", **source)["media"]
        lens = next(row for row in optical if row["label"] == "N-BK7 condenser")
        assert lens["coefficients"][0][0] > lens["coefficients"][1][0] > 1.51
        node = next(row for row in view["rows"] if row["label"] == lens["label"])
        editor.edit("assign", kind="optics.medium", node=node["node"], variant="domain_override",
                    build=view["build"], numbers=[lens["domain"]], library="Vacuum",
                    fields=dict(absorption="0[1/m]", scattering="0[1/m]", g="0"))
        editor.edit("configure-optics", study=study, **dict(view["optical"], path_depth=0))
        matched = run_job(editor, "trace-rays", study=study)
        reference = matched["result"]["optical"]
        assert reference["detectors"][0]["power"] == pytest.approx(.25, abs=.007)
        assert reference["detectors"][1]["power"] == pytest.approx(1., abs=1e-9)
        assert abs(reference["balance"]["closure_W"]) < 1e-10
        assert editor.call("optical-media", **source)["media"] == optical
        assert editor.call("optical-paths", run=matched["run"], artifact=matched["result"]["artifact"]) == {"available": False}
        assert editor.call("optical-paths", **source)["available"]


def verify_condenser_paths(editor, source, report, spectrum):
    result = editor.call("optical-paths", **source)
    assert result["available"] and result["depth"] == 16
    assert result["band"] is None and result["page"] == 0
    assert result["emitted_W"] == pytest.approx(1.)
    assert result["terminal_W"] == pytest.approx(1., abs=1e-10)
    direct = result["rows"][:2]
    assert sum(row["power_W"] for row in direct) == pytest.approx(report["detectors"][0]["power"], abs=.005)
    assert all(row["codes"] and row["standard_error_W"] > 0 for row in direct)
    band = editor.call("optical-paths", **source, band=1)
    assert band["emitted_W"] == pytest.approx(.4)
    assert band["terminal_W"] == pytest.approx(.4, abs=1e-10)
    assert sum(row["power_W"] for row in band["rows"][:2]) == pytest.approx(spectrum["band_W"][1], abs=.005)
    last = editor.call("optical-paths", **source, page=312)
    assert last["page"] == (last["count"]-1)//last["page_size"]
    assert last["rows"][0]["rank"] == last["page"]*last["page_size"] + 1
    with pytest.raises(Error, match="missing-optical-band"):
        editor.call("optical-paths", **source, band=2)


def test_turbidity_monitor(tmp_path):
    with Service.blank(tmp_path/"turbidity-monitor") as service:
        author(service, "turbidity-monitor")
        editor = Author(service)
        view = editor.science()
        assert len(view["domains"]) == 3 and not view["diagnostics"]
        job = run_job(editor, "trace-rays", study=view["study"])
        report = job["result"]["optical"]
        inline, side = report["detectors"]
        assert inline["label"] == "Inline detector" and inline["area_m2"] == pytest.approx(.005*.010)
        assert side["label"] == "Side-scatter detector" and side["area_m2"] == pytest.approx(.024*.010)
        source = dict(run=job["run"], artifact=job["result"]["artifact"])
        for detector, reference in enumerate(([.103, .142, .194], [.0211, .0181, .0124])):
            spectrum = editor.call("optical-spectrum", **source, detector=detector)
            assert spectrum["wavelengths_nm"] == [450, 550, 650]
            assert spectrum["band_W"] == pytest.approx(reference, abs=.004)
        assert abs(report["balance"]["closure_W"]) < 1e-9
        sample = next(row for row in editor.call("optical-media", **source)["media"] if row["label"] == "Sample liquid")
        assert sample["coefficients"][1] == [1, 2, 25, 0]
        node = next(row for row in view["rows"] if row["label"] == "Sample liquid")
        editor.edit("assign", kind="optics.medium", variant="domain_override", build=view["build"],
                    node=node["node"], numbers=[sample["domain"]], medium_scattering=None,
                    fields=dict(n="1", absorption="2[1/m]", scattering="0", g="0"))
        control = run_job(editor, "trace-rays", study=view["study"])["result"]["optical"]
        assert control["detectors"][0]["power"] == pytest.approx(np.exp(-2*.032), rel=1e-7)
        assert control["detectors"][1]["power"] == 0
        assert {row["scattering_source"] for row in editor.call("optical-media", **source)["media"]
                if row["domain"] == sample["domain"]} == {"Synthetic model for a turbid process liquid"}


def check_optical_surface(service, job, reading, spectrum):
    import json
    from studio.engineering.contracts import Error, digest
    from web.scene import Scene, render_data

    def project(quantity, band=None, history=None):
        req = Scene(version=1, project=service.project, op="scene", run=job["run"],
                    revision=job["revision"], artifact=job["result"]["artifact"],
                    optical=dict(quantity=quantity, band=band, history=history))
        packet = render_data(service, req)
        size = int.from_bytes(packet[:4], "little")
        meta = json.loads(packet[4:4+size])
        data = packet[4+size:]
        assert digest(data) == meta["hash"]
        n = meta["points"]
        xyz = np.frombuffer(data, dtype="<f8", count=3*n).reshape(-1, 3, 3)
        flux = np.frombuffer(data, dtype="<f8", offset=24*n, count=n).reshape(-1, 3)
        assert np.isfinite(xyz).all() and (flux == flux[:, :1]).all()
        a, b, c = xyz.transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b-a, c-a), axis=1)/2
        total = meta["opticalTotal"]
        assert area.sum() == pytest.approx(total["area"])
        assert area @ flux[:, 0] == pytest.approx(total["power"])
        if history is not None:
            path = np.frombuffer(data, dtype="<f8", offset=32*n, count=4*total["samples"]).reshape(-1, 4)
            assert len(path) > 1 and np.isfinite(path).all()
            assert path[0, 0] == pytest.approx(0, abs=1e-8)
            assert path[0, 3] > 0
        return total

    escaped = project("escaped", history=0)
    assert escaped["power"] == pytest.approx(reading["power"])
    assert escaped["error"] == pytest.approx(reading["standard_error"])
    assert project("absorbed", band=1)["power"] == pytest.approx(.4 - spectrum["band_W"][1])
    with pytest.raises(Error, match="missing-optical-history"):
        project("incident", band=1, history=0)


def test_interdigitated_cell(tmp_path):
    """Equal kinetics, opposed combs and an insulating outer pair of walls."""
    with Service.blank(tmp_path/"comb-cell") as service:
        author(service, "comb-cell")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        anode, cathode = result["electrodes"]
        current = anode["current_A_per_m"]
        assert current == pytest.approx(1.514, rel=.01)
        assert cathode["current_A_per_m"] == pytest.approx(-current, rel=1e-7)
        assert "current_A" not in anode and "current_A" not in cathode
        field, = result["fields"]
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      field="phil", name="phil", derived=False, mesh=field["mesh"], checksum=field["hash"])
        spec = dict(kind="profile", source=source, start_m=[.007, .003, 0], count=73,
                    arc=dict(plane="xy", radius_m=.0004, start_deg=0, stop_deg=360))
        curve = editor.call("evaluate-analysis", spec=spec)["primary"]
        values = np.array([row["value"] for row in curve["samples"]])
        assert 0 < values.min() and values.max() < .1
        assert values[0] == pytest.approx(.02878, abs=.0002)
        np.testing.assert_allclose(values[:37] + values[36:], .1, rtol=0, atol=5e-6)
        assert curve["line_statistics"]["mean"] == pytest.approx(.05, abs=1e-6)


def test_link_bias_response(tmp_path):
    with Service.blank(tmp_path/"copper-link") as service:
        author(service, "copper-link")
        editor = Author(service)
        info = editor.science()
        study = info["study"]
        for index in range(4):
            run_job(editor, "solve-sweep-case", study=study, case=index)
        report = editor.call("sweep-response", revision=editor.base, study=study)
        assert report["axes"] == [dict(name="contactBias", unit="V")]
        assert len(report["points"]) == 4
        for point, voltage in zip(report["points"], (.005, .01, .015, .020)):
            assert point["si"]["contactBias"] == pytest.approx(voltage)
            metrics = {m["name"]: m["value"] for m in point["measures"]}
            assert metrics["Temperature · Nodal maximum"] == pytest.approx(300 + 58e6*voltage**2/(8*400), abs=1e-3)
            assert metrics["Potential · Nodal maximum"] == pytest.approx(voltage)


def verify_velocity(service, job):
    import json
    from web.scene import Scene, render_data
    from studio.engineering.fields import solution_archive

    source = job["result"]["source"]
    args = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
    request = Scene(**args, op="scene", revision=job["revision"], planar_velocity=True)
    velocity = next(f for f in job["result"]["fields"] if f["name"] == "velocity")
    packet = render_data(service, request)
    start = 4 + int.from_bytes(packet[:4], "little")
    meta = json.loads(packet[4:start])
    assert meta["velocityHash"] == velocity["hash"] and meta["source"] == source
    n = meta["points"]
    xy = np.frombuffer(packet, "<f8", 2*n, start+32*n).reshape(n, 2)
    with solution_archive(service.artifact(args), source) as sol:
        np.testing.assert_array_equal(xy, sol.arrays(0)["velocity"][:, :2])
        np.testing.assert_array_equal(np.frombuffer(packet, "<f8", n, start+24*n), sol.arrays(0)["pressure"])
    plain = render_data(service, request.model_copy(update={"planar_velocity": False}))
    header = 4 + int.from_bytes(plain[:4], "little")
    assert plain[header:] == packet[start:start+32*n] + packet[start+48*n:]

    from studio.engineering.contracts import Error, uid
    a = Author(service)
    address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                   mesh=source["mesh_hash"], **meta["plotEvaluation"])
    previous = a.call("plot-history", **address)["revisions"]
    version = previous[0]["version"] if previous else 0
    flow = dict(mode="streamlines", density=12, station=83, axis=0, checksum=velocity["hash"])
    display = dict(divisions=12, flow=flow, palette="Viridis")
    with pytest.raises(Error, match="field-mismatch"):
        a.call("save-plot", **address, key=uid(), previous=version,
               display=dict(display, flow=dict(flow, checksum="0"*64)))
    a.call("save-plot", **address, key=uid(), previous=version, display=display)
    assert a.call("plot-history", **address)["revisions"][0] == dict(version=version+1, display=display)


def verify_meridian(service, job, axial=True):
    import json
    from studio.engineering.contracts import Error
    from web.scene import Scene, render_data

    def packet(mirrored):
        request = Scene(version=1, op="scene", project=service.project, revision=job["revision"],
                        run=job["run"], artifact=job["result"]["source"]["artifact"], mirrored=mirrored)
        return render_data(service, request)

    def decode(data):
        start = 4 + int.from_bytes(data[:4], "little")
        meta = json.loads(data[4:start])
        n, cells = meta["points"], meta["triangles"]
        return (meta, np.frombuffer(data, "<f8", 3*n, start).reshape(-1, 3),
                np.frombuffer(data, "<f8", n, start+24*n),
                np.frombuffer(data, "<i4", 3*cells, start+32*n).reshape(-1, 3),
                np.frombuffer(data, "<i4", cells, start+32*n+12*cells),
                np.frombuffer(data, "<i4", offset=start+32*n+16*cells).reshape(-1, 2))

    if not axial:
        with pytest.raises(Error, match="invalid-projection"):
            packet(True)
        return
    native = packet(False)
    half, xyz, values, triangles, domains, edges = decode(native)
    full, points, scalars, cells, ids, lines = decode(packet(True))
    assert half["mirrorAvailable"] and full["mirrored"] and half["source"] == full["source"]
    np.testing.assert_array_equal(points, np.vstack([xyz, xyz*[-1, 1, 1]]))
    np.testing.assert_array_equal(scalars, np.tile(values, 2))
    np.testing.assert_array_equal(cells, np.vstack([triangles, triangles[:, ::-1]+len(xyz)]))
    np.testing.assert_array_equal(ids, np.tile(domains, 2))
    np.testing.assert_array_equal(lines, np.vstack([edges, edges+len(xyz)]))
    assert packet(False) == native


def test_pot_magnet(tmp_path):
    from studio.engineering.fields import solution_archive

    with Service.blank(tmp_path/"pot-magnet") as service:
        author(service, "pot-magnet")
        editor = Author(service)

        def measure(current):
            info = editor.science()
            assert not info["diagnostics"]
            target, = [r["selection"]["entities"] for r in info["rows"] if r["kind"] == "mf.ecd"]
            mesh = run_job(editor, "generate-mesh", component=info["component"])
            job = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])
            result = job["result"]
            if current == 1.2e6:
                verify_meridian(service, job)
            energy = result["energy_J"]
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            flux = next(field for field in result["fields"] if field["name"] == "flux_density")
            spec = dict(kind="integral", level="domain", revolved=True, entities=[3], magnetic_force=True,
                        source=dict(run=job["run"], artifact=source["artifact"], revision=job["revision"],
                                    field="flux_density", name="flux_density", mesh=flux["mesh"],
                                    checksum=flux["hash"], derived=False))
            force = editor.call("evaluate-analysis", spec=spec)
            assert force["air_domains"] == [1] and force["surface_m2"] == pytest.approx(.005180547)
            assert len(force["side_archive_hash"]) == len(force["sample_hash"]) == 64
            with pytest.raises(Error, match="magnetic-force-scope"):
                editor.call("evaluate-analysis", spec=dict(spec, entities=[1]))
            with solution_archive(service.artifact(address), source) as sol:
                work = .5 * current * sol._integrate_values(sol.evaluate("Az", 0), "domain", target, revolved=True)
                assert work == pytest.approx(energy, rel=.02)
                assert sol.integrate("mf_wm", 0, level="domain", revolved=True) == pytest.approx(energy, rel=.02)
                points = np.array([[.004, .026], [.017, .026], [.023, .026]])
                return energy, sol.point_eval("mf.normB", 0, points), force["axial_force_N"]

        energy, field, force = measure(1.2e6)
        assert energy == pytest.approx(.005, rel=.02)
        assert force == pytest.approx(-1.271128, rel=.025)
        np.testing.assert_allclose(field, [.0983, .00376, .0258], rtol=.08)
        editor.edit("parameters", rows=[dict(name="gap", expr="2[mm]"), dict(name="poleZ", expr="25[mm]+gap"),
                                        dict(name="windingJ", expr="0.6[A/mm^2]")])
        editor.prepare()
        reduced, weaker, weaker_force = measure(.6e6)
        assert reduced == pytest.approx(energy/4, rel=1e-4)
        assert weaker_force == pytest.approx(force/4, rel=1e-3)
        np.testing.assert_allclose(weaker, field/2, rtol=1e-3)


def test_labyrinth(tmp_path):
    from studio.engineering.fields import solution_archive

    with Service.blank(tmp_path/"labyrinth") as service:
        author(service, "labyrinth")
        editor = Author(service)

        def measure():
            info = editor.science()
            ports = [row["selection"]["entities"] for row in info["rows"] if row["kind"] == "tds.conc"]
            mesh = run_job(editor, "generate-mesh", component=info["component"])
            job = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                sol.flux_boundaries = {b for port in ports for b in port}
                inlet, outlet = [sol.integrate("tds.ntflux", 0, "boundary", port) for port in ports]
                field = next(f for f in job["result"]["fields"] if f["name"] == "concentration")
                rates = editor.call("nodal-statistics", run=job["run"], artifact=source["artifact"],
                                    revision=job["revision"], field=field["name"], checksum=field["hash"],
                                    mesh=field["mesh"])["ports"]
                assert rates["unit"] == "mol/(m·s)"
                assert [r["boundaries"] for r in rates["rows"]] == ports
                np.testing.assert_allclose([r["outward"] for r in rates["rows"]], [inlet, outlet], rtol=1e-9)
                assert inlet < 0 and outlet == pytest.approx(-inlet, rel=1e-5, abs=1e-15)
                points = np.column_stack([np.full(97, .03), np.linspace(-.012, .012, 97)])
                c = sol.point_eval("c", 0, points)
                np.testing.assert_allclose(c+c[::-1], 1., atol=2e-4)
                assert np.all(np.diff(c) < 0)
                return outlet, c

        flow, profile = measure()
        assert flow == pytest.approx(5.501e-7, rel=.005)
        np.testing.assert_allclose(profile[[16, 48, 80]], [.551, .5, .449], atol=.001)
        editor.edit("parameters", rows=[dict(name="clearance", expr="6[mm]"),
                                        dict(name="tipY", expr="12[mm]-clearance"),
                                        dict(name="shoulderY", expr="tipY-1[mm]")])
        editor.prepare()
        # The passage changed. Verify both assignments on the new geometry.
        ports = [row for row in editor.science()["rows"] if row["kind"] == "tds.conc"]
        for row, x, c in zip(ports, (0., .06), (1, 0), strict=True):
            edge, = [e["number"] for e in editor.shape["entities"]["boundary"]
                     if max(abs(e["bounds"][i]-x) for i in (0, 3)) < 1e-9]
            editor.assign("tds.conc", [edge], node=row["node"], c0=f"{c}[mol/m^3]")
        wider, _ = measure()
        assert wider == pytest.approx(7.009e-7, rel=.005)


def verify_passage_section(editor, flow):
    source = dict(run=flow["run"], revision=flow["revision"], artifact=flow["result"]["source"]["artifact"])
    report = editor.call("evaluate-analysis", spec=dict(
        kind="cells", source=source, expressions=["speed", "curl_z", "shear_rate", "p"],
        view=dict(index=0, normal=2, percent=50, palette="Viridis", edges=False)))["cells"]
    speed, curl, shear, pressure = report["rows"]
    assert .001 < speed["weighted_mean"] < .002
    assert curl["minimum"]["value"] < 0 < curl["maximum"]["value"]
    assert shear["minimum"]["value"] >= 0 and pressure["unit"] == "Pa"
    assert report["section"]["offset"] == pytest.approx(.003)
    area = 0.
    for cell, value, *coordinates in report["section"]["polygons"]:
        xy = np.asarray(coordinates).reshape(-1, 2)
        x, y = xy.T
        area += (x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2
        assert 0 <= cell < report["count"] and value >= 0
        # The middle of the support is outside the fluid.
        cx, cy = xy.mean(axis=0)
        assert not (.017 < cx < .022 and -.003 < cy < .003)
    assert area == pytest.approx(521e-6)


def test_flow_cell(tmp_path):
    """Solve both stages on one CAD inventory. Check balance and conditional exposure."""
    from studio.engineering import foam
    from studio.engineering.contracts import Error, uid

    if "14" not in foam.choices():
        pytest.skip("This flow-cell tutorial is authored for OpenFOAM Foundation 14")
    with Service.blank(tmp_path/"flow-cell") as service:
        author(service, "flow-cell")
        a = Author(service)
        study = a.science()
        flow = run_job(a, "solve-foam", study=study["study"])
        result = flow["result"]
        assert result["foam"]["cells"] < 12000
        verify_passage_section(a, flow)
        p = result["statistics"]["pressure"]["pressure"]
        # Oblique boundary stencils in the original reconstruction produced -5e10 Pa.
        assert -.01 < p["minimum"] <= 0 < .03 < p["maximum"] < .09
        window = dict(build=study["build"], power="100[mW]", refractive_index="1.33",
                      packets=80000, batches=8, seed=12, threads=2, mesh_size=2, grid=[20, 10, 3],
                      lines=[dict(wavelength_nm=254, weight=.6, absorption_per_m=30),
                             dict(wavelength_nm=280, weight=.4, absorption_per_m=10)])
        with pytest.raises(Error, match="stale-topology"):
            a.edit("add-ray-analysis", window=dict(window, build="0"*64))
        assert a.science()["study"] == study["study"]
        a.edit("add-ray-analysis", window=window)
        ray = a.science()
        assert ray["inventory"] == study["inventory"] and not ray["diagnostics"]
        light = run_job(a, "trace-rays", study=ray["study"])
        report = light["result"]["optical"]
        assert abs(report["balance"]["closure_W"]) < 1e-10
        detector, = report["detectors"]
        assert detector["area_m2"] == pytest.approx(521e-6)
        assert detector["power"] == pytest.approx(.086, abs=.001)
        upper, = report["sources"]
        assert upper["label"] == "Upper UV window"
        inputs = dict(flow=flow["run"], optical=light["run"])
        dose = run_job(a, "particle-dose", **inputs)["result"]["dose"]
        obs = dose["observations"]
        out = np.array(obs["termination"]) == "outlet"
        assert len(out) == 16 and out.sum() >= 13
        assert np.all(np.array(obs["coverage"])[out] == "complete")
        w = np.array(obs["weight"])[out]
        def mean(values):
            return np.average(np.array(values)[out], weights=w)
        assert dose["residence"]["mean"] == pytest.approx(mean(obs["residence_s"]))
        exposure = dose["all_bands"]["statistics"]["mean"]
        assert exposure == pytest.approx(mean(dose["all_bands"]["exposure_J_m2"]))
        assert exposure == pytest.approx(sum(mean(b["exposure_J_m2"]) for b in dose["spectrum"]))
        # Undo the single transition without invalidating either saved input.
        a.call("model-history", base=a.base, key=uid(), direction="undo")
        a.refresh()
        assert a.science()["study"] == study["study"]
        assert {item["run"] for item in a.call("dose-inputs")} == set(inputs.values())
        a.edit("add-ray-analysis", window=dict(window, side="lower"))
        lower = a.science()
        assert lower["inventory"] == study["inventory"] and not lower["diagnostics"]
        assert any(row["label"] == "Lower UV window" for row in lower["rows"])
        assert any(row["label"] == "Upper window detector" for row in lower["rows"])
        assert {item["run"] for item in a.call("dose-inputs")} == set(inputs.values())


def test_vent_panel(tmp_path):
    with Service.blank(tmp_path/"vent-panel") as service:
        author(service, "vent-panel")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        check_vent_panel(a, job)


def check_vent_panel(a, job):
    from experiments.p3d.test_plate import check_shape

    result = job["result"]
    field = next(f for f in result["fields"] if f["name"] == "deflection")
    peak = result["statistics"]["deflection"]["deflection"]["maximum"]
    assert peak == pytest.approx(8.70e-6, rel=.015)
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field="deflection", name="deflection", derived=False, mesh=field["mesh"], checksum=field["hash"])
    spec = dict(kind="profile", source=source, start_m=[.12, 0, 0], end_m=[.12, .16, 0], count=81)
    samples = a.call("evaluate-analysis", spec=spec)["primary"]["samples"]
    w = np.array([sample["value"] for sample in samples])
    assert abs(w[0])+abs(w[-1]) < 1e-12
    assert w[40] == pytest.approx(8.65e-6, rel=.015)
    np.testing.assert_allclose(w, w[::-1], atol=.001*peak)
    archived = a.call("run", run=job["run"])["result"]
    for key, sign in (("plate_top", 1), ("plate_bottom", -1)):
        f = next(item for item in archived["fields"] if item["name"] == key)
        face = dict(source, field=key, name="yy", derived=True, checksum=f["hash"])
        stress = a.call("evaluate-analysis", spec=dict(spec, source=face))["primary"]["samples"]
        assert sign*stress[40]["value"] == pytest.approx(327000, rel=.02)
        assert sign*stress[0]["value"] < 0
    energy = next(item for item in archived["fields"] if item["name"] == "plate_bending_energy")
    src = dict(source, field=energy["name"], name=energy["name"], derived=True, checksum=energy["hash"])
    report = a.call("evaluate-analysis", spec=dict(kind="integral", source=src, level="domain", entities=[], revolved=False))
    assert report["integral_unit"] == "J"
    assert report["integral"] == pytest.approx(4.03e-6, rel=.02)
    check_shape(a.s, job)


def test_drive_shaft(tmp_path):
    with Service.blank(tmp_path/"drive-shaft") as service:
        author(service, "drive-shaft")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        check_drive_shaft(a, job)


def check_drive_shaft(a, job):
    result = job["result"]
    u, = result["fields"]
    assert u["alias"] == "pde.u" and u["unit"] == "1"
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field="u", name="u", derived=False, mesh=u["mesh"], checksum=u["hash"])
    spec = dict(kind="integral", source=source, level="domain", entities=[], revolved=False)
    report = a.call("evaluate-analysis", spec=spec)
    assert report["integral_unit"] == "m²"
    assert report["measure"] == pytest.approx(340.2e-6, rel=.001)
    # Prandtl's function divided by G times twist rate is refL² u.
    # The section contains its circular core. A disk of equal area gives
    # the Saint-Venant upper bound on the torsion constant.
    torsion = 2 * .01**2 * report["integral"]
    assert np.pi*.009**4/2 < torsion < report["measure"]**2/(2*np.pi)
    assert torsion == pytest.approx(1.3658e-8, rel=.005)
    spec = dict(kind="profile", source=source, start_m=[0, 0, 0], count=121,
                arc=dict(plane="xy", radius_m=.0085, start_deg=0, stop_deg=360))
    curve = a.call("evaluate-analysis", spec=spec)["primary"]
    values = np.array([row["value"] for row in curve["samples"]])
    assert values[0] > values[10] > 0
    np.testing.assert_allclose(values[:-20], values[20:], atol=.001)


def test_gapped_core(tmp_path):
    with Service.blank(tmp_path/"gapped-core") as service:
        author(service, "gapped-core")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        check_gapped_core(a, job)


def check_gapped_core(a, job):
    frames = job["result"]["series"]
    field = next(f for f in frames[0]["fields"] if f["name"] == "az_phasor")
    source = dict(run=job["run"], revision=job["revision"], artifact=frames[0]["source"]["artifact"],
                  field="az_phasor", name="Magnitude", derived=True, frame=0,
                  mesh=field["mesh"], checksum=field["hash"])
    spec = dict(kind="profile", source=source, start_m=[0, 0, 0], history_axis="frequency", phasor="phase")
    report = a.call("evaluate-analysis", spec=spec)
    assert report["source"]["quantity"]["unit"] == "Wb/m"
    resistance = 2 + 60**2 / (5.998e7 * 244e-6)
    for frame, point, f in zip(frames, report["samples"], (10, 25, 50, 100, 200, 400, 800), strict=True):
        assert point["coordinate"] == f
        drive, coil, ballast = frame["circuit"]
        current = complex(drive["current_A"], drive["imag_current_A"])
        voltage = sum(complex(r["voltage_V"], r["imag_voltage_V"]) for r in (coil, ballast))
        assert voltage == pytest.approx(1.)
        impedance = voltage / current
        assert impedance.real == pytest.approx(resistance, rel=1e-5)
        inductance = impedance.imag / (2*np.pi*f)
        assert inductance == pytest.approx(.027, rel=.01)
        assert frame["energy_J_per_m"] == pytest.approx(.5*inductance*abs(current)**2, rel=.005)
        # Nonconducting linear yoke, real permeability and one stranded winding.
        assert point["value"] == pytest.approx(np.angle(current, deg=True), abs=.01)
        assert point["complex"]["rms"] == pytest.approx(point["complex"]["amplitude"]/np.sqrt(2))
    check_magnetic_interface(a, job)


def check_magnetic_interface(a, job):
    from studio.engineering import jobs
    from studio.engineering.contracts import decode, Error

    entry = job["result"]["series"][3]
    with a.s.tx(False) as db:
        raw = jobs.get(db, job["run"])
        assert jobs.valid(raw)
        original = decode(raw["result"])["series"][3]
        assert entry["source"] == original["source"]
        assert entry["fields"][:len(original["fields"])] == original["fields"]
    fields = {f["name"]: f for f in entry["fields"]}

    def probe(key, point, name, bad=False):
        f = fields[key]
        source = dict(run=job["run"], revision=job["revision"], artifact=entry["source"]["artifact"],
                      field=key, name=name, derived=True, frame=3, mesh=f["mesh"],
                      checksum="0"*64 if bad else f["hash"])
        spec = dict(kind="profile", source=source, start_m=point)
        profile = a.call("evaluate-analysis", spec=spec)["primary"]
        return {(item["domain"], item["cell"]): item["value"] for item in profile["elements"]}

    pole = [.001, .018, 0]
    with pytest.raises(Error, match="analysis-field-unavailable"):
        probe("flux_density_phasor", pole, "x amplitude", bad=True)
    b = probe("flux_density_phasor", pole, "x amplitude")
    h = probe("magnetic_field_phasor", pole, "x amplitude")
    assert b.keys() == h.keys()
    assert len({key[0] for key in h}) == 2
    mu = np.array([b[k]/h[k] for k in h])/1.25663706212e-6
    assert mu.min() == pytest.approx(1., rel=1e-4)
    assert mu.max() == pytest.approx(250., rel=1e-4)
    j = probe("current_density_phasor", [0, 0, 0], "z amplitude")
    coil = entry["circuit"][1]
    current = abs(complex(coil["current_A"], coil["imag_current_A"]))
    assert j and all(value == pytest.approx(current*60/244e-6, rel=.001) for value in j.values())


def verify_bend(editor, run, revision):
    from studio.engineering.contracts import Error

    result = editor.call("run", run=run)["result"]
    original = result["trajectory"]
    assert original["rtd"]["counts"] == {"outlet": 2, "wall": 7}
    for name, component in (("velocity", "x"), ("vorticity", "z")):
        field = next(f for f in result["fields"] if f["name"] == name)
        source = dict(run=run, revision=revision, artifact=result["source"]["artifact"], mesh=field["mesh"],
                      field=name, name=component, derived=name == "vorticity", checksum=field["hash"])
        line = editor.call("evaluate-analysis", spec=dict(
            kind="profile", source=source, count=81,
            start_m=[.004, -.003, .003], end_m=[.004, .003, .003]))["primary"]["samples"]
        if name == "velocity":
            assert line[40]["value"] == pytest.approx(.0177, rel=.08)
        else:
            assert line[20]["value"] < -3 and line[60]["value"] > 3
    assert original["hydraulic"]["volume"] == pytest.approx(1.416e-6, rel=.0001)
    assert original["hydraulic"]["outflow"] == pytest.approx(3.25e-7, rel=.07)
    assert original["rtd"]["mean"] == pytest.approx(2.36, rel=.04)
    source = dict(run=run, revision=revision, artifact=result["source"]["artifact"])
    with pytest.raises(Error, match="analysis-source-changed"):
        editor.call("passive-reference", **dict(source, revision=revision + 1))
    control = editor.call("passive-reference", **source)
    assert control["rtd"]["counts"] == {"outlet": 9}
    assert control["rtd"]["mean"] == pytest.approx(2.22, rel=.04)
    for i, (track, ref) in enumerate(zip(original["tracks"], control["tracks"], strict=True)):
        assert track["position_m"][0] == ref["position_m"][0]
        assert ref["position_m"][-1][0] == pytest.approx(.036)
        x, y, z = track["position_m"][-1]
        if i < 7:
            # Inclined wall from (15, -2) to (23, 6) in the original sketch.
            assert y == pytest.approx(x - .017, abs=1e-7)
        else:
            assert x == pytest.approx(.036)
        assert z == pytest.approx(.003, abs=.0001)
    motion = dict(relaxation_s=.1, initial_slip_m_s=[0, 0, 0])
    with pytest.raises(Error, match="particle-reference-budget"):
        editor.call("inertial-reference", **source, inertia=dict(motion, relaxation_s=.0001))
    with pytest.raises(Error, match="analysis-source-changed"):
        editor.call("inertial-reference", **dict(source, artifact="0"*64), inertia=motion)
    short = editor.call("inertial-reference", **source, inertia=motion)
    assert short["rtd"]["counts"] == {"outlet": 9}
    assert short["rtd"]["mean"] == pytest.approx(2.4, rel=.03)
    acceleration = dict(motion, relaxation_s=.35, acceleration_m_s2=[0,0,-.01])
    impact = editor.call("inertial-reference", **source, inertia=acceleration)
    assert impact["rtd"]["counts"] == {"wall": 9}
    assert impact["release"]["inertia"] == acceleration
    new_release = dict(mode="line", first=[.004, -.0015, .003], last=[.004, .0015, .003],
                       count=3, distribution="uniform", pulses=1, seed=0, period=1, duration=4, step=.022)
    spec = dict(kind="particle-trace", source=source, release=new_release)
    replay = editor.call("evaluate-analysis", spec=spec)
    assert replay["tracking"]["rtd"]["counts"] == {"outlet": 3}
    assert [track["position_m"][-1][0] for track in replay["tracking"]["tracks"]] == pytest.approx([.036]*3)
    assert all(1.8 < track["summary"]["residence_time"] < 2.25 for track in replay["tracking"]["tracks"])
    assert replay["velocity_frames"] == [
        dict(frame=0, hash=next(row["hash"] for row in result["fields"] if row["name"] == "velocity"))
    ]
    velocity = next(row for row in result["fields"] if row["name"] == "velocity")
    flow = dict(kind="streamlines", source=dict(source, mesh=velocity["mesh"], field="velocity",
                checksum=velocity["hash"], name="Magnitude", derived=True), maximum_length_m=.06,
                count=3, start_m=new_release["first"], end_m=new_release["last"])
    spatial = editor.call("evaluate-analysis", spec=flow)
    assert spatial["source"]["evaluation"]["checksum"] == velocity["hash"]
    address = {k: v for k, v in flow["source"].items() if k not in ("name", "derived")}
    assert spatial["source"] == editor.call("nodal-statistics", **address)["statistics"]["Magnitude"]["source"]
    for streamline in spatial["lines"]:
        points = streamline["samples"]
        arc = np.array([point["distance_m"] for point in points])
        assert sum(arc == 0) == 1 and np.all(np.diff(arc) > 0)
        assert points[0]["xyz_m"][0] == pytest.approx(0, abs=1e-8)
        assert points[-1]["xyz_m"][0] == pytest.approx(.036)
        assert all(stop["status"] == "exterior" for stop in streamline["stops"])
        assert "time_s" not in points[0]
    with pytest.raises(Error, match="streamline-seed"):
        editor.call("evaluate-analysis", spec=dict(flow, start_m=[1., 1., 1.], end_m=None))
    with pytest.raises(Error, match="analysis-source-changed"):
        editor.call("evaluate-analysis", spec=dict(spec, source=dict(source, artifact="0"*64)))
    with pytest.raises(Error, match="step-limit"):
        editor.call("evaluate-analysis", spec=dict(spec, release=dict(new_release, step=1e-9)))
    assert editor.call("run", run=run)["result"]["trajectory"] == original


def test_offset_bend(tmp_path):
    with Service.blank(tmp_path / "offset-bend") as service:
        author(service, "offset-bend")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_bend(editor, job["run"], job["revision"])


def verify_cyclone(editor, job, *, verify_particles=True):
    result = job["result"]
    assert result["convergence"] == "converged"
    velocity = next(f for f in result["fields"] if f["name"] == "velocity")
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field="velocity", name="z", derived=False, mesh=velocity["mesh"], checksum=velocity["hash"])
    profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=81,
                          start_m=[-.009, 0, .004], end_m=[.009, 0, .004]))["primary"]
    assert profile["samples"][40]["value"] == pytest.approx(.058, abs=.006)
    assert profile["samples"][70]["value"] < -.035
    circles = []
    for radius in (.004, .006):
        arc = dict(plane="xy", radius_m=radius, start_deg=0, stop_deg=360, tangential=True)
        circular = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                               start_m=[0, 0, .004], count=129, arc=arc))["primary"]
        circles.append(circular["line_statistics"]["integral"])
    np.testing.assert_allclose(circles, [-.00108, -.00184], rtol=.06)
    ports = []
    for kind in ("spf.inlet", "spf.outlet"):
        boundary = next(row for row in editor.science()["rows"] if row["kind"] == kind)
        report = editor.call("evaluate-analysis", spec=dict(kind="integral", source=source,
                             level="boundary", entities=boundary["selection"]["entities"], revolved=False))
        ports.append(report["outward"]["value"])
    # No slip at the inlet rim reduces the realised mean below the speed target.
    assert ports[0] == pytest.approx(-4.81e-6, rel=.02)
    assert ports[1] == pytest.approx(-ports[0], rel=.002)
    if verify_particles:
        assert result["trajectory"]["rtd"]["counts"] == {"wall": 9}
        passive = editor.call("passive-reference", run=job["run"], revision=job["revision"],
                              artifact=result["source"]["artifact"])
        assert passive["rtd"]["counts"]["outlet"] >= 1


def test_cyclone(tmp_path):
    with Service.blank(tmp_path / "cyclone") as service:
        author(service, "cyclone")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        assert mesh["result"]["stats"]["min_quality"] > .1
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        assert "trajectory" in job["result"]
        verify_cyclone(editor, job)


def verify_conjugate_plate(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    data = {f["name"]: f for f in result["fields"]}
    fluid, = data["velocity"]["regions"]
    assert len(data["temperature"]["regions"]) >= 2
    assert data["pressure"]["regions"] == [fluid]
    assert data["velocity"]["layout"] == "Elmer fluid domain"
    t = data["temperature"]
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field="temperature", name="temperature", derived=False, mesh=t["mesh"], checksum=t["hash"])
    rows = editor.science()["rows"]
    sets = {row["kind"]: row["selection"]["entities"] for row in rows
            if row["kind"] in ("spf.inlet", "spf.outlet", "ht.heatflux")}

    def integral(kind):
        return editor.call("evaluate-analysis", spec=dict(kind="integral", level="boundary",
                           entities=sets[kind], source=source, revolved=False))

    inlet, outlet = (integral(kind)["port"] for kind in ("spf.inlet", "spf.outlet"))
    assert inlet["mixed_K"] == pytest.approx(300, abs=1e-6)
    assert outlet["mixed_K"] == pytest.approx(300.88, abs=.05)
    assert outlet["outward_m3_s"] == pytest.approx(-inlet["outward_m3_s"], rel=.002)
    carried = 998.2 * 4182 * outlet["outward_m3_s"] * (outlet["mixed_K"] - inlet["mixed_K"])
    reaction = result["thermal_reaction"]
    assert reaction["boundaries"] == sets["spf.inlet"]
    assert .65 < reaction["outward_W"] < .84
    assert carried + reaction["outward_W"] == pytest.approx(1800 * integral("ht.heatflux")["measure"], rel=.02)
    path = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=81,
                       start_m=[.018,.003,-.002], end_m=[.018,.003,.004]))["primary"]
    assert len([r for r in path["samples"] if r["value"] is not None]) == 81
    assert path["samples"][0]["value"] > path["samples"][-1]["value"] + 1.5


def test_pin_insert(tmp_path):
    from studio.engineering import foam

    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    folder = tmp_path / "pin-insert"
    values = []
    sources = []
    with Service.blank(folder) as service:
        author(service, "pin-insert")
        a = Author(service)
        study = a.science()["study"]
        for size in (.00105, .00155):
            if values:
                a.edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=size)
            job = run_job(a, "solve-foam", study=study)
            result = a.call("run", run=job["run"])["result"]
            report = result["foam"]
            assert report["mesh_check"]["status"] == "passed"
            balance = report["flow_balance"]
            assert balance["unit"] == "m^3/s"
            np.testing.assert_allclose([port["outward"] for port in balance["boundaries"]],
                                       [-2.16e-7, 2.16e-7], rtol=1e-6)
            assert abs(balance["net_outward"]) < 1e-12
            address = {k: result["source"][k] for k in ("run", "revision", "artifact")}
            sources.append(address)
            cut = a.call("evaluate-analysis", spec=dict(kind="cells", source=address, expressions=["speed", "p"],
                         view=dict(index=0, normal=2, percent=50, palette="Viridis", edges=False)))["cells"]
            assert cut["section"]["polygons"] and cut["rows"][0]["maximum"]["value"] > .006
            wall = next(row for row in report["wall"]["boundaries"] if row["label"] == "Centre pin")
            assert wall["measure"] == pytest.approx(2*np.pi*.00125*.006, rel=.06)
            friction = a.call("evaluate-analysis", spec=dict(kind="wall", source=address, boundary=wall["boundary"],
                              quantity="skin_friction", reference_speed_m_s=.006))
            assert friction["mesh"] and friction["count"] == wall["faces"]
            triangles = np.asarray(friction["mesh"]["faces"])[:, 1:]
            xyz = np.asarray(friction["mesh"]["points"])[triangles]
            triangulated_area = np.linalg.norm(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]), axis=1).sum()/2
            assert wall["measure"] == pytest.approx(triangulated_area, rel=1e-12)
            values.append((report["cells"], balance["pressure_drop_Pa"], friction["statistics"]["mean"]))
        selection = dict(region="internal", metric="skewness", minimum=.5, maximum=.8)
        displayed = a.call("mesh-face-range", **sources[1], **selection, reference=sources[0])
        fine_mesh = a.call("mesh-face-range", **sources[0], **selection)
        assert displayed["reference"]["cell_hash"] == fine_mesh["cell_hash"]
        assert displayed["reference"]["count"] == fine_mesh["count"]
        assert displayed["reference"]["total"] == fine_mesh["total"]
        assert "faces" not in displayed["reference"]
        invalid = a.call("mesh-face-range", **sources[1], **selection,
                         reference=dict(sources[0], artifact="f"*64))
        assert invalid["reference_issue"]["error"] == "analysis-source-changed"
        assert invalid["count"] == displayed["count"]
    fine, coarse = values
    assert 0 < coarse[0] < fine[0] < 20000
    np.testing.assert_allclose([fine[1], coarse[1]], [.21192, .18950], rtol=.045)
    np.testing.assert_allclose([fine[2], coarse[2]], [.24554, .21487], rtol=.07)


def test_conjugate_plate(tmp_path):
    with Service.blank(tmp_path / "conjugate-plate") as service:
        author(service, "conjugate-plate")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        assert mesh["result"]["stats"]["min_quality"] > .1
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_conjugate_plate(editor, job)


def test_capillary_jacket(tmp_path):
    with Service.blank(tmp_path/"capillary-jacket") as service:
        author(service, "capillary-jacket")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        study = view["study"]

        def solve():
            job = run_job(editor, "compute", study=study, mesh=mesh["run"])
            result = job["result"]
            assert result["source"]["mesh_hash"] == mesh["result"]["artifact"]
            balance = result["elmer_balance"]
            assert balance["revolved"] and balance["density_kg_m3"] == 1000
            ports = {port["label"]: port for port in balance["boundaries"]}
            feed, drain = ports["Coolant feed"], ports["Coolant return"]
            assert feed["mixed_K"] == pytest.approx(300)
            assert feed["outward"] == pytest.approx(-drain["outward"], rel=1e-5)
            advected = 1000*4200*drain["outward"]*(drain["mixed_K"]-feed["mixed_K"])
            reaction = result["thermal_reaction"]["outward_W"]
            assert advected + reaction == pytest.approx(1000*2*np.pi*.004*.02, rel=.015)
            print(f"Coolant return {drain['outward']*1e6:.6f} mL/s at {drain['mixed_K']:.6f} K, "
                  f"advected {advected:.6f} W, inlet reaction {reaction:.6f} W")
            return drain

        baseline = solve()
        assert baseline["outward"] == pytest.approx(2.72e-7, rel=.02)
        assert baseline["mixed_K"] == pytest.approx(300.42, abs=.006)
        editor.edit("parameters", rows=[dict(name="boreRadius", expr="4[mm]"), dict(name="wallRadius", expr="6[mm]"),
                                         dict(name="jacketRadius", expr="10[mm]"), dict(name="sleeveLength", expr="20[mm]"),
                                         dict(name="drivePressure", expr="0.4[Pa]"), dict(name="boreHeatFlux", expr="1000[W/m^2]")])
        more = solve()
        assert more["outward"] == pytest.approx(2*baseline["outward"], rel=1e-5)
        assert 300 < more["mixed_K"] < baseline["mixed_K"]-.1


def verify_twin_driver(editor, job):
    frames = job["result"]["series"]
    frame = frames[-1]
    pressure = next(f for f in frame["fields"] if f["name"] == "acoustic_phasor")
    source = dict(run=job["run"], revision=job["revision"], artifact=frame["source"]["artifact"],
                  frame=pressure["frame"], field=pressure["name"], checksum=pressure["hash"],
                  mesh=pressure["mesh"], derived=True, name="Magnitude")
    spec = dict(kind="profile", source=source, exterior_tag=frame["exterior"][0]["tag"],
                start_m=[0, 0, 0], count=73,
                arc=dict(radius_m=2, plane="zx", start_deg=-180, stop_deg=180, plot="polar"))
    report = editor.call("evaluate-analysis", spec=dict(spec, directivity=dict(normalization="axis")))
    assert [s["frequency_Hz"] for s in report["spectra"]] == [400, 700, 1000]
    for entry, spectrum, side in zip(frames, report["spectra"], (-3.14, -8.89, -17.56), strict=True):
        values = np.asarray(spectrum["relative_dB"])
        assert spectrum["reference_Pa"] == pytest.approx(abs(complex(*entry["exterior"][0]["pressure_Pa"])))
        assert values[54] == pytest.approx(side, abs=.15)
        np.testing.assert_allclose(values, values[::-1], atol=.05)
    curve = editor.call("evaluate-analysis", spec=spec)["primary"]
    np.testing.assert_allclose([s["value"] for s in curve["samples"]], report["spectra"][-1]["pressure_Pa"])


def test_twin_driver(tmp_path):
    with Service.blank(tmp_path / "twin-driver") as service:
        author(service, "twin-driver")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_twin_driver(editor, job)


def verify_cold_plate(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    labels = {node["kind"]: node["label"] for node in editor.call("snapshot")["nodes"]}
    assert labels["physics.ht"] == "Heat Transfer in Fluids" and labels["ht.solid"] == "Fluid heat transport"
    fields = {row["name"]: row for row in result["fields"]}
    source = dict(run=job["run"], artifact=result["source"]["artifact"], revision=job["revision"],
                  field="temperature", mesh=fields["temperature"]["mesh"],
                  checksum=fields["temperature"]["hash"], name="temperature", derived=False)
    selection = {r["kind"]: r["selection"]["entities"] for r in editor.science()["rows"]
                 if r["kind"] in ("spf.inlet", "spf.outlet", "ht.heatflux") and r["selection"]}

    def read(kind):
        return editor.call("evaluate-analysis", spec=dict(kind="integral", source=source, level="boundary",
                                                          entities=selection[kind], revolved=False))

    fins = read("ht.heatflux")
    assert fins["measure"] == pytest.approx(.004*.03*2)
    assert not fins.get("port")
    inlet = read("spf.inlet")["port"]
    outlet = read("spf.outlet")
    port = outlet["port"]
    assert port["normal"] == "+X" and not port["bidirectional"]
    assert port["velocity_hash"] == fields["velocity"]["hash"]
    assert port["outward_m3_s"] == pytest.approx(-inlet["outward_m3_s"], rel=1e-6)
    assert inlet["mixed_K"] == pytest.approx(293.15)
    assert port["mixed_K"] == pytest.approx(293.79, abs=.025)
    assert outlet["mean"] < port["mixed_K"]
    power = port["outward_m3_s"]*998.2*4182*(port["mixed_K"]-inlet["mixed_K"])
    assert power == pytest.approx(500*fins["measure"], rel=.005)
    profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                          start_m=[.036, -.003, .002], end_m=[.036, .003, .002], count=81))
    assert profile["primary"]["line_statistics"]["max_absolute"] == pytest.approx(293.85, abs=.025)


def test_cold_plate(tmp_path):
    with Service.blank(tmp_path/"cold-plate") as service:
        author(service, "cold-plate")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_cold_plate(editor, job)
        assert verify_isotherm(editor, job) > 0


def verify_isotherm(editor, job):
    import json
    from web.scene import Scene, render_data
    result = job["result"]
    temperature = next(row for row in result["fields"] if row["name"] == "temperature")
    surface = dict(normal=[1,0,0], position=.5, level=293.6, outline=True, contours=0)
    request = Scene(op="scene", version=1, project=editor.s.project, run=job["run"], revision=job["revision"],
                    artifact=result["source"]["artifact"], cut=surface)
    packet = render_data(editor.s, request)
    start = 4 + int.from_bytes(packet[:4], "little")
    meta = json.loads(packet[4:start])
    assert meta["source"]["quantity"]["field"] == "T"
    assert meta["plotEvaluation"] == dict(field="temperature", checksum=temperature["hash"],
                                           name="temperature", derived=False)
    assert meta["cut"] == surface and meta["section"]["level"] == 293.6
    n = meta["points"]
    triangles = np.frombuffer(packet, "<i4", 3*meta["triangles"], start+32*n).reshape(-1, 3)
    values = np.frombuffer(packet, "<f8", n, start+24*n)
    np.testing.assert_equal(values[triangles], 293.6)
    xyz = np.frombuffer(packet, "<f8", 3*n, start).reshape(-1, 3)
    a, b, c = xyz[triangles].transpose(1,0,2)
    area = np.linalg.norm(np.cross(b-a, c-a), axis=1).sum()/2
    assert area == pytest.approx(meta["section"]["area"], rel=1e-12)
    return area


def verify_thermal_flexure(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    fields = {r["name"]: r for r in result["fields"]}

    def sample(field, name, **points):
        descriptor = fields[field]
        source = dict(run=job["run"], artifact=result["source"]["artifact"], revision=job["revision"],
                      field=field, mesh=descriptor["mesh"], checksum=descriptor["hash"], name=name,
                      derived=False)
        report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, **points))
        return [r["value"] for r in report["primary"]["samples"]]

    path = sample("displacement", "x", start_m=[0,.003,.001], end_m=[0,-.003,.001],
                  via_m=[[.027,.003,.001],[.030,0,.001],[.027,-.003,.001]], count=157)
    assert all(v is not None for v in path)
    np.testing.assert_allclose(np.array(path)[[0,67,78,89,156]]*1e6, [0,23,14.17,2.65,0], atol=.12)
    nose = [.034, 0, .001]
    # By Y reflection the temperature and its reflection sum to the two rail temperatures.
    assert sample("temperature", "temperature", start_m=nose)[0] == pytest.approx(313.15, abs=.04)
    u = np.array([sample("displacement", axis, start_m=nose)[0] for axis in "xyz"])*1e6
    np.testing.assert_allclose(u, [16., -65.25, 0.], atol=.25, rtol=0)
    for y, end in ((.003, -41.4), (-.003, -44.15)):
        rail = sample("displacement", "y", start_m=[0,y,.001], end_m=[.028,y,.001], count=57)
        assert all(x is not None for x in rail) and abs(rail[0]) < 1e-10
        assert rail[-1]*1e6 == pytest.approx(end, abs=.25)


def test_thermal_flexure(tmp_path):
    with Service.blank(tmp_path/"flexure") as service:
        author(service, "thermal-flexure")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_thermal_flexure(editor, job)


def verify_gas_mixer(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    field = next(f for f in result["fields"] if f["name"] == "concentration")
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field=field["name"], mesh=field["mesh"], checksum=field["hash"], name=field["name"], derived=False)
    selection = {r["kind"]: r["selection"]["entities"] for r in editor.science()["rows"]
                 if r["kind"] in ("spf.inlet", "spf.outlet")}
    assert len(selection["spf.inlet"]) == 2

    def flow(kind):
        return editor.call("evaluate-analysis", spec=dict(kind="integral", source=source, level="boundary",
                           entities=selection[kind], revolved=False))["port"]

    feeds, outlet = flow("spf.inlet"), flow("spf.outlet")
    assert not feeds["bidirectional"] and not outlet["bidirectional"]
    assert outlet["outward_m3_s"] == pytest.approx(2.07e-6, rel=.02)
    assert outlet["outward_m3_s"] == pytest.approx(-feeds["outward_m3_s"], rel=1e-6)
    assert outlet["advective_mol_s"] == pytest.approx(-feeds["advective_mol_s"], rel=.002)
    assert outlet["mixed_mol_m3"] == pytest.approx(.05, abs=.0001)
    for x, half_width, spread in [(.018, .005, .045), (.04, .004, .0255)]:
        profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                              start_m=[x, -half_width, .002], end_m=[x, half_width, .002], count=81))
        stats = profile["primary"]["line_statistics"]
        assert stats["standard_deviation"] == pytest.approx(spread, rel=.03)
        assert stats["mean"] == pytest.approx(.05, abs=.0005)
    means = {}
    for name in ("diffusive_flux", "convective_flux", "species_flux"):
        field = next(f for f in result["fields"] if f["name"] == name)
        flux = dict(source, field=name, name="y", checksum=field["hash"], derived=True)
        profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=flux,
                              start_m=[.018, -.005, .002], end_m=[.018, .005, .002], count=81))
        means[name] = profile["primary"]["line_statistics"]["mean"]
    assert means["diffusive_flux"] == pytest.approx(-.0001, rel=.03)
    assert means["species_flux"] == pytest.approx(-.00031, rel=.04)
    assert means["species_flux"] == pytest.approx(means["diffusive_flux"] + means["convective_flux"])


def test_gas_mixer(tmp_path):
    with Service.blank(tmp_path/"gas-mixer") as service:
        author(service, "gas-mixer")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_gas_mixer(editor, job)


def test_guide_design(tmp_path):
    from studio.engineering.contracts import Error

    with Service.blank(tmp_path/"guide") as service:
        author(service, "light-guide")
        editor = Author(service)
        info = editor.science()
        design = info["optical_design"]
        assert [p["name"] for p in design["parameters"]] == ["wallReflectance"]
        detector, = design["detectors"]
        settings = dict(info["optical"], study=info["study"])
        bound = dict(name="wallReflectance", lower=.8, upper=.98)
        search = dict(bounds=[bound], detector=detector["id"], goal="target", target_W=.5,
                      evaluations=18, packets=4000, tolerance=.005)
        for change, code in [(dict(bounds=[dict(bound, name="rise")]), "optical-design-parameter"),
                             (dict(bounds=[dict(bound, upper=1.01)]), "optical-design-bounds"),
                             (dict(bounds=[dict(bound, upper=.92)]), "optical-design-bounds"),
                             (dict(packets=52000), "optical-design-budget")]:
            with pytest.raises(Error, match=code):
                editor.edit("configure-optics", **dict(settings, search=dict(search, **change)))
        editor.edit("configure-optics", **dict(settings, search=search))
        job = run_job(editor, "trace-rays", study=info["study"])
        report = job["result"]["optical"]
        result = report["search"]
        assert result["units"] == {"wallReflectance": "1"}
        assert result["converged"] and 4 < result["evaluations"] <= 18
        assert result["history"][0]["parameters"]["wallReflectance"] == pytest.approx(.94)
        assert result["history"][0]["power_W"] == pytest.approx(.622, abs=.015)
        assert .89 < result["optimum"]["parameters"]["wallReflectance"] < .93
        assert result["optimum"]["power_W"] == pytest.approx(.5, abs=.01)
        assert result["optimum"]["power_W"] == report["detectors"][0]["power"]
        assert result["optimum"]["packets"] == 96000
        assert abs(report["balance"]["closure_W"]) < 1e-10
    with Service(tmp_path/"guide") as service:
        editor = Author(service)
        assert editor.science()["optical_design"]["parameters"][0]["value"] == .94
        assert editor.science()["optical"]["search"] == search
        assert editor.call("run", run=job["run"])["result"]["optical"] == report


def trough_power(height):
    """Independent aperture-width integral in mm, using symmetry and a collimated beam."""
    width = 0.
    # The central 10 mm of the input hits the back of the receiver directly.
    for left in range(5, 40, 5):
        right = left + 5
        slope = (left + right) / 88
        # Invert the ray from y=m*x-left*right/88 reflected along (-2m,1-m²).
        def incoming(x_receiver):
            return (x_receiver * (1 - slope**2) + 2*slope*(height + left*right/88)) / (1 + slope**2)
        width += max(0., min(right, incoming(5)) - max(left, incoming(-5)))
    return 1.6 * .94 * width / 40


def check_receiver(a, job, height):
    result = job["result"]
    report = result["optical"]
    detector, = report["detectors"]
    expected = trough_power(height)
    assert detector["area_m2"] == pytest.approx(.01*.02)
    assert abs(detector["power"]-expected) < 4*detector["standard_error"] < .02
    assert abs(report["balance"]["closure_W"]) < 1e-10
    source = dict(run=job["run"], artifact=result["artifact"])
    bands = a.call("optical-spectrum", detector=0, **source)
    assert len(bands["boundaries"]) == 1
    assert sum(bands["band_W"]) == pytest.approx(detector["power"])
    spec = dict(kind="photochemistry", source=dict(source, revision=job["revision"]),
                boundaries=bands["boundaries"], duration_s=10, reaction="A to B", species="Film A",
                spectrum="450 0.2 0.5\n630 0.2 0.5", profile_source="Synthetic tutorial example",
                conditions="Uniform active coating", physical_spectrum=True, use_band_centres=False)
    film = a.call("evaluate-analysis", spec=spec)
    # 10 seconds, 0.2 mol/mol yield and a species share of 0.5.
    amount = np.dot(bands["band_W"], [450.,630.]) * 1e-9 / (6.62607015e-34*299792458*6.02214076e23)
    assert film["surface"]["area_m2"] == pytest.approx(.0002)
    assert film["total_mol"] == pytest.approx(amount, rel=1e-10, abs=0)


def test_solar_trough(tmp_path):
    with Service.blank(tmp_path/"solar-trough") as service:
        author(service, "solar-trough")
        a = Author(service)
        study = a.science()["study"]
        initial = run_job(a, "trace-rays", study=study)
        check_receiver(a, initial, 22)
        a.edit("parameters", rows=[dict(name="receiverHeight", expr="25[mm]"),
                                   dict(name="halfStrip", expr="5[mm]"), dict(name="mirrorR", expr="0.94"),
                                   dict(name="sag", expr="25[mm]/88")])
        a.prepare()
        info = a.science()
        rows = [n for n in info["rows"] if n.get("review")]
        assert len(rows) == 4 and info["diagnostics"]
        for node in rows:
            assert not node.get("assignment") and not node["selection"]["entities"]
            review = node["review"]
            if node["label"] in ("Black receiver", "Active underside"):
                assert review["translation_m"] == [0., .003, 0.]
            assert len(review["preview"]) == len(review["entities"])
            a.edit("assign", kind=node["kind"], node=node["node"], variant=node.get("variant"),
                   fields=node["fields"], build=a.shape["build"], numbers=review["preview"])
        assert not a.science()["diagnostics"]
        check_receiver(a, run_job(a, "trace-rays", study=study), 25)
        check_receiver(a, initial, 22)


def verify_sleeve(a, job):
    result = job["result"]
    flow = result["elmer_balance"]
    assert result["convergence"] == "converged" and flow["revolved"]
    assert abs(flow["net_outward"]) < 1e-12
    rate = sum(max(0., edge["outward"]) for edge in flow["boundaries"])
    assert rate * 60e6 == pytest.approx(1.82, rel=.01)  # mL/min

    def profile(field, quantity, start, end):
        descriptor = next(f for f in result["fields"] if f["name"] == field)
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      name=quantity, field=field, checksum=descriptor["hash"], mesh=descriptor["mesh"],
                      derived=field in ("dynamic_pressure", "total_pressure"))
        spec = dict(kind="profile", source=source, count=109, start_m=start, end_m=end)
        report = a.call("evaluate-analysis", spec=spec)["primary"]
        return np.array([sample["value"] for sample in report["samples"]])

    speed = profile("velocity", "y", [.004,.018,0], [.005,.018,0])
    pressure = profile("pressure", "pressure", [.0045,0,0], [.0045,.036,0])
    density = flow["density_kg_m3"]
    assert density == pytest.approx(870.)
    assert rate*density*1e6 == pytest.approx(26.4, rel=.01)
    dynamic = profile("dynamic_pressure", "dynamic_pressure", [.0045,0,0], [.0045,.036,0])
    total = profile("total_pressure", "total_pressure", [.0045,0,0], [.0045,.036,0])
    np.testing.assert_allclose(total - pressure, dynamic, atol=1e-13)
    assert dynamic[54] == pytest.approx(.5*density*speed[54]**2, rel=.01)
    assert pressure[36] - pressure[72] == pytest.approx(9.30, abs=.1)
    # Local annular Poiseuille solution away from both shoulders. Measure the
    # pressure gradient in the central 6 mm to exclude expansion/entry losses.
    grad = np.polyfit(np.arange(45,64)/3000, pressure[45:64], 1)[0]
    inner, outer = .004, .005
    r = np.linspace(inner, outer, len(speed))
    expected = -grad/(4*.06)*(outer**2-r**2-(outer**2-inner**2)*np.log(outer/r)/np.log(outer/inner))
    return rate, np.linalg.norm(expected-speed)/np.linalg.norm(expected)


def verify_pressure_comparison(a, archived):
    result = archived["result"]
    descriptor = next(f for f in result["fields"] if f["name"] == "pressure")
    source = dict(run=archived["run"], revision=archived["revision"], artifact=result["source"]["artifact"],
                  field="pressure", name="pressure", derived=False, mesh=descriptor["mesh"], checksum=descriptor["hash"])
    entry, = a.call("analysis-references", source=source)["references"]
    spec = dict(kind="profile", source=source, count=109, reference=entry["source"], comparison_view="difference",
                start_m=[.0045,0,0], end_m=[.0045,.036,0])
    report = a.call("evaluate-analysis", spec=spec)
    assert report["coverage"] == 109
    assert report["comparison"][0]["relative_percent"] is None
    assert report["comparison"][-1]["difference"] == pytest.approx(.00356, abs=.001)
    assert report["relative_l2_percent"] < .05
    assert report["primary"]["drop"]["initial"] == pytest.approx(12., abs=.01)


def test_metering_sleeve(tmp_path):
    with Service.blank(tmp_path/"sleeve") as service:
        author(service, "metering-sleeve")
        a = Author(service)
        a.shape = info = a.science()
        size = next(row["node"] for row in info["rows"] if row["kind"] == "mesh.size")

        def solve():
            mesh = run_job(a, "generate-mesh", component=info["component"])
            return run_job(a, "compute", study=info["study"], mesh=mesh["run"])

        coarse = solve()
        a.assign("mesh.size", node=size, hmax=".12[mm]", hmin=".06[mm]", hcurve=".2")
        fine_rate, fine_error = verify_sleeve(a, solve())
        archived = a.call("run", run=coarse["run"])
        rate, error = verify_sleeve(a, archived)
        verify_pressure_comparison(a, archived)
        assert fine_rate == pytest.approx(rate, rel=.005, abs=0)
        assert fine_error < .015 and fine_error < error < .03


def adapter_profiles(a, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    profiles = []
    for field, name, start, end in (("stress", "Hoop", [.010,.012,0], [.016,.012,0]),
                                     ("displacement", "x", [.01,0,0], [.01,.072,0])):
        descriptor = next(f for f in result["fields"] if f["name"] == field)
        assert name in result["quantity_names"][field]
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      name=name, field=field, checksum=descriptor["hash"], mesh=descriptor["mesh"], derived=False)
        spec = dict(kind="profile", source=source, count=73, start_m=start, end_m=end)
        report = a.call("evaluate-analysis", spec=spec)["primary"]
        profiles.append(np.array([v["value"] for v in report["samples"]]))
    return np.array(profiles)


def check_adapter(full, half):
    hoop, radial = full
    r = np.linspace(.010,.016,73)
    reference = 6e6*.010**2/(.016**2-.010**2)*(1+.016**2/r**2)
    np.testing.assert_allclose(hoop, reference, rtol=.015)
    assert radial[12] == pytest.approx(.78e-6, rel=.015)
    assert radial[42] == pytest.approx(.58e-6, rel=.015)
    np.testing.assert_allclose(half, full/2, rtol=1e-5)


def test_pressure_adapter(tmp_path):
    path = tmp_path/"adapter"
    with Service.blank(path) as service:
        author(service, "pressure-adapter")
        a = Author(service)

        def solve():
            info = a.science()
            assert not info["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=info["component"])
            return run_job(a, "compute", study=info["study"], mesh=mesh["run"])["run"]

        full = solve()
        a.edit("parameters", rows=[dict(name="borePressure", expr="3[MPa]"), dict(name="wall", expr="6[mm]"),
                                   dict(name="barrelR", expr="10[mm]+wall"), dict(name="collarR", expr="24[mm]")])
        a.prepare()
        half = solve()
    with Service(path) as service:
        a = Author(service)
        check_adapter(*(adapter_profiles(a, a.call("run", run=key)) for key in (full, half)))
        compare_adapter_strain(a, full, half)


def compare_adapter_strain(a, full, half):
    job = a.call("run", run=full)
    strain = next(f for f in job["result"]["fields"] if f["name"] == "small_strain")
    source = dict(run=full, revision=job["revision"], artifact=job["result"]["source"]["artifact"],
                  name="Hoop", field=strain["name"], checksum=strain["hash"], mesh=strain["mesh"], derived=True)
    reference, = a.call("analysis-references", source=source)["references"]
    assert reference["source"]["run"] == half
    spec = dict(kind="profile", source=source, reference=reference["source"], count=73,
                start_m=[.01,.012,0], end_m=[.016,.012,0])
    report = a.call("evaluate-analysis", spec=spec)
    assert report["coverage"] == 73
    assert report["relative_l2_percent"] == pytest.approx(50, abs=.001)


def heater_readings(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    balance = result["elmer_balance"]
    assert balance["revolved"] and abs(balance["net_outward"]) < 1e-12
    inlet, = [row for row in balance["boundaries"] if row["outward"] < -1e-12]
    outlet, = [row for row in balance["boundaries"] if row["outward"] > 1e-12]
    assert (inlet["label"], outlet["label"]) == ("Oil supply", "Oil return")
    assert inlet["mixed_K"] == pytest.approx(300.)
    assert outlet["outward"]*6e7 == pytest.approx(3.92, abs=.04)
    assert outlet["mixed_K"] == pytest.approx(302.46, abs=.03)
    field = next(f for f in result["fields"] if f["name"] == "temperature")
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field=field["name"], name=field["name"], checksum=field["hash"], mesh=field["mesh"], derived=False)

    def profile(start, end):
        spec = dict(kind="profile", source=source, start_m=start, end_m=end, count=109)
        samples = editor.call("evaluate-analysis", spec=spec)["primary"]["samples"]
        return np.array([p["value"] for p in samples])

    film = profile([.006,.01,0], [.006,.038,0])
    returning = profile([.005,.048,0], [.0085,.048,0])
    assert returning.min() < outlet["mixed_K"] < returning.max()
    assert film.max() == pytest.approx(303.5, abs=.06)
    assert film.max() > film[-1] + .2
    supplied = 2*np.pi*.006*.028*250
    adv = next(f for f in result["fields"] if f["name"] == "heat_advection")
    src = dict(source, field=adv["name"], name=adv["name"], checksum=adv["hash"], derived=True)
    advected = editor.call("evaluate-analysis", spec=dict(kind="integral", source=src, level="domain",
                                                         entities=[], revolved=True))
    assert advected["integral_unit"] == "W"
    assert advected["integral"] == pytest.approx(supplied, rel=.015)
    carried = 870*1900*outlet["outward"]*(outlet["mixed_K"]-inlet["mixed_K"])
    return abs(carried/supplied - 1)


def test_oil_heater(tmp_path):
    path = tmp_path/"heater"
    with Service.blank(path) as service:
        author(service, "oil-heater")
        editor = Author(service)
        editor.shape = info = editor.science()
        size = next(row["node"] for row in info["rows"] if row["kind"] == "mesh.size")
        runs = []
        for h in (None, ".15[mm]"):
            if h:
                editor.assign("mesh.size", node=size, hmax=h, hmin=".06[mm]", hcurve=".2")
            mesh = run_job(editor, "generate-mesh", component=info["component"])
            runs.append(run_job(editor, "compute", study=info["study"], mesh=mesh["run"])["run"])
        material = next(row["node"] for row in editor.science()["rows"] if row["kind"] == "material")
        editor.assign("material", [1], node=material, rho="870", mu="oilViscosity(T)", k=".135", Cp="1900")
        assert editor.science()["mesh"] == mesh["run"]
        viscous = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])["run"]
    with Service(path) as service:
        editor = Author(service)
        coarse_job, fine_job = (editor.call("run", run=run) for run in runs)
        coarse, fine = (heater_readings(editor, job) for job in (coarse_job, fine_job))
        assert fine < .005 and fine < coarse < .01
        verify_oil_viscosity(editor, fine_job, editor.call("run", run=viscous))


def verify_oil_viscosity(editor, baseline, variable):
    result = variable["result"]
    assert baseline["result"]["source"]["mesh_hash"] == result["source"]["mesh_hash"]
    assert result["convergence"] == "converged"
    viscosity = next(field for field in result["fields"] if field["name"] == "dynamic_viscosity")
    assert viscosity["dimension"] == 2 and viscosity["unit"] == "Pa*s"
    law = next(item for item in result["thermal_laws"] if item["property"] == "mu")
    assert law["valid_interval_K"] == [295., 320.]
    temperature = result["statistics"]["temperature"]["temperature"]
    stats = result["statistics"]["dynamic_viscosity"]["dynamic_viscosity"]
    knots_K, knots_mu = [295., 300., 310., 320.], [.075, .065, .045, .033]
    assert stats["minimum"] == pytest.approx(np.interp(temperature["maximum"], knots_K, knots_mu), abs=1e-9)
    assert stats["maximum"] == pytest.approx(np.interp(temperature["minimum"], knots_K, knots_mu), abs=1e-9)
    source = dict(run=variable["run"], revision=variable["revision"], artifact=result["source"]["artifact"],
                  field=viscosity["name"], name=viscosity["name"], checksum=viscosity["hash"],
                  mesh=viscosity["mesh"], derived=True)
    profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                          start_m=[.0061, .024, 0], end_m=[.0072, .024, 0], count=33))["primary"]
    assert profile["samples"][0]["value"] < profile["samples"][-1]["value"]
    flow = result["elmer_balance"]
    assert flow["revolved"] and abs(flow["net_outward"]) < 1e-12
    feed, = [row for row in flow["boundaries"] if row["label"] == "Oil supply"]
    drain, = [row for row in flow["boundaries"] if row["label"] == "Oil return"]
    control, = [row for row in baseline["result"]["elmer_balance"]["boundaries"] if row["label"] == "Oil return"]
    assert drain["outward"] > control["outward"]
    assert drain["mixed_K"] < control["mixed_K"]
    heat = 870*1900*drain["outward"]*(drain["mixed_K"]-feed["mixed_K"])
    assert heat == pytest.approx(2*np.pi*.006*.028*250, rel=.01)
    print("Oil tutorial: constant and variable mL/min", control["outward"]*6e7, drain["outward"]*6e7,
          "viscosity minimum", stats["minimum"], "mixed temperature", drain["mixed_K"], "heat W", heat)


def ion_throat_profiles(editor, job, bias):
    result = job["result"]
    assert result["convergence"] == "converged"
    series = {}
    for field in result["fields"]:
        name = field["name"]
        if name not in ("concentration", "phil", "ion_flux", "diffusive_flux", "migration_flux"):
            continue
        vector = name.endswith("_flux")
        src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                   mesh=field["mesh"], checksum=field["hash"], field=name,
                   name="y" if vector else name, derived=vector)
        profile = editor.call("evaluate-analysis", spec=dict(kind="profile", source=src,
                              start_m=[0,0,0], end_m=[0,.0024,0], count=121))["primary"]
        series[name] = np.array([r["value"] for r in profile["samples"]])
    # In a uniform electrolyte phi is harmonic. The exponential function of
    # phi below gives a total flux proportional to grad(phi) everywhere,
    # including through the tapered entries and insulated sidewalls.
    beta = 96485.33212/(8.314462618*298.15)
    reference = 1 + np.expm1(beta*series["phil"])/np.expm1(beta*bias)
    deviation = np.max(abs(reference-series["concentration"]))
    print(bias, deviation, flush=True)
    assert deviation < 3.e-4
    ion = series["ion_flux"]*1.e6
    np.testing.assert_allclose(ion, (series["diffusive_flux"]+series["migration_flux"])*1.e6, atol=1e-8)
    assert (series["diffusive_flux"] < 0).all() and (series["migration_flux"] > 0).all()
    if bias == .05:
        assert ion.min() > 0 and ion[60] == pytest.approx(2.642, abs=.005)
        assert ion[60]/ion[0] == pytest.approx(10.83, abs=.05)
    else:
        assert ion.max() < 0 and ion[60] == pytest.approx(-.698, abs=.005)
    return ion[60]


def test_ion_throat(tmp_path):
    with Service.blank(tmp_path/"aperture") as service:
        author(service, "ion-throat")
        editor = Author(service)
        info = editor.science()
        mesh = run_job(editor, "generate-mesh", component=info["component"])
        strong = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])
        editor.edit("parameters", rows=[dict(name="throatR", expr="140[um]"), dict(name="bias", expr="10[mV]"),
                                        dict(name="diffusivity", expr="1.5e-9[m^2/s]"), dict(name="bathT", expr="298.15[K]")])
        assert editor.science()["mesh"] == mesh["run"]
        weak = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])
        ion_throat_profiles(editor, weak, .01)
        ion_throat_profiles(editor, editor.call("run", run=strong["run"]), .05)


def test_sleeve_cell(tmp_path):
    with Service.blank(tmp_path/"jacket") as service:
        author(service, "sleeve-cell")
        a = Author(service)
        info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        full = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        a.edit("assign", kind="mp.ech", variant="electrolyte", build=info["build"], fields={})
        assert a.science()["mesh"] == mesh["run"]
        ohmic = run_job(a, "compute", study=info["study"], mesh=mesh["run"])

        def profile(job, name="temperature", start=(.004, 0), end=(.004, .016), count=161):
            result = job["result"]
            f = next(r for r in result["fields"] if r["name"] == name)
            src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                       mesh=f["mesh"], checksum=f["hash"], field=name, name=name, derived=name == "electrolyte_heat")
            line = a.call("evaluate-analysis", spec=dict(kind="profile", source=src, count=count,
                          start_m=[*start, 0], end_m=[*end, 0]))["primary"]
            return np.array([point["value"] for point in line["samples"]])

        full = a.call("run", run=full["run"])
        for job in (full, ohmic):
            assert job["result"]["electrodes"][0]["current_A"] == pytest.approx(.63727, abs=5e-5)
        hot, cold = profile(full), profile(ohmic)
        assert np.all(hot > cold)
        np.testing.assert_allclose(hot[[40, 80, 120]], [299.827, 299.080, 299.827], atol=.002)
        losses = profile(full, "electrolyte_heat")
        np.testing.assert_allclose(losses, profile(ohmic, "electrolyte_heat"), rtol=1e-6)
        np.testing.assert_allclose(losses[[40, 80, 120]]/1e6, [1.081, .191, 1.081], atol=.003)
        for job, land, waist in [(full, 300.025, 300.075), (ohmic, 299.192, 299.320)]:
            for radius, y, expected in [(.0038, .004, land), (.0024, .008, waist)]:
                gap = profile(job, start=(radius, y), end=(.005, y), count=81)
                np.testing.assert_allclose(gap[[0, -1]], [expected, 298.15], atol=.002)
        jacket_balance(a, full, ohmic)


def jacket_balance(editor, full, ohmic):
    def rate(job, name, unit):
        result = job["result"]
        f = next(item for item in result["fields"] if item["name"] == name)
        address = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                       field=name, checksum=f["hash"], mesh=f["mesh"])
        scope = editor.call("nodal-statistics", **address)["integration"]
        sleeve, = [int(i) for i, bounds in scope["bounds_m"]["boundary"].items()
                   if all(abs(p[0]-.005) < 1e-10 for p in bounds)]
        # Pick the transverse component deliberately. Only the vector
        # projection should recover the rate through the cylindrical wall.
        report = editor.call("evaluate-analysis", spec=dict(kind="integral", level="boundary",
                             source=dict(address, name="y", derived=False), entities=[sleeve], revolved=True))
        assert abs(report["integral"]) < 1.e-3
        assert report["outward"]["unit"] == unit
        return report["outward"]["value"]

    current = full["result"]["electrodes"][0]["current_A"]
    assert rate(full, "electrolyte_current", "A") == pytest.approx(current, rel=1e-3)
    assert rate(full, "heat_flux", "W") == pytest.approx(.7*current, rel=1e-3)
    assert rate(ohmic, "heat_flux", "W") == pytest.approx(.3258, abs=.001)
    verify_flux_overlay(editor.s, full)


def verify_flux_overlay(service, job):
    import json
    from web.scene import Scene, render_data
    from studio.engineering.fields import solution_archive

    source = job["result"]["source"]
    args = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
    with solution_archive(service.artifact(args), source) as sol:
        for name, array in [("heat_flux", "temperature flux"), ("electrolyte_current", "phil flux")]:
            field = next(f for f in job["result"]["fields"] if f["name"] == name)
            request = Scene(**args, op="scene", revision=job["revision"], planar_flux=True,
                            evaluation=dict(field=name, checksum=field["hash"], name="Magnitude", derived=True))
            data = render_data(service, request)
            offset = 4 + int.from_bytes(data[:4], "little")
            meta = json.loads(data[4:offset])
            assert meta["fluxHash"] == field["hash"] and "velocityHash" not in meta
            n = meta["points"]
            xy = np.frombuffer(data, "<f8", 2*n, offset+32*n).reshape(n, 2)
            np.testing.assert_array_equal(xy, sol.arrays(0)[array][:, :2])
            mirrored = render_data(service, request.model_copy(update={"mirrored": True}))
            header = 4 + int.from_bytes(mirrored[:4], "little")
            meta = json.loads(mirrored[4:header])
            assert meta["mirrored"] and "fluxHash" not in meta


def test_link_conductivity_lesson(tmp_path):
    project = tmp_path / "link"
    with Service.blank(project) as service:
        author(service, "copper-link")
        editor = Author(service)
        view = editor.science()
        table, = [row for row in view["rows"] if row["kind"] == "func.interp"]
        assert table["evaluated"]["knots"]["x"] == [290, 300, 310, 325, 350]
        material, = [row for row in view["rows"] if row["kind"] == "material"]
        editor.shape = dict(build=view["build"])
        editor.assign("material", [1], node=material["node"], k="400[W/(m*K)]", rho="8960", Cp="385",
                      sigma="linkSigma(T)")
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        assert job["result"]["convergence"] == "converged"
        _, _, temp = field(project, "temperature")
        _, _, voltage = field(project, "potential")
        rise = -np.expm1(-.004*58e6*voltage*(.02-voltage)/(2*400))/.004
        np.testing.assert_allclose(temp-300, rise, rtol=0, atol=.003)
        assert temp.max() == pytest.approx(307.146, abs=.003)


def foil_readings(editor, job):
    result = job["result"]
    frames = result["series"]
    assert len(frames) == 10
    fields = {f["name"]: f for f in frames[-1]["fields"]}

    def evaluate(field, **settings):
        f = fields[field]
        src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                   field=field, name=field, frame=9, mesh=f["mesh"], checksum=f["hash"], derived=field != "temperature")
        return editor.call("evaluate-analysis", spec=dict(source=src, **settings))

    for x, y, initial, final in ((27, 13, 302.57, 325.66), (46, 5.5, 302.86, 325.32), (3, 3, 300.29, 302.71)):
        trace = evaluate("temperature", kind="profile", start_m=[x/1000, y/1000, 0], history_axis="time")
        samples = trace["samples"]
        np.testing.assert_allclose([s["coordinate"] for s in samples], np.arange(1, 11)/5)
        np.testing.assert_allclose([samples[0]["value"], samples[-1]["value"]], [initial, final], atol=.03)
    loss = evaluate("ohmic_loss", kind="profile", start_m=[.0458, .0055, 0], end_m=[.0472, .0055, 0], count=65)
    q = np.array([s["value"] for s in loss["primary"]["samples"]])
    np.testing.assert_allclose(q[[0, -1]]/1e6, [92, 29], rtol=.04)
    power = evaluate("ohmic_loss", kind="integral", level="domain", entities=[], revolved=False)
    assert power["integral_unit"] == "W/m"
    assert power["integral"] * 50e-6 == pytest.approx(.86, rel=.005)
    # Stored energy must be positive and smaller than the work supplied, with cold ends.
    stored = (frames[-1]["values"]["volume_mean"]-300)*8000*500*power["measure"]
    assert .98 < stored/(power["integral"]*2) < 1


def test_foil_heater(tmp_path):
    project = tmp_path/"foil-heater"
    with Service.blank(project) as service:
        author(service, "foil-heater")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        foil_readings(a, a.call("run", run=job["run"]))
        saved = compare_foil_probes(a, job)
    with Service(project) as service:
        verify_foil_probes(Author(service), saved)


def test_ceramic_heater(tmp_path):
    project = tmp_path / "ceramic-heater"
    with Service.blank(project) as service:
        author(service, "ceramic-heater")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        assert result["convergence"] == "converged"
        assert result["values"]["maximum"] == pytest.approx(325., abs=1e-6)
        balance = result["electrical_balance"]
        assert result["thermal_reaction"]["outward_W"] == pytest.approx(balance["integral"], rel=1e-7)
        assert balance["integral"] == pytest.approx(1.)
        shared = [row["outward"] for row in balance["boundaries"] if row["neighbor"] is not None]
        np.testing.assert_allclose(sorted(shared), [-1., 1.], rtol=1e-7)


def verify_cooled_coupon(editor, job, bias):
    result = job["result"]
    assert result["convergence"] == "converged"
    current = result["electrodes"][0]["current_A"]
    heat = result["electrochemical_heat"]
    assert all(heat[key] > 0 for key in ("electrode", "electrolyte", "activation"))
    assert heat["generated"] == pytest.approx(current * bias, rel=.002)
    assert result["thermal_reaction"]["outward_W"] == pytest.approx(heat["generated"], rel=1e-8)

    temperature = next(item for item in result["fields"] if item["name"] == "temperature")
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  mesh=temperature["mesh"], checksum=temperature["hash"],
                  field="temperature", name="temperature", derived=False)
    report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=81,
                         start_m=[.008, .0065, -.001], end_m=[.008, .0065, .004]))
    values = [point["value"] for point in report["primary"]["samples"]]
    assert values[0] == pytest.approx(293.15, abs=1e-8)
    assert values[-1] == pytest.approx(293.15, abs=1e-8)
    assert 293.15 < max(values) <= result["values"]["maximum"] + 1e-4
    return current, heat["generated"], max(values)


def test_cooled_coupon(tmp_path):
    with Service.blank(tmp_path / "coupon") as service:
        author(service, "cooled-coupon")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])["run"]
        baseline = run_job(editor, "compute", study=view["study"], mesh=mesh)
        high = verify_cooled_coupon(editor, baseline, .22)

        editor.edit("parameters", rows=[
            dict(name="bias", expr="160[mV]"), dict(name="clampT", expr="293.15[K]"),
            dict(name="couponThickness", expr="1[mm]"), dict(name="bathHeight", expr="4[mm]"),
        ])
        assert editor.science()["mesh"] == mesh
        reduced = run_job(editor, "compute", study=view["study"], mesh=mesh)
        low = verify_cooled_coupon(editor, reduced, .16)
        assert all(lower < upper for lower, upper in zip(low, high, strict=True))
        assert verify_cooled_coupon(editor, baseline, .22) == high


def verify_gel_cassette(editor, job):
    result = job["result"]
    frames = result["series"]
    assert [frame["source"]["quantity"]["time_s"] for frame in frames] == list(range(1800, 10801, 1800))
    assert result["mesh"]["domains"] == 1
    assert len(editor.science()["targets"]["boundary"]) == 24
    schedules = {entry["species"]: entry for entry in result["species_schedules"]}
    assert schedules["c"]["label"] == "Left tracer bath"
    assert schedules["c2"]["label"] == "Right tracer bath"
    assert set(schedules["c"]["entities"]).isdisjoint(schedules["c2"]["entities"])
    address = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
    for field, expected, port_x, input_values in (
            ("concentration", .223906, 0, [1]*6),
            ("concentration_c2", .026673, .009, [.8, .8, 0, 0, 0, 0])):
        record = next(f for f in frames[0]["fields"] if f["name"] == field)
        source = dict(address, field=field, name=field, derived=False, frame=0,
                      mesh=record["mesh"], checksum=record["hash"])
        report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, history_axis="time",
                             start_m=[.00435, .00025, 0], probes_m=[[port_x, 0, 0]], probe_index=1))
        values = [sample["value"] for sample in report["samples"]]
        assert values == sorted(values)
        assert values[-1] == pytest.approx(expected, abs=2e-4)
        assert [sample["value"] for sample in report["probes"][0]["samples"]] == pytest.approx(input_values, abs=1e-8)


def test_gel_cassette(tmp_path):
    with Service.blank(tmp_path/"cassette") as service:
        author(service, "gel-cassette")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])["run"]
        verify_gel_cassette(editor, run_job(editor, "compute", study=view["study"], mesh=mesh))


def verify_sensor_carrier(editor, job):
    result = job["result"]
    frames = result["series"]
    assert [entry["source"]["quantity"]["time_s"] for entry in frames] == list(range(5, 111, 5))
    record = next(field for field in frames[0]["fields"] if field["name"] == "temperature")
    address = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
    source = dict(**address, field="temperature", name="temperature", derived=False, frame=0,
                  mesh=record["mesh"], checksum=record["hash"])
    report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source, history_axis="time",
        start_m=[.048, 0, .006], probes_m=[[0., 0, .0015], [.028, .008, .0015], [.028, 0, .0015]], probe_index=1))
    jaw, rail, opening = report["probes"]
    assert jaw["samples"][9]["value"] == pytest.approx(343.15, abs=1e-8)
    assert rail["samples"][9]["value"] == pytest.approx(332.46, abs=.10)
    assert all(sample["issue"] == "Outside the field" for sample in opening["samples"])
    peak = max(report["samples"], key=lambda row: row["value"])
    assert peak["coordinate"] == 55 and peak["value"] == pytest.approx(330.75, abs=.10)
    assert report["samples"][-1]["value"] == pytest.approx(297.95, abs=.10)
    monitor, = result["heat_monitors"]
    heat = editor.call("evaluate-analysis", spec=dict(kind="thermal-reaction", source=address,
                       monitor=monitor["tag"], quantity="power"))
    assert monitor["label"] == "Controlled jaw" and heat["heat_monitor"]["rate_unit"] == "W"
    assert len(heat["samples"]) == 66 and heat["samples"][0]["value"] < 0 < heat["samples"][-1]["value"]


def test_sensor_carrier(tmp_path):
    with Service.blank(tmp_path/"carrier") as service:
        author(service, "sensor-carrier")
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])["run"]
        verify_sensor_carrier(editor, run_job(editor, "compute", study=view["study"], mesh=mesh))


def compare_foil_probes(editor, job):
    from studio.engineering.contracts import Error, uid

    row = job["result"]["series"][0]
    field = next(f for f in row["fields"] if f["name"] == "temperature")
    source = dict(run=job["run"], revision=job["revision"], artifact=row["source"]["artifact"], field="temperature",
                  name="temperature", frame=0, mesh=field["mesh"], checksum=field["hash"], derived=False)
    spec = dict(kind="profile", source=source, history_axis="time", start_m=[.027, .013, 0],
                probes_m=[[.046, .0055, 0], [.003, .003, 0], [.027, .010, 0]], probe_index=1, probe_view="difference")
    for invalid, error in ((dict(probes_m=[spec["start_m"]]), "duplicate-probe"),
                           (dict(history_axis=None), "analysis-series-location")):
        with pytest.raises(Error, match=error):
            editor.call("evaluate-analysis", spec={**spec, **invalid})
    saved = editor.call("save-analysis", key=uid(), previous=0, analysis=uid(), title="Warm-up", spec=spec)
    return saved


def verify_foil_probes(editor, saved):
    restored = next(row for row in editor.call("analyses")["analyses"] if row["analysis"] == saved["analysis"])
    assert restored["spec"] == saved["spec"]
    report = editor.call("evaluate-analysis", spec=restored["spec"])
    bend, pad, gap = report["probes"]
    assert all(row["value"] is None and row["issue"] == "Outside the field" for row in gap["samples"])
    assert "time_statistics" not in gap
    assert bend["samples"][0]["value"] > report["samples"][0]["value"]
    assert bend["samples"][-1]["value"] < report["samples"][-1]["value"]
    assert pad["time_statistics"]["mean"] < bend["time_statistics"]["mean"]
    assert bend["difference"]["samples"][0]["value"] == pytest.approx(.293, abs=.02)
    assert bend["difference"]["samples"][-1]["value"] == pytest.approx(-.344, abs=.02)
    assert bend["difference"]["time_statistics"]["mean"] == pytest.approx(
        bend["time_statistics"]["mean"] - report["time_statistics"]["mean"])
    assert "time_statistics" not in gap["difference"]
    for i, frame in enumerate(report["samples"]):
        assert all(probe["samples"][i]["source"] == frame["source"] for probe in report["probes"])


def test_vented_source_cavity(tmp_path):
    with Service.blank(tmp_path/"vented-source-cavity") as service:
        author(service, "vented-source-cavity")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])

        def solve(native_mesh):
            job = run_job(a, "compute", study=view["study"], mesh=native_mesh["run"])
            frames = job["result"]["series"]
            assert [row["source"]["quantity"]["frequency_Hz"] for row in frames] == [160, 220, 280, 360, 460]
            for row in frames:
                report = row["acoustic_power"]
                source, = report["sources"]
                assert report["unit"] == "W/m" and source["label"] == "Chamber volume injection"
                assert source["source_real_per_s"] == .02 and source["area_m2"] > .014
                assert report["supplied_active_W_per_m"] > report["absorbed_W_per_m"] > 0
                assert report["exterior_active_W_per_m"] > 0
                assert abs(report["active_balance_residual_W_per_m"]) < .008*report["supplied_active_W_per_m"]
            frame = frames[2]
            pressure, = [item for item in frame["fields"] if item["name"] == "acoustic_phasor"]
            spec = dict(kind="profile", start_m=[.09, 0, 0], probes_m=[[.217, .023, 0]],
                        history_axis="frequency", phasor="amplitude",
                        source=dict(run=job["run"], revision=job["revision"], artifact=frame["source"]["artifact"],
                                    field=pressure["name"], name="Magnitude", derived=True, frame=2,
                                    mesh=pressure["mesh"], checksum=pressure["hash"]))
            profiles = a.call("evaluate-analysis", spec=spec)
            probes = [profiles, *profiles["probes"]]
            assert [p["xyz_m"] for p in probes] == [[.09, 0, 0], [.217, .023, 0]]
            assert all(sample["issue"] is None for probe in probes for sample in probe["samples"])
            powers = frame["acoustic_power"]
            pressure = [probe["samples"][2]["value"] for probe in probes]
            print(job["run"], powers["exterior_active_W_per_m"], powers["absorbed_W_per_m"], pressure)
            return job, powers, pressure

        original, first, first_p = solve(mesh)
        assert first["absorbed_W_per_m"] == pytest.approx(1.147e-4, rel=.01)
        a.edit("parameters", rows=[dict(name="chamberDamping", expr="8[1/m]"),
                                   dict(name="volumeInjection", expr="0.02[1/s]")])
        changed, after, after_p = solve(mesh)
        assert changed["result"]["source"]["mesh_hash"] == original["result"]["source"]["mesh_hash"]
        assert after["absorbed_W_per_m"]/after["supplied_active_W_per_m"] > .9
        assert after["exterior_active_W_per_m"] < .6*first["exterior_active_W_per_m"]
        assert all(new < previous for new, previous in zip(after_p, first_p, strict=True))
        assert a.call("run", run=original["run"])["result"]["series"][2]["acoustic_power"] == first


def test_waisted_elastomer_bushing(tmp_path):
    from studio.engineering.quadrature import integrate

    with Service.blank(tmp_path/"elastomer-bushing") as service:
        author(service, "elastomer-bushing")
        a = Author(service)
        info = a.science()
        study = info["study"]
        mesh = run_job(a, "generate-mesh", component=info["component"])

        def solve(native_mesh, traction):
            job = run_job(a, "compute", study=study, mesh=native_mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged" and result["finite_material"] == "neo-hookean"
            assert [row["factor"] for row in result["load_continuation"]] == [i/6 for i in range(1, 7)]
            support = result["support_reactions"]
            assert support["revolved"] and support["configuration"] == "deformed"
            seat, = support["values"]
            force = seat["force_N"][1]
            assert seat["label"] == "Bonded mounting seat" and force > 0
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                xy = sol.topo.nodes*sol.scale
                top = np.isclose(xy[:, 1], .020, atol=1e-10, rtol=0)
                assert top.any()
                displacement = sol.arrays(0)["displacement"]
                travel = -displacement[top, 1]
                assert travel.min() > 0
                shortening = float(travel.mean())
                edges = [(kind, conn[np.all(top[conn], axis=1)]) for groups in sol.topo.bnd.values() for kind, conn in groups]
                top_edges = [(kind, conn) for kind, conn in edges if len(conn)]
                _, area = integrate(xy+displacement, top_edges, np.ones(len(xy)), True)
                assert force == pytest.approx(traction*area, rel=1e-5)
            field = next(row for row in result["fields"] if row["name"] == "displacement")
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                         mesh=field["mesh"], checksum=field["hash"], field="displacement", name="x",
                         derived=False)
            report = a.call("evaluate-analysis", spec=dict(kind="profile", source=query,
                            start_m=[.013, 0, 0], end_m=[.013, .020, 0], count=81))
            values = np.array([row["value"] for row in report["primary"]["samples"]])
            assert np.isfinite(values).all() and abs(values[0]) < 1e-10 and values[40] > 0
            print("Bushing", job["run"], result["mesh"]["elements"], force, shortening, values[40], values.max(), flush=True)
            return result, shortening, values

        def prescribe_compression(value):
            parameters = dict(bushingHeight="20[mm]", boreRadius="8[mm]", flangeRadius="16[mm]",
                              waistRadius="14.5[mm]", compressiveTraction=value)
            a.edit("parameters", rows=[dict(name=name, expr=expr) for name, expr in parameters.items()])

        original, travel, bulge = solve(mesh, 80000.)
        prescribe_compression("40[kPa]")
        half, half_travel, half_bulge = solve(mesh, 40000.)
        assert half["source"]["mesh_hash"] == original["source"]["mesh_hash"]
        assert .35 < half_travel/travel < .65
        assert .65 < half_bulge[40]/bulge[40] < .78
        assert .32 < half_bulge.max()/bulge.max() < .45
        prescribe_compression("80[kPa]")
        a.prepare()
        size = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "mesh.size")
        a.assign("mesh.size", node=size, hmax=".8[mm]", hmin=".4[mm]", hcurve=".2")
        fine_mesh = run_job(a, "generate-mesh", component=info["component"])
        _, fine_travel, fine_bulge = solve(fine_mesh, 80000.)
        assert fine_travel == pytest.approx(travel, rel=.015)
        assert fine_bulge[40] == pytest.approx(bulge[40], abs=2e-5)


def test_pulsed_annular_heater(tmp_path):
    with Service.blank(tmp_path/"pulsed-annular-heater") as service:
        author(service, "pulsed-annular-heater")
        a = Author(service)
        info = a.science()
        study = info["study"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        geometry = [(0., .013), (.005, .013), (.009, .010), (.020, .010), (.024, .0115),
                    (.028, .015), (.036, .015)]
        points, weights = np.polynomial.legendre.leggauss(8)
        resistance = 0.
        for (y0, r0), (y1, r1) in zip(geometry, geometry[1:]):
            radii = r0+(points+1)*(r1-r0)/2
            resistance += (y1-y0)/2*float(weights @ (1/(2500*np.pi*(radii**2-.006**2))))

        def solve():
            job = run_job(a, "compute", study=study, mesh=mesh["run"])
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            outputs = result["series"]
            assert len(outputs) == 16
            power = np.array([entry["bulk_joule_heat"]["generated"] for entry in outputs])
            first = next(entry for entry in outputs[0]["fields"] if entry["name"] == "native_joule_heat")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          mesh=first["mesh"], checksum=first["hash"], field=first["name"], name=first["name"],
                          frame=0, derived=False)
            analysis = a.call("evaluate-analysis", spec=dict(kind="integral", source=source, level="domain",
                              entities=[1], history_axis="time", reduction="integral", revolved=True))
            assert [row["value"] for row in analysis["samples"]] == pytest.approx(power)
            energy = analysis["time_statistics"]["integral"]
            temperature = np.array([entry["statistics"]["temperature"]["temperature"]["maximum"] for entry in outputs])
            assert power[5] > 0 and max(abs(power[7:])) < 1e-10
            assert temperature[5] > temperature[0] and temperature[-1] < temperature.max()
            print("Annular heater", job["run"], result["mesh"]["elements"], power[5], resistance,
                  energy, temperature[5], temperature[-1], flush=True)
            return result, power, energy, temperature

        baseline, power, energy, temperature = solve()
        assert power[5] == pytest.approx(1.8**2/resistance, rel=.08)
        params = dict(resistorLength="36[mm]", boreRadius="6[mm]", neckRadius="10[mm]", peakVoltage=".9[V]")
        a.edit("parameters", rows=[dict(name=name, expr=value) for name, value in params.items()])
        half, reduced, energy_half, temperature_half = solve()
        assert half["source"]["mesh_hash"] == baseline["source"]["mesh_hash"]
        np.testing.assert_allclose(reduced, power/4, atol=1e-8, rtol=0)
        np.testing.assert_allclose(temperature_half-295.15, (temperature-295.15)/4, atol=1e-6, rtol=0)
        assert energy_half == pytest.approx(energy/4, rel=1e-10)



def test_pulsed_resistive_joint(tmp_path):
    from studio.engineering import quadrature

    with Service.blank(tmp_path/"pulsed-resistive-joint") as service:
        author(service, "pulsed-resistive-joint")
        a = Author(service)
        science = a.science()
        mesh = run_job(a, "generate-mesh", component=science["component"])
        contact_area = .012*.008
        areal_joint_resistance = .001
        areal_bulk_resistance = .008/16 + .016/32
        heat_capacity = 1.6e6

        def solve(peak):
            job = run_job(a, "compute", study=science["study"], mesh=mesh["run"])
            result = a.call("run", run=job["run"])["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"],
                                         artifact=source["artifact"]))
            stored = [0.]
            maximum = []
            with solution_archive(blob, source) as sol:
                groups = [group for domain in sol.topo.bulk.values() for group in domain]
                xyz = sol.topo.nodes*sol.scale
                for i, (frame, voltage) in enumerate(zip(result["series"], (peak, peak, 0., 0.), strict=True)):
                    assert frame["source"]["quantity"]["time_s"] == i+1
                    arrays = sol.arrays(i)
                    heat = frame["contact_joule_heat"]
                    pair, = heat["pairs"]
                    assert pair["source_fraction"] == .65 and pair["area_m2"] == pytest.approx(contact_area)
                    assert heat["voltage_V"] == voltage
                    assert heat["potential_sha256"] == digest(arrays["potential"].astype("<f8").tobytes())
                    current_density = voltage/(areal_joint_resistance+areal_bulk_resistance)
                    contact_power = current_density**2*contact_area*areal_joint_resistance
                    bulk_power = current_density**2*contact_area*areal_bulk_resistance
                    assert heat["total_W"] == pytest.approx(contact_power, rel=.002, abs=1e-12)
                    bulk = frame["bulk_joule_heat"]["generated"]
                    assert bulk == pytest.approx(bulk_power, rel=.002, abs=1e-12)
                    rise = arrays["temperature"]-300
                    maximum.append(float(rise.max()))
                    stored.append(heat_capacity*quadrature.integrate(xyz, groups, rise, False)[0])
                    rate = stored[-1] if i == 0 else (3*stored[-1]-4*stored[-2]+stored[-3])/2
                    outward = frame["thermal_reaction"]["outward_W"]
                    assert bulk+heat["total_W"]-outward == pytest.approx(rate, abs=1e-8)
                    energy = frame["contact_thermal_energy"]
                    assert energy["stored"] == pytest.approx(stored[-1]-stored[1], abs=1e-9)
                    if i >= 2:
                        assert energy["balance"]["outward"] > 0.
                        assert energy["storage_rate"] == pytest.approx(-outward, abs=1e-8)
                        assert abs(energy["balance"]["residual"]) < 1e-8
            assert maximum[1] > maximum[0] > 0
            assert maximum[1] > maximum[2] >= maximum[3] > 0
            print("Resistive contact pulse", job["run"], result["series"][1]["contact_joule_heat"]["total_W"],
                  maximum, flush=True)
            return source, np.asarray(maximum)

        baseline, rise = solve(3.)
        parameters = dict(peakDrive="1.5[V]", clampT="300[K]", contactResistance="0.001[ohm*m^2]",
                          contactThermalResistance="0.0015[m^2*K/W]")
        a.edit("parameters", rows=[dict(name=name, expr=value) for name, value in parameters.items()])
        reduced, reduced_rise = solve(1.5)
        assert reduced["mesh_hash"] == baseline["mesh_hash"]
        np.testing.assert_allclose(reduced_rise, rise/4, atol=1e-7, rtol=0)


def test_induction_sleeve(tmp_path):
    with Service.blank(tmp_path/"induction-sleeve") as service:
        author(service, "induction-sleeve")
        a = Author(service)
        info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        radii = np.array([[.007, .020], [.0098, .020]])

        def solve():
            job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            frames = result["series"]
            assert [entry["source"]["quantity"]["frequency_Hz"] for entry in frames] == [500, 2000, 8000]
            power = np.array([frame["bulk_joule_heat"]["generated"] for frame in frames])
            peak = np.array([frame["values"]["maximum"] for frame in frames])
            assert all(abs(frame["bulk_joule_heat"]["residual"]) < 1e-8 for frame in frames)
            with solution_archive(service.artifact(addr), source) as solution:
                inner, wall = np.array([solution.point_eval("mf.Q_loss", i, radii) for i in range(3)]).T
            print("Sleeve", job["run"], result["mesh"]["elements"], power, peak, inner/wall, flush=True)
            return source["mesh_hash"], power, peak, inner/wall

        original, power, peak, penetration = solve()
        assert power[0] < power[1] < power[2] and peak[0] < peak[1] < peak[2]
        assert penetration[-1] < .8*penetration[0]
        parameters = dict(sleeveLength="32[mm]", boreRadius="5[mm]", wallPotential="25e-6[Wb/m]")
        a.edit("parameters", rows=[dict(name=name, expr=value) for name, value in parameters.items()])
        reduced, half_power, half_peak, _ = solve()
        assert reduced == original
        np.testing.assert_allclose(half_power, power/4, rtol=1e-9)
        np.testing.assert_allclose(half_peak-300, (peak-300)/4, atol=2e-7, rtol=0)


def test_plastic_tensile_coupon(tmp_path):
    with Service.blank(tmp_path/"plastic-tensile-coupon") as service:
        author(service, "plastic-tensile-coupon")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])

        def solve():
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged" and result["criteria"]["steps"] == 16
            frames = result["series"]
            peak = frames[3]
            last = frames[-1]
            fixed = next(item["tag"] for item in last["support_reactions"]["values"] if item["label"] == "Fixed grip")
            source = result["source"]
            history = a.call("evaluate-analysis", spec=dict(kind="support-reaction", support=fixed, axis="y",
                source=dict(run=job["run"], revision=job["revision"], artifact=source["artifact"])))
            forces = [sample["value"] for sample in history["samples"]]
            plastic = [frame["plastic_state"]["maximum"] for frame in frames]
            print("Coupon", job["run"], result["mesh"]["elements"], forces[3], forces[-1], plastic, flush=True)
            return source["mesh_hash"], forces, peak["plastic_state"]["maximum"], last["plastic_state"]["maximum"]

        baseline, forces, peak, residual = solve()
        assert peak > .001 and residual >= peak*.999
        assert forces[3] < -4000 and forces[-1] > 0
        parameters = dict(gaugeRadius="2.5[mm]", gripRadius="4.5[mm]", peakTravel="18[um]")
        a.edit("parameters", rows=[dict(name=name, expr=value) for name, value in parameters.items()])
        reduced, elastic, elastic_peak, elastic_residual = solve()
        assert reduced == baseline
        assert max(elastic_peak, elastic_residual) < 1e-8
        assert abs(elastic[-1]) < 1


@pytest.mark.parametrize("size,travels", [("1[mm]", (85, -85)), (".7[mm]", (85,))])
def test_seating_shoe(tmp_path, size, travels):
    with Service.blank(tmp_path/"seating-shoe") as service:
        author(service, "seating-shoe")
        a = Author(service)
        view = a.science()
        if len(travels) == 1:
            sizing = next(row["node"] for row in view["rows"] if row["kind"] == "mesh.size")
            a.edit("assign", kind="mesh.size", node=sizing, build=view["build"], numbers=[],
                   fields=dict(hmax=size, hmin=size+"/2", hcurve="0.2"))
            view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        baseline = None
        for travel in travels:
            if baseline:
                a.edit("parameters", rows=[
                    dict(name="jointHalf", expr="5[mm]"), dict(name="clampTravel", expr=f"{travel}[um]")])
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            contact, = result["mechanical_contacts"]
            assert contact["label"] == "Seat and shoe pair"
            assert contact["length_m"] == pytest.approx(.01)
            force = contact["compressive_force_N_per_m"]
            source = result["source"]
            profile = a.call("mechanical-contact-profile", run=job["run"], revision=job["revision"],
                             artifact=source["artifact"], pair=contact["pair"])
            assert sum(row["pressure_Pa"]*row["weight_m"] for row in profile["samples"]) == pytest.approx(force)
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as solution:
                x = solution.topo.nodes[:, 0]*solution.scale
                loads = solution.arrays(0)["displacement loads"][:, 0]
                seat, shoe = (float(loads[np.isclose(x, end, atol=1e-10, rtol=0)].sum()) for end in (0., .042))
                assert [seat, shoe] == pytest.approx([force, -force], abs=1e-5, rel=1e-6)
            pressure = np.array([row["pressure_Pa"] for row in profile["samples"]])
            if baseline is None:
                assert contact["status"] == "engaged"
                assert force == pytest.approx(2393.22, rel=.01)
                assert np.ptp(pressure) > .01*pressure.mean()
                baseline = source["mesh_hash"]
            else:
                assert source["mesh_hash"] == baseline
                assert contact["status"] == "open" and force == pytest.approx(0., abs=1e-6)
                assert [contact["minimum_gap_m"], contact["maximum_gap_m"]] == pytest.approx([85e-6]*2, abs=1e-9)
            print(job["run"], result["mesh"]["elements"], force, pressure.min(), pressure.max(),
                  contact["minimum_gap_m"], contact["maximum_gap_m"], flush=True)


def test_offset_sensor_arm(tmp_path):
    with Service.blank(tmp_path/"offset-sensor-arm") as service:
        author(service, "offset-sensor-arm")
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        eccentric = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        rows = [dict(name=key, expr=value) for key, value in
                (("armLength", "240[mm]"), ("sensorLoad", "8[N]"), ("sensorOffset", "0[mm]"))]
        a.edit("parameters", rows=rows)
        centered = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        assert eccentric["source"]["mesh_hash"] == centered["source"]["mesh_hash"]
        shear = 70e9/(2*(1+.33))
        twist = .12*.24/(shear*1210e-12)
        bending = 8*.24**3/(3*70e9*512e-12)
        shear_deflection = 8*.24/((5/6)*shear*96e-6)
        for result, torque, rotation in ((eccentric, -.12, twist), (centered, 0., 0.)):
            beam = result["beam"]
            assert beam["force_N"] == pytest.approx([0., 8., 0.], abs=1e-7)
            assert beam["moment_N_m"] == pytest.approx([torque, 0., 1.92], abs=1e-7)
            assert beam["tip_rotation_rad"][0] == pytest.approx(rotation, abs=1e-10)
            assert beam["tip_displacement_m"][1] == pytest.approx(-bending-shear_deflection, rel=2e-4)
        assert eccentric["beam"]["tip_displacement_m"] == pytest.approx(centered["beam"]["tip_displacement_m"], abs=1e-11)


def test_loaded_sensor_rail(tmp_path):
    with Service.blank(tmp_path/"loaded-sensor-rail") as service:
        author(service, "loaded-sensor-rail")
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        sources = []
        for side_load in (18., 0.):
            if side_load == 0.:
                a.edit("parameters", rows=[dict(name="farSideLoad", expr="0[N/m]")])
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = a.call("run", run=job["run"])["result"]
            report = result["beam"]
            assert [row["label"] for row in report["line_loads"]] == ["Near-end loading", "Far-end loading"]
            assert report["force_N"] == pytest.approx([-.40, .48-.04*side_load, 0.], abs=1e-8)
            assert report["moment_N_m"] == pytest.approx([0., 0., .0096-.004*side_load], abs=1e-8)
            source = result["source"]
            field, = [row for row in result["fields"] if row["name"] == "beam_shear_2"]
            profile = a.call("spatial-samples", run=job["run"], revision=job["revision"],
                             artifact=source["artifact"], mesh=field["mesh"], checksum=field["hash"],
                             field=field["name"], name=field["name"], derived=False,
                             start_m=[0., 0., 0.], end_m=[.12, 0., 0.], count=61)
            assert len(profile["samples"]) == 61
            for index, sample in enumerate(profile["samples"]):
                x = index*.002
                shear = -12.*max(0., .04-x) + side_load*max(0., .12-max(x, .08))
                assert sample["value"] == pytest.approx(shear, abs=1e-9)
            sources.append(source)
            print("Sensor rail", job["run"], side_load, report["tip_displacement_m"], flush=True)
        assert sources[0]["mesh_hash"] == sources[1]["mesh_hash"]
        assert sources[0]["artifact"] != sources[1]["artifact"]


def test_graded_contact_pad_tutorial(tmp_path):
    with Service.blank(tmp_path/"graded-contact-pad") as service:
        author(service, "graded-contact-pad")
        a = Author(service)
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        records = []
        for grade in (.5, .25):
            if grade != .5:
                a.edit("parameters", rows=[dict(name="gradeAmplitude", expr=str(grade))])
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged"
            source = result["source"]
            assert source["mesh_hash"] == mesh["result"]["artifact"]
            assert service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            frame = result["series"][1]
            assert frame["source"]["quantity"]["time_s"] == 2.
            heat = frame["contact_joule_heat"]
            assert heat["voltage_programs"] == [dict(table="leftBias", voltage_V=1.), dict(table="rightBias", voltage_V=1.)]
            records.append(heat["total_W_per_m"])
            assert abs(result["series"][2]["contact_thermal_energy"]["balance"]["residual"]) < 1e-8
            print("Graded contact pad", job["run"], grade, records[-1], flush=True)
        assert records[0] == pytest.approx(.0836905453, rel=.002)
        assert records[1] == pytest.approx(records[0]/4, rel=1e-7)
        uniform, = (row for row in a.science()["rows"] if row["label"] == "Uniform electrode")
        right = uniform["selection"]["entities"]
        a.edit("remove-input", node=uniform["node"])
        a.edit("define", kind="func.interp", name="returnCurrent", argument="time", argument_unit="s",
               output_unit="A/m^2", table=[dict(x=f"{time}[s]", y=f"{value}[A/m^2]")
                                           for time, value in ((0, 0), (2, 0), (3, -1250), (4, 0))])
        a.prepare()
        a.assign("ec.ncd", right, Jn="returnCurrent(t)")
        current = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        frame = current["series"][2]
        assert frame["source"]["quantity"]["time_s"] == 3.
        assert frame["source"]["mesh_hash"] == mesh["result"]["artifact"]
        report = frame["contact_joule_heat"]
        assert report["drive_programs"] == [dict(table="leftBias", quantity="voltage_V", value=0.),
                                             dict(table="returnCurrent", quantity="current_density_A_m2", value=-1250.)]
        assert report["total_W_per_m"] == pytest.approx(46.875, rel=.002)
        assert abs(frame["contact_thermal_energy"]["balance"]["residual"]) < 1e-8
        print("Graded contact pad with return current", current["source"]["run"], report["total_W_per_m"], flush=True)


def test_ring_contact_feedback_tutorial(tmp_path):
    with Service.blank(tmp_path/"ring-contact-feedback") as service:
        author(service, "ring-contact-feedback")
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"]
        pair, = (row["node"] for row in a.snap["nodes"] if row["label"] == "Cylindrical contact")
        mesh = run_job(a, "generate-mesh", component=view["component"])
        results = []
        for feedback in (True, False):
            if not feedback:
                a.edit("configure", node=pair, fields=dict(electrical_resistance="0.00015[ohm*m^2]"))
                assert a.science()["mesh"] == mesh["run"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            source = result["source"]
            assert source["mesh_hash"] == mesh["result"]["artifact"]
            assert service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            contact, = result["electrical_contacts"]
            heat = result["contact_joule_heat"]
            assert contact["current_unit"] == "A"
            assert abs(heat["residual_W"]) < 1e-4
            assert heat["outward_W"] == pytest.approx(1.15*abs(contact["current"]), rel=.002)
            results.append(result)
            print("Ring contact lesson", job["run"], feedback, contact["current"], heat["total_W"], flush=True)
        coupled, fixed = results
        assert coupled["source"]["artifact"] != fixed["source"]["artifact"]
        for result, current, power in ((coupled, 4.05309, 2.010808), (fixed, 4.773628, 1.813374)):
            contact, = result["electrical_contacts"]
            assert abs(contact["current"]) == pytest.approx(current, rel=.002)
            assert result["contact_joule_heat"]["total_W"] == pytest.approx(power, rel=.002)
        assert coupled["electrical_contacts"][0]["resistance_result"]["table"] == "ringResistance"
        assert "resistance_result" not in fixed["electrical_contacts"][0]
