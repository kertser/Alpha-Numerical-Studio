"""Thermoelastic reference stresses and displacements in restrained solids."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


@pytest.mark.parametrize("imported", [False, True], ids=["block", "STEP"])
def test_expansion(tmp_path, imported):
    project = tmp_path/"heated"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("ht")
        a.interface("solid")
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            step = tmp_path/"restrained-block.step"
            with geometry.session("restrained block") as gmsh:
                gmsh.model.occ.addBox(0, 0, 0, 20, 20, 20)
                gmsh.model.occ.synchronize()
                gmsh.write(str(step))
            a.insert("import", file=upload(a, step.read_bytes()))
        else:
            a.insert("block", w="20[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("stationary")
        # A rigid 1 µm offset retains zero strain and gives the relative solver
        # convergence test a nonzero displacement norm.
        a.edit("assign", build=a.shape["build"], kind="solid.disp", variant="xyz",
               numbers=list(range(1, 7)), fields=dict(ux="1e-6[m]", uy="0", uz="0"))
        a.assign("ht.temperature", [1], T0="313.15[K]")
        material = dict(E="200[GPa]", nu="0.25", rho="7850", k="50", Cp="480")
        node = a.assign("material", [1], **material)
        problems = str(a.science()["diagnostics"])
        assert "alpha" in problems and "Thermal Expansion" in problems
        a.assign("material", [1], node=node, alpha="1e-5[1/K]", **material)
        a.interface("mp.te")
        with pytest.raises(Error, match="dimension"):
            a.assign("mp.te", Tref="1[Pa]")
        a.assign("mp.te", Tref="303.15[K]")
        a.size("16[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        if imported:
            assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged", result["criteria"]
        stats = result["statistics"]
        expected = -200e9*1e-5*10/(1-2*.25)
        print(stats["stress"])
        for end in ("minimum", "maximum"):
            assert stats["displacement"]["x"][end] == pytest.approx(1e-6, rel=1e-6)
            for axis in ("xx", "yy", "zz"):
                assert stats["stress"][axis][end] == pytest.approx(expected, rel=1e-6)
            for shear in ("xy", "yz", "xz"):
                assert stats["stress"][shear][end] == pytest.approx(0, abs=.1)


def test_step_series_expansion(tmp_path):
    """Axial restraint of joined materials of differing modulus at uniform temperature."""
    from experiments.p3b1.test_cad import upload
    from studio.core import geometry
    from studio.engineering.fields import solution_archive

    step = tmp_path / "restrained-stack.step"
    with geometry.session("Thermal restraint") as gmsh:
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.addBox(10, 0, 0, 20, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step))

    with Service.blank(tmp_path / "restrained-stack") as service:
        a = Author(service)
        a.interface("solid")
        a.interface("ht")
        a.insert("import", file=upload(a, step.read_bytes()))
        a.prepare()
        a.interface("mp.te")
        a.interface("stationary")
        a.assign("mp.te", Tref="300[K]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda item: item["bounds"][0])
        for item, modulus, conductivity in zip(domains, (100, 200), (20, 40), strict=True):
            a.assign("material", [item["number"]], E=f"{modulus}[GPa]", nu="0", alpha="1e-5[1/K]",
                     rho="7800[kg/m^3]", Cp="500[J/(kg*K)]", k=f"{conductivity}[W/(m*K)]")
        faces = a.shape["entities"]["boundary"]

        def at(axis, coordinate):
            return [f["number"] for f in faces if max(abs(f["bounds"][i]-coordinate) for i in (axis, axis+3)) < 1e-8]

        left, right = at(0, 0.), at(0, .03)
        a.assign("ht.temperature", left + right, T0="310[K]")
        for axis, selected in (("x", left), ("x", right), ("y", at(1, 0.)), ("z", at(2, 0.))):
            if axis == "z":
                assert any("constrain translations and rotations" in message for message in a.science()["diagnostics"])
            a.edit("assign", kind="solid.disp", variant=axis, numbers=selected, build=a.shape["build"],
                   fields={"u"+axis: "0[m]"})
        a.size("3[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        reactions = result["support_reactions"]
        assert reactions["field"] == "displacement loads"
        assert reactions["shared_N"] == [None, None, None]
        clamped = {tuple(row["boundaries"]): row["force_N"] for row in reactions["values"]}
        assert clamped[tuple(left)] == [pytest.approx(1500., abs=.001), None, None]
        assert clamped[tuple(right)] == [pytest.approx(-1500., abs=.001), None, None]
        for statistic in ("minimum", "maximum"):
            stress = result["statistics"]["stress"]
            assert stress["xx"][statistic] == pytest.approx(-15e6, abs=1.)
            for axis in ("yy", "zz", "xy", "yz", "xz"):
                assert stress[axis][statistic] == pytest.approx(0., abs=1.)
        source = result["source"]
        artifact = service.artifact(dict(version=1, project=service.project,
                                         run=job["run"], artifact=source["artifact"]))
        with solution_archive(artifact, source) as sol:
            coords = sol.topo.nodes * sol.scale
            x = coords[:, 0]
            axial = np.where(x < .01, -50e-6*x, 25e-6*(x - .03))
            expected = np.column_stack((axial, 1e-4*coords[:, 1:]))
            np.testing.assert_allclose(sol.arrays(0)["temperature"], 310., rtol=0, atol=1e-7)
            print("Thermoelastic stack maximum displacement error (m)", np.max(np.abs(sol.arrays(0)["displacement"]-expected)))
            np.testing.assert_allclose(sol.arrays(0)["displacement"], expected, rtol=0, atol=1e-10)


def test_time_dependent_thermoelastic_stack(tmp_path):
    from experiments.p3b1.test_cad import upload
    from studio.core import geometry

    path = tmp_path / "restrained-transient-stack.step"
    with geometry.session("Insulated thermoelastic stack") as gmsh:
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.addBox(10, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))

    with Service.blank(tmp_path / "restrained-transient-stack") as service:
        a = Author(service)
        a.interface("solid")
        a.interface("ht")
        a.insert("import", file=upload(a, path.read_bytes()))
        a.prepare()
        a.interface("mp.te")
        a.interface("time")
        a.assign("mp.te", Tref="300[K]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda item: item["bounds"][0])
        numbers = [item["number"] for item in domains]
        # E alpha is the same on both sides. Uniform heating and zero displacement
        # give identical normal tractions across the shared internal face.
        for domain, modulus, alpha in zip(numbers, (100, 200), (1e-5, .5e-5), strict=True):
            a.assign("material", [domain], E=f"{modulus}[GPa]", nu="0", alpha=f"{alpha}[1/K]",
                     rho="8000[kg/m^3]", Cp="500[J/(kg*K)]", k="20[W/(m*K)]")
        exterior = [face["number"] for face in a.shape["entities"]["boundary"] if len(face["up"]) == 1]
        a.assign("solid.fixed", exterior)
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", numbers, Q0="8e6[W/m^3]")
        a.size("4[mm]")
        info = a.science()
        a.edit("configure-time", study=info["study"], interval=".5[s]", outputs=4, substeps=2, bdf="2")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        verify_time_dependent_thermoelastic_stack(job)


def verify_time_dependent_thermoelastic_stack(job):
    result = job["result"]
    assert result["convergence"] == "converged"
    for i, frame in enumerate(result["series"], 1):
        assert frame["source"]["quantity"]["time_s"] == .5*i
        assert frame["values"]["volume_mean"] == pytest.approx(300.+i, abs=1e-9)
        for axis in ("x", "y", "z"):
            for statistic in ("minimum", "maximum"):
                assert frame["statistics"]["displacement"][axis][statistic] == pytest.approx(0, abs=1e-9)
        for statistic in ("minimum", "maximum"):
            for axis in ("xx", "yy", "zz"):
                assert frame["statistics"]["stress"][axis][statistic] == pytest.approx(-i*1e6, abs=5.)
                assert frame["projections"]["stress"][axis][statistic] == frame["statistics"]["stress"][axis][statistic]
            for axis in ("xy", "yz", "xz"):
                assert frame["statistics"]["stress"][axis][statistic] == pytest.approx(0, abs=5.)


@pytest.mark.parametrize("case", ["plane-stress", "plane-strain", "2Daxi", "restrained"])
def test_uniform_heating(tmp_path, case):
    dimension = "2Daxi" if case == "2Daxi" else "2D"
    project = tmp_path/"expansion"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("solid")
        assert any(p["kind"] == "ht" and p["admitted"] for p in a.science()["physics"])
        a.interface("ht")
        if case == "plane-stress":
            a.edit("configure-solid", kinematics=case)
        a.interface("mp.te")
        a.interface("stationary")
        a.insert("rectangle", w="10[mm]", h="20[mm]")
        a.prepare()
        a.assign("mp.te", Tref="300[K]")
        a.assign("material", [1], E="200[GPa]", nu=".25", rho="7850", k="50", Cp="480", alpha="1e-5[1/K]")
        a.assign("ht.temperature", [3], T0="310[K]")
        restrained = case == "restrained"
        if restrained:
            a.edit("assign", kind="solid.disp", variant="xy", numbers=[1,2,3,4], build=a.shape["build"],
                   fields=dict(ux="1e-6[m]", uy="0"))
        for edge, axis in enumerate("" if restrained else "xy", 1):
            a.edit("assign", kind="solid.disp", variant=axis, numbers=[edge], build=a.shape["build"],
                   fields={"u"+axis: "0"})
        a.size("2[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged", result["criteria"]
        stats = result["statistics"]
        for name, stress in stats["stress"].items():
            expected = -20e6 if case == "plane-strain" and name == "zz" else 0
            if restrained and name != "xy":
                expected = -40e6
            for key in ("minimum", "maximum"):
                assert stress[key] == pytest.approx(expected, abs=.1)
        field = next(f for f in result["fields"] if f["name"] == "stress")
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="stress", checksum=field["hash"])
        editor = Author(service)
        mises = editor.call("nodal-statistics", **query)["statistics"]["von Mises stress"]
        profile = editor.call("evaluate-analysis", spec=dict(kind="profile",
                    source=dict(**query, name="von Mises stress", derived=True),
                    start_m=[0.,0.,0.], end_m=[.01,.02,0.], count=33))["primary"]
        target = 20e6 if case == "plane-strain" else 0.
        assert mises["maximum"]["value"] == pytest.approx(target, abs=.1)
        assert all(s["value"] == pytest.approx(target, abs=.1) for s in profile["samples"])
        if restrained:
            assert stats["displacement"]["x"]["maximum"] == pytest.approx(1e-6)
            return
        factor = 1.25 if case == "plane-strain" else 1.
        for i, axis in enumerate("xy", 1):
            assert stats["displacement"][axis]["maximum"] == pytest.approx(i*1e-6*factor, rel=1e-6)


@pytest.mark.parametrize('kinematics', ('plane-stress', 'plane-strain', 'axisymmetric'))
def test_transient_thermoelastic_section(tmp_path, kinematics):
    axial = kinematics == 'axisymmetric'
    with Service.blank(tmp_path / kinematics) as service:
        a = Author(service)
        a.edit('component', dimension='2Daxi' if axial else '2D')
        a.insert('rectangle', w='10[mm]', h='20[mm]')
        a.prepare()
        a.interface('ht')
        if axial:
            a.interface('time')
            assert any(row['kind'] == 'solid' and row['admitted'] for row in a.science()['physics'])
        a.interface('solid')
        if kinematics == 'plane-stress':
            a.edit('configure-solid', kinematics=kinematics)
        a.interface('mp.te')
        if not axial:
            a.interface('stationary')
            a.edit('change-study', study=a.science()['study'], kind='time')
        a.assign('mp.te', Tref='300[K]')
        a.assign('material', [1], E='200[GPa]', nu='.25', rho='8000[kg/m^3]', k='20[W/(m*K)]',
                 Cp='500[J/(kg*K)]', alpha='1e-5[1/K]')
        a.assign('ht.init', T0='300[K]')
        a.assign('ht.source', [1], Q0='8e6[W/m^3]')
        a.assign('solid.fixed', [edge['number'] for edge in a.shape['entities']['boundary']])
        a.size('2[mm]')
        study = a.science()['study']
        a.edit('configure-time', study=study, interval='.5[s]', outputs=3, substeps=2, bdf='2')
        info = a.science()
        assert not info['diagnostics'], info['diagnostics']
        assert info['time']['bdf'] == '2' and 'sine_frequency' not in info['time']
        mesh = run_job(a, 'generate-mesh', component=info['component'])['run']
        result = run_job(a, 'compute', study=study, mesh=mesh)['result']
        assert result['convergence'] == 'converged'
        stress_names = ('Radial', 'Axial', 'Hoop', 'Radial–axial shear') if axial else ('xx', 'yy', 'zz', 'xy')
        for step, frame in enumerate(result['series'], 1):
            stats = frame['statistics']
            assert frame['source']['quantity']['time_s'] == .5*step
            assert frame['values']['volume_mean'] == pytest.approx(300+step, abs=1e-8)
            normal = -2e6*step/(.75 if kinematics == 'plane-stress' else .5)
            for key in ('minimum', 'maximum'):
                for axis in ('x', 'y'):
                    assert stats['displacement'][axis][key] == pytest.approx(0, abs=1e-11)
                for axis in stress_names:
                    zero = axis == stress_names[-1] or axis == 'zz' and kinematics == 'plane-stress'
                    expected = 0 if zero else normal
                    assert stats['stress'][axis][key] == pytest.approx(expected, abs=5.)
                    assert frame['projections']['stress'][axis][key] == stats['stress'][axis][key]
        if axial:
            archived = result['source']
            field = next(f for f in result['fields'] if f['name'] == 'temperature')
            source = dict(run=archived['run'], revision=archived['revision'], artifact=archived['artifact'],
                          mesh=field['mesh'], checksum=field['hash'], field='temperature', name='temperature',
                          frame=field['frame'], derived=False)
            report = a.call('evaluate-analysis', spec=dict(kind='temporal-field', source=source,
                            window=dict(first=0, last=2, statistic='fluctuation')))
            assert [sample['time_s'] for sample in report['frames']] == [.5, 1., 1.5]
            for extreme in ('minimum', 'maximum'):
                assert report[extreme]['value'] == pytest.approx(1/np.sqrt(3), abs=1e-8)
        print(kinematics, result['series'][-1]['statistics']['stress'])


@pytest.mark.parametrize("kinematics", ["plane-stress", "plane-strain", "3D"])
def test_thermoviscoelastic_maxwell(tmp_path, kinematics):
    spatial = kinematics == "3D"
    area = .01**2 if spatial else .01
    with Service.blank(tmp_path/"maxwell-thermal-ramp") as service:
        a = Author(service)
        a.edit("component", dimension="3D" if spatial else "2D")
        if spatial:
            a.insert("block", w="20[mm]", d="10[mm]", h="10[mm]")
        else:
            a.insert("rectangle", w="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("ht")
        a.interface("solid")
        if kinematics == "plane-stress":
            a.edit("configure-solid", kinematics=kinematics)
        a.interface("mp.te")
        a.interface("time")
        a.assign("mp.te", Tref="300[K]")
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000[kg/m^3]", k="3[W/(m*K)]",
                 Cp="1000[J/(kg*K)]", alpha="1e-3[1/K]")
        a.assign("solid.maxwell", [1], eta="200[kPa*s]")
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", [1], Q0="2e6[W/m^3]")
        for axis in range(3 if spatial else 2):
            faces = [row["number"] for row in a.shape["entities"]["boundary"]
                     if np.isclose(row["bounds"][axis], row["bounds"][axis+3], atol=1e-10, rtol=0)]
            assert len(faces) == 2
            # Restrain the normal on each face so reactions at the axial
            # faces include every corner without sharing that component.
            for face in faces:
                component = "xyz"[axis]
                a.edit("assign", kind="solid.disp", variant=component, build=a.shape["build"],
                       numbers=[face], fields={"u"+component: "0[m]"})
        a.size("3[mm]")
        view = a.science()
        a.edit("configure-time", study=view["study"], interval=".2[s]", outputs=4, substeps=4, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["time"]["maxwell"] and view["time"]["bdf"] == "1"
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        constrained_modulus = 1e6/(.75 if kinematics == "plane-stress" else .5)
        stress = 0.
        for i, entry in enumerate(result["series"], 1):
            instant = entry["source"]["quantity"]["time_s"]
            assert instant == pytest.approx(i*.2)
            assert entry["values"]["volume_mean"] == pytest.approx(300+2*instant, abs=1e-7)
            assert set(field["name"] for field in entry["fields"]) >= {"temperature", "displacement"}
            assert "stress" not in entry["statistics"]
            for _ in range(4):
                stress = (stress-constrained_modulus*.001*.1)/1.1
            output = entry["support_reactions"]
            key = "force_N" if spatial else "force_N_per_m"
            axial = [row[key][0] for row in output["values"] if row[key][0] is not None]
            assert sorted(axial) == pytest.approx([stress*area, -stress*area], rel=1e-7)
            print(kinematics, instant, entry["values"]["volume_mean"], axial, flush=True)


def test_tabulated_youngs_modulus_in_thermoelasticity(tmp_path):
    from studio.engineering.fields import solution_archive

    table = ((300., 200.), (302., 180.), (304., 150.), (305., 145.))
    with Service.blank(tmp_path/"thermoelastic-modulus") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("block", w="12[mm]", d="10[mm]", h="8[mm]")
        a.prepare()
        for kind in ("solid", "ht", "mp.te", "time"):
            a.interface(kind)
        a.assign("mp.te", Tref="300[K]")
        a.edit("define", kind="func.interp", name="elasticModulus", argument="temperature", argument_unit="K",
               output_unit="Pa", table=[dict(x=f"{temperature:g}[K]", y=f"{modulus:g}[GPa]")
                                        for temperature, modulus in table])
        a.assign("material", [1], E="elasticModulus(T)", nu=".25", alpha="1e-5[1/K]",
                 rho="8000[kg/m^3]", Cp="500[J/(kg*K)]", k="20[W/(m*K)]")
        edges = [row["number"] for row in a.shape["entities"]["boundary"]]
        a.assign("solid.fixed", edges)
        heating = a.assign("ht.source", [1], Q0="8e6[W/m^3]")
        a.assign("ht.init", T0="299[K]")
        assert any(issue["code"] == "youngs-modulus-outside-table" for issue in a.science()["issue_refs"].values())
        a.assign("ht.init", T0="300[K]")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval=".5[s]", outputs=4, substeps=2, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        a.size("3[mm]")
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        transient = run_job(a, "compute", study=study, mesh=mesh)
        a.edit("change-study", study=study, kind="stationary")
        a.assign("ht.source", [1], node=heating, Q0="0")
        a.assign("ht.temperature", edges, T0="303.5[K]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        stationary = run_job(a, "compute", study=study, mesh=mesh)
        assert transient["result"]["source"]["mesh_hash"] == stationary["result"]["source"]["mesh_hash"]
        for job, temperatures in ((transient, [301., 302., 303., 304.]), (stationary, [303.5])):
            result = job["result"]
            assert result["convergence"] == "converged"
            moduli = 1e9*np.interp(temperatures, *np.asarray(table).T)
            law, = result["thermal_laws"]
            assert law["property"] == "E" and law["valid_interval_K"] == [300., 305.]
            assert law["interval_K"] == pytest.approx([min(temperatures), max(temperatures)], abs=1e-8)
            assert law["value_interval_Pa"] == pytest.approx([moduli.min(), moduli.max()], abs=100.)
            source = result["source"]
            blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
            with solution_archive(blob, source) as sol:
                for i, (frame, temperature, modulus) in enumerate(zip(
                        result.get("series", [result]), temperatures, moduli, strict=True)):
                    stress = -modulus*1e-5*(temperature-300.)/(1.-2*.25)
                    arrays = sol.arrays(i)
                    np.testing.assert_allclose(arrays["temperature"], temperature, atol=1e-8, rtol=0)
                    np.testing.assert_allclose(arrays["displacement"], 0., atol=1e-11, rtol=0)
                    for statistic in ("minimum", "maximum"):
                        for axis in ("xx", "yy", "zz", "xy", "yz", "xz"):
                            assert frame["statistics"]["stress"][axis][statistic] == pytest.approx(
                                stress if axis[0] == axis[1] else 0., abs=5.)
                    print("Tabulated modulus", job["run"], temperature, modulus, stress, flush=True)
        verify_spatial_temperature_modulus(a, study, mesh)


def verify_spatial_temperature_modulus(a, study, mesh):
    view = a.science()
    temperature, = (row for row in view["rows"] if row["kind"] == "ht.temperature")
    fixed, = (row for row in view["rows"] if row["kind"] == "solid.fixed")
    material, = (row for row in view["rows"] if row["kind"] == "material")
    length = .012
    inlet, outlet = ([face["number"] for face in a.shape["entities"]["boundary"]
                      if np.allclose(face["bounds"][::3], x, atol=1e-9, rtol=0)] for x in (0., length))
    a.edit("assign", kind="solid.fixed", node=fixed["node"], build=view["build"], numbers=inlet, fields={})
    a.edit("assign", kind="ht.temperature", node=temperature["node"], build=view["build"], numbers=inlet,
           fields=dict(T0="300[K]"))
    a.edit("assign", kind="ht.temperature", build=view["build"], numbers=outlet, fields=dict(T0="304[K]"))
    a.edit("assign", kind="solid.bload", build=view["build"], numbers=outlet,
           fields=dict(Fx="10[MPa]", Fy="0", Fz="0"))
    a.edit("assign", kind="material", node=material["node"], build=view["build"], numbers=[1],
           fields=dict(material["fields"], nu="0", alpha="0[1/K]"))
    job = run_job(a, "compute", study=study, mesh=mesh)
    check_spatial_temperature_modulus(a, job)


def check_spatial_temperature_modulus(a, job):
    from studio.engineering.fields import solution_archive

    length = .012
    result = job["result"]
    source = result["source"]
    blob = a.s.artifact(dict(version=1, project=a.s.project, run=job["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        x = sol.topo.nodes[:, 0]*sol.scale
        native = sol.arrays(0)
        delta = 4*x/length
        modulus = np.interp(delta, [0., 2., 4.], [200e9, 180e9, 150e9])
        compliance = np.where(delta <= 2., np.log(modulus/200e9)/(-10e9),
                              np.log(180e9/200e9)/(-10e9) + np.log(modulus/180e9)/(-15e9))
        expected = 1e7*length*compliance/4
        np.testing.assert_allclose(native["temperature"], 300.+delta, atol=1e-8, rtol=0)
        np.testing.assert_allclose(native["displacement"][:, 0], expected, atol=4e-10, rtol=0)
        np.testing.assert_allclose(native["displacement"][:, 1:], 0., atol=1e-10, rtol=0)
        tip = native["displacement"][np.isclose(x, length), 0].mean()
        assert tip == pytest.approx(float(expected[x.argmax()]), abs=2e-10)
        print("Spatial Young’s modulus", job["run"], tip, float(max(abs(native["displacement"][:, 0]-expected))), flush=True)
