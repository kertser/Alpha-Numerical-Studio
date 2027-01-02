"""Mass-damped forced rod with the legacy 12-cycle Bossak benchmark."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.core.results import Solution
from studio.engineering.contracts import Error, digest
from studio.engineering.service import Service
from tests.test_solid_dynamics import F1, exact_tip, tip
from web.scene import Scene, render_data


@pytest.mark.parametrize("variant,key,unit,gain", [
    ("total", "Ftx", "N", 1.),
    ("force", "Fx", "N/m^2", 1 / .02**2),
    ("pressure", "p", "Pa", -1 / .02**2),
])
def test_transient_structural_force_table(tmp_path, variant, key, unit, gain):
    """Before the reflected wave returns, tip velocity is traction divided by rho*c."""
    with Service.blank(tmp_path / "ramped-rod") as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="400[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.assign("material", [1], E="2.5[MPa]", nu="0", rho="1000[kg/m^3]")
        a.assign("solid.fixed", [1])
        a.interface("stationary")
        times = np.array([0., .0042, .0084, .012])
        forces = np.array([0., .12, .07, -.03])
        values = forces * gain
        a.edit("define", kind="func.interp", name="driveLoad", argument="time", argument_unit="s", output_unit=unit,
               table=[dict(x=f"{t}[s]", y=f"{value}[{unit}]") for t, value in zip(times, values, strict=True)])
        other_components = {f"{key[:-1]}{axis}": "0" for axis in "yz"} if key.endswith("x") else {}
        a.edit("assign", kind="solid.bload", build=a.shape["build"], numbers=[6], variant=variant,
               fields={key: "driveLoad(t)", **other_components})
        study = a.science()["study"]

        def diagnostics():
            return [ref["code"] for ref in a.science()["issue_refs"].values()]

        assert "structural-time-study" in diagnostics()
        a.edit("change-study", study=study, kind="time")
        settings = dict(study=study, interval="3[ms]", outputs=4, substeps=6)
        a.edit("configure-dynamics", **dict(settings, outputs=5))
        assert "structural-time-coverage" in diagnostics()
        a.edit("configure-dynamics", **settings, sine_frequency="20[Hz]")
        assert "structural-time-excitation" in diagnostics()
        a.edit("configure-dynamics", **settings)
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        schedule, = job["result"]["load_schedules"]
        assert schedule["unit"] == unit and schedule["entities"] == [6]
        np.testing.assert_allclose(schedule["samples"], np.column_stack((times, values)))
        assert schedule["checksum"] == digest({key: value for key, value in schedule.items() if key != "checksum"})
        for frame, result in enumerate(job["result"]["series"]):
            t = result["source"]["quantity"]["time_s"]
            t_eval = np.r_[times[times < t], t]
            integral = np.trapezoid(np.interp(t_eval, times, forces), t_eval)
            expected = integral / (.02**2 * 1000 * 50)
            record = next(f for f in result["fields"] if f["name"] == "displacement")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          mesh=record["mesh"], checksum=record["hash"], field="displacement", name="x", frame=frame, derived=False)
            report = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=3,
                            start_m=[.4, 0, .01], end_m=[.4, .02, .01]))
            measured = [point["value"] for point in report["primary"]["samples"]]
            print(t, expected, measured, flush=True)
            np.testing.assert_allclose(measured, expected, atol=1.2e-6, rtol=0)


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
        verify_motion_history(a,job)
        for i in (0, 59):
            row = result["series"][i]
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i,
                                 revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))
            assert row["source"]["field_hash"].encode() in packet


def verify_motion_history(editor, job):
    result = job["result"]
    frame = result["series"][55]
    frequency = F1/2
    alpha = .2*2*math.pi*F1
    omega = 2*math.pi*frequency
    for field, unit, order, tolerance in (
        ("solid_velocity", "m/s", 1, .09), ("solid_acceleration", "m/s^2", 2, .05),
    ):
        record = next(item for item in frame["fields"] if item["name"] == field)
        assert record["unit"] == unit
        source = dict(run=job["run"], revision=job["revision"], artifact=frame["source"]["artifact"],
                      field=field, name="x", frame=record["frame"], checksum=record["hash"], mesh=record["mesh"],
                      derived=True)
        report = editor.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                             history_axis="time", start_m=[1., .025, .025]))
        samples = report["samples"][55:58]
        times = np.array([reading["coordinate"] for reading in samples])
        recovered = np.array([reading["value"] for reading in samples])
        exact = (exact_tip(frequency, alpha, 0)*(1j*omega)**order*np.exp(1j*omega*times)).imag
        assert (np.linalg.norm(recovered-exact)/np.linalg.norm(exact)) < tolerance
        for reading, data in zip(samples, result["series"][55:58], strict=True):
            digest = next(q["hash"] for q in data["fields"] if q["name"] == field)
            assert reading["source"]["evaluation"]["checksum"] == digest


def test_time_derivatives_of_unequal_archived_outputs():
    from studio.engineering.solid_motion import differentiate, sample_window

    t = np.array([.06, .15, .47, .8, 1.02])
    states = np.column_stack((12*t + 30, 3*t**2, 10*t**4 - 4*t**3 + 2))
    for i, stamp in enumerate(t):
        fields = differentiate(t, states, i)
        np.testing.assert_allclose(fields["solid_velocity"], [12, 6*stamp, 40*stamp**3-12*stamp**2])
        np.testing.assert_allclose(fields["solid_acceleration"], [0, 6, 120*stamp**2-24*stamp], atol=1e-10)
    pair = differentiate(t[:2], states[:2], 0)
    assert list(pair) == ["solid_velocity"]
    assert pair["solid_velocity"][0] == pytest.approx(12)
    assert differentiate(t[[0, 0, 1]], states[:3], 0) == {}
    assert list(sample_window(8, 0)) == [0, 1, 2]
    assert list(sample_window(8, 4)) == [2, 3, 4, 5, 6]
    assert list(sample_window(8, 7)) == [5, 6, 7]


@pytest.mark.parametrize('dimension', ('2D', '2Daxi'))
def test_section_longitudinal_stress_wave(tmp_path, dimension):
    with Service.blank(tmp_path/f'longitudinal-wave-{dimension}') as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        a.insert('rectangle', w='20[mm]', h='400[mm]')
        a.prepare()
        a.interface('solid')
        a.interface('stationary')
        faces = a.shape['entities']['boundary']

        def edge(axis, coordinate):
            boundary, = [row['number'] for row in faces
                         if all(abs(row['bounds'][i]-coordinate) < 1e-9 for i in (axis, axis+3))]
            return boundary

        a.assign('solid.fixed', [edge(1, 0.)])
        if dimension == '2Daxi':
            a.assign('solid.symmetry', [edge(0, 0.)])
        a.assign('material', [1], E='2.5[MPa]', nu='0', rho='1000[kg/m^3]')
        a.edit('define', kind='func.interp', name='tractionRamp', argument='time', argument_unit='s', output_unit='Pa',
               table=[dict(x=f'{t}[ms]', y=f'{p}[Pa]') for t,p in ((0, 0), (6, 300), (12, 300))])
        a.edit('assign', kind='solid.bload', build=a.shape['build'], numbers=[edge(1, .4)], variant='force',
               fields=dict(Fx='0[Pa]', Fy='tractionRamp(t)'))
        study = a.science()['study']
        a.edit('change-study', study=study, kind='time')
        a.edit('configure-dynamics', study=study, interval='2[ms]', outputs=6, substeps=4)
        a.size('12[mm]')
        info = a.science()
        assert not info['diagnostics'], info['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=info['component'])['run']
        job = run_job(a, 'compute', study=study, mesh=mesh)
        result = job['result']
        assert result['convergence'] == 'converged'
        assert result['load_schedules'][0]['samples'] == [[0., 0.], [.006, 300.], [.012, 300.]]

        def read(frame, field, derived):
            entry = result['series'][frame]
            record = next(r for r in entry['fields'] if r['name'] == field)
            source = dict(run=job['run'], revision=job['revision'], artifact=entry['source']['artifact'], mesh=record['mesh'],
                          checksum=record['hash'], field=field, name='y', frame=frame, derived=derived)
            report = a.call('evaluate-analysis', spec=dict(kind='profile', source=source, count=5,
                            start_m=[0., .4, 0.], end_m=[.02, .4, 0.]))
            return [s['value'] for s in report['primary']['samples']]

        for frame, entry in enumerate(result['series']):
            time = entry['source']['quantity']['time_s']
            # Before the first reflected wave returns, u'(t) = applied traction/(rho*c).
            expected = (.5*min(time, .006)**2 + .006*max(time-.006, 0))
            measured = read(frame, 'displacement', False)
            print(dimension, time, expected, measured[2])
            assert measured == pytest.approx([expected]*5, abs=.8e-6)
        assert read(5, 'solid_velocity', True) == pytest.approx([.006]*5, abs=.3e-3)
        assert read(0, 'solid_acceleration', True) == pytest.approx([1.]*5, abs=.15)


@pytest.mark.parametrize('dimension', ('2D', '2Daxi'))
def test_section_prescribed_motion(tmp_path, dimension):
    path = tmp_path/'driven-section'
    with Service.blank(path) as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        a.insert('rectangle', w='20[mm]', h='400[mm]')
        a.prepare()
        a.interface('solid')
        a.interface('stationary')
        faces = a.shape['entities']['boundary']

        def edge(axis, coordinate):
            boundary, = [face['number'] for face in faces
                         if all(abs(face['bounds'][i]-coordinate) < 1e-9 for i in (axis, axis+3))]
            return boundary

        a.assign('material', [1], E='2.5[MPa]', nu='0', rho='1000[kg/m^3]')
        a.assign('solid.fixed', [edge(1, 0.)])
        if dimension == '2Daxi':
            a.assign('solid.symmetry', [edge(0, 0.)])
        a.edit('define', kind='func.interp', name='actuatorTravel', argument='time', argument_unit='s', output_unit='m',
               table=[dict(x='0[ms]', y='0[um]'), dict(x='6[ms]', y='24[um]'), dict(x='12[ms]', y='48[um]')])
        a.edit('assign', build=a.shape['build'], kind='solid.disp', variant='xy', numbers=[edge(1,.4)],
               fields=dict(ux='0[m]', uy='actuatorTravel(t)'))
        assert 'Select a time-dependent study' in str(a.science()['diagnostics'])
        study = a.science()['study']
        a.edit('change-study', study=study, kind='time')
        a.edit('configure-dynamics', study=study, interval='2[ms]', outputs=6, substeps=6)
        a.size('8[mm]')
        info = a.science()
        assert not info['diagnostics'], info['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=info['component'])['run']
        job = run_job(a, 'compute', study=study, mesh=mesh)
    with Service(path) as service:
        a = Author(service)
        result = a.call('run', run=job['run'])['result']
        table, = result['load_schedules']
        assert table['field'] == 'Prescribed Y displacement'
        assert table['unit'] == 'm'
        assert table['samples'] == [[0., 0.], [.006, 24e-6], [.012, 48e-6]]
        assert digest({key: value for key, value in table.items() if key != 'checksum'}) == table['checksum']
        first = result['series'][0]
        displacement = next(record for record in first['fields'] if record['name'] == 'displacement')
        source = dict(run=job['run'], revision=job['revision'], artifact=first['source']['artifact'], frame=0,
                      field='displacement', name='y', derived=False, checksum=displacement['hash'], mesh=displacement['mesh'])
        history = a.call('evaluate-analysis', spec=dict(kind='profile', source=source, history_axis='time',
                         start_m=[.01, .4, 0.], probes_m=[[.01, .2, 0.]]))
        axes = np.arange(1, 7)*.002
        assert [row['value'] for row in history['samples']] == pytest.approx(.004*axes, abs=1e-11)
        receiver = history['probes'][0]['samples']
        assert [row['value'] for row in receiver] == pytest.approx(.004*np.maximum(axes-.004, 0), abs=1.3e-6)


def test_section_body_force_table(tmp_path):
    path = tmp_path/'axisymmetric-body-force'
    with Service.blank(path) as service:
        a = Author(service)
        a.edit('component', dimension='2Daxi')
        a.insert('rectangle', w='20[mm]', h='400[mm]')
        a.prepare()
        a.interface('solid')
        a.interface('stationary')
        faces = a.shape['entities']['boundary']

        def edge(axis):
            return next(face['number'] for face in faces if all(abs(face['bounds'][i]) < 1e-9 for i in (axis, axis+3)))

        a.assign('material', [1], E='2.5[MPa]', nu='0', rho='1000[kg/m^3]')
        a.assign('solid.fixed', [edge(1)])
        a.assign('solid.symmetry', [edge(0)])
        a.edit('define', kind='func.interp', name='fieldForce', argument='time', argument_unit='s', output_unit='N/m^3',
               table=[dict(x='0[ms]', y='0[N/m^3]'), dict(x='6[ms]', y='2000[N/m^3]')])
        a.assign('solid.bodyload', [1], Fx='0[N/m^3]', Fy='fieldForce(t)')
        study = a.science()['study']
        a.edit('change-study', study=study, kind='time')
        a.edit('configure-dynamics', study=study, interval='2[ms]', outputs=3, substeps=8)
        a.size('8[mm]')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])['run']
        job = run_job(a, 'compute', study=study, mesh=mesh)
    with Service(path) as service:
        a = Author(service)
        result = a.call('run', run=job['run'])['result']
        load, = result['load_schedules']
        assert load['level'] == 'domain' and load['entities'] == [1]
        assert load['field'] == 'Y body force density' and load['unit'] == 'N/m^3'
        assert load['samples'] == [[0., 0.], [.006, 2000.]]
        entry = result['series'][0]
        displacement = next(record for record in entry['fields'] if record['name'] == 'displacement')
        source = dict(run=job['run'], revision=job['revision'], artifact=entry['source']['artifact'], frame=0,
                      field='displacement', name='y', derived=False, mesh=displacement['mesh'], checksum=displacement['hash'])
        history = a.call('evaluate-analysis', spec=dict(kind='profile', source=source, history_axis='time',
                         start_m=[.01, .4, 0.], probes_m=[[.01, 0., 0.]]))
        times = np.arange(1, 4)*.002
        # The uniform force produces a=2*t/0.006 before a wave reaches
        # the free end from the clamp at t=L/c=8 ms.
        expected = 2*times**3/(6*.006)
        assert [row['value'] for row in history['samples']] == pytest.approx(expected, abs=.35e-6)
        assert [row['value'] for row in history['probes'][0]['samples']] == pytest.approx([0.]*3, abs=1e-12)


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_maxwell_relaxation_reactions(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    axial = dimension == "2Daxi"
    spatial = dimension == "3D"
    axis, tangent = (1, 0) if axial else (0, 1)
    area = np.pi*.01**2 if axial else .01**2 if spatial else .01
    with Service.blank(tmp_path/"maxwell-relaxation") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if spatial:
            a.insert("block", w="40[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", w="10[mm]" if axial else "40[mm]", h="40[mm]" if axial else "10[mm]")
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        a.size("4[mm]")
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000[kg/m^3]")
        with pytest.raises(Error, match="nonpositive"):
            a.assign("solid.maxwell", [1], eta="0[Pa*s]")
        law = a.assign("solid.maxwell", [1], eta="200[kPa*s]")

        def face(direction, coordinate):
            return next(item["number"] for item in a.shape["entities"]["boundary"]
                        if np.allclose(item["bounds"][direction::3], coordinate, atol=1e-9, rtol=0))

        fixed = face(axis, 0)
        a.assign("solid.fixed", [fixed])
        for direction in (1, 2) if spatial else (tangent,):
            component = "xyz"[direction]
            a.edit("assign", kind="solid.disp", variant=component, build=a.shape["build"],
                   numbers=[face(direction, value) for value in (0., .01)], fields={"u"+component: "0[m]"})
        info = a.science()
        assert any(item["code"] == "maxwell-study" and item["node"] == law
                   for item in info["issue_refs"].values())
        a.edit("change-study", study=info["study"], kind="time")
        a.edit("define", kind="func.interp", name="relaxationRamp", argument="time", argument_unit="s", output_unit="m",
               table=[dict(x="0[s]", y="0[mm]"), dict(x=".1[s]", y=".4[mm]"), dict(x="1[s]", y=".4[mm]")])
        component = "xyz"[axis]
        a.edit("assign", kind="solid.disp", variant=component, build=a.shape["build"], numbers=[face(axis, .04)],
               fields={"u"+component: "relaxationRamp(t)"})
        a.edit("configure-dynamics", study=info["study"], interval=".1[s]", outputs=10, substeps=4)
        info = a.science()
        assert info["time"]["maxwell"] and not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert result["maxwell"] == [{"domain": 1, "viscosity_Pa_s": 200000.}]
        assert len(result["series"]) == 10
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        dt, relaxation_time, constrained_modulus = .025, .5, 1.2e6
        reference = [0.]
        for i in range(1, 41):
            increment = .0025 if i <= 4 else 0.
            reference.append((reference[-1] + constrained_modulus*increment)/(1+dt/relaxation_time))
        with solution_archive(blob, source) as sol:
            coordinate = sol.topo.nodes[:, axis]*sol.scale
            for i, entry in enumerate(result["series"], 1):
                assert entry["source"]["quantity"]["time_s"] == pytest.approx(.1*i)
                assert "stress" not in {field["name"] for field in entry["fields"]}
                report = entry["support_reactions"]
                row = next(record for record in report["values"] if fixed in record["boundaries"])
                output = sol.arrays(i-1)
                key = "force_N_per_m" if dimension == "2D" else "force_N"
                assert row[key][axis] == pytest.approx(-area*reference[4*i], rel=2e-7)
                assert report["checksum"] == digest(output["displacement loads"].astype("<f8").tobytes())
                np.testing.assert_allclose(output["displacement"][:, axis], .01*coordinate, rtol=0, atol=1e-9)
                if i in (1, 10):
                    print(dimension, i, row[key][axis], flush=True)
        fixed_tag = next(row["tag"] for row in result["series"][0]["support_reactions"]["values"]
                         if fixed in row["boundaries"])
        spec = dict(kind="support-reaction", source=dict(run=job["run"], revision=job["revision"],
                    artifact=source["artifact"]), support=fixed_tag, axis=component)
        history = a.call("evaluate-analysis", spec=spec)
        assert history["support_reaction"]["unit"] == ("N/m" if dimension == "2D" else "N")
        values = -area*np.array(reference[4::4])
        assert [row["value"] for row in history["samples"]] == pytest.approx(values, rel=2e-7)
        assert [row["support_checksum"] for row in history["samples"]] == [
            row["support_reactions"]["checksum"] for row in result["series"]]
        assert history["time_statistics"]["integral"] == pytest.approx(.05*np.sum(values[:-1]+values[1:]))
        with pytest.raises(Error, match="support-reaction-selection"):
            a.call("evaluate-analysis", spec=dict(spec, support="missing-restraint"))


@pytest.mark.parametrize("dimension", ["2D", "3D", "2Daxi"])
def test_j2_plastic_load_and_unload(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    spatial = dimension == "3D"
    revolved = dimension == "2Daxi"
    load_axis = 1 if revolved else 0
    prefix = {"2D": "plane-strain", "3D": "spatial", "2Daxi": "revolved"}[dimension]
    project = tmp_path/(prefix+"-j2-plasticity")
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if spatial:
            a.insert("block", w="40[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", w="10[mm]" if revolved else "40[mm]", h="40[mm]" if revolved else "10[mm]")
        a.prepare()
        a.interface("solid")
        a.interface("time")
        study = a.science()["study"]
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000[kg/m^3]")
        a.assign("solid.plastic", [1], yield_stress="4[kPa]", hardening="50[kPa]", end_plastic_strain=".02")

        def face(axis, coordinate):
            return next(edge["number"] for edge in a.shape["entities"]["boundary"]
                        if np.allclose(edge["bounds"][axis::3], coordinate, rtol=0, atol=1e-9))

        fixed = face(load_axis, 0)
        a.assign("solid.fixed", [fixed])
        for axis in ((0,) if revolved else (1, 2) if spatial else (1,)):
            direction = "xyz"[axis]
            a.edit("assign", kind="solid.disp", variant=direction, build=a.shape["build"],
                   numbers=[face(axis, 0), face(axis, .01)], fields={"u"+direction: "0[m]"})
        a.edit("define", kind="func.interp", name="plasticRamp", argument="time", argument_unit="s", output_unit="m",
               table=[dict(x="0[s]", y="0[mm]"), dict(x=".5[s]", y=".4[mm]"), dict(x="1[s]", y="0[mm]")])
        direction = "xyz"[load_axis]
        a.edit("assign", kind="solid.disp", variant=direction, build=a.shape["build"],
               numbers=[face(load_axis, .04)], fields={"u"+direction: "plasticRamp(t)"})
        a.edit("configure-dynamics", study=study, interval=".1[s]", outputs=10, substeps=2)
        a.size("4[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged" and result["criteria"]["steps"] == 20
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        shear, bulk, yield_stress, hardening = 400_000., 2e6/3, 4_000., 50_000.
        strains = [0., .002, .004, .006, .008, .01, .008, .006, .004, .002, 0.]
        equivalent_plastic_strain, deviatoric, reference = 0., 0., []
        for before, after in zip(strains[:-1], strains[1:], strict=True):
            trial = deviatoric + 2*shear*(after-before)
            increment = max(0., (abs(trial)-yield_stress-hardening*equivalent_plastic_strain)/(3*shear+hardening))
            equivalent_plastic_strain += increment
            deviatoric = trial - np.sign(trial)*3*shear*increment
            reference.append((equivalent_plastic_strain, bulk*after + 2*deviatoric/3, abs(deviatoric)))
        area = np.pi*.01**2 if revolved else .01**2 if spatial else .01
        force_key = "force_N_per_m" if dimension == "2D" else "force_N"
        with solution_archive(blob, source) as sol:
            for index, (entry, (strain, stress, equivalent_stress)) in enumerate(zip(result["series"], reference, strict=True)):
                state = entry["plastic_state"]
                arrays = sol.arrays(index)
                if revolved:
                    assert not any(record["name"] == "stress" for record in entry["fields"])
                else:
                    np.testing.assert_allclose(arrays["stress"][:, load_axis], stress, atol=22, rtol=0)
                measures = entry["statistics"]["umat_von_mises"]["umat_von_mises"]
                assert measures["minimum"] == pytest.approx(equivalent_stress, abs=15)
                assert measures["maximum"] == pytest.approx(equivalent_stress, abs=15)
                assert state["minimum"] == pytest.approx(strain, abs=1e-5)
                assert state["maximum"] == pytest.approx(strain, abs=1e-5)
                restraint = next(row for row in entry["support_reactions"]["values"] if fixed in row["boundaries"])
                assert restraint[force_key][load_axis] == pytest.approx(-stress*area, abs=18*area)
                assert entry["support_reactions"]["checksum"] == digest(arrays["displacement loads"].astype("<f8").tobytes())
                if index in (4, 9):
                    print(dimension, index, state["maximum"], restraint[force_key][load_axis], stress, flush=True)
        final = result["series"][-1]
        field = next(field for field in final["fields"] if field["name"] == "equivalent_plastic_strain")
        history = a.call("evaluate-analysis", spec=dict(kind="profile", history_axis="time",
            source=dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], mesh=field["mesh"],
                        checksum=field["hash"], field=field["name"], name=field["name"], derived=True, frame=9),
            start_m=[.005, .020, 0.] if revolved else [.020, .005, .005 if spatial else 0.]))
        np.testing.assert_allclose([row["value"] for row in history["samples"]],
                                   [strain for strain, _, _ in reference], atol=1e-5, rtol=0)
