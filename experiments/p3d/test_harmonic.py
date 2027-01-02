"""Native damped phasors of solids and sections compared with axial wave solutions."""
import base64
import cmath

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from tests.test_solid_dynamics import FREQS, F1, ALPHA, BETA, E, F, RHO, exact_tip
from web.scene import Scene, render_data


def test_rod(tmp_path):
    project = tmp_path/"rod"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="1[MPa]", Fy="0", Fz="0")
        with pytest.raises(Error, match="range"):
            a.assign("solid.damp", [1], alpha="-1[1/s]", beta="0")
        a.assign("solid.damp", [1], alpha=f"{ALPHA}[1/s]", beta=f"{BETA}[s]")
        a.size("30[mm]")
        a.interface("freq")
        study = a.science()["study"]
        for values, reason in [(["0"], "invalid-frequencies"), (["1[kHz]", "1000[Hz]"], "invalid-frequencies"),
                               (["1[m]"], "dimension")]:
            with pytest.raises(Error, match=reason):
                a.edit("configure-frequency", frequencies=values, study=study)
        frequencies = [f"{f}[Hz]" for f in FREQS]
        a.edit("configure-frequency", frequencies=frequencies, study=study)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        assert a.science()["frequency"] == frequencies
        result = a.call("run", run=job["run"])["result"]
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, (row, f) in enumerate(zip(result["series"], FREQS, strict=True)):
            field = next(record for record in row["fields"] if record["name"] == "displacement_phasor")
            assert field["axes"]["frequency_Hz"] == pytest.approx(f)
            query = dict(**addr, mesh=field["mesh"], field="displacement_phasor", checksum=field["hash"])
            stats = a.call("nodal-statistics", **query, frame=i)
            if i == 0:
                spec = dict(kind="profile", source=dict(query, name="Magnitude", derived=True, frame=0),
                            history_axis="frequency", phasor_view="polar", phasor="phase", phasor_axis="x", start_m=[1., .025, .025])
                samples = a.call("evaluate-analysis", spec=spec)["samples"]
                assert len(samples) == len(FREQS)
                for sample, hz in zip(samples, FREQS, strict=True):
                    expected = exact_tip(hz, ALPHA, BETA)
                    c = sample["complex"]
                    assert abs(c["real"] + 1j*c["imaginary"] - expected) <= 2e-4*abs(expected)
                    assert c["rms"] == pytest.approx(abs(expected)/np.sqrt(2), rel=2e-4)
                    assert sample["value"] == pytest.approx(np.angle(expected, deg=True), abs=.02)
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(spec, phasor_axis=None))
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(spec, phasor=None, phasor_axis=None))
                for key, unit, derivative in (
                    ("solid_velocity_phasor", "m/s", lambda w: 1j*w),
                    ("solid_acceleration_phasor", "m/s^2", lambda w: -w*w),
                ):
                    record = next(r for r in row["fields"] if r["name"] == key)
                    assert record["unit"] == unit
                    assert record["mesh"] == field["mesh"] and record["native"] == field["native"]
                    source = dict(spec["source"], field=key, checksum=record["hash"], name="Peak vector norm")
                    motion = a.call("evaluate-analysis", spec=dict(spec, source=source))
                    for entry, hz, saved in zip(motion["samples"], FREQS, result["series"], strict=True):
                        expected = derivative(2*np.pi*hz)*exact_tip(hz, ALPHA, BETA)
                        compare = entry["complex"]
                        assert abs(compare["real"]+1j*compare["imaginary"]-expected) <= 2e-4*abs(expected)
                        assert compare["rms"] == pytest.approx(abs(expected)/np.sqrt(2), rel=2e-4)
                        assert np.angle(np.exp(1j*np.radians(compare["phase"]-np.angle(expected, deg=True))),
                                        deg=True) == pytest.approx(0, abs=.02)
                        assert entry["source"]["evaluation"]["checksum"] == next(
                            d["hash"] for d in saved["fields"] if d["name"] == key)
                    sample = a.call("spatial-samples", **source, start_m=spec["start_m"])["samples"][0]
                    assert sample["value"] == pytest.approx(motion["samples"][0]["complex"]["amplitude"], rel=1e-9)
                stress = next(r for r in row["fields"] if r["name"] == "elastic_stress_phasor")
                stress_spec = dict(spec, source=dict(spec["source"], field=stress["name"], checksum=stress["hash"],
                                                    name="Peak elastic von Mises stress"),
                                   start_m=[.5, .025, .025], phasor_axis="xx")
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(stress_spec, phasor_axis="x"))
                with pytest.raises(Error, match="analysis-phasor-source"):
                    a.call("evaluate-analysis", spec=dict(spec, phasor_axis="xx"))
                axial = a.call("evaluate-analysis", spec=stress_spec)["samples"]
                mises = a.call("evaluate-analysis", spec=dict(stress_spec, phasor=None,
                               phasor_axis=None, phasor_view=None))["samples"]
                assert stress["unit"] == "Pa" and stress["native"] == field["native"]
                for normal, equivalent, hz in zip(axial, mises, FREQS, strict=True):
                    omega = 2*np.pi*hz
                    stiffness = 1 + 1j*omega*BETA
                    k = cmath.sqrt(RHO*(omega**2 - 1j*omega*ALPHA)/(E*stiffness))
                    exact = F*cmath.cos(.5*k)/(stiffness*cmath.cos(k))
                    native = complex(normal["complex"]["real"], normal["complex"]["imaginary"])
                    assert abs(native-exact) <= 4e-4*abs(exact)
                    assert equivalent["value"] == pytest.approx(abs(exact), rel=4e-4)
            tips = []
            for start in range(0, stats["total"], 1024):
                samples = a.call("native-samples", **query, frame=i, start=start,
                                 count=min(1024, stats["total"]-start))
                rows = np.frombuffer(base64.b64decode(samples["binary"]), dtype="<f8").reshape(-1, 9)
                tips.extend(rows[np.isclose(rows[:, 0], 1)])
            assert len(tips) >= 3
            u = np.mean([p[3]+1j*p[6] for p in tips])
            exact = exact_tip(f, ALPHA, BETA)
            print(f, u, abs(u-exact)/abs(exact), flush=True)
            assert abs(u-exact) <= 2e-4*abs(exact)
            if f == F1:
                assert abs(u.real) < .05*abs(u.imag)
                packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
                assert row["source"]["field_hash"].encode() in packet


