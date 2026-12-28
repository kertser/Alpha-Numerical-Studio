"""Mass-damped forced rod with the legacy 12-cycle Bossak benchmark."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.core.results import Solution
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from tests.test_solid_dynamics import F1, exact_tip, tip
from web.scene import Scene, render_data


def test_forced_rod(tmp_path):
    project = tmp_path/"forced"
    f = F1/2
    alpha = .2*2*math.pi*F1
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="1[MPa]", Fy="0", Fz="0")
        a.assign("solid.damp", [1], alpha=f"{alpha}[1/s]", beta="0")
        a.size("80[mm]")
        a.interface("time")
        study = a.science()["study"]
        cfg = dict(study=study, outputs=60, substeps=10, interval=f"{1/(5*f)}[s]")
        with pytest.raises(Error, match="unsupported-combination"):
            a.edit("configure-time", **cfg, bdf="1")
        with pytest.raises(Error, match="undersampled-drive"):
            a.edit("configure-dynamics", **cfg, sine_frequency="10[kHz]")
        a.edit("configure-dynamics", **cfg, sine_frequency=f"{f}[Hz]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert len(result["series"]) == 60
        sol = Solution(str(project/job["attempt"]/"std1"/"sol_0_0"))
        ts = np.array([entry["source"]["quantity"]["time_s"] for entry in result["series"]])
        assert np.allclose(ts, np.arange(1, 61)/(5*f))
        u = exact_tip(f, alpha, 0)
        want = (u*np.exp(2j*math.pi*f*ts)).imag
        got = np.array([tip(sol, i) for i in range(len(ts))])
        errors = np.abs(got-want)/abs(u)
        print(errors[:5].max(), errors[-5:].max())
        assert errors[:5].max() > .05
        assert errors[-5:].max() < .01
        for i in (0, 59):
            row = result["series"][i]
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i,
                                 revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))
            assert row["source"]["field_hash"].encode() in packet
