"""Elmer ModelPDE controls for a dimensionless dependent variable."""
import math
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from studio.engineering.fields import solution_archive
from web.scene import Scene, render_data


@pytest.mark.parametrize("time", [False, True])
@pytest.mark.parametrize("dimension", ["3D", "2D", "2Daxi"])
def test_scalar(tmp_path, time, dimension):
    project = tmp_path/"scalar"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("pde")
        if dimension == "3D":
            a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        else:
            a.insert("rectangle", x="10[mm]", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("time" if time else "stationary")
        study = a.science()["study"]
        eq = dict(c="1e-3[m^2/s]", a="1[1/s]" if time else "0", f="0", da="1", bx="0", by="0", bz="0")
        if dimension != "3D":
            eq.pop("bz")
        with pytest.raises(Error, match="dimension"):
            a.assign("pde.cfeq", **dict(eq, c="1[m/s]"))
        a.assign("pde.cfeq", **eq)
        if time:
            a.assign("pde.init", u0="1")
            a.edit("configure-time", study=study, interval="0.1[s]", outputs=5, substeps=10, bdf="2")
        else:
            a.assign("pde.dir", [1], r="0")
            # Unit outer value. For the annulus, u = ln(r/a)/ln(b/a).
            flux = .01+.001/(.05*math.log(5)) if dimension == "2Daxi" else .035
            a.assign("pde.flux", [6 if dimension == "3D" else 4], g=f"{flux}[m/s]", q="0.01[m/s]")
        a.size("0.5[mm]" if dimension == "2Daxi" and not time else "5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result["convergence"], result["statistics"])
        assert result["source"]["quantity"]["unit"] == "1"
        assert result["fields"][0]["alias"] == "pde.u"
        if time:
            assert len(result["series"]) == 5
            for i, row in enumerate(result["series"], 1):
                packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i-1,
                                     revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))
                assert row["source"]["field_hash"].encode() in packet
                for end in ("minimum", "maximum"):
                    assert row["statistics"]["u"]["u"][end] == pytest.approx(math.exp(-i*.1), rel=3e-4)
        else:
            assert result["convergence"] == "converged"
            field = result["statistics"]["u"]["u"]
            assert field["minimum"] == pytest.approx(0, abs=1e-8)
            print(dimension, field["maximum"])
            assert field["maximum"] == pytest.approx(1, abs=1e-7)
            if dimension == "2Daxi":
                source = result["source"]
                addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
                with solution_archive(service.artifact(addr), source) as sol:
                    radius = sol.topo.nodes[:, 0]*sol.scale
                    profile = sol.arrays(0)["u"]
                    error = np.max(np.abs(profile-np.log(radius/.01)/np.log(5)))
                    print("radial error", error)
                    assert error < 1e-5


