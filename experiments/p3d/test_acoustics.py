"""Planar control and 3D extrusion of tests/test_pipeline.py::test_acoustic_duct."""
import base64
from math import factorial

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_axisymmetric_pressure_and_revolved_complex_power(tmp_path):
    from studio.engineering.fields import solution_archive

    frequencies = [280, 420]
    rho, speed = 1.204, 343.2
    length, inner, outer = .55, .08, .22
    with Service.blank(tmp_path / "annular-duct") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", x=f"{inner}[m]", w=f"{outer-inner}[m]", h=f"{length}[m]")
        a.prepare()
        assert any(row["kind"] == "acpr" for row in a.science()["physics"])
        a.interface("acpr")
        a.interface("freq")
        a.assign("material", [1], library="Air")
        edges = a.shape["entities"]["boundary"]
        inlet, = [edge["number"] for edge in edges if np.allclose(edge["bounds"][1::3], 0., atol=1e-8)]
        outlet, = [edge["number"] for edge in edges if np.allclose(edge["bounds"][1::3], length, atol=1e-8)]
        a.assign("acpr.pressure", [inlet], p0="1[Pa]")
        expected_power = []
        impedances = [540-110j, 390+90j]
        samples = [[f, z.real, z.imag] for f, z in zip(frequencies, impedances, strict=True)]
        a.edit("assign", kind="acpr.imp", build=a.shape["build"], numbers=[outlet],
               acoustic_impedance=dict(citation="Analytical passive axial termination", samples_hz=samples))
        a.size("20[mm]")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as solution:
            axial = solution.topo.nodes[:, 1] * solution.scale
            for frame, (f, z) in enumerate(zip(frequencies, impedances, strict=True)):
                k = 2*np.pi*f/speed
                reflected = (z-rho*speed)/(z+rho*speed)*np.exp(-2j*k*length)
                expected = (np.exp(-1j*k*axial) + reflected*np.exp(1j*k*axial))/(1+reflected)
                exit_pressure = (np.exp(-1j*k*length) + reflected*np.exp(1j*k*length))/(1+reflected)
                expected_power.append(.5*np.pi*(outer**2-inner**2)*abs(exit_pressure)**2/z.conjugate())
                pressure = solution.arrays(frame)["pressure wave"]
                observed = pressure[:, 0] + 1j*pressure[:, 1]
                assert np.linalg.norm(observed-expected)/np.linalg.norm(expected) < 1e-3
        for field, expected in (("active_intensity", np.real(expected_power)), ("reactive_intensity", np.imag(expected_power))):
            record, = [row for row in job["result"]["series"][0]["fields"] if row["name"] == field]
            spec = dict(kind="integral", level="boundary", entities=[outlet], revolved=True,
                        source=dict(run=job["run"], revision=job["revision"], frame=0, artifact=source["artifact"],
                                    field=field, checksum=record["hash"], mesh=record["mesh"], name="x", derived=True))
            result = a.call("evaluate-analysis", spec=dict(spec, history_axis="frequency", reduction="outward"))
            assert result["integration"]["unit"] == "W"
            measured = [row["value"] for row in result["samples"]]
            np.testing.assert_allclose(measured, expected, rtol=.012, atol=0.)
            inward = a.call("evaluate-analysis", spec=dict(spec, entities=[inlet]))
            if field == "active_intensity":
                assert inward["outward"]["value"] == pytest.approx(-expected[0], rel=.012)

    with Service.blank(tmp_path / "closed-cylinder") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", w=f"{outer}[m]", h="60[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("freq")
        a.assign("material", [1], library="Air")
        axis, = [edge["number"] for edge in a.shape["entities"]["boundary"] if np.allclose(edge["bounds"][::3], 0., atol=1e-8)]
        outer_edge, = [edge["number"] for edge in a.shape["entities"]["boundary"] if np.allclose(edge["bounds"][::3], outer, atol=1e-8)]
        with pytest.raises(Error, match="acoustic-axis-regularity"):
            a.assign("acpr.pressure", [axis], p0="1[Pa]")
        a.assign("acpr.pressure", [outer_edge], p0="1[Pa]")
        a.size("12[mm]")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=["280[Hz]"])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as solution:
            r = solution.topo.nodes[:, 0] * solution.scale
            k = 2*np.pi*frequencies[0]/speed
            # The regular radial solution is J0(kr)/J0(kR). At kr < 1.2 the
            # first nine terms of the convergent J0 and J1 series suffice.
            j0 = [(-1)**m/factorial(m)**2 for m in range(9)]
            j1 = [(-1)**m/(factorial(m)*factorial(m+1)) for m in range(9)]
            polyval = np.polynomial.polynomial.polyval
            boundary = polyval((k*outer/2)**2, j0)
            pressure, phase = solution.arrays(0)["pressure wave"].T[:2]
            np.testing.assert_allclose(pressure, polyval((k*r/2)**2, j0)/boundary, atol=8e-5, rtol=0.)
            np.testing.assert_allclose(phase, 0., atol=1e-10, rtol=0.)
            from studio.engineering.fields import acoustic_vectors
            velocity, _ = acoustic_vectors(solution, 0)["acoustic_velocity"]
            np.testing.assert_array_equal(velocity[r == 0, 0], 0.)
            np.testing.assert_array_equal(velocity[r == 0, 3], 0.)
            reference = -k*r*polyval((k*r/2)**2, j1)/(2*rho*speed*boundary)
            assert np.linalg.norm(velocity[:, 3]-reference)/np.linalg.norm(reference) < .012


def test_frequency_dependent_impedance(tmp_path):
    from studio.engineering.fields import solution_archive

    frequencies = [100, 200, 300]
    data = dict(citation="Synthetic passive termination", samples_hz=[[100, 600, -180], [300, 300, 160]])
    with Service.blank(tmp_path / "impedance-spectrum") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w="1[m]", h="50[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("freq")
        a.assign("material", [1], library="Air")
        ends = sorted(a.shape["entities"]["boundary"], key=lambda face: face["bounds"][0]+face["bounds"][3])
        left, right = ends[0]["number"], ends[-1]["number"]
        a.assign("acpr.pressure", [left], p0="1[Pa]")
        boundary = dict(kind="acpr.imp", build=a.shape["build"], numbers=[right])
        with pytest.raises(Error, match="invalid-impedance-table"):
            a.edit("assign", **boundary, acoustic_impedance=dict(data, samples_hz=data["samples_hz"][::-1]))
        with pytest.raises(Error, match="zero-acoustic-impedance"):
            a.edit("assign", **boundary, fields=dict(Z="0", Zimag="0"))
        node = a.edit("assign", **boundary, acoustic_impedance=data)
        a.size("25[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-frequency", study=study, frequencies=["99[Hz]"])
        assert any("covers 100–300 Hz" in issue for issue in a.science()["diagnostics"])
        a.edit("configure-frequency", study=study, frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]

        def check(impedances):
            job = run_job(a, "compute", study=study, mesh=mesh)
            source = job["result"]["source"]
            request = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            powers = []
            with solution_archive(service.artifact(request), source) as solution:
                x = solution.topo.nodes[:, 0] * solution.scale
                for frame, (frequency, z) in enumerate(zip(frequencies, impedances, strict=True)):
                    k = 2*np.pi*frequency/343.2
                    reflected = (z - 1.204*343.2)/(z + 1.204*343.2) * np.exp(-2j*k)
                    expected = (np.exp(-1j*k*x) + reflected*np.exp(1j*k*x))/(1 + reflected)
                    pressure = solution.arrays(frame)["pressure wave"]
                    actual = pressure[:, 0] + 1j*pressure[:, 1]
                    assert np.linalg.norm(actual-expected)/np.linalg.norm(expected) < .002
                    observed, = job["result"]["series"][frame]["boundary_impedance"]
                    assert observed["boundaries"] == [right]
                    assert observed["resistance_Pa_s_m"] == pytest.approx(z.real)
                    assert observed["reactance_Pa_s_m"] == pytest.approx(z.imag)
                    exit_pressure = (np.exp(-1j*k) + reflected*np.exp(1j*k))/(1 + reflected)
                    powers.append(.05*.5*abs(exit_pressure)**2 / z.conjugate())
            estimates = []
            for name in ("active_intensity", "reactive_intensity"):
                field = next(f for f in job["result"]["series"][0]["fields"] if f["name"] == name)
                address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                               frame=0, field=name, mesh=field["mesh"], checksum=field["hash"], name="x", derived=True)
                spec = dict(kind="integral", source=address, level="boundary", entities=[right], revolved=False)
                spectrum = a.call("evaluate-analysis", spec=dict(spec, history_axis="frequency", reduction="outward"))
                direct = a.call("evaluate-analysis", spec=spec)
                assert spectrum["integration"]["unit"] == direct["outward"]["unit"] == "W/m"
                assert spectrum["samples"][0]["value"] == pytest.approx(direct["outward"]["value"])
                estimates.append(np.array([row["value"] for row in spectrum["samples"]]))
            calculated = estimates[0] + 1j*estimates[1]
            assert np.linalg.norm(calculated-powers)/np.linalg.norm(powers) < .006

        check([600-180j, 450-10j, 300+160j])
        a.edit("assign", **boundary, node=node, acoustic_impedance=None, fields=dict(Z="0", Zimag="200[Pa*s/m]"))
        check([200j]*3)


