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


def test_stokes_settling_on_archived_foundation_flow(tmp_path):
    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    path = tmp_path/"stokes-settling"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("block", w="80[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("spf")
        a.interface("stationary")
        a.assign("material", [1], rho="1.2[kg/m^3]", mu="1.8e-5[Pa*s]")
        faces = a.shape["entities"]["boundary"]
        inlet, outlet = (next(row["number"] for row in faces if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, atol=1e-9, rtol=0)) for x in (0., .08))
        a.assign("spf.inlet", [inlet], U0=".001[m/s]")
        a.assign("spf.outlet", [outlet], p0="0[Pa]")
        study = a.science()["study"]
        a.edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=.0025)
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        job = run_job(a, "solve-foam", study=study)
        original = job["result"]
        source = {key: original["source"][key] for key in ("run", "revision", "artifact")}
        release = dict(x=.06, y=.005, z=.008, duration=.2, step=.005, delay=0.)
        sphere = dict(diameter_m=25e-6, density_kg_m3=1000., gravity_m_s2=[0., 0., -9.81],
                      initial_slip_m_s=[0., 0., 0.])
        spec = dict(kind="particle-trace", source=source, release=release, stokes=sphere)
        with pytest.raises(Error, match="stokes-motion-conflict"):
            a.call("evaluate-analysis", spec=dict(spec, release=dict(release, inertia=dict(
                relaxation_s=.01, initial_slip_m_s=[0., 0., 0.]))))
        saved = a.call("save-analysis", analysis=uid(), key=uid(), previous=0,
                       title="Spherical particle settling", spec=spec)
    check_saved_stokes(path, saved["analysis"], spec, original)
    check_schiller_naumann(path, spec, original)


def check_saved_stokes(path, analysis_id, spec, original):
    from studio.core.particles import MeshField
    from studio.engineering.fields import solution_archive

    source = spec["source"]
    with Service(path) as service:
        a = Author(service)
        analysis, = a.call("analyses")["analyses"]
        assert analysis["analysis"] == analysis_id and analysis["spec"] == spec
        report = a.call("evaluate-analysis", spec=analysis["spec"])
        assert report["stokes_supported"]
        assert report["source"]["artifact"] == source["artifact"]
        assert [row["hash"] for row in report["velocity_frames"]] == [
            item["hash"] for item in original["fields"] if item["name"] == "velocity"]
        track = report["tracking"]
        summary = track["stokes"]
        motion = track["release"]["inertia"]
        mu, density, diameter = 1.8e-5, 1.2, 25e-6
        tau = 1000*diameter**2/(18*mu)
        settling = -9.81*(1000-density)*diameter**2/(18*mu)
        assert summary["dynamic_viscosity_Pa_s"] == pytest.approx(mu)
        assert summary["fluid_density_kg_m3"] == density
        assert motion["relaxation_s"] == pytest.approx(tau)
        assert track["release"]["step"] == pytest.approx(tau/2)
        assert summary["matched_samples"] == summary["total_samples"] == len(track["time_s"])
        np.testing.assert_allclose(summary["terminal_slip_m_s"], [0., 0., settling], atol=1e-12)
        assert summary["peak_particle_reynolds"] == pytest.approx(abs(settling)*diameter*density/mu, rel=.01)
        times = np.asarray(track["time_s"])
        positions = np.asarray(track["position_m"])
        velocities = np.asarray(track["velocity_m_s"])
        assert np.all(np.diff(positions[:, 0]) > 0) and .06 < positions[-1, 0] < .061
        blob = service.artifact(dict(version=1, project=service.project, run=source["run"], artifact=source["artifact"]))
        with solution_archive(blob, original["source"]) as solution:
            fluid = MeshField.from_solution(solution).sample(positions, times)
        lateral_speed = np.max(np.abs(fluid[:, 1:3]), axis=0)
        assert np.max(lateral_speed) < 2e-5
        # A bounded carrier cross-flow perturbs the still-fluid solution by at most its integrated displacement.
        delta = times+tau*np.expm1(-times/tau)
        assert np.all(np.abs(positions[:, 1]-.005) < times*lateral_speed[0]+2e-7)
        assert np.all(np.abs(positions[:, 2]-(.008+settling*delta)) < times*lateral_speed[1]+2e-7)
        np.testing.assert_allclose(velocities[:, 2], settling*(-np.expm1(-times/tau)),
                                   rtol=0, atol=lateral_speed[1]+2e-5)
        assert times[-1] == pytest.approx(.2)
        print("Sphere settling", source["run"], "tau", tau, "drop", .008-positions[-1, 2],
              "sampled Reynolds number", summary["peak_particle_reynolds"], flush=True)