@pytest.mark.parametrize(('dimension', 'kinematics'), (
    ('2D', 'plane-stress'), ('2D', 'plane-strain'), ('2Daxi', None),
), ids=('plane-stress', 'plane-strain', 'axisymmetric'))
def test_harmonic_section(tmp_path, dimension, kinematics):
    path = tmp_path/'harmonic-section'
    length, density, modulus = .4, 1000., 2.5e6
    traction, alpha, beta = 300., 20., 3e-5
    frequencies = (10., 25., 32., 48.)
    with Service.blank(path) as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        a.insert('rectangle', w='20[mm]', h='400[mm]')
        a.prepare()
        a.interface('solid')
        a.interface('stationary')
        if kinematics == 'plane-stress':
            a.edit('configure-solid', kinematics=kinematics)
        faces = a.shape['entities']['boundary']

        def edge(axis, coordinate):
            boundary, = [row['number'] for row in faces
                         if all(abs(row['bounds'][i]-coordinate) < 1e-9 for i in (axis, axis+3))]
            return boundary

        a.assign('material', [1], E='2.5[MPa]', nu='0', rho='1000[kg/m^3]')
        a.assign('solid.fixed', [edge(1, 0.)])
        if dimension == '2Daxi':
            a.assign('solid.symmetry', [edge(0, 0.)])
        a.edit('assign', kind='solid.bload', build=a.shape['build'], numbers=[edge(1, length)], variant='force',
               fields=dict(Fx='0[Pa]', Fy='300[Pa]'))
        a.assign('solid.damp', [1], alpha='20[1/s]', beta='3e-5[s]')
        a.size('9[mm]')
        study = a.science()['study']
        a.edit('change-study', study=study, kind='freq')
        a.edit('configure-frequency', study=study, frequencies=[f'{hz:g}[Hz]' for hz in frequencies])
        info = a.science()
        assert not info['diagnostics'], info['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=info['component'])['run']
        job = run_job(a, 'compute', study=study, mesh=mesh)
    with Service(path) as service:
        a = Author(service)
        result = a.call('run', run=job['run'])['result']
        entry = result['series'][0]
        def read(field, name, component, y):
            record = next(r for r in entry['fields'] if r['name'] == field)
            address = dict(run=job['run'], revision=job['revision'], artifact=entry['source']['artifact'], mesh=record['mesh'],
                           checksum=record['hash'], field=field, name=name, frame=0, derived=True)
            report = a.call('evaluate-analysis', spec=dict(kind='profile', source=address, history_axis='frequency',
                            phasor_view='polar', phasor_axis=component, phasor='amplitude', start_m=[.01, y, 0.]))
            return [complex(row['complex']['real'], row['complex']['imaginary']) for row in report['samples']], record

        motion, _ = read('displacement_phasor', 'Magnitude', 'y', length)
        accel, _ = read('solid_acceleration_phasor', 'Peak vector norm', 'y', length)
        stress, record = read('elastic_stress_phasor', 'Peak elastic von Mises stress', 'yy', length/2)
        assert record['dimension'] == 2
        assert ('Axisymmetric basis' if dimension == '2Daxi' else kinematics.replace('-', ' ').capitalize()) in record['layout']
        for i, frequency in enumerate(frequencies):
            omega = 2*np.pi*frequency
            stiffness = 1+1j*omega*beta
            k = cmath.sqrt(density*(omega**2-1j*omega*alpha)/(modulus*stiffness))
            tip = traction*cmath.tan(k*length)/(modulus*stiffness*k)
            axial = traction*cmath.cos(k*length/2)/(stiffness*cmath.cos(k*length))
            assert motion[i] == pytest.approx(tip, rel=5e-4)
            assert accel[i] == pytest.approx(-omega**2*tip, rel=5e-4)
            assert stress[i] == pytest.approx(axial, rel=5e-4)


def test_complex_reading():
    from studio.engineering.fields import complex_reading

    assert complex_reading([0, 0])["phase"] is None
    assert complex_reading([0, -1])["phase"] == -90.
    pair = complex_reading([-3., 4.])
    assert pair["amplitude"] == 5.
    assert pair["rms"] == pytest.approx(5 / np.sqrt(2))
    assert pair["phase"] == pytest.approx(126.86989764584402)


def test_harmonic_section_constitutive_recovery():
    from types import SimpleNamespace

    from studio.engineering.harmonic import recover_elastic_stress

    nodes = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
    grid = SimpleNamespace(celltypes=np.array([5]), cell_connectivity=np.array([0, 1, 2]))
    topo = SimpleNamespace(nodes=nodes, bulk={1: None}, bulk_grid=lambda: grid)
    real = nodes*np.array([.002, .001, 0.])
    displacement = np.column_stack((real, .25*real))
    for axial, plane_stress, normal in (
            (False, True, [24., 16., 0.]), (False, False, [28., 20., 12.]), (True, False, [36., 28., 36.])):
        solution = SimpleNamespace(sdim=2, scale=1., topo=topo, meta={"axi": axial},
                                   harmonic_elastic_material=(1e4, .25, plane_stress))
        stress = recover_elastic_stress(solution, displacement)
        expected = np.array([*normal, 0., 0., 0.])
        np.testing.assert_allclose(stress, np.broadcast_to(np.r_[expected, .25*expected], (3, 12)), atol=1e-12)


def test_motion_vector_peak():
    from studio.engineering.fields import POINT, nodal_columns

    key = "solid_acceleration_phasor"
    record = dict(name=key, components=POINT[key][2])
    # Circular motion has constant norm. A line has a larger peak than its RMS.
    arrays = np.array([[3., 0., 0., 0., -3., 0.], [0., 0., -3., 0., 0., 4.], [0.]*6])
    values = {name: column for name, column, _ in nodal_columns(record, arrays, np.zeros((3, 3)))}
    np.testing.assert_allclose(values["Peak vector norm"], [3., 5., 0.])
    np.testing.assert_allclose(values["Vector RMS"], [3., 5./np.sqrt(2), 0.])


def test_elastic_equivalent_stress_with_phase_difference():
    from studio.engineering.harmonic import PEAK, RMS, stress_equivalents

    normal = 100.
    shear = 80./np.sqrt(3)
    # Phase-shifted axial and shear stresses never attain their peaks together.
    packed = np.array([[normal, 0., 0., 0., 0., 0., 0., 0., 0., shear, 0., 0.],
                       [1e9, 1e9, 1e9, 0., 0., 0., -2e9, -2e9, -2e9, 0., 0., 0.]])
    values = stress_equivalents(packed)
    np.testing.assert_allclose(values[PEAK], [100., 0.])
    np.testing.assert_allclose(values[RMS], [np.sqrt((normal**2 + 3*shear**2)/2), 0.])

    # General phase offsets, using direct evaluation of the physical tensor over a cycle.
    unaligned = np.array([[40., -7., 25., -12., 23., 20., -2., 44., 9., -53., -1., 21.]])
    phase = np.linspace(0, 2*np.pi, 65536, endpoint=False)
    xx, yy, zz, xy, yz, xz = unaligned[0, :6, None]*np.cos(phase) - unaligned[0, 6:, None]*np.sin(phase)
    reference = ((xx-yy)**2 + (yy-zz)**2 + (zz-xx)**2)/2 + 3*(xy**2 + yz**2 + xz**2)
    measures = stress_equivalents(unaligned)
    assert measures[PEAK][0] == pytest.approx(np.sqrt(reference.max()), rel=1e-8)
    assert measures[RMS][0] == pytest.approx(np.sqrt(reference.mean()))