@pytest.mark.parametrize("termination", ["soft", "pwr", "imp", "acceleration", "planar"])
def test_duct(tmp_path, termination):
    project = tmp_path/"duct"
    with Service.blank(project) as service:
        a = Author(service)
        planar = termination == "planar"
        if planar:
            a.edit("component", dimension="2D")
            termination = "soft"
        if planar:
            a.insert("rectangle", w="1[m]", h="50[mm]")
        else:
            a.edit("component", dimension="3D")
            a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], library="Air")
        assert not a.science()["required"]
        a.interface("acpr")
        assert set(a.science()["required"]) == {"rho", "c"}
        view = a.science()
        initial, = [r for r in view["rows"] if r["kind"] == "acpr.init"]
        assert "complex pressure" in view["defaults"][initial["node"]]["description"]
        assert "acpr.init" not in {spec["kind"] for spec in view["assignments"]}
        if planar:
            with pytest.raises(Error, match="unsupported-planar-interface"):
                a.interface("spf")
        ends = sorted(a.shape["entities"]["boundary"], key=lambda v:v["bounds"][0]+v["bounds"][3])
        left, right = ends[0]["number"], ends[-1]["number"]
        if planar:
            with pytest.raises(Error, match="unsupported-planar-feature"):
                a.assign("acpr.swr", [left], x0="0", y0="0", z0="0")
        with pytest.raises(Error, match="unsupported-planar-interface" if planar else "frequency-study-required"):
            a.interface("stationary")
        if termination == "acceleration":
            a.assign("acpr.nacc", [left], an="1[m/s^2]")
        else:
            a.assign("acpr.pressure", [left], p0="1[Pa]")
        fields = {"Z":"1.204*343.2[Pa*s/m]"} if termination == "imp" else {}
        a.assign("acpr."+("pwr" if termination == "acceleration" else termination), [right], **fields)
        a.size("30[mm]")
        a.interface("freq")
        study = a.science()["study"]
        a.edit("configure-frequency", study=study, frequencies=["100[Hz]", "200[Hz]"])
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        if planar:
            assert mesh["result"]["asset"]["family"] == "triangle"
            print(left, right, mesh["result"]["stats"])
            req = dict(version=1, project=service.project, op="scene", revision=a.base, run=mesh["run"],
                       artifact=mesh["result"]["artifact"])
            for metric in (None, "quality", "size", "domain"):
                assert render_data(service, Scene(**req, metric=metric))
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, (row, f) in enumerate(zip(result["series"], [100, 200], strict=True)):
            field, level, velocity_field, active_field, reactive_field = row["fields"]
            assert [r["unit"] for r in (velocity_field, active_field, reactive_field)] == ["m/s", "W/m^2", "W/m^2"]
            assert level["unit"] == "dB" and level["alias"] == "acpr.Lp"
            assert field["axes"]["frequency_Hz"] == f and field["unit"] == "Pa"
            args = dict(**addr, mesh=field["mesh"], field=field["name"], checksum=field["hash"], frame=i)
            count = a.call("nodal-statistics", **args)["total"]
            chunks = []
            for start in range(0, count, 1024):
                samples = a.call("native-samples", **args, start=start, count=min(1024, count-start))
                chunks.append(np.frombuffer(base64.b64decode(samples["binary"]), dtype="<f8").reshape(-1, 5))
            x, _, _, real, imag = np.vstack(chunks).T
            k = 2*np.pi*f/343.2
            exact = np.sin(k*(1-x))/np.sin(k) if termination == "soft" else np.exp(-1j*k*x)
            if termination == "acceleration":
                exact *= -1j*1.204/k
            levels = a.call("nodal-statistics", **addr, field=level["name"], checksum=level["hash"],
                            mesh=level["mesh"], frame=i)["statistics"]["Sound pressure level"]
            assert levels["derived"] and levels["source"]["quantity"]["unit"] == "dB"
            maximum = 20*np.log10(np.abs(real + 1j*imag).max()/np.sqrt(2)/20e-6)
            assert levels["maximum"]["value"] == pytest.approx(maximum, abs=1e-9)
            if termination in ("soft", "pwr"):
                def vector(record):
                    key = dict(args, field=record["name"], checksum=record["hash"])
                    columns = 3 + len(record["components"])
                    raw = [a.call("native-samples", **key, start=j, count=min(1024, count-j))["binary"]
                           for j in range(0, count, 1024)]
                    return np.frombuffer(b"".join(map(base64.b64decode, raw)), dtype="<f8").reshape(-1, columns)[:, 3:]

                velocity = vector(velocity_field)
                vx = velocity[:, 0] + 1j * velocity[:, 3]
                intensity = vector(active_field) + 1j * vector(reactive_field)
                impedance = 1.204 * 343.2
                expected_v = (-1j * np.cos(k * (1-x)) / np.sin(k)
                              if termination == "soft" else exact) / impedance
                expected_i = 0.5 * exact * expected_v.conj()
                relative_v = np.linalg.norm(vx - expected_v) / np.linalg.norm(expected_v)
                relative_i = np.linalg.norm(intensity[:, 0] - expected_i) / np.linalg.norm(expected_i)
                print("velocity/intensity relative L2", f, relative_v, relative_i, flush=True)
                assert relative_v < .003 and relative_i < .003
                if termination == "soft":
                    assert np.max(np.abs(intensity.real)) < 1e-8
                else:
                    assert np.all(intensity[:, 0].real > 0)
            error = np.max(np.abs(real + 1j*imag - exact))
            print(termination, f, error, imag[x.argmax()], flush=True)
            assert error < 2e-2
            if termination == "imp":
                source = dict(**addr, frame=i, field=active_field["name"], mesh=active_field["mesh"],
                              checksum=active_field["hash"], name="x", derived=True)
                result_power = a.call("evaluate-analysis", spec=dict(kind="integral", source=source,
                                      level="boundary", entities=[right], revolved=False))["outward"]
                assert result_power["unit"] == "W"
                assert result_power["value"] == pytest.approx(.05**2/(2*1.204*343.2), rel=.004)
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert row["source"]["field_hash"].encode() in packet


