"""Two spectral lines through 100 mm of absorbing medium."""
import io
import zipfile

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.core.optics import OpticalResult
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_two_lines(tmp_path):
    project = tmp_path/"light"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1000[mW]")
        a.assign("optics.detector", [6])
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        lines = [dict(wavelength_nm=450, weight=.6, absorption_per_m=10),
                 dict(wavelength_nm=650, weight=.4, absorption_per_m=0)]
        settings = dict(study=view["study"], packets=8000, batches=8, seed=1,
                        threads=2, mesh_size=5, grid=[10, 1, 1])
        with pytest.raises(Error, match="increasing-wavelengths"):
            a.edit("configure-optics", lines=lines[::-1], **settings)
        a.edit("configure-optics", lines=lines, **settings)
        job = run_job(a, "trace-rays", study=view["study"])
    with Service(project) as service:
        a = Author(service)
        assert a.science()["optical"]["lines"] == lines
        result = a.call("run", run=job["run"])["result"]
        report = result["optical"]
        print(report, flush=True)
        expected = .6*np.exp(-1) + .4
        np.testing.assert_allclose(report["emitted_W"], [.6,.4], rtol=1e-9)
        assert report["detectors"][0]["power"] == pytest.approx(expected, rel=1e-9)
        assert report["balance"]["volume_absorbed_W"] == pytest.approx(1-expected, rel=1e-9)
        assert abs(report["balance"]["closure_W"]) < 1e-12
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=result["artifact"]))
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            name, = [p for p in archive.namelist() if p.endswith("/result.npz")]
            path = tmp_path/"result.npz"
            path.write_bytes(archive.read(name))
        mean, _ = OpticalResult.load(path).grid_values("fluence_rate")
        x = (np.arange(10)+.5)*.01
        exact = 2500*(.6*(np.exp(-10*(x-.005))-np.exp(-10*(x+.005)))/.1 + .4)
        np.testing.assert_allclose(mean.ravel(), exact, rtol=1e-6)


def test_cancel_trace_and_reopen(tmp_path):
    import time
    from studio.engineering import jobs
    from studio.engineering.contracts import uid
    project = tmp_path/"stop"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        study = a.science()["study"]
        with pytest.raises(Error, match="incomplete-model"):
            a.call("trace-rays", study=study, base=a.base, key=uid())
        with pytest.raises(Error, match="independent-optical-mesh"):
            a.call("generate-mesh", component=a.science()["component"], base=a.base, key=uid())
        with pytest.raises(Error, match="range"):
            a.assign("optics.medium", n="1", scattering="-1[1/m]", g="0")
        a.assign("optics.medium", n="1", scattering="100[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1[W]")
        a.edit("configure-optics", study=study, packets=1000000, batches=64, seed=123,
               grid=[5,5,5], mesh_size=5, threads=1,
               lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=10)])
        receipt = a.call("trace-rays", study=study, base=a.base, key=uid())
        run = receipt["run"]
        for _ in range(300):
            row = a.call("run", run=run)
            if (row["progress"] or {}).get("phase") == "solving":
                break
            time.sleep(.1)
        assert row["status"] == "running" and row["intent"]["profile"]["solver"] == "optical"
        a.call("stop", run=run, key=uid())
    with Service(project) as service:
        a = Author(service)
        for _ in range(300):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE:
                break
            time.sleep(.1)
        assert row["status"] == "cancelled" and row["stop_requested"] and "result" not in row
