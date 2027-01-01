"""Clamped steel beam from tests/test_pipeline.py through the supervised API."""
import base64
import math
import time

import numpy as np

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_cantilever(tmp_path):
    project = tmp_path/"beam"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0.3", rho="7850")
        a.assign("solid.fixed", [1])
        a.size("24[mm]")
        a.interface("eigen")
        study = a.science()["study"]
        assert not a.science()["settings"]
        with pytest.raises(Error, match="fixed-eigensolver"):
            a.edit("configure-solver", study=study, interface="solid", linear="iterative")
        with pytest.raises(Error, match="dimension"):
            a.edit("configure-eigen", study=study, modes=4, shift="1[s]")
        a.edit("configure-eigen", study=study, modes=4, shift="0[Hz]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        series = result["series"]
        expected = 1.8751**2/(2*math.pi)*math.sqrt(200e9*.05**2/(12*7850))
        frequencies = [entry["source"]["quantity"]["frequency_Hz"] for entry in series]
        print(expected, frequencies)
        assert len(series) == a.science()["eigen"]["modes"] == 4
        assert frequencies[0] == pytest.approx(expected, rel=.03)
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, row in enumerate(series):
            field, = row["fields"]
            assert field["axes"] == dict(mode=i+1, frequency_Hz=frequencies[i])
            query = dict(**addr, mesh=field["mesh"], field="mode_shape", checksum=field["hash"])
            with pytest.raises(Error, match="field-mismatch"):
                a.call("nodal-statistics", **query, frame=(i+1)%4)
            stats = a.call("nodal-statistics", **query, frame=i)
            assert stats["statistics"]["Magnitude"]["maximum"]["value"] > 0
            fixed = 0
            for start in range(0, stats["total"], 1024):
                samples = a.call("native-samples", **query, frame=i, start=start,
                                 count=min(1024, stats["total"]-start))
                rows = np.frombuffer(base64.b64decode(samples["binary"]), dtype="<f8").reshape(-1, 6)
                clamp = rows[abs(rows[:, 0]) < 1e-12]
                fixed += len(clamp)
                assert np.allclose(clamp[:, 3:], 0, atol=1e-12)
            assert fixed >= 4
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert row["source"]["field_hash"].encode() in packet


@pytest.mark.parametrize('dimension', ('2D', '2Daxi'))
def test_section_modes(tmp_path, dimension):
    project = tmp_path/'section-modes'
    radius, length, speed = .02, .4, 50.
    with Service.blank(project) as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        a.insert('rectangle', w='20[mm]', h='400[mm]')
        a.prepare()
        a.interface('solid')
        a.interface('stationary')
        faces = a.shape['entities']['boundary']

        def edge(axis):
            boundary, = [row['number'] for row in faces
                         if all(abs(row['bounds'][i]) < 1e-9 for i in (axis, axis+3))]
            return boundary

        a.assign('material', [1], E='2.5[MPa]', nu='0', rho='1000[kg/m^3]')
        a.assign('solid.fixed', [edge(1)])
        if dimension == '2Daxi':
            a.assign('solid.symmetry', [edge(0)])
        else:
            a.edit('configure-solid', kinematics='plane-stress')
        a.size('8[mm]')
        study = a.science()['study']
        a.edit('change-study', study=study, kind='eigen')
        with pytest.raises(Error, match='unloaded-section-required'):
            a.edit('configure-eigen', study=study, modes=2, shift='0[Hz]', analysis='buckling')
        a.edit('configure-eigen', study=study, modes=2, shift='0[Hz]')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        job = run_job(a, 'compute', study=study, mesh=mesh['run'])
    with Service(project) as service:
        a = Author(service)
        result = a.call('run', run=job['run'])['result']
        series = result['series']
        frequencies = [row['source']['quantity']['frequency_Hz'] for row in series]
        if dimension == '2Daxi':
            assert frequencies == pytest.approx([speed/4/length, 3*speed/4/length], rel=1e-3)
        else:
            expected = np.array([1.875104, 4.694091])**2 * (speed*radius/np.sqrt(12))/(2*np.pi*length**2)
            assert frequencies == pytest.approx(expected, rel=.02)
        for i, row in enumerate(series):
            field, = row['fields']
            source = row['source']
            assert field['axes'] == dict(mode=i+1, frequency_Hz=frequencies[i])
            addr = dict(run=job['run'], revision=job['revision'], artifact=source['artifact'])
            packet = render_data(service, Scene(version=1, project=service.project, op='scene', frame=i, **addr))
            assert source['field_hash'].encode() in packet
            deformed = render_data(service, Scene(version=1, project=service.project, op='scene', frame=i,
                                   deformation=dict(scale='auto', outline=True), **addr))
            assert b'deformationFactor' in deformed and source['field_hash'].encode() in deformed
            query = dict(**addr, mesh=field['mesh'], field='mode_shape', checksum=field['hash'], frame=i,
                         name='y' if dimension == '2Daxi' else 'x', derived=False)
            profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=query, count=3,
                             start_m=[radius/2, 0., 0.], end_m=[radius/2, length, 0.]))
            clamped, mid, tip = [point['value'] for point in profile['primary']['samples']]
            assert abs(clamped) < abs(tip)*1e-10
            if dimension == '2Daxi':
                assert mid/tip == pytest.approx((-1)**i/np.sqrt(2), rel=1e-3)