def check_schiller_naumann(path, original_spec, original):
    diameter, density, nu, fluid_density = 250e-6, 1000., 1.5e-5, 1.2
    tau = density*diameter**2/(18*fluid_density*nu)
    acceleration = 9.81*(1-fluid_density/density)
    factor = diameter/nu
    spec = dict(original_spec, release=dict(original_spec["release"], duration=.035, step=.00025),
                stokes=dict(original_spec["stokes"], diameter_m=diameter, drag_model="schiller-naumann"))
    with Service(path) as service:
        a = Author(service)
        saved = a.call("save-analysis", analysis=uid(), key=uid(), previous=0,
                       title="Finite Reynolds sphere settling", spec=spec)
        reports = a.call("analyses")["analyses"]
        persisted = next(row["spec"] for row in reports if row["analysis"] == saved["analysis"])
        assert persisted == spec
        report = a.call("evaluate-analysis", spec=persisted)
        track, source = report["tracking"], report["source"]
        assert source["artifact"] == original["source"]["artifact"]
        assert [row["hash"] for row in report["velocity_frames"]] == [
            item["hash"] for item in original["fields"] if item["name"] == "velocity"]
        assert track["method"] == "Schiller–Naumann drag and buoyancy RK3(2)"
        summary = track["stokes"]
        assert summary["drag_model"] == "schiller-naumann"
        terminal_speed = -summary["terminal_slip_m_s"][2]
        assert 0. < terminal_speed < acceleration*tau
        assert terminal_speed/tau*(1+.15*(terminal_speed*factor)**.687) == pytest.approx(acceleration, rel=1e-12)
        time = np.asarray(track["time_s"])
        vertical_speed = np.maximum(-np.asarray(track["velocity_m_s"])[:, 2], 0.)
        height = np.asarray(track["position_m"])[:, 2]
        assert time[-1] == pytest.approx(.035)
        assert summary["matched_samples"] == summary["total_samples"] == len(time)
        assert 4. < summary["peak_particle_reynolds"] < 6.
        # Integrate the independent still-fluid time and displacement as functions of vertical velocity.
        nodes, weights = np.polynomial.legendre.leggauss(32)
        u = vertical_speed[:, None]*(nodes+1.)/2
        dt_du = 1./(acceleration-u*(1+.15*(factor*u)**.687)/tau)
        expected_time = vertical_speed/2*(dt_du @ weights)
        expected_drop = vertical_speed/2*((u*dt_du) @ weights)
        np.testing.assert_allclose(time, expected_time, atol=1e-5, rtol=0)
        np.testing.assert_allclose(.008-height, expected_drop, atol=4e-7, rtol=0)

        # Start above the correlation's transition and compare with quadratic deceleration over that branch.
        fast = dict(spec, release=dict(spec["release"], duration=50e-6, step=2e-6),
                    stokes=dict(spec["stokes"], gravity_m_s2=[0., 0., 0.], initial_slip_m_s=[0., 0., -80.]))
        high_re = a.call("evaluate-analysis", spec=fast)["tracking"]
        time_fast = np.asarray(high_re["time_s"])
        damping = .44*factor/(24*tau)
        expected_speed = 80./(1+80*damping*time_fast)
        assert time_fast[-1] == pytest.approx(50e-6) and factor*expected_speed[-1] > 1000
        np.testing.assert_allclose(-np.asarray(high_re["velocity_m_s"])[:, 2], expected_speed,
                                   atol=3e-5, rtol=0)
        np.testing.assert_allclose(.008-np.asarray(high_re["position_m"])[:, 2],
                                   np.log1p(80*damping*time_fast)/damping, atol=1e-8, rtol=0)
        print("Schiller–Naumann sphere", source["run"], terminal_speed, .008-height[-1],
              summary["peak_particle_reynolds"], high_re["stokes"]["peak_particle_reynolds"], flush=True)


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
        assert candidates[0]["wavelengths_nm"] == [254., 280.]
        assert candidates[0]["band_edges_nm"] is None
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
        other = a.call("exposure-history", run=job["run"], artifact=result["artifact"], particle=2, band=1)
        np.testing.assert_allclose(history["all_bands_J_m2"],
                                   np.add(history["samples_J_m2"], other["samples_J_m2"]))
        assert history["all_bands_J_m2"][-1] == pytest.approx(report["all_bands"]["exposure_J_m2"][2])
        assert np.all(np.diff(history["samples_J_m2"]) >= 0)
        verify_modulation(a, flow["run"], light["run"], report)