def test_acoustic_density():
    from studio.engineering.fields import acoustic_density

    deck = "Material 1\n  Density = Real 1.204e0\nEnd\n"
    assert acoustic_density(deck.replace("\n", "\r\n")) == 1.204
    for invalid in ("", deck * 2, deck.replace("End", "Density = Variable Time\nEnd"),
                    deck.replace("1.204e0", "0"), deck.replace("1.204e0", "1e999")):
        assert acoustic_density(invalid) is None


def verify_power_spectrum(author, result, quantity, **side):
    source = {key: result["source"][key] for key in ("run", "revision", "artifact")}
    spec = dict(kind="acoustic-power", source=source, quantity=quantity, **side)
    response = author.call("evaluate-analysis", spec=spec)
    assert response["axis"] == "frequency"
    assert response["axis_unit"] == "Hz"
    unit = response["acoustic_power"]["unit"]
    assert unit == result["series"][0]["acoustic_power"].get("unit", "W")
    suffix = "W_per_m" if unit == "W/m" else "W"
    for sample, frame in zip(response["samples"], result["series"], strict=True):
        power = frame["acoustic_power"]
        assert sample["source"] == frame["source"]
        assert sample["coordinate"] == frame["source"]["quantity"]["frequency_Hz"]
        assert sample["pressure_hash"] == power["pressure"]["hash"]
        if side:
            row, = [row for row in power["boundaries"] if all(row[k] == v for k, v in side.items())]
            assert sample["value"] == row[f"{quantity}_{suffix}"]
        else:
            assert sample["value"] == power[f"absorbed_{suffix}"]
    return spec, response


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_layered_duct(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, interface, width, height = .16, .052, .02, .015
    fluids = ((1.25, 340.), (2.5, 270.))
    frequencies = [1800., 3200.]
    termination = 540 + 85j
    planar = dimension == "2D"
    revolved = dimension == "2Daxi"
    axial = 1 if revolved else 0
    measure = np.pi*width**2 if revolved else width if planar else width*height
    suffix = "W_per_m" if planar else "W"
    with Service.blank(tmp_path / "layered-duct") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "3D":
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            step = tmp_path/"acoustic-layers.step"
            with geometry.session("STEP acoustic layers") as gmsh:
                gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
                gmsh.model.occ.addBox(0, 0, 0, 1000*interface, 1000*width, 1000*height)
                gmsh.model.occ.addBox(1000*interface, 0, 0, 1000*(length-interface), 1000*width, 1000*height)
                gmsh.model.occ.synchronize()
                gmsh.write(str(step))
            a.insert("import", file=upload(a, step.read_bytes()))
        elif revolved:
            a.insert("rectangle", w=f"{width}[m]", h=f"{interface}[m]")
            a.insert("rectangle", y=f"{interface}[m]", w=f"{width}[m]", h=f"{length-interface}[m]")
        else:
            a.insert("rectangle", w=f"{interface}[m]", h=f"{width}[m]")
            a.insert("rectangle", x=f"{interface}[m]", w=f"{length-interface}[m]", h=f"{width}[m]")
        a.prepare()
        a.interface("acpr")
        a.interface("freq")
        geometry = a.shape["entities"]
        left, right = sorted(geometry["domain"], key=lambda item: item["bounds"][axial])
        for region, (density, speed) in zip((left, right), fluids, strict=True):
            a.assign("material", [region["number"]], rho=f"{density}[kg/m^3]", c=f"{speed}[m/s]")

        def boundary(x):
            face, = [b["number"] for b in geometry["boundary"] if np.allclose(b["bounds"][axial::3], x, atol=1e-9)]
            return face

        inlet, junction, outlet = map(boundary, (0., interface, length))
        a.assign("acpr.pressure", [inlet], p0="1[Pa]")
        a.assign("acpr.imp", [outlet], Z=f"{termination.real}[Pa*s/m]", Zimag=f"{termination.imag}[Pa*s/m]")
        a.size("9[mm]")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, axial]*sol.scale
            for i, frequency in enumerate(frequencies):
                omega = 2*np.pi*frequency

                def propagate(pressure, velocity, displacement, fluid):
                    density, speed = fluid
                    impedance = density*speed
                    phase = omega*displacement/speed
                    cosine, sine = np.cos(phase), -1j*np.sin(phase)
                    return (cosine*pressure + sine*impedance*velocity,
                            sine*pressure/impedance + cosine*velocity)

                p_right, v_right = 1.+0j, 1/termination
                p_join, v_join = propagate(p_right, v_right, interface-length, fluids[1])
                p_left, v_left = propagate(p_join, v_join, -interface, fluids[0])
                expected = np.where(x <= interface,
                                    propagate(p_join, v_join, x-interface, fluids[0])[0],
                                    propagate(p_right, v_right, x-length, fluids[1])[0])/p_left
                wave = sol.arrays(i)["pressure wave"]
                observed = wave[:, 0] + 1j*wave[:, 1]
                assert np.linalg.norm(observed-expected)/np.linalg.norm(expected) < .002
                assert len(sol.topo.bulk) == 2
                report = result["series"][i]["acoustic_power"]
                assert report["unit"] == ("W/m" if planar else "W")
                assert report.get("revolved", False) is revolved
                if revolved:
                    edges_on_axis = {b["number"] for b in geometry["boundary"] if np.allclose(b["bounds"][::3], 0.)}
                    assert edges_on_axis and all(side["boundary"] not in edges_on_axis for side in report["boundaries"])
                sides = {(row["domain"], row["boundary"]): row for row in report["boundaries"]}
                record = next(r for r in result["series"][i]["fields"] if r["name"] == "acoustic_phasor")
                assert report["pressure"] == {key: record[key] for key in ("name", "hash", "mesh")}

                def power(pressure, velocity):
                    return .5*measure*pressure*velocity.conjugate()/abs(p_left)**2

                for region, face, expected_power in (
                    (left, inlet, -power(p_left, v_left)),
                    (left, junction, power(p_join, v_join)),
                    (right, junction, -power(p_join, v_join)),
                    (right, outlet, power(p_right, v_right)),
                ):
                    row = sides[region["number"], face]
                    assert row["length_m" if planar else "area_m2"] == pytest.approx(measure)
                    actual = complex(row[f"active_{suffix}"], row[f"reactive_{suffix}"])
                    assert actual == pytest.approx(expected_power, rel=.018)
                assert abs(report[f"exterior_active_{suffix}"]) < .015*power(p_right, v_right).real
                assert report[f"max_interface_imbalance_{suffix}"] < .015*abs(power(p_join, v_join))

        verify_power_spectrum(a, result, "active", domain=left["number"], boundary=junction)
        spec, response = verify_power_spectrum(a, result, "reactive", domain=right["number"], boundary=junction)
        saved_id = uid()
        a.call("save-analysis", key=uid(), analysis=saved_id, previous=0, title="Transmission", spec=spec)
        saved, = [row for row in a.call("analyses")["analyses"] if row["analysis"] == saved_id]
        assert a.call("evaluate-analysis", spec=saved["spec"]) == response
        with pytest.raises(Error, match="acoustic-power-selection"):
            a.call("evaluate-analysis", spec={**spec, "boundary": inlet})



