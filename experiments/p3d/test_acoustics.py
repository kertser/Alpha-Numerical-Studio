"""Planar control and 3D extrusion of tests/test_pipeline.py::test_acoustic_duct."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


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