def verify_modulation(a, flow, optical, fixed):
    profile = [dict(time_s=t, fraction=f) for t, f in [(0, .25), (1, .25)]]
    with pytest.raises(Error, match="invalid-power-schedule"):
        a.call("particle-dose", base=a.base, key=uid(), flow=flow, optical=optical, power_schedule=profile[::-1])
    job = run_job(a, "particle-dose", flow=flow, optical=optical, power_schedule=profile)
    result = job["result"]
    report = result["dose"]
    assert job["intent"]["power_schedule"] == report["power_schedule"] == profile
    assert report["method"] == "modulated-optical-dose/1"
    assert report["observations"] == fixed["observations"]
    for before, after in zip([fixed["all_bands"], *fixed["spectrum"]],
                             [report["all_bands"], *report["spectrum"]], strict=True):
        for field in ("exposure_J_m2", "standard_error_J_m2"):
            np.testing.assert_allclose(after[field], np.asarray(before[field])*.25, rtol=1e-10)
    history = a.call("exposure-history", run=job["run"], artifact=result["artifact"], particle=2, band=0)
    assert history["start_s"] == pytest.approx(0.)
    assert history["samples_J_m2"][-1] == pytest.approx(report["spectrum"][0]["exposure_J_m2"][2])

    spectral = [dict(band=1, points=profile)]
    for schedules, common in ((spectral*2, None), ([dict(band=2, points=profile)], None),
                              (spectral, profile), ([dict(band=0, points=profile[::-1])], None)):
        with pytest.raises(Error, match="invalid-power-schedule"):
            a.call("particle-dose", base=a.base, key=uid(), flow=flow, optical=optical,
                   band_power_schedules=schedules, power_schedule=common)
    job = run_job(a, "particle-dose", flow=flow, optical=optical, band_power_schedules=spectral)
    result, intent = job["result"], job["intent"]
    report = result["dose"]
    assert intent["band_power_schedules"] == report["band_power_schedules"] == spectral
    assert report["method"] == "spectrally-modulated-optical-dose/1"
    assert report["observations"] == fixed["observations"]
    for field in ("exposure_J_m2", "standard_error_J_m2"):
        for i, fraction in enumerate((1., .25)):
            np.testing.assert_allclose(report["spectrum"][i][field], np.asarray(fixed["spectrum"][i][field])*fraction,
                                       rtol=1e-10)
    history = a.call("exposure-history", run=job["run"], artifact=result["artifact"], particle=2, band=1)
    assert history["samples_J_m2"][-1] == pytest.approx(report["spectrum"][1]["exposure_J_m2"][2])
    assert history["all_bands_J_m2"][-1] == pytest.approx(report["all_bands"]["exposure_J_m2"][2])