@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_damped_duct(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, width, height = .16, .02, .015
    density, speed, damping = 1.25, 340., 8.
    frequencies = (1800., 3200.)
    planar = dimension == "2D"
    revolved = dimension == "2Daxi"
    axial = 1 if revolved else 0
    inner = width/2
    measure = np.pi*((inner+width)**2-inner**2) if revolved else width if planar else width*height
    suffix = "W_per_m" if planar else "W"

    def wavenumber(frequency):
        lossless = 2*np.pi*frequency/speed
        return np.sqrt(lossless**2 - 1j*lossless*damping)

    with Service.blank(tmp_path / "damped-duct") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if planar:
            a.insert("rectangle", w=f"{length}[m]", h=f"{width}[m]")
        elif revolved:
            a.insert("rectangle", x=f"{inner}[m]", w=f"{width}[m]", h=f"{length}[m]")
        else:
            a.insert("block", w=f"{length}[m]", d=f"{width}[m]", h=f"{height}[m]")
        a.prepare()
        a.interface("acpr")
        a.interface("freq")
        material = dict(rho=f"{density}[kg/m^3]", c=f"{speed}[m/s]")
        with pytest.raises(Error, match="range"):
            a.assign("material", [1], **material, sound_damping="-1[1/m]")
        a.assign("material", [1], **material, sound_damping=f"{damping}[1/m]")
        inlet, outlet = [
            next(face["number"] for face in a.shape["entities"]["boundary"] if np.allclose(face["bounds"][axial::3], x, atol=1e-9))
            for x in (0., length)
        ]
        a.assign("acpr.pressure", [inlet], p0="1[Pa]")
        impedances = [2*np.pi*f*density/wavenumber(f) for f in frequencies]
        knots = [[f, float(z.real), float(z.imag)] for f, z in zip(frequencies, impedances, strict=True)]
        a.edit("assign", kind="acpr.imp", build=a.shape["build"], numbers=[outlet],
               acoustic_impedance=dict(citation="Analytical damped-duct termination", samples_hz=knots))
        a.size("9[mm]")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, axial]*sol.scale
            for i, frequency in enumerate(frequencies):
                k = wavenumber(frequency)
                wave = sol.arrays(i)["pressure wave"]
                pressure = wave[:, 0]+1j*wave[:, 1]
                reference = np.exp(-1j*k*x)
                assert np.linalg.norm(pressure-reference)/np.linalg.norm(reference) < .002
                report = result["series"][i]["acoustic_power"]
                assert report.get("revolved", False) is revolved
                assert next(row for row in report["boundaries"] if row["boundary"] == outlet)[
                    "length_m" if planar else "area_m2"] == pytest.approx(measure)
                integral = np.expm1(2*k.imag*length)/(2*k.imag)
                expected_loss = measure*damping*integral/(2*density*speed)
                assert report[f"absorbed_{suffix}"] == pytest.approx(expected_loss, rel=.003)
                assert abs(report[f"active_balance_residual_{suffix}"]) < .012*expected_loss
        verify_power_spectrum(a, result, "absorption")


@pytest.mark.parametrize("dimension", ["3D", "2Daxi"])
def test_monopole_sources_preserve_closed_cavity_phasor(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    frequencies = [240, 480]
    pressure_rate = -220 + 440j
    damping = 2.5 if dimension == "3D" else 0.
    with Service.blank(tmp_path/"monopole-cavity") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "3D":
            a.insert("block", w="60[mm]", d="10[mm]", h="40[mm]")
        else:
            inner = a.insert("rectangle", w="30[mm]", h="40[mm]")
            outer = a.insert("rectangle", x="30[mm]", w="30[mm]", h="40[mm]")
            a.insert("union", input=[inner, outer], interior=True)
        a.prepare()
        a.interface("acpr")
        a.interface("freq")
        domains = a.shape["entities"]["domain"]
        media = {}
        for i, domain in enumerate(domains):
            density, speed = (1.24, 340) if i == 0 else (2.48, 280)
            number = domain["number"]
            media[number] = (density, speed)
            a.assign("material", [number], rho=f"{density}[kg/m^3]", c=f"{speed}[m/s]",
                     sound_damping=f"{damping}[1/m]")
            strength = pressure_rate/(density*speed**2)
            if i == 0:
                with pytest.raises(Error, match="dimension"):
                    a.assign("acpr.src", [number], source_real="1[Pa]", source_imag="0[1/s]")
                source_node = a.assign("acpr.src", [number], source_real="0[1/s]", source_imag="0[1/s]")
                assert any("nonzero" in message for message in a.science()["diagnostics"])
            else:
                source_node = None
            a.assign("acpr.src", [number], node=source_node, source_real=f"{strength.real:.16g}[1/s]",
                     source_imag=f"{strength.imag:.16g}[1/s]")
        a.size("12[mm]")
        view = a.science()
        a.edit("configure-frequency", study=view["study"], frequencies=[f"{f}[Hz]" for f in frequencies])
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        src = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=src["artifact"])
        with solution_archive(service.artifact(address), src) as sol:
            assert set(sol.topo.bulk) == {item["number"] for item in domains}
            for frame, f in enumerate(frequencies):
                # Rigid boundaries and equal rho*c^2*s in each domain give a
                # constant solution with zero normal velocity on both sides.
                omega = 2*np.pi*f
                expected = -1j*pressure_rate/omega
                if damping:
                    expected /= 1 - 1j*damping*media[1][1]/omega
                p_re, p_im = sol.arrays(frame)["pressure wave"].T[:2]
                actual = p_re + 1j*p_im
                np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-8)
                print(dimension, f, actual[0], np.max(np.abs(expected-actual)))
                report = result["series"][frame]["acoustic_power"]
                record, = [item for item in result["series"][frame]["fields"] if item["name"] == "acoustic_phasor"]
                assert report["pressure"]["hash"] == record["hash"]
                assert report["unit"] == "W"
                expected_supplied = 0j
                for row in report["sources"]:
                    domain = row["domain"]
                    density, speed = media[domain]
                    strength = pressure_rate/(density*speed**2)
                    if dimension == "3D":
                        volume = .06*.01*.04
                    else:
                        bounds = next(item["bounds"] for item in domains if item["number"] == domain)
                        volume = np.pi*(bounds[3]**2-bounds[0]**2)*.04
                    assert row["volume_m3"] == pytest.approx(volume)
                    work = .5*expected*strength.conjugate()*volume
                    expected_supplied += work
                    assert complex(row["active_W"], row["reactive_W"]) == pytest.approx(work, abs=1e-14)
                assert len(report["sources"]) == len(domains)
                supplied = complex(report["supplied_active_W"], report["supplied_reactive_W"])
                assert supplied == pytest.approx(expected_supplied, abs=1e-14)
                assert report["exterior_active_W"] == pytest.approx(0, abs=1e-14)
                assert report["active_balance_residual_W"] == pytest.approx(0, abs=1e-14)
                if damping:
                    absorbed = damping*abs(expected)**2*volume/(2*density*speed)
                    assert report["absorbed_W"] == pytest.approx(absorbed, abs=1e-14)
                    assert supplied.real == pytest.approx(absorbed, abs=1e-14)