def test_loaded(tmp_path):
    with Service.blank(tmp_path/"column") as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0", rho="7850")
        a.assign("solid.fixed", [1])
        a.size("24[mm]")
        a.interface("eigen")
        study = a.science()["study"]
        cfg = dict(study=study, modes=2)
        with pytest.raises(Error, match="buckling-has-no-frequency"):
            a.edit("configure-eigen", **cfg, shift="1[Hz]", analysis="buckling")
        a.edit("configure-eigen", **cfg, shift="0", analysis="buckling")
        assert any("nonzero" in d for d in a.science()["diagnostics"])
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])

        def solve(analysis):
            if a.science()["eigen"]["analysis"] != analysis:
                a.edit("configure-eigen", **cfg, shift="0", analysis=analysis)
            view = a.science()
            assert not view["diagnostics"], view["diagnostics"]
            job = run_job(a, "compute", study=study, mesh=mesh["run"])
            entry = job["result"]["series"][0]
            axes = entry["fields"][0]["axes"]
            print(analysis, axes, flush=True)
            assert entry["source"]["quantity"].items() >= axes.items()
            return axes

        ref = solve("modal")["frequency_Hz"]
        load = a.assign("solid.bload", [6], Fx="-10[MPa]", Fy="0", Fz="0")
        assert any("Unloaded" in d for d in a.science()["diagnostics"])
        compressed = solve("prestress")["frequency_Hz"]
        factor = solve("buckling")
        assert "frequency_Hz" not in factor
        # Fixed-free Euler column, effective length twice the beam length.
        expected = math.pi**2 * 200e9 * .05**2 / (12 * 4 * 10e6)
        assert factor["load_factor"] == pytest.approx(expected, rel=.01)
        a.assign("solid.bload", [6], node=load, Fx="10[MPa]", Fy="0", Fz="0")
        # Elmer 26.2 reports signed factors for this reversed load but can
        # write all-zero vectors. Reject that artifact even if it exited 0.
        receipt = a.call("compute", key=uid(), base=a.base, study=study, mesh=mesh["run"])
        deadline = time.monotonic()+180
        while True:
            job = a.call("run", run=receipt["run"])
            if job["status"] not in ("queued", "running"):
                break
            assert time.monotonic() < deadline
            time.sleep(.2)
        from studio.core.results import Solution, mode_shape_problems
        folder, = (tmp_path/"column"/job["attempt"]).glob("*/sol_0_0")
        sol = Solution(str(folder))
        assert sol.frames[0].value == pytest.approx(-factor["load_factor"], rel=1e-9)
        if mode_shape_problems(str(folder), 2):
            assert job["status"] == "failed" and job["failure"]["code"] == "empty-mode"
        else:
            assert job["result"]["series"][0]["fields"][0]["axes"]["load_factor"] == sol.frames[0].value
        assert compressed < ref < solve("prestress")["frequency_Hz"]