def test_poisson(tmp_path):
    # Extrude the legacy unit square through z with natural end caps.
    # Invariance in z preserves the original analytical maximum and 3% tolerance.
    with Service.blank(tmp_path/"poisson") as service:
        a = Author(service)
        a.interface("pde")
        a.insert("block", w="1[m]", d="1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("pde.cfeq", c="1[m^2/s]", a="0", f="1[1/s]", da="0", bx="0", by="0", bz="0")
        sides = [face["number"] for face in a.shape["entities"]["boundary"]
                 if face["bounds"][5] - face["bounds"][2] > .09]
        assert len(sides) == 4
        a.assign("pde.dir", sides, r="0")
        a.size("0.1[m]")
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        assert job["result"]["convergence"] == "converged"
        maximum = job["result"]["statistics"]["u"]["u"]["maximum"]
        print("Poisson maximum", maximum)
        assert maximum == pytest.approx(.0736713532, rel=.03)


@pytest.mark.parametrize("axial", [True, False])
def test_axisymmetric_source(tmp_path, axial):
    """Constant source balances axial transport or radial diffusion through r=0."""
    with Service.blank(tmp_path/"section") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("pde")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("pde.cfeq", c="1e-4[m^2/s]", a="0", f="1[1/s]" if axial else "4[1/s]",
                 da="0", bx="0", by="0.01[m/s]" if axial else "0")
        if axial:
            for value in (0, 1):
                edge, = [b["number"] for b in a.shape["entities"]["boundary"]
                         if max(abs(b["bounds"][j]-.01*value) for j in (1, 4)) < 1e-10]
                a.assign("pde.dir", [edge], r=str(value))
        else:
            a.assign("pde.dir", [4], r="0")
        a.size("0.5[mm]")
        info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        source = job["result"]["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            r, z = (sol.topo.nodes*sol.scale/.01).T[:2]
            expected = z if axial else 1-r*r
            error = np.max(np.abs(sol.arrays(0)["u"]-expected))
            print("source error", error)
            assert error < 1e-6


@pytest.mark.parametrize('dimension', ['2D', '2Daxi', '3D'])
def test_coefficient_domains_keep_value_and_normal_flux_continuous(tmp_path, dimension):
    with Service.blank(tmp_path/'coefficient-layers') as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        shape = 'block' if dimension == '3D' else 'rectangle'
        depth = {'d': '10[mm]'} if dimension == '3D' else {}
        left = a.insert(shape, x='10[mm]', w='20[mm]', h='10[mm]', **depth)
        right = a.insert(shape, x='30[mm]', w='20[mm]', h='10[mm]', **depth)
        a.insert('union', input=[left, right], interior=True)
        a.prepare()
        a.interface('pde')
        a.interface('stationary')
        coefficients = dict(c='1e-3[m^2/s]', a='0', f='0', da='1', bx='0', by='0')
        if dimension == '3D':
            coefficients['bz'] = '0'
        a.assign('pde.cfeq', **coefficients)
        outer = max(a.shape['entities']['domain'], key=lambda row: row['bounds'][3])['number']
        layer = dict(coefficients, c='4e-3[m^2/s]')
        override = a.edit('assign', build=a.shape['build'], kind='pde.cfeq', variant='domain_override',
                          numbers=[outer], fields=layer)
        constraints = []
        for radius, value in ((.01, '0'), (.05, '1')):
            edge, = [row['number'] for row in a.shape['entities']['boundary'] if
                     np.allclose([row['bounds'][0], row['bounds'][3]], radius, atol=1e-8, rtol=0)]
            constraints.append(a.assign('pde.dir', [edge], r=value))
        a.size('1[mm]')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        job = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
        source = job['result']['source']
        balance = job['result']['pde_diffusion']
        assert balance['field_sha256'] == source['field_hash']
        assert balance['unit'] == ('m^2/s' if dimension == '2D' else 'm^3/s')
        expected_rate = {'2D': 4e-4, '3D': 4e-6,
                         '2Daxi': 2*math.pi*.01/(1000*math.log(3)+250*math.log(5/3))}[dimension]
        sides = [row['outward_diffusive_rate'] for row in balance['boundaries'] if row['neighbor'] is not None]
        assert sorted(sides) == pytest.approx([-expected_rate, expected_rate], rel=.003)
        assert balance['max_interface_imbalance_diffusive_rate'] < .003*expected_rate
        addr = dict(version=1, project=service.project, run=job['run'], artifact=source['artifact'])
        with solution_archive(service.artifact(addr), source) as sol:
            r = sol.topo.nodes[:, 0]*sol.scale
            assert set(sol.topo.bulk) == {1, 2}
            low = np.minimum(r, .03)
            high = np.maximum(r, .03)
            if dimension == '2Daxi':
                ref = 1000*np.log(low/.01)+250*np.log(high/.03)
                ref /= 1000*np.log(3)+250*np.log(5/3)
            else:
                ref = (1000*(low-.01)+250*(high-.03))/25
            u = sol.arrays(0)['u']
            np.testing.assert_allclose(u, ref, atol=3e-5, rtol=0)
        field, = job['result']['fields']
        query = dict(run=job['run'], revision=job['revision'], artifact=source['artifact'],
                     mesh=field['mesh'], field='u', checksum=field['hash'], name='u', derived=False)
        z = .005 if dimension == '3D' else 0.
        report = a.call('evaluate-analysis', spec=dict(kind='profile', source=query, count=3,
                         start_m=[.029, .005, z], end_m=[.031, .005, z]))
        inner, at, outer_value = [point['value'] for point in report['primary']['samples']]
        flux_in = .001*(at-inner)
        flux_out = .004*(outer_value-at)
        if dimension == '2Daxi':
            flux_in /= math.log(.030/.029)
            flux_out /= math.log(.031/.030)
        assert flux_in == pytest.approx(flux_out, rel=.003)
        if dimension == '2Daxi':
            for node in constraints:
                a.edit('remove-input', node=node)
            a.edit('change-study', study=view['study'], kind='time')
            a.assign('pde.init', u0='1')
            a.assign('pde.cfeq', **dict(coefficients, a='1[1/s]'))
            a.edit('assign', node=override, build=a.shape['build'], kind='pde.cfeq', variant='domain_override',
                   numbers=[outer], fields=dict(layer, a='2[1/s]', da='2'))
            a.edit('configure-time', study=view['study'], interval='0.1[s]', outputs=3, substeps=10, bdf='2')
            run = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
            assert run['result']['source']['mesh_hash'] == source['mesh_hash']
            for index, sample in enumerate(run['result']['series'], 1):
                stats = sample['statistics']['u']['u']
                assert stats['maximum'] == pytest.approx(math.exp(-index*.1), rel=3e-4)
                assert stats['minimum'] == pytest.approx(stats['maximum'], abs=3e-8)


@pytest.mark.parametrize('dimension', ['2Daxi', '3D'])
def test_transient_diffusive_flux_matches_axial_diffusion(tmp_path, dimension):
    length, diffusion = .04, .001
    with Service.blank(tmp_path/'transient-diffusion') as service:
        a = Author(service)
        a.edit('component', dimension=dimension)
        revolved = dimension == '2Daxi'
        if revolved:
            a.insert('rectangle', x='10[mm]', w='10[mm]', h='40[mm]')
            measure = np.pi*(.02**2-.01**2)
        else:
            a.insert('block', w='40[mm]', d='5[mm]', h='5[mm]')
            measure = .005**2
        a.prepare()
        a.interface('pde')
        a.interface('time')
        coefficients = dict(c='1e-3[m^2/s]', a='0', f='0', da='1', bx='0', by='0')
        if not revolved:
            coefficients['bz'] = '0'
        a.assign('pde.cfeq', **coefficients)
        a.assign('pde.init', u0='0')
        axis = 1 if revolved else 0
        ports = []
        for x, value in ((0., '1'), (length, '0')):
            boundary, = [row['number'] for row in a.shape['entities']['boundary']
                         if np.allclose(row['bounds'][axis::3], x, atol=1e-9)]
            a.assign('pde.dir', [boundary], r=value)
            ports.append(boundary)
        a.size('1.4[mm]' if revolved else '2.7[mm]')
        view = a.science()
        a.edit('configure-time', study=view['study'], interval='0.1[s]', outputs=4, substeps=25, bdf='2')
        mesh = run_job(a, 'generate-mesh', component=view['component'])
        job = run_job(a, 'compute', study=view['study'], mesh=mesh['run'])
        series = job['result']['series']
        assert len(series) == 4
        modes = np.arange(1, 33)
        for frame, saved in enumerate(series, 1):
            time = saved['source']['quantity']['time_s']
            assert time == pytest.approx(frame*.1)
            report = saved['pde_diffusion']
            assert report['field_sha256'] == saved['source']['field_hash']
            assert report['unit'] == 'm^3/s'
            assert bool(report.get('revolved')) == revolved
            decay = np.exp(-diffusion*(modes*np.pi/length)**2*time)
            inlet = -diffusion*measure/length*(1+2*decay.sum())
            outlet = diffusion*measure/length*(1+2*np.dot((-1.)**modes, decay))
            rates = {row['boundary']:row['outward_diffusive_rate'] for row in report['boundaries']}
            numeric = [rates[port] for port in ports]
            print(dimension, time, numeric, [inlet, outlet])
            np.testing.assert_allclose(numeric, [inlet, outlet], rtol=.035, atol=1e-10)
            assert max(abs(rate) for side, rate in rates.items() if side not in ports) < abs(inlet)*.006


def test_scalar_pde_time_tables_in_annulus(tmp_path):
    from studio.engineering.contracts import digest
    from studio.engineering.quadrature import nodal_weights

    inner, outer, height, dt = .01, .02, .01, .02
    volume = np.pi*(outer**2-inner**2)*height
    area = 2*np.pi*outer*height
    with Service.blank(tmp_path/'scheduled-pde') as service:
        a = Author(service)
        a.edit('component', dimension='2Daxi')
        a.insert('rectangle', x='10[mm]', w='10[mm]', h='10[mm]')
        a.prepare()
        a.interface('pde')
        a.interface('time')
        study = a.science()['study']
        edges = a.shape['entities']['boundary']
        inner_edge, outer_edge = [next(row['number'] for row in edges
                                      if np.allclose(row['bounds'][::3], radius, atol=1e-9))
                                  for radius in (inner, outer)]

        def define(name, unit, samples):
            a.edit('define', kind='func.interp', name=name, argument='time', argument_unit='s',
                   output_unit=unit, table=[dict(x=f'{time:.4g}[s]', y=f'{value:.12g}[{unit}]')
                                            for time, value in samples])

        define('bodyRamp', '1/s', [(0, 0), (.4, 1)])
        define('inwardRamp', 'm/s', [(0, 0), (.4, .002)])
        coefficients = dict(c='1e-3[m^2/s]', a='0', f='bodyRamp(t)', da='2', bx='0', by='0')
        a.assign('pde.cfeq', **coefficients)
        natural = a.assign('pde.flux', [outer_edge], g='inwardRamp(t)', q='0')
        a.assign('pde.init', u0='0')
        a.size('1.4[mm]')
        a.edit('configure-time', study=study, interval='0.125[s]', outputs=4, substeps=5, bdf='2')
        rejected = a.science()
        assert sum('covers 0 to 0.5 s' in item for item in rejected['diagnostics']) == 2
        a.edit('configure-time', study=study, interval='0.1[s]', outputs=4, substeps=5, bdf='2')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        mesh = run_job(a, 'generate-mesh', component=view['component'])

        def run():
            job = run_job(a, 'compute', study=study, mesh=mesh['run'])
            result = job['result']
            for schedule in result['pde_schedules']:
                assert schedule['checksum'] == digest({key:value for key,value in schedule.items() if key!='checksum'})
            source = result['source']
            blob = service.artifact(dict(version=1,project=service.project,run=job['run'],artifact=source['artifact']))
            return source, blob, {law['table']:law for law in result['pde_schedules']}

        source, blob, schedules = run()
        assert schedules['bodyRamp']['entities'] == [1] and schedules['bodyRamp']['unit'] == '1/s'
        assert schedules['inwardRamp']['entities'] == [outer_edge] and schedules['inwardRamp']['unit'] == 'm/s'

        def integrated_forcing(t):
            return (volume + .002*area)*t/.4/2

        exact = [0., dt*integrated_forcing(dt)]
        for step in range(2, 21):
            t = step*dt
            exact.append((4*exact[-1]-exact[-2]+2*dt*integrated_forcing(t))/3)
        with solution_archive(blob, source) as sol:
            weights, measured = nodal_weights(sol.topo.nodes*sol.scale, sol.topo.bulk[1], True)
            assert measured == pytest.approx(volume)
            integrals = [float(weights @ sol.arrays(frame)['u']) for frame in range(4)]
            print('integrated source and inward flux', integrals)
            np.testing.assert_allclose(integrals, exact[5::5], rtol=0., atol=1e-10)

        define('prescribedRamp', '1', [(0, 0), (.4, .2)])
        define('transferRamp', 'm/s', [(0, .005), (.4, .01)])
        # The polynomial product is sampled at every solver time, where the
        # prescribed inward flux is exactly q(t)*u(t).
        define('balancedFlux', 'm/s', [(step*dt, .5*step*dt*(.005+.0125*step*dt)) for step in range(21)])
        a.assign('pde.cfeq', **dict(coefficients, f='1[1/s]'))
        a.assign('pde.dir', [inner_edge], r='prescribedRamp(t)')
        a.assign('pde.flux', [outer_edge], node=natural, g='balancedFlux(t)', q='transferRamp(t)')
        other, blob, schedules = run()
        assert other['mesh_hash'] == source['mesh_hash']
        assert schedules['prescribedRamp']['entities'] == [inner_edge]
        assert schedules['transferRamp']['samples'][-1] == [.4, .01]
        with solution_archive(blob, other) as sol:
            for index, frame in enumerate(sol.frames):
                exact_u = .5*frame.value
                observed = sol.arrays(index)['u']
                print('prescribed value and balanced Robin flux', frame.value, np.max(abs(observed-exact_u)))
                np.testing.assert_allclose(observed, exact_u, atol=2e-7, rtol=0.)