@pytest.mark.parametrize("dimension, drive", [("2D", "pressure"), ("3D", "acceleration")])
def test_transient_duct_pulse(tmp_path, dimension, drive):
    from studio.engineering.contracts import digest
    from studio.engineering.fields import field_record, solution_archive

    length, duration, amplitude = .16, .0006, 5.
    rho, speed = 1.204, 343.2
    interval, outputs = .00008, 16
    t = np.linspace(0, duration, 31)
    pressure = amplitude*np.sin(np.pi*t/duration)**2
    if drive == "pressure":
        unit, values, key, kind = "Pa", pressure, "p0", "acpr.pressure"
    else:
        acceleration = amplitude*np.pi/duration*np.sin(2*np.pi*t/duration)/(rho*speed)
        unit, values, key, kind = "m/s^2", acceleration, "an", "acpr.nacc"
    sample_times = np.r_[t, interval*outputs]
    sample_values = np.r_[values, 0.]
    sample_values[-2] = 0.

    with Service.blank(tmp_path/"acoustic-pulse") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w=f"{length}[m]", h="20[mm]")
        else:
            a.insert("block", w=f"{length}[m]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        a.assign("material", [1], library="Air")
        ends = sorted(a.shape["entities"]["boundary"], key=lambda face: sum(face["bounds"][::3]))
        inlet, outlet = ends[0]["number"], ends[-1]["number"]
        a.edit("define", kind="func.interp", name="pulse", argument="time", argument_unit="s", output_unit=unit,
               table=[dict(x=f"{x:.12g}[s]", y=f"{y:.12g}[{unit}]")
                      for x, y in zip(sample_times, sample_values, strict=True)])
        a.assign(kind, [inlet], **{key: "pulse(t)"})
        radiation = a.assign("acpr.pwr", [outlet])
        view = a.science()
        study = view["study"]
        a.edit("configure-time", study=study, interval=f"{interval}[s]", outputs=outputs+1, substeps=10, bdf="2")
        assert any(ref["code"] == "acoustic-time-coverage" and ref["field"] == key
                   for ref in a.science()["issue_refs"].values())
        a.edit("configure-time", study=study, interval=f"{interval}[s]", outputs=outputs, substeps=10, bdf="2")
        a.size("6[mm]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        schedule, = result["load_schedules"]
        assert schedule["entities"] == [inlet] and schedule["unit"] == unit and schedule["table"] == "pulse"
        np.testing.assert_allclose(schedule["samples"], np.column_stack([sample_times, sample_values]), rtol=1e-11)
        assert schedule["checksum"] == digest({key: value for key, value in schedule.items() if key != "checksum"})
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(addr)
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            np.testing.assert_allclose([frame.value for frame in sol.frames],
                                       np.arange(1, outputs+1)*interval, rtol=0, atol=1e-12)
            integral = np.r_[0., np.cumsum(np.diff(sample_times)*(sample_values[:-1]+sample_values[1:])/2)]
            errors = []
            for i, frame in enumerate(sol.frames):
                delay = np.clip(frame.value - x/speed, 0., sample_times[-1])
                if drive == "pressure":
                    reference = np.interp(delay, sample_times, sample_values)
                else:
                    j = np.clip(np.searchsorted(sample_times, delay, side="right")-1, 0, len(sample_times)-2)
                    dt = delay-sample_times[j]
                    slope = (sample_values[j+1]-sample_values[j])/(sample_times[j+1]-sample_times[j])
                    reference = rho*speed*(integral[j]+dt*(sample_values[j]+slope*dt/2))
                record, = result["series"][i]["fields"]
                checked, actual = field_record(sol, "transient_acoustic_pressure", view["component"], i,
                                               with_array=True)
                assert record == checked and record["unit"] == "Pa"
                assert record["axes"] == {"time_s": frame.value}
                assert record["hash"] == digest(actual.astype("<f8").tobytes())
                errors.append(np.max(np.abs(actual-reference)))
            print(dimension, drive, len(x), "max and final error [Pa]", max(errors), errors[-1])
            assert max(errors) < .065
            assert errors[-1] < .004
        record, = result["series"][7]["fields"]
        spec = dict(kind="profile", start_m=[.08, .01, .01 if dimension == "3D" else 0], history_axis="time",
                    source=dict(run=job["run"], revision=job["revision"], frame=7, artifact=source["artifact"],
                                field=record["name"], checksum=record["hash"], mesh=record["mesh"],
                                name=record["name"], derived=False))
        history = a.call("evaluate-analysis", spec=spec)
        assert len(history["samples"]) == outputs
        assert max(row["value"] for row in history["samples"]) > 4.8

        if dimension == "2D":
            a.edit("remove-input", node=radiation)
            a.assign("acpr.soft", [outlet])
            reflected = run_job(a, "compute", study=study, mesh=mesh["run"])
            source = reflected["result"]["source"]
            addr.update(run=reflected["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(addr), source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale
                errors = []
                for i, frame in enumerate(sol.frames):
                    outgoing = [frame.value-(2*j*length+x)/speed for j in range(2)]
                    incoming = [frame.value-(2*(j+1)*length-x)/speed for j in range(2)]
                    reference = sum(np.interp(delay, sample_times, sample_values) for delay in outgoing)
                    reference -= sum(np.interp(delay, sample_times, sample_values) for delay in incoming)
                    actual = sol.arrays(i)["acoustic pressure"]
                    np.testing.assert_array_equal(actual[np.isclose(x, length)], 0.)
                    errors.append(np.max(np.abs(actual-reference)))
                print("2D soft termination max error [Pa]", max(errors))
                assert max(errors) < .075


def test_transient_transmission_through_a_fluid_interface(tmp_path):
    from studio.engineering.fields import solution_archive

    length, junction, width = .16, .10, .02
    rho_left, speed_left = 1.204, 343.2
    rho_right, speed_right = 2.4, 260.
    impedance_left, impedance_right = rho_left*speed_left, rho_right*speed_right
    reflection = (impedance_right-impedance_left)/(impedance_left+impedance_right)
    pulse_times = np.linspace(0., .0006, 31)
    times = np.r_[pulse_times, .00128]
    pressures = np.r_[5*np.sin(np.pi*pulse_times/.0006)**2, 0.]
    pressures[-2] = 0.

    with Service.blank(tmp_path/"layered-pulse") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w=f"{junction}[m]", h=f"{width}[m]")
        a.insert("rectangle", x=f"{junction}[m]", w=f"{length-junction}[m]", h=f"{width}[m]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        geometry = a.shape["entities"]
        left, right = sorted(geometry["domain"], key=lambda domain: domain["bounds"][0])
        for region, rho, speed in ((left, rho_left, speed_left), (right, rho_right, speed_right)):
            a.assign("material", [region["number"]], rho=f"{rho}[kg/m^3]", c=f"{speed}[m/s]")
        inlet, outlet = [next(face["number"] for face in geometry["boundary"]
                              if np.allclose(face["bounds"][::3], x, atol=1e-9)) for x in (0., length)]
        a.edit("define", kind="func.interp", name="pulse", argument="time", argument_unit="s", output_unit="Pa",
               table=[dict(x=f"{t:.12g}[s]", y=f"{p:.12g}[Pa]") for t, p in zip(times, pressures, strict=True)])
        a.assign("acpr.pressure", [inlet], p0="pulse(t)")
        a.assign("acpr.pwr", [outlet])
        a.size("5[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-time", study=study, interval="0.08[ms]", outputs=16, substeps=10, bdf="2")
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        source = job["result"]["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            assert len(sol.topo.bulk) == 2
            x = sol.topo.nodes[:, 0]*sol.scale
            for index, frame in enumerate(sol.frames):
                def pulse(delay):
                    return np.interp(frame.value-delay, times, pressures)

                # Each return to the pressure-controlled inlet changes sign.
                # At the absorbing end of the second fluid no wave returns.
                incident = sum((-reflection)**n*pulse((2*n*junction+x)/speed_left) for n in range(3))
                reflected = reflection*sum((-reflection)**n*pulse((2*(n+1)*junction-x)/speed_left)
                                           for n in range(3))
                transmitted = (1+reflection)*sum((-reflection)**n*pulse((2*n+1)*junction/speed_left
                                                                       +(x-junction)/speed_right)
                                                 for n in range(3))
                expected = np.where(x <= junction, incident+reflected, transmitted)
                actual = sol.arrays(index)["acoustic pressure"]
                np.testing.assert_allclose(actual, expected, atol=.045, rtol=0.)


@pytest.mark.parametrize("dimension, ratios", [("2D", (.5, 2.)), ("3D", (2.,))])
def test_transient_resistive_termination(tmp_path, dimension, ratios):
    from studio.engineering.fields import solution_archive

    length, duration, amplitude = .16, .0006, 5.
    density, speed = 1.204, 343.2
    interval, outputs = .00008, 16
    knots = np.linspace(0, duration, 31)
    times = np.r_[knots, interval*outputs]
    drive = np.r_[amplitude*np.sin(np.pi*knots/duration)**2, 0.]
    drive[-2] = 0.
    project = tmp_path/"resistive-acoustic-termination"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="160[mm]", h="20[mm]")
        else:
            a.insert("block", w="160[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        a.assign("material", [1], library="Air")
        ends = sorted(a.shape["entities"]["boundary"], key=lambda face: sum(face["bounds"][::3]))
        inlet, outlet = ends[0]["number"], ends[-1]["number"]
        a.edit("define", kind="func.interp", name="pulse", argument="time", argument_unit="s", output_unit="Pa",
               table=[dict(x=f"{t:.12g}[s]", y=f"{p:.12g}[Pa]") for t, p in zip(times, drive, strict=True)])
        a.assign("acpr.pressure", [inlet], p0="pulse(t)")
        termination = a.assign("acpr.imp", [outlet], Z="1[Pa*s/m]", Zimag="1[Pa*s/m]")
        if dimension == "2D":
            assert any(row["code"] == "acoustic-impedance-resistive" and row["field"] == "Zimag"
                       for row in a.science()["issue_refs"].values())
            a.assign("acpr.imp", [outlet], node=termination, Z="1[Pa*s/m]", Zimag="0[Pa*s/m]")
            assert any(row["code"] == "acoustic-impedance-range" and row["field"] == "Z"
                       for row in a.science()["issue_refs"].values())
        view = a.science()
        study = view["study"]
        a.edit("configure-time", study=study, interval="80[us]", outputs=outputs, substeps=10, bdf="2")
        a.size("6[mm]")
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        for ratio in ratios:
            resistance = ratio*density*speed
            node = a.assign("acpr.imp", [outlet], node=termination, Z=f"{resistance:.12g}[Pa*s/m]", Zimag="0[Pa*s/m]")
            assert node == termination and a.science()["mesh"] == mesh
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            job = run_job(a, "compute", study=study, mesh=mesh)
            result = job["result"]
            source = result["source"]
            law, = result["transient_acoustic_impedance"]
            reflection = (ratio-1)/(ratio+1)
            assert law["domain"] == 1 and law["boundaries"] == [outlet]
            assert law["resistance_Pa_s_m"] == pytest.approx(resistance)
            assert law["fluid_impedance_Pa_s_m"] == pytest.approx(density*speed)
            assert law["normal_reflection"] == pytest.approx(reflection)
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale
                maximum = dot = norm = 0.
                for i, frame in enumerate(sol.frames):
                    def pulse(distance):
                        return np.interp(frame.value-distance/speed, times, drive)

                    incident = pulse(x)
                    # The first echo from the imposed-pressure inlet reverses sign.
                    echo = pulse(2*length-x)-pulse(2*length+x)
                    actual = sol.arrays(i)["acoustic pressure"]
                    maximum = max(maximum, float(np.max(abs(actual-incident-reflection*echo))))
                    dot += float((actual-incident) @ echo)
                    norm += float(echo @ echo)
                    pressure, rate = result["series"][i]["fields"]
                    assert pressure["unit"] == "Pa" and rate["unit"] == "Pa/s"
                recovered = dot/norm
                assert abs(recovered-reflection) < .006
                assert maximum < .055
                print("Transient acoustic termination", dimension, ratio, job["run"], maximum, recovered, flush=True)

def test_annular_transient_acoustic_radial_wave(tmp_path):
    from studio.engineering.fields import solution_archive

    inner, outer, speed = .02, .18, 343.2
    amplitude, slope, density = 10., 5000., 1.204
    times = np.array([0., .00128])
    project = tmp_path/"annular-acoustic-wave"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.edit("parameters", rows=[dict(name="boreRadius", expr="0[mm]")])
        a.insert("rectangle", x="boreRadius", w="160[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        view = a.science()
        assert any(row["code"] == "acoustic-transient-annulus" for row in view["issue_refs"].values())
        a.edit("parameters", rows=[dict(name="boreRadius", expr="20[mm]")])
        a.prepare()
        a.assign("material", [1], c="343.2[m/s]", rho="1.204[kg/m^3]")
        a.assign("acpr.start", initial_pressure="10[Pa/m^2]*x*x",
                 initial_pressure_rate="5000[Pa/(m^2*s)]*x*x")
        radial_edges = [next(face["number"] for face in a.shape["entities"]["boundary"]
                             if np.allclose(face["bounds"][::3], radius, atol=1e-9)) for radius in (inner, outer)]
        radiation = a.assign("acpr.pwr", [radial_edges[0]])
        assert any(row["code"] == "acoustic-annular-radiation-end" for row in a.science()["issue_refs"].values())
        a.edit("remove-input", node=radiation)
        for wall, radius, edge in zip(("innerPressure", "outerPressure"), (inner, outer), radial_edges, strict=True):
            values = radius**2*(amplitude+slope*times)
            a.edit("define", kind="func.interp", name=wall, argument="time", argument_unit="s", output_unit="Pa",
                   table=[dict(x=f"{t:.14g}[s]", y=f"{p:.14g}[Pa]") for t,p in zip(times, values, strict=True)])
            a.assign("acpr.pressure", [edge], p0=wall+"(t)")
        # p = r²(A + Bt) has zero second time derivative and radial Laplacian
        # 4(A + Bt). The pressure and source tables both represent it exactly in time.
        a.edit("define", kind="func.interp", name="radialInjection", argument="time", argument_unit="s",
               output_unit="1/s^2", table=[dict(x=f"{t:.14g}[s]", y=f"{s:.14g}[1/s^2]")
                                           for t,s in zip(times, -4*(amplitude+slope*times)/density, strict=True)])
        a.assign("acpr.pulse", [1], injection_derivative="radialInjection(t)")
        a.edit("configure-time", study=view["study"], interval="80[us]", outputs=16, substeps=20, bdf="2")
        errors = []
        for size in ("4[mm]", "2.5[mm]"):
            a.size(size)
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            source = result["source"]
            assert {law["unit"] for law in result["load_schedules"]} == {"Pa", "1/s^2"}
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                assert sol.meta["axi"] and sol.meta["acoustic_annulus"]
                radius = sol.topo.nodes[:, 0]*sol.scale
                maximum = velocity_error = 0.
                for i, frame in enumerate(sol.frames):
                    native = sol.arrays(i)
                    exact = radius**2*(amplitude+slope*frame.value)
                    rate = slope*radius**2
                    maximum = max(maximum, float(np.max(abs(native["acoustic pressure"]-exact))))
                    velocity_error = max(velocity_error, float(np.max(abs(native["acoustic pressure velocity"]-rate))))
                    pressure, derivative = result["series"][i]["fields"]
                    assert pressure["coordinates"] == derivative["coordinates"] == "Meridional X radius, Y axial"
                    assert pressure["unit"] == "Pa" and derivative["unit"] == "Pa/s"
                errors.append(maximum)
                print("Annular pressure wave", size, job["run"], maximum, velocity_error, flush=True)
                assert velocity_error < .1
        assert errors[1] < errors[0] < .00001


def test_annular_acoustic_cavity_modes(tmp_path):
    from studio.engineering.fields import solution_archive

    radius, outer, speed = .02, .18, 343.2
    project = tmp_path/"annular-acoustic-modes"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.edit("parameters", rows=[dict(name="boreRadius", expr="0[mm]")])
        a.insert("rectangle", x="boreRadius", w="160[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("eigen")
        assert any(row["code"] == "acoustic-modal-annulus" for row in a.science()["issue_refs"].values())
        a.edit("parameters", rows=[dict(name="boreRadius", expr="20[mm]")])
        a.prepare()
        a.assign("material", [1], c="343.2[m/s]", rho="1.204[kg/m^3]")
        end, = [face["number"] for face in a.shape["entities"]["boundary"]
                if np.allclose(face["bounds"][::3], outer, atol=1e-9)]
        soft = a.assign("acpr.soft", [end])
        a.size("4.5[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-eigen", study=study, analysis="modal", modes=4, shift="0[Hz]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        jobs = []
        for closed in (False, True):
            if closed:
                a.edit("remove-input", node=soft)
                assert a.science()["mesh"] == mesh
            jobs.append(run_job(a, "compute", study=study, mesh=mesh))

    # Cell-centred radial Sturm–Liouville problem with symmetry at the bore.
    # Its face conductance and cell mass are integrated independently from the finite element mesh.
    faces = np.linspace(radius, outer, 641)
    distance = faces[1]-faces[0]
    r = (faces[1:]+faces[:-1])/2
    mass = distance*r
    link = faces[1:-1]/distance
    off = -link/np.sqrt(mass[:-1]*mass[1:])
    with Service(project) as service:
        for closed, job in zip((False, True), jobs, strict=True):
            outer_link = 0. if closed else 2*outer/distance
            diagonal = np.r_[0., link]+np.r_[link, outer_link]
            roots, vectors = np.linalg.eigh(np.diag(diagonal/mass)+np.diag(off, 1)+np.diag(off, -1))
            expected = np.sqrt(np.maximum(roots[:4], 0.))*speed/(2*np.pi)
            shapes = vectors[:, :4]/np.sqrt(mass[:, None])
            if closed:
                expected[0] = 0.
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                assert sol.meta["acoustic_annulus"]
                actual = np.asarray([frame.value for frame in sol.frames])
                np.testing.assert_allclose(actual, expected, rtol=.0008, atol=0.)
                x = sol.topo.nodes[:, 0]*sol.scale
                for i, entry in enumerate(job["result"]["series"]):
                    record, = entry["fields"]
                    assert record["coordinates"] == "Meridional X radius, Y axial"
                    target = np.interp(x, np.r_[radius, r, outer],
                                       np.r_[shapes[0, i],shapes[:, i],shapes[-1, i] if closed else 0.])
                    native = sol.arrays(i)["acoustic pressure"]
                    correlation = native @ target/(np.linalg.norm(native)*np.linalg.norm(target))
                    assert abs(correlation) > .9999
                if closed:
                    assert sol.meta["native_acoustic_eigen"][0] == job["result"]["acoustic_uniform_mode"]["native_eigenvalue"]
                print("Annular modes", closed, job["run"], actual, expected,flush=True)

@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_transient_monopole_volume_source(tmp_path, dimension):
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    length, speed, density = .16, 343.2, 1.204
    times = np.array([0., .08, .16, .32, .40, .48, 1.28])*1e-3
    derivative = np.array([0., 750., 0., 0., -750., 0., 0.])
    project = tmp_path/"acoustic-volume-injection"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="80[mm]", h="20[mm]")
            a.insert("rectangle", x="80[mm]", w="80[mm]", h="20[mm]")
        else:
            a.insert("block", w="160[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        domains = a.shape["entities"]["domain"]
        driven = min(domains, key=lambda domain: domain["bounds"][0])["number"]
        a.assign("material", [domain["number"] for domain in domains], c="343.2[m/s]", rho="1.204[kg/m^3]")
        node = a.assign("acpr.pulse", [driven], injection_derivative="0[1/s^2]")
        view = a.science()
        assert any(issue["code"] == "zero-transient-acoustic-source" for issue in view["issue_refs"].values())
        if dimension == "2D":
            a.edit("define", kind="func.interp", name="cavityInjection", argument="time", argument_unit="s",
                   output_unit="1/s^2", table=[dict(x=f"{t:.14g}[s]", y=f"{s:.14g}[1/s^2]")
                                               for t, s in zip(times, derivative, strict=True)])
        a.assign("acpr.pulse", [driven], node=node,
                 injection_derivative="cavityInjection(t)" if dimension == "2D" else "20[1/s^2]")
        a.size("4[mm]" if dimension == "2D" else "20[mm]")
        interval, substeps = ("80[us]", 20) if dimension == "2D" else ("34[us]", 32)
        a.edit("configure-time", study=view["study"], interval=interval, outputs=16, substeps=substeps, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        schedule, = result["load_schedules"]
        assert schedule["entities"] == [driven] and schedule["level"] == "domain" and schedule["unit"] == "1/s^2"
        assert schedule["checksum"] == digest({k: v for k, v in schedule.items() if k != "checksum"})
        if dimension == "2D":
            assert schedule["table"] == "cavityInjection"
            np.testing.assert_allclose(schedule["samples"], np.column_stack((times, derivative)), atol=1e-14)
        else:
            assert "table" not in schedule
            np.testing.assert_allclose(schedule["samples"], [[0., 20.], [.000544, 20.]], atol=1e-14)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            modes = np.arange(1, 402, 2)
            wave = modes*np.pi/length
            omega = speed*wave
            shape = np.cos(wave[:, None]*x)
            coefficients = 2*np.sin(modes*np.pi/2)/(modes*np.pi)
            slope_changes = np.diff(np.r_[0., np.diff(derivative)/np.diff(times), 0.])
            errors = []
            for i, frame in enumerate(sol.frames):
                t = frame.value
                if dimension == "2D":
                    # Expand the driven half in hard-wall cosine modes and
                    # use the step-ramp response for every slope change.
                    delay = np.maximum(t-times, 0.)
                    response = (omega[:, None]*delay-np.sin(omega[:, None]*delay))/omega[:, None]**3
                    mean = slope_changes @ (delay**3/12)
                    exact = density*speed**2*(mean + (coefficients*(response @ slope_changes)) @ shape)
                else:
                    exact = .5*density*speed**2*20.*t**2
                actual = sol.arrays(i)["acoustic pressure"]
                errors.append(np.max(abs(exact-actual)))
                if dimension == "3D":
                    assert np.ptp(actual) < 1e-9
                assert result["series"][i]["fields"][0]["name"] == "transient_acoustic_pressure"
            print("Transient monopole", dimension, job["run"], max(errors), float(actual.min()), float(actual.max()))
            assert max(errors) < (.008 if dimension == "2D" else .001)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_viscous_acoustic_diffusivity_damps_transient_response(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, speed, amplitude, diffusivity = .16, 343.2, 2.5, 7.5
    omega = 2*np.pi*1000
    stop = .00128
    times = np.linspace(0., stop, 64)
    drive = amplitude*(1-np.cos(omega*times))

    with Service.blank(tmp_path/"viscous-duct") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w=f"{length}[m]", h="20[mm]")
        else:
            a.insert("block", w=f"{length}[m]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        material = a.assign("material", [1], c=f"{speed}[m/s]", rho="1.204[kg/m^3]",
                            sound_diffusivity=f"{diffusivity}[m^2/s]")
        inlet, outlet = [next(face["number"] for face in a.shape["entities"]["boundary"]
                              if np.allclose(face["bounds"][::3], x, atol=1e-9)) for x in (0., length)]
        a.edit("define", kind="func.interp", name="pressureDrive", argument="time", argument_unit="s", output_unit="Pa",
               table=[dict(x=f"{t:.12g}[s]", y=f"{p:.12g}[Pa]") for t, p in zip(times, drive, strict=True)])
        a.assign("acpr.pressure", [inlet], p0="pressureDrive(t)")
        if dimension == "2D":
            radiation = a.assign("acpr.pwr", [outlet])
            assert any(item["code"] == "acoustic-viscous-boundary" for item in a.science()["issue_refs"].values())
            a.edit("remove-input", node=radiation)
        a.assign("acpr.soft", [outlet])
        a.size("6[mm]" if dimension == "2D" else "8[mm]")
        info = a.science()
        a.edit("configure-time", study=info["study"], interval="0.08[ms]", outputs=16, substeps=10, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])["run"]
        phases = (diffusivity, 0.) if dimension == "2D" else (diffusivity,)
        final_peak = []
        for delta in phases:
            if delta == 0:
                a.assign("material", [1], node=material, c=f"{speed}[m/s]", rho="1.204[kg/m^3]",
                         sound_diffusivity="0[m^2/s]")
                assert a.science()["mesh"] == mesh
            job = run_job(a, "compute", study=info["study"], mesh=mesh)
            result = job["result"]
            if delta > 0:
                assert result["acoustic_diffusivity"] == [dict(domain=1, diffusivity_m2_s=delta)]
            else:
                assert "acoustic_diffusivity" not in result
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                x = sol.topo.nodes[:, 0]*sol.scale
                modes = np.arange(1, 401)
                wave = np.pi*modes/length
                stiffness = (wave*speed)**2
                damping = delta*wave**2
                # The boundary lift (1 - x/L) f(t) leaves homogeneous ends.
                # Projecting its second time derivative gives the modal driving term.
                response = -2*amplitude*omega**2/(np.pi*modes)/(stiffness-omega**2+1j*damping*omega)
                separation = np.sqrt((damping**2-4*stiffness).astype(complex))
                r1, r2 = (-damping+separation)/2, (-damping-separation)/2
                a1 = (omega*response.imag+r2*response.real)/separation
                a2 = -response.real-a1
                shape = np.sin(wave[:, None]*x)
                errors = []
                for i, frame in enumerate(sol.frames):
                    t = frame.value
                    modes_at_time = (response*np.exp(1j*omega*t)+a1*np.exp(r1*t)+a2*np.exp(r2*t)).real
                    expected = amplitude*(1-np.cos(omega*t))*(1-x/length) + modes_at_time @ shape
                    observed = sol.arrays(i)["acoustic pressure"]
                    errors.append(np.max(np.abs(observed-expected)))
                final_peak.append(float(np.max(np.abs(observed))))
                print("Viscous wave", dimension, delta, job["run"], max(errors), final_peak[-1], flush=True)
                assert max(errors) < .035
        if dimension == "2D":
            assert final_peak[0] < .75*final_peak[1]


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_transient_acoustic_initial_pressure_and_rate(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, speed = .16, 343.2
    eigen_angular_frequency = np.pi*speed/length
    pressure = "2[Pa]*sin(pi*x/(160[mm]))"
    rate = "-5000[Pa/s]*sin(pi*x/(160[mm]))"
    with Service.blank(tmp_path/"closed-pressure-pulse") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="160[mm]", h="20[mm]")
        else:
            a.insert("block", w="160[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("time")
        a.assign("material", [1], library="Air")
        ends = [face["number"] for face in a.shape["entities"]["boundary"]
                if any(np.allclose(face["bounds"][::3], x, atol=1e-9) for x in (0., length))]
        assert len(ends) == 2
        a.assign("acpr.soft", ends)
        a.assign("acpr.start", initial_pressure=pressure, initial_pressure_rate=rate)
        a.size("6[mm]" if dimension == "2D" else "8[mm]")
        view = a.science()
        assert view["time"]["acoustic_initial"]
        a.edit("configure-time", study=view["study"], interval="0.08[ms]", outputs=16, substeps=20, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        assert result["acoustic_initial_state"] == dict(pressure=pressure, pressure_rate=rate)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale
            shape = np.sin(np.pi*x/length)
            pressure_errors, rate_errors = [], []
            for i, frame in enumerate(sol.frames):
                t = frame.value
                w = eigen_angular_frequency
                native = sol.arrays(i)
                exact_pressure = (2*np.cos(w*t)-5000/w*np.sin(w*t))*shape
                exact_rate = (-2*w*np.sin(w*t)-5000*np.cos(w*t))*shape
                pressure_errors.append(np.max(np.abs(native["acoustic pressure"]-exact_pressure)))
                rate_errors.append(np.max(np.abs(native["acoustic pressure velocity"]-exact_rate)))
                record, = [field for field in result["series"][i]["fields"] if field["name"] == "acoustic_pressure_rate"]
                assert record["unit"] == "Pa/s" and record["axes"] == {"time_s": t}
            print(dimension, job["run"], max(pressure_errors), max(rate_errors), flush=True)
            assert max(pressure_errors) < .032
            assert max(rate_errors) < 215
        rate_record, = [field for field in result["series"][3]["fields"] if field["name"] == "acoustic_pressure_rate"]
        spec = dict(kind="profile", start_m=[.08, .01, .01 if dimension == "3D" else 0.], history_axis="time",
                    source=dict(run=job["run"], revision=job["revision"], frame=3, artifact=source["artifact"],
                                field=rate_record["name"], checksum=rate_record["hash"], mesh=rate_record["mesh"],
                                name=rate_record["name"], derived=False))
        history = a.call("evaluate-analysis", spec=spec)
        assert len(history["samples"]) == 16
        assert any(sample["value"] < 0 for sample in history["samples"])
        assert any(sample["value"] > 0 for sample in history["samples"])


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_acoustic_cavity_modes_include_the_closed_uniform_mode(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, speed = .16, 343.2
    count = 4
    with Service.blank(tmp_path/"acoustic-cavity-modes") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="160[mm]", h="20[mm]")
        else:
            a.insert("block", w="160[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("acpr")
        a.interface("eigen")
        a.assign("material", [1], library="Air")
        outlet, = [face["number"] for face in a.shape["entities"]["boundary"]
                   if np.allclose(face["bounds"][::3], length, atol=1e-9)]
        soft = a.assign("acpr.soft", [outlet])
        a.size("6[mm]" if dimension == "2D" else "8[mm]")
        view = a.science()
        study = view["study"]
        a.edit("configure-eigen", study=study, analysis="modal", modes=count, shift="0[Hz]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        cases = (False, True) if dimension == "2D" else (False,)
        for closed in cases:
            if closed:
                a.edit("remove-input", node=soft)
                assert a.science()["mesh"] == mesh
            job = run_job(a, "compute", study=study, mesh=mesh)
            result = job["result"]
            source = result["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            harmonics = np.arange(count) if closed else np.arange(count)+.5
            reference_Hz = harmonics*speed/(2*length)
            with solution_archive(service.artifact(address), source) as sol:
                observed_Hz = np.array([frame.value for frame in sol.frames])
                np.testing.assert_allclose(observed_Hz, reference_Hz, rtol=.001, atol=0.)
                x = sol.topo.nodes[:, 0]*sol.scale
                for index, (factor, entry) in enumerate(zip(harmonics, result["series"], strict=True)):
                    record, = entry["fields"]
                    native = sol.arrays(index)["acoustic pressure"]
                    assert record["name"] == "acoustic_mode" and record["unit"] == "a.u."
                    assert record["axes"] == dict(frequency_Hz=observed_Hz[index], mode=index+1)
                    if factor == 0:
                        assert np.ptp(native) <= 1e-8*np.max(abs(native))
                        assert observed_Hz[0] == 0
                        assert (result["acoustic_uniform_mode"]["native_eigenvalue"]
                                == sol.meta["native_acoustic_eigen"][0])
                    else:
                        exact = np.cos(factor*np.pi*x/length)
                        assert abs(np.corrcoef(exact, native)[0, 1]) > .9999
                print("Acoustic cavity modes", dimension, closed, job["run"], observed_Hz, flush=True)
