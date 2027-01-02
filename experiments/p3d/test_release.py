"""Repeated injection into a native plug flow with analytical V/Q and exposure."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from experiments.p3d.test_flow import column
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_flux_weighted(tmp_path):
    project = tmp_path/"pulses"
    with Service.blank(project) as service:
        a = Author(service)
        column(a)
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2,3,4,5], variant="slip")
        release = dict(mode="inlet", distribution="flux", count=6, pulses=2, period=5, seed=42,
                       duration=45, step=.5, integrate_pressure=True)
        with pytest.raises(Error, match="release-budget"):
            a.edit("configure-trace", release=dict(release, count=40))
        a.edit("configure-trace", release=release)
        assert any("inlet" in p for p in a.science()["diagnostics"])
        a.assign("spf.inlet", [1], U0=".001")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        a.edit("configure-trace", release=dict(release, distribution="uniform", duration=1))
        short = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        spatial_jobs = {}
        for mode, end in (("line", [.01, .008, .008]), ("region", [.02, .008, .008])):
            spatial = dict(release, mode=mode, distribution="uniform", count=3, delay=3,
                           first=[.01, .002, .002], last=end)
            with pytest.raises(Error, match="particle-release-(segment|box)"):
                a.edit("configure-trace", release=dict(spatial, last=spatial["first"]))
            a.edit("configure-trace", release=spatial)
            assert a.science()["particle"]["mode"] == mode
            spatial_jobs[mode] = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["run"]
    with Service(project) as service:
        a = Author(service)
        data = a.call("run", run=job["run"])["result"]["trajectory"]
        print(data["rtd"]["counts"], data["rtd"]["mean"], data["hydraulic"], flush=True)
        assert data["rtd"]["outlet_recovery_fraction"] == 1
        assert data["rtd"]["mean"] == pytest.approx(40, rel=1e-4)
        assert data["hydraulic"]["time"] == pytest.approx(40, rel=1e-5)
        assert data["pressure_statistics"]["mean"] == pytest.approx(40, rel=1e-4)
        assert len(data["tracks"]) == 12
        for i, p in enumerate(data["tracks"]):
            assert p["time_s"][0] == 5*(i//6)
            assert p["position_m"][-1][0] == pytest.approx(.04, abs=1e-7)
            assert p["pressure_integral_Pa_s"][-1] == pytest.approx(40, rel=1e-4)
        censored = a.call("run", run=short["run"])["result"]["trajectory"]
        assert censored["rtd"]["counts"] == {"max_time": 12}
        assert censored["rtd"]["incomplete_fraction"] == 1
        assert censored["rtd"]["mean"] is None
        for mode, run in spatial_jobs.items():
            released = a.call("run", run=run)["result"]["trajectory"]
            assert released["injection"]["mode"] == mode
            assert released["rtd"]["counts"] == {"outlet": 6}
            for i, particle in enumerate(released["tracks"]):
                assert particle["time_s"][0] == 3 + 5*(i//3)
                x = particle["position_m"][0][0]
                assert .01 <= x < .02
                assert particle["summary"]["residence_time"] == pytest.approx((.04-x)/.001, rel=1e-4)


def test_inertial_column(tmp_path):
    project = tmp_path/"inertia"
    with Service.blank(project) as service:
        a = Author(service)
        column(a)
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2,3,4,5], variant="slip")
        a.assign("spf.inlet", [1], U0=".001")
        release = dict(x=.01, y=.005, z=.005, duration=40, step=.25,
                       inertia=dict(relaxation_s=2, initial_slip_m_s=[-.001, 0., 0.]))
        with pytest.raises(Error, match="particle-relaxation-step"):
            a.edit("configure-trace", release=dict(release, step=2))
        a.edit("configure-trace", release=release)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        wall = dict(release, inertia=dict(relaxation_s=2, initial_slip_m_s=[0., .005, 0.]))
        a.edit("configure-trace", release=wall)
        hit = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        data = a.call("run", run=job["run"])["result"]["trajectory"]
        assert data["method"] == "linear drag RK3(2)"
        assert data["release"] == release | {"delay": 0}
        assert data["summary"]["termination_status"] == "outlet"
        assert data["summary"]["residence_time"] == pytest.approx(32., abs=.001)
        assert data["velocity_m_s"][0][0] == pytest.approx(0., abs=1e-8)
        assert data["velocity_m_s"][-1][0] == pytest.approx(.001, abs=1e-8)
        collision = a.call("run", run=hit["run"])["result"]["trajectory"]
        assert collision["summary"]["termination_status"] == "wall"
        assert collision["summary"]["residence_time"] == pytest.approx(1.38629436, abs=.001)
        assert collision["position_m"][-1][1] == pytest.approx(.01)
        assert collision["rtd"]["outlet_recovery_fraction"] == 0
