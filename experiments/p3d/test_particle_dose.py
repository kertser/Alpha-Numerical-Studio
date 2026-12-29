import io

import numpy as np
import pytest

from experiments.p3b1.test_cad import upload
from experiments.p3b2.test_science import Author, run_job
from studio.core import geometry
from studio.core.dose import DoseResult
from studio.engineering import foam
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_foundation_14_particles_to_spectral_dose(tmp_path):
    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    cad = tmp_path/"exposure-duct.step"
    with geometry.session("Exposure Duct") as g:
        g.option.setString("Geometry.OCCTargetUnit", "MM")
        g.model.occ.addBox(0, 0, 0, 20, 10, 10)
        g.model.occ.synchronize()
        g.write(str(cad))
    project = tmp_path/"exposure"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("import", file=upload(a, cad.read_bytes()))
        a.prepare()
        a.interface("spf")
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        faces = a.shape["entities"]["boundary"]
        inlet, = [f["number"] for f in faces if abs(f["bounds"][3]) < 1e-9]
        outlet, = [f["number"] for f in faces if abs(f["bounds"][0] - .02) < 1e-9]
        a.assign("spf.inlet", [inlet], U0="1[mm/s]")
        a.assign("spf.outlet", [outlet], p0="0[Pa]")
        a.edit("configure-trace", release=dict(mode="inlet", count=6, distribution="flux", pulses=1,
                                                period=1, seed=17, duration=120, step=.4))
        study = a.science()["study"]
        a.edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=.002)
        flow = run_job(a, "solve-foam", study=study)
        residence = flow["result"]["trajectory"]["rtd"]
        assert residence["outlet_recovery_fraction"] == pytest.approx(1)
        assert 10 < residence["mean"] < 40

        a.edit("add-ray-analysis")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [inlet], power="100[mW]")
        a.assign("optics.detector", [outlet])
        optical_study = a.science()["study"]
        a.edit("configure-optics", study=optical_study, packets=80000, batches=8, seed=12, threads=2,
               mesh_size=5, grid=[10, 1, 1], lines=[dict(wavelength_nm=254, weight=.6, absorption_per_m=0),
                                                     dict(wavelength_nm=280, weight=.4, absorption_per_m=0)])
        light = run_job(a, "trace-rays", study=optical_study)
        candidates = a.call("dose-inputs")
        assert [item["kind"] for item in candidates] == ["optical", "flow"]
        assert candidates[0]["topology"] == candidates[1]["topology"]
        with pytest.raises(Error, match="invalid-dose-source"):
            a.call("particle-dose", base=a.base, key=uid(), flow=light["run"], optical=flow["run"])
        job = run_job(a, "particle-dose", flow=flow["run"], optical=light["run"])

    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        report = result["dose"]
        assert report["inputs"]["flow"]["artifact"] == flow["result"]["source"]["artifact"]
        assert report["inputs"]["optical"]["artifact"] == light["result"]["artifact"]
        assert report["observations"]["coverage"] == ["complete"] * 6
        assert report["observations"]["termination"] == ["outlet"] * 6
        total = report["all_bands"]["statistics"]["mean"]
        # A normally incident, unattenuated 0.1 W beam over 1e-4 m² gives
        # 1000 W/m². Exposure scales with each independently computed residence time.
        np.testing.assert_allclose(report["all_bands"]["exposure_J_m2"],
                                   1000*np.asarray(report["observations"]["residence_s"]), rtol=.12)
        assert [item["wavelength_nm"] for item in report["spectrum"]] == [254., 280.]
        assert sum(item["statistics"]["mean"] for item in report["spectrum"]) == pytest.approx(total)
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=result["artifact"]))
        archive = DoseResult.load(io.BytesIO(blob))
        np.testing.assert_allclose(archive.values()[0], report["all_bands"]["exposure_J_m2"])
        history = a.call("exposure-history", run=job["run"], artifact=result["artifact"], particle=2, band=0)
        assert history["coverage"] == "complete"
        assert history["samples_J_m2"][0] == 0
        assert history["samples_J_m2"][-1] == pytest.approx(report["spectrum"][0]["exposure_J_m2"][2])
        assert history["covered_s"] == pytest.approx(history["elapsed_s"])
        assert np.all(np.diff(history["samples_J_m2"]) >= 0)
