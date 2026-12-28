"""3D extrusion of tests/test_pipeline.py::test_acoustic_duct."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("termination", ["soft", "pwr", "imp"])
def test_duct(tmp_path, termination):
    project = tmp_path/"duct"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("acpr")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        with pytest.raises(Error, match="frequency-study-required"):
            a.interface("stationary")
        a.assign("material", [1], library="Air")
        a.assign("acpr.pressure", [1], p0="1[Pa]")
        fields = {"Z":"1.204*343.2[Pa*s/m]"} if termination == "imp" else {}
        a.assign("acpr."+termination, [6], **fields)
        a.size("30[mm]")
        a.interface("freq")
        study = a.science()["study"]
        a.edit("configure-frequency", study=study, frequencies=["100[Hz]", "200[Hz]"])
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, (row, f) in enumerate(zip(result["series"], [100, 200], strict=True)):
            field, = row["fields"]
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
            error = np.max(np.abs(real + 1j*imag - exact))
            print(termination, f, error, imag[x.argmax()], flush=True)
            assert error < 2e-2
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert row["source"]["field_hash"].encode() in packet
