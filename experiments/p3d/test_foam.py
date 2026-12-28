"""Foundation 13, matching the legacy straight channel with a uniform inlet."""
import io
import zipfile

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


def test_foam_channel(tmp_path):
    path = tmp_path/"foam"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        a.assign("spf.inlet", [1], U0="0.001[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        study = a.science()["study"]
        a.edit("flow-backend", study=study, backend="openfoam", cell_size_m=.0005)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["solver"]["solver"] == "openfoam"
        with pytest.raises(Error, match="elmer-flow-required"):
            a.edit("configure-flow", formulation="stokes")
        job = run_job(a, "solve-foam", study=study)
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        info = result["foam"]
        print(info, flush=True)
        assert info["cells"] == 4000 and result["convergence"] == "converged"
        assert all("reconstruction" in f["layout"] for f in result["fields"])
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        from web.scene import Scene, render_data
        scene = render_data(service, Scene(**addr, op="scene", revision=job["revision"]))
        assert source["field_hash"].encode() in scene
        blob = service.artifact(addr)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            raw = archive.read("work/std1/sol_0_0/cells.npz")
            assert digest(raw) == info["cell_hash"]
            with np.load(io.BytesIO(raw)) as cells:
                np.testing.assert_allclose(cells["pressure_Pa"], cells["kinematic_pressure_m2_s2"]*998.2)
                assert cells["velocity_m_s"].shape == (4000,3)
        with solution_archive(blob, source) as sol:
            outlet = np.isclose(sol.topo.nodes[:,0], .1, atol=1e-9)
            peak = sol.arrays(0)["velocity"][outlet,0].max()
            print(peak, flush=True)
            assert peak == pytest.approx(.0015, rel=.01)
        a.edit("flow-backend", study=study, backend="elmer")
        assert not a.science().get("foam")


def test_cancel_and_reject_unsupported(tmp_path):
    import time
    from studio.engineering import jobs
    from studio.engineering.contracts import uid
    path = tmp_path/"cancel"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        a.assign("spf.inlet", [1], U0=".001[m/s]")
        a.assign("spf.outlet", [4], p0="0")
        study = a.science()["study"]
        with pytest.raises(Error, match="openfoam-required"):
            a.call("solve-foam", study=study, base=a.base, key=uid())
        a.edit("flow-backend", study=study, backend="openfoam", cell_size_m=.00025)
        with pytest.raises(Error, match="independent-block-mesh"):
            a.call("generate-mesh", component=a.science()["component"], base=a.base, key=uid())
        gravity = a.assign("spf.gravity", [1], gx="1", gy="0")
        assert "Gravity" in str(a.science()["diagnostics"])
        with pytest.raises(Error, match="incomplete-model"):
            a.call("solve-foam", study=study, base=a.base, key=uid())
        a.edit("remove-input", node=gravity)
        run = a.call("solve-foam", study=study, base=a.base, key=uid())["run"]
        for _ in range(900):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE or (row["progress"] or {}).get("iteration"):
                break
            time.sleep(.1)
        assert row["status"] == "running" and row["progress"]["iteration"] > 0
        a.call("stop", run=run, key=uid())
    with Service(path) as service:
        a = Author(service)
        for _ in range(300):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE:
                break
            time.sleep(.1)
        assert row["status"] == "cancelled" and row["stop_requested"] and "result" not in row


@pytest.mark.parametrize("closure", ["k_epsilon", "k_omega_sst"])
def test_rans(tmp_path, closure):
    from tests import test_openfoam_turbulence as control
    from studio.engineering.foam import installation
    path = tmp_path/closure
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="800[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        water = a.science()["materials"]["Water, liquid"]
        nu = float(water["mu"])/float(water["rho"])
        speed = control.RE_B*nu/control.H
        a.assign("spf.inlet", [1], U0=f"{speed}[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        study = a.science()["study"]
        grid = dict(nx=control.NX, ny=control.NY, expansion_y=control.GROW)
        settings = dict(study=study, backend="openfoam", turbulence=dict(closure=closure, intensity=.05))
        with pytest.raises(Error, match="even-y-distribution-required"):
            a.edit("flow-backend", distribution=grid | dict(ny=19), **settings)
        a.edit("flow-backend", distribution=grid, **settings)
        job = run_job(a, "solve-foam", study=study)
        report = job["result"]["foam"]
        assert report["cells"] == control.NX*control.NY and report["closure"] == closure
        assert report["turbulence"]["k_m2_s2"][1] > 0
        folder = path/job["attempt"]/"std1"/"sol_0_0"
        result = control.measure_channel(installation()[0], str(folder), closure, nu)
        control.assert_channel_friction(closure, result)
        control.assert_first_cell(closure, result)
        control.assert_wall_range(closure, result)
    with Service(path) as service:
        assert Author(service).science()["foam"]["distribution"] == grid