def test_power_integration():
    from types import SimpleNamespace
    from threading import Event
    from studio.core.dose import _particle_dose, effective_seconds, validate_power

    # The particle is released one second after startup. It crosses the
    # interface at 2 s. The source turns off inside the second cell.
    profile = ((0., 0.), (2., 1.), (2.5, 0.))
    validate_power(profile)
    assert effective_seconds(profile, 1., 2.) == pytest.approx(1.)
    assert effective_seconds(profile, 3., 4.) == 0.
    assert effective_seconds(((0., 0.), (1., .4)), .5, 2.) == pytest.approx(.75)
    for bad in [((0., 0.),), ((0., 0.), (0., 1.)), ((0., 1.), (1., 2.)), ((0., 0.), (1., np.nan))]:
        with pytest.raises(ValueError):
            validate_power(bad)

    planes = np.zeros((2, 4, 4))
    planes[:, 0, 0] = 1.
    planes[:, 0, 3] = [1., 2.]
    mesh = SimpleNamespace(locate=lambda _: [0], planes=planes, n_cells=2, tolerance=1e-12, length=2.,
                           neighbours=np.array([[1,-1,-1,-1],[-1,-1,-1,-1]]), volumes=np.array([1., 2.]))
    track = SimpleNamespace(statistical_weight=1., particle_id=1, time=np.array([1., 3.]),
                            position=np.array([[0.,0.,0.],[2.,0.,0.]]), status="outlet", boundary=1,
                            residence_time=2., path_length=np.array([0., 2.]))
    # Independent batches, two bands. The first cell contributes 0.75
    # equivalent seconds and the second 0.25, despite equal transit times.
    raw = np.array([[[2., 12.], [4., 16.]], [[4., 8.], [2., 8.]]])
    batches, obs, history = _particle_dose(mesh, raw, [track], Event(), None, True, profile)
    np.testing.assert_allclose(batches[:, :, 0], [[3., 5.], [4., 2.5]])
    np.testing.assert_allclose(history["exposure_J_m2"][-1], [3.5, 3.75])
    assert history["start_s"][0] == 1.
    assert obs["coverage"][0] == "complete" and obs["covered_s"][0] == 2

    # The second band decreases after particle release and turns off in the
    # first cell. A third band is unscheduled and sees both full seconds.
    raw = np.concatenate((raw, raw[:, :1, :]), axis=1)
    bands = ((0, profile), (1, ((0., 1.), (1., 1.), (1.5, 0.))))
    batches, obs, history = _particle_dose(mesh, raw, [track], Event(), None, True, band_schedules=bands)
    np.testing.assert_allclose(batches[:, :, 0], [[3., 1., 8.], [4., .5, 8.]])
    np.testing.assert_allclose(history["exposure_J_m2"][-1], [3.5, .75, 8.])
    assert obs["coverage"][0] == "complete" and obs["covered_s"][0] == 2


def test_reentry_clock():
    from studio.core.dose import effective_seconds
    from studio.core.optical_fields import chord_intervals
    from studio.core.optics import OpticalMesh

    tetra = np.array([[0., 0, 0], [1., 0, 0], [0., 1, 0], [0., 0, 1]])
    mesh = OpticalMesh(np.vstack([tetra, tetra+[2, 0, 0]]), [[0, 1, 2, 3], [4, 5, 6, 7]])
    a, b = [-1., .1, .1], [4., .1, .1]
    forward = chord_intervals(mesh, a, b, 5.)
    np.testing.assert_allclose(forward, [[0, 1., .8], [1, 3., .8]])
    np.testing.assert_allclose(chord_intervals(mesh, b, a, 5.), [[1, 1.2, .8], [0, 3.2, .8]])
    np.testing.assert_allclose(chord_intervals(mesh, [.1, .1, .1], b, 3.9), [[0, 0, .7], [1, 1.9, .8]])
    assert chord_intervals(mesh, a, a, 5.) == []
    # The lamp ramps during the gap. The second cell gets full power.
    curve = ((0., 0.), (2., 0.), (3., 1.))
    assert sum(effective_seconds(curve, start, dt) for _, start, dt in forward) == pytest.approx(.8)
