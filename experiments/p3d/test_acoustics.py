"""Planar control and 3D extrusion of tests/test_pipeline.py::test_acoustic_duct."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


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
            field, level = row["fields"]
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
            error = np.max(np.abs(real + 1j*imag - exact))
            print(termination, f, error, imag[x.argmax()], flush=True)
            assert error < 2e-2
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert row["source"]["field_hash"].encode() in packet
