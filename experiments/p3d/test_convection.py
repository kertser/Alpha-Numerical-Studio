"""Manufactured plug-flow energy balance with computed Stokes velocity."""
import math

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from studio.engineering.contracts import Error


def test_stationary_conduction_on_reviewed_step(tmp_path):
    import numpy as np

    from experiments.p3b1.test_cad import upload
    from studio.core import geometry

    cad = tmp_path / "drilled-spreader.step"
    with geometry.session("STEP fixture") as gmsh:
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        occ = gmsh.model.occ
        bar = occ.addBox(0, 0, 0, 40, 12, 12)
        bore = occ.addCylinder(0, 6, 6, 40, 0, 0, 2)
        occ.cut([(3, bar)], [(3, bore)])
        occ.synchronize()
        gmsh.write(str(cad))

    with Service.blank(tmp_path / "drilled-spreader") as service:
        a = Author(service)
        component = a.edit("component", dimension="3D")
        a.edit("configure", node=component, fields=dict(unit="mm"))
        a.insert("import", file=upload(a, cad.read_bytes()))
        a.prepare()
        cad.unlink()
        assert len(a.shape["entities"]["domain"]) == 1
        a.interface("ht")
        a.interface("stationary")
        a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        for x, temperature in [(0., 320), (.04, 300)]:
            face, = (row["number"] for row in a.shape["entities"]["boundary"]
                     if np.allclose(np.array(row["bounds"])[[0, 3]] * a.shape["scale"], x, atol=1e-9))
            a.assign("ht.temperature", [face], T0=f"{temperature}[K]")
        a.assign("mesh.size", hmax="4[mm]", hmin="0.45[mm]", hcurve="0.35")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["intent"]["isolated_import"] and mesh["result"]["asset"]["order"] == 2
        assert mesh["result"]["asset"]["unit"] == "mm"
        solved = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        assert solved["intent"]["isolated_import"]
        result = solved["result"]
        field = next(row for row in result["fields"] if row["name"] == "temperature")
        source = dict(run=solved["run"], revision=solved["revision"], artifact=result["source"]["artifact"],
                      field=field["name"], mesh=field["mesh"], name=field["name"], derived=False, checksum=field["hash"])
        profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=41,
                         start_m=[0., .003, .006], end_m=[.04, .003, .006]))
        samples = profile["primary"]["samples"]
        np.testing.assert_allclose([row["value"] for row in samples],
                                   [320-500*row["distance_m"] for row in samples], atol=1e-5, rtol=0)
        assert result["values"]["volume_mean"] == pytest.approx(310, abs=1e-5)
        a.assign("ht.fluid", [1], ux="0", uy="0", uz="0")
        assert any(ref["code"] == "import-meshing-requires-supported-study" for ref in a.science()["issue_refs"].values())


def test_closed_radiation_enclosure(tmp_path):
    """Check the editable vacuum-capsule lesson on its standard linear mesh."""
    import time

    from studio.engineering.contracts import uid
    from tools.tutorial_models import author

    with Service.blank(tmp_path / "radiation-enclosure") as service:
        author(service, "vacuum-capsule")
        a = Author(service)
        a.shape = info = a.science()
        mesh = run_job(a, "generate-mesh", component=info["component"])
        assert mesh["result"]["mesh"]["order"] == 1
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        verify_closed_radiation_enclosure(job)

        inputs = {row["label"]: row for row in info["rows"]}
        shield, cooling = inputs["Shield coating"], inputs["External cooling"]
        a.edit("remove-input", node=shield["node"])
        a.edit("remove-input", node=cooling["node"])
        a.assign("ht.enclosure", cooling["selection"]["entities"], eps=".8")
        a.assign("ht.temperature", shield["selection"]["entities"], T0="300[K]")
        assert a.science()["mesh"] == mesh["run"]
        receipt = a.call("compute", base=a.base, key=uid(), study=info["study"], mesh=mesh["run"])
        end = time.monotonic()+20
        while time.monotonic() < end:
            row = a.call("run", run=receipt["run"])
            if row["status"] not in ("queued", "running"):
                break
            time.sleep(.25)
        assert row["status"] == "failed" and row["failure"]["code"] == "radiation-open-enclosure", row


def verify_closed_radiation_enclosure(job):
    import numpy as np

    hot_radius, cavity_radius, cold_radius = .1, .2, .25
    result = job["result"]
    assert result["convergence"] == "converged"
    boundary = {row["label"]: row for row in result["radiation_enclosure"]}
    power = result["thermal_reaction"]["outward_W"]
    assert power == pytest.approx(10., rel=.08)
    wall_T = 300 + power/(4*np.pi*20)*(1/cavity_radius - 1/cold_radius)
    hot_area = 4*np.pi*hot_radius**2
    hot_T = (wall_T**4 + power/(5.670374419e-8*hot_area)*
             (1/.7+(hot_radius/cavity_radius)**2*(1/.8-1)))**.25
    assert boundary["Shield coating"]["mean_temperature_K"] == pytest.approx(wall_T, abs=.06)
    assert boundary["Capsule coating"]["mean_temperature_K"] == pytest.approx(hot_T, abs=.7)
    print("Cavity outgoing power and wall readings", power, boundary, wall_T, hot_T)


def test_transient_radiation_enclosure(tmp_path):
    from tools.tutorial_models import author

    with Service.blank(tmp_path / "transient-enclosure") as service:
        author(service, "vacuum-capsule")
        a = Author(service)
        a.shape = info = a.science()
        a.edit("change-study", study=info["study"], kind="time")
        a.assign("ht.init", T0="300[K]")
        material = next(row for row in info["rows"] if row["kind"] == "material")
        a.assign("material", material["selection"]["entities"], node=material["node"],
                 k="1000[W/(m*K)]", rho="1000[kg/m^3]", Cp="10[J/(kg*K)]")
        a.assign("mesh.size", hmax="55[mm]", hmin="32[mm]", hcurve=".4")
        a.edit("configure-time", study=info["study"], interval="2[s]", outputs=4, substeps=2, bdf="2")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert len(result["domain_history"]) == 8
        frames = result["series"]
        times = [frame["source"]["quantity"]["time_s"] for frame in frames]
        assert times == [2., 4., 6., 8.]
        assert result["radiation_enclosure"] == frames[-1]["radiation_enclosure"]
        verify_enclosure_startup(a, job)
        verify_reaction_history(a, job)


def verify_enclosure_startup(a, job):
    import numpy as np

    from studio.engineering import fields, quadrature
    result = job["result"]
    frames = result["series"]
    times = [frame["source"]["quantity"]["time_s"] for frame in frames]
    areas = {row["label"]: row["area_m2"] for row in result["radiation_enclosure"]}
    artifact = a.s.artifact(dict(version=1, project=a.s.project, run=job["run"], artifact=result["source"]["artifact"]))
    with fields.solution_archive(artifact, result["source"]) as sol:
        xyz = sol.topo.nodes*sol.scale
        volumes = [quadrature.integrate(xyz, groups, np.ones(len(xyz)), False)[1] for groups in sol.topo.bulk.values()]
    volume = min(volumes)
    power = 10*volume/(4*np.pi*.1**3/3)
    conductance = 5.670374419e-8*areas["Capsule coating"]/(1/.7+areas["Capsule coating"]/areas["Shield coating"]*(1/.8-1))
    def rate(temperature):
        return (power-conductance*(temperature**4-300**4))/(1e4*volume)

    # Independent lumped heat balance integrated by the explicit midpoint method.
    prediction, temperature = [], 300.
    for start, end in zip([0., *times[:-1]], times, strict=True):
        dt = (end-start)/1000
        for _ in range(1000):
            temperature += dt*rate(temperature+.5*dt*rate(temperature))
        prediction.append(temperature)
    prediction = np.array(prediction)
    observations = [next(row["mean_temperature_K"] for row in frame["radiation_enclosure"]
                    if row["label"] == "Capsule coating") for frame in frames]
    np.testing.assert_allclose(observations, prediction, rtol=0, atol=.01)
    measured = [frame["thermal_reaction"]["outward_W"] for frame in frames]
    expected_heat = conductance*(prediction**4-300**4)
    np.testing.assert_allclose(measured, expected_heat, rtol=0, atol=.03)
    print("Vacuum capsule maximum errors", float(np.max(abs(observations-prediction))),
          float(np.max(abs(measured-expected_heat))))


def test_quadratic_tetrahedron_face_gradients():
    import numpy as np

    from studio.engineering import quadrature

    corners = np.vstack([np.zeros(3), np.eye(3)])
    xyz = np.vstack([corners, [(corners[i] + corners[j])/2 for i, j in quadrature.PAIRS]])
    tet = np.arange(10)[None, :]
    face = np.array([[1, 2, 3, 5, 8, 9]])
    weights, barycentric, _ = quadrature.triangle_reference(True)
    scalar = 300 + np.sum(xyz**2, axis=1)
    expected = 2*barycentric
    gradients = quadrature.face_gradient(xyz, tet, face, barycentric, True, scalar)
    np.testing.assert_allclose(gradients[0], expected, rtol=0, atol=1e-12)

    # Curved physical face, affine physical field. The curved geometry and field
    # share the quadratic element mapping, so the spatial gradient is constant.
    xyz[5, 0] += .06
    xyz[8, 1] += .04
    xyz[9, 2] += .05
    scalar = 300 + xyz @ np.array([2., -3., .5])
    gradients = quadrature.face_gradient(xyz, tet, face, barycentric, True, scalar)
    np.testing.assert_allclose(gradients[0], np.broadcast_to([2., -3., .5], (len(weights), 3)),
                               rtol=0, atol=1e-12)


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_conductive_heat_across_section_materials(tmp_path, dimension):
    import numpy as np

    radial = dimension == "2Daxi"
    start, join, end = (.01, .02, .04) if radial else (0., .01, .03)
    height = .015
    with Service.blank(tmp_path/"layered-wall") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.insert("rectangle", x=f"{start}[m]", w=f"{join-start}[m]", h=f"{height}[m]")
        a.insert("rectangle", x=f"{join}[m]", w=f"{end-join}[m]", h=f"{height}[m]")
        a.prepare()
        a.interface("ht")
        a.interface("stationary")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        first, second = [domain["number"] for domain in domains]
        a.assign("material", [first], k="2", rho="1000", Cp="800")
        a.assign("material", [second], k="4", rho="1000", Cp="800")

        def edge_at(x):
            edge, = [row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(row["bounds"][::3], x, atol=1e-9)]
            return edge

        hot, shared, cold = map(edge_at, (start, join, end))
        a.assign("ht.temperature", [hot], T0="330[K]")
        a.assign("ht.temperature", [cold], T0="300[K]")
        a.size(".8[mm]" if radial else "2[mm]")
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        balance = result["conductive_heat_balance"]
        arc = 2*np.pi*height
        resistance = (np.log(join/start)/2+np.log(end/join)/4)/arc if radial else (
            (join-start)/2+(end-join)/4)/height
        reference = 30/resistance
        tolerance = .004 if radial else 1e-8
        suffix = "W" if radial else "W_per_m"
        assert balance["unit"] == ("W" if radial else "W/m")
        assert balance.get("revolved", False) is radial
        assert balance[f"exterior_outward_{suffix}"] == pytest.approx(0., abs=tolerance*reference)
        assert balance[f"max_interface_imbalance_{suffix}"] < tolerance*reference
        source = next(field for field in result["fields"] if field["name"] == "temperature")
        assert balance["temperature"] == {key: source[key] for key in ("name", "hash", "mesh")}
        sides = {(row["domain"], row["boundary"]): row for row in balance["boundaries"]}
        for domain, edge, radius, sign in ((first, hot, start, -1.), (first, shared, join, 1.),
                                            (second, shared, join, -1.), (second, cold, end, 1.)):
            side = sides[domain, edge]
            assert side["area_m2" if radial else "length_m"] == pytest.approx(arc*radius if radial else height)
            assert side[f"outward_{suffix}"] == pytest.approx(sign*reference, rel=tolerance)


def test_step_domains_keep_a_shared_thermal_interface(tmp_path):
    import numpy as np

    from experiments.p3b1.test_cad import upload
    from studio.core import geometry

    cad = tmp_path / "joined-conductors.step"
    with geometry.session("Conforming STEP fixture") as gmsh:
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        gmsh.model.occ.addBox(0, 0, 0, 12, 10, 10)
        gmsh.model.occ.addBox(12, 0, 0, 18, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(cad))

    with Service.blank(tmp_path / "joined-conductors") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("import", file=upload(a, cad.read_bytes()))
        a.prepare()
        a.interface("ht")
        a.interface("stationary")
        domains = sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0])
        left, right = [row["number"] for row in domains]
        faces = a.shape["entities"]["boundary"]
        shared, = [row for row in faces if sorted(row["up"]) == sorted((left, right))]
        assert shared["measure"] == pytest.approx(1e-4)
        a.assign("material", [left], k="10", rho="2700", Cp="900")
        a.assign("material", [right], k="25", rho="8000", Cp="500")
        ends = []
        for x, temperature in [(0., 324), (.03, 300)]:
            face, = (row["number"] for row in faces if np.allclose(row["bounds"][::3], x, atol=1e-9))
            ends.append(a.assign("ht.temperature", [face], T0=f"{temperature}[K]"))
        a.size("4[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        study = view["study"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["result"]["asset"]["regions"] == sorted((left, right))
        steady = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = steady["result"]
        field = next(row for row in result["fields"] if row["name"] == "temperature")
        source = dict(run=steady["run"], revision=steady["revision"], artifact=result["source"]["artifact"],
                      field=field["name"], mesh=field["mesh"], name=field["name"], derived=False, checksum=field["hash"])
        profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, count=31,
                         start_m=[0., .005, .005], end_m=[.03, .005, .005]))
        expected = np.interp(np.linspace(0, .03, 31), [0, .012, .03], [324, 309, 300])
        np.testing.assert_allclose([point["value"] for point in profile["primary"]["samples"]], expected, atol=1e-7, rtol=0)
        balance = result["conductive_heat_balance"]
        assert balance["temperature"] == {key: field[key] for key in ("name", "hash", "mesh")}
        assert balance["exterior_outward_W"] == pytest.approx(0., abs=1e-8)
        assert balance["max_interface_imbalance_W"] == pytest.approx(0., abs=1e-8)
        shared_sides = [row for row in balance["boundaries"] if row["boundary"] == shared["number"]]
        assert {row["domain"]: row["neighbor"] for row in shared_sides} == {left: right, right: left}
        for side in shared_sides:
            assert side["area_m2"] == pytest.approx(1e-4)
            assert side["outward_W"] == pytest.approx(1.25 if side["domain"] == left else -1.25, abs=1e-8)

        a.edit("change-study", study=study, kind="time")
        for end in ends:
            a.edit("remove-input", node=end)
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", [left], Q0="607500[W/m^3]")
        a.assign("ht.source", [right], Q0="1e6[W/m^3]")
        a.edit("configure-time", study=study, interval="0.5[s]", outputs=4, substeps=2, bdf="2", monitor=False)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["mesh"] == mesh["run"]
        transient = run_job(a, "compute", study=study, mesh=mesh["run"])
        for entry in transient["result"]["series"]:
            temperature = entry["statistics"]["temperature"]["temperature"]
            expected = 300 + .25*entry["source"]["quantity"]["time_s"]
            assert temperature["minimum"] == pytest.approx(expected, abs=1e-7)
            assert temperature["maximum"] == pytest.approx(expected, abs=1e-7)
            assert entry["source"]["mesh_hash"] == result["source"]["mesh_hash"]
        assert a.call("run", run=steady["run"])["result"]["fields"] == result["fields"]


@pytest.mark.parametrize(("dimension", "axis", "length", "conductivity"), [
    ("2D", 1, .05, 5.),
    ("3D", 0, .10, 20.),
])
def test_directional_heat_conductivity(tmp_path, dimension, axis, length, conductivity):
    import numpy as np

    from studio.engineering.fields import solution_archive

    values = dict(kxx="20[W/(m*K)]", kyy="5[W/(m*K)]", rho="1000", Cp="800")
    required_axis = "kyy"
    if dimension == "3D":
        values["kzz"] = "2[W/(m*K)]"
        required_axis = "kzz"
    with Service.blank(tmp_path/"orthotropic") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="100[mm]", h="50[mm]")
        else:
            a.insert("block", w="100[mm]", d="50[mm]", h="20[mm]")
        a.prepare()
        a.interface("ht")
        a.interface("stationary")

        def material(fields, mode, node=None):
            return a.edit("assign", kind="material", build=a.shape["build"], numbers=[1],
                          fields=fields, conductivity_mode=mode, node=node)

        assigned = material({key: value for key, value in values.items() if key != required_axis}, "directional")
        study = a.science()["study"]
        assert any(required_axis in message for message in a.science()["diagnostics"])
        with pytest.raises(Error, match="nonpositive"):
            material(dict(values, kxx="0"), "directional", assigned)
        material(values, "directional", assigned)
        for coordinate, temperature in ((0., 310), (length, 290)):
            targets = [face["number"] for face in a.shape["entities"]["boundary"]
                       if all(abs(face["bounds"][i] - coordinate) < 1e-9 for i in (axis, axis+3))]
            assert len(targets) == 1
            a.assign("ht.temperature", targets, T0=f"{temperature}[K]")
        a.size("10[mm]")
        assert not a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]
        job = run_job(a, "compute", mesh=mesh, study=study)
        result = job["result"]
        assert result["convergence"] == "converged"
        if not planar:
            balance = result["conductive_heat_balance"]
            assert balance["domains"][0]["conductivity_law"] == "tensor"
            assert {side["boundary"]: side["outward_W"] for side in balance["boundaries"]} == pytest.approx(exterior, abs=1e-7)
        address = dict(version=1, project=service.project, run=job["run"], artifact=result["source"]["artifact"])
        with solution_archive(service.artifact(address), result["source"]) as solution:
            native = solution.arrays(0)
            np.testing.assert_allclose(native["temperature"], 310 - 20*solution.topo.nodes[:, axis]/length, atol=1e-7)
            expected = np.zeros(3)
            expected[axis] = 20*conductivity/length
            np.testing.assert_allclose(native["temperature flux"], np.broadcast_to(expected, native["temperature flux"].shape),
                                       atol=1e-5)
        if dimension == "2D":
            a.edit("change-study", study=study, kind="time")
            a.edit("configure-time", study=study, interval="50[s]", outputs=3, substeps=10, bdf="2")
            time_job = run_job(a, "compute", mesh=mesh, study=study)
            times = [50., 100., 150.]
            entries = time_job["result"]["series"]
            assert [row["source"]["quantity"]["time_s"] for row in entries] == times
            for time, row in zip(times, entries, strict=True):
                temperature = next(f for f in row["fields"] if f["name"] == "temperature")
                source = dict(run=time_job["run"], revision=time_job["revision"], artifact=row["source"]["artifact"],
                              field="temperature", name="temperature", mesh=temperature["mesh"],
                              checksum=temperature["hash"], frame=temperature["frame"], derived=False)
                probe = a.call("evaluate-analysis", spec=dict(kind="profile", source=source, start_m=[.05, .025, 0]))
                # Fourier sine series for the deviation from the 310 to 290 K steady profile.
                expected = 300 + sum(
                    2*(-16.85*(1-(-1)**n)-20*(-1)**n)/(n*math.pi) * math.sin(n*math.pi/2) *
                    math.exp(-conductivity*time/(1000*800)*(n*math.pi/length)**2)
                    for n in range(1, 21))
                assert probe["primary"]["samples"][0]["value"] == pytest.approx(expected, abs=.03)


@pytest.mark.parametrize(("dimension", "angles", "flux"), [
    ("2D", {"z_deg": 45}, (2500., 1500., 0.)),
    ("3D", {"y_deg": 30., "z_deg": 45.}, (2050., 1050., -900.*math.sqrt(1.5))),
])
def test_rotated_orthotropic_heat_flux(tmp_path, dimension, angles, flux):
    import numpy as np

    from studio.engineering.fields import solution_archive

    project = tmp_path / "rotated-heat"
    planar = dimension == "2D"
    lengths = (.1, .05, .02)
    values = dict(kxx="20[W/(m*K)]", kyy="5[W/(m*K)]", rho="1000", Cp="800")
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if planar:
            a.insert("rectangle", w="100[mm]", h="50[mm]")
        else:
            a.insert("block", w="100[mm]", d="50[mm]", h="20[mm]")
            values["kzz"] = "2[W/(m*K)]"
        a.prepare()
        a.interface("ht")
        a.interface("stationary")
        assignment = dict(kind="material", build=a.shape["build"], numbers=[1], fields=values, conductivity_mode="directional")
        if planar:
            with pytest.raises(Error, match="unsupported-conductivity-orientation"):
                a.edit("assign", **assignment, conductivity_orientation=dict(x_deg=30., z_deg=45.))
        material = a.edit("assign", **assignment, conductivity_orientation=angles)
        # Older callers can edit the existing material without resetting its axes.
        a.edit("assign", **dict(assignment, fields=dict(values, Cp="801")), node=material)
        exterior = {}
        for axis, extent in enumerate(lengths[:2] if planar else lengths):
            for coordinate, sign in ((0., 1), (extent, -1)):
                target, = [face["number"] for face in a.shape["entities"]["boundary"]
                           if all(abs(face["bounds"][i] - coordinate) < 1e-9 for i in (axis, axis+3))]
                measure = math.prod(length for i, length in enumerate(lengths[:2] if planar else lengths) if i != axis)
                exterior[target] = -sign*flux[axis]*measure
                if axis == 0:
                    a.assign("ht.temperature", [target], T0=f"{300+sign*10}[K]")
                else:
                    a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=[target],
                           variant="general", fields=dict(q0=f"{sign*flux[axis]}[W/m^2]"))
        a.size("12[mm]")
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", mesh=mesh, study=view["study"])
        result = job["result"]
        assert result["convergence"] == "converged"
        balance = result["conductive_heat_balance"]
        assert balance["domains"][0]["conductivity_law"] == "tensor"
        rate = "outward_W_per_m" if planar else "outward_W"
        for row in balance["boundaries"]:
            assert row[rate] == pytest.approx(exterior[row["boundary"]], abs=1e-6)
        address = dict(version=1, project=service.project, run=job["run"], artifact=result["source"]["artifact"])
        with solution_archive(service.artifact(address), result["source"]) as solution:
            native = solution.arrays(0)
            np.testing.assert_allclose(native["temperature"], 310 - 200*solution.topo.nodes[:, 0], atol=2e-7)
            vector = native["temperature flux"]
            np.testing.assert_allclose(vector, np.broadcast_to(flux, vector.shape), atol=2e-5)
    with Service(project) as service:
        a = Author(service)
        orientation = next(row["conductivity_orientation"] for row in a.science()["rows"] if row["node"] == material)
        assert orientation == {"x_deg": 0., "y_deg": 0., "z_deg": 0.} | angles
        a.edit("assign", **assignment, node=material, conductivity_orientation=None)
        assert next(row["conductivity_orientation"] for row in a.science()["rows"] if row["node"] == material) is None


@pytest.mark.parametrize("imported", [False, True], ids=["native", "STEP"])
def test_conjugate_heat_transfer(tmp_path, imported):
    import json
    import numpy as np

    from studio.engineering.fields import solution_archive
    from web.scene import Scene, render_data

    with Service.blank(tmp_path / "conjugate") as service:
        a = Author(service)
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.interface("mp.nitf")
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            path = tmp_path / "conjugate-channel.step"
            with geometry.session("Conjugate channel") as gmsh:
                gmsh.model.occ.addBox(0, 0, -2, 20, 8, 2)
                gmsh.model.occ.addBox(0, 0, 0, 20, 8, 4)
                gmsh.model.occ.synchronize()
                gmsh.write(str(path))
            a.insert("import", file=upload(a, path.read_bytes()))
        else:
            slab = a.insert("block", w="20[mm]", d="8[mm]", h="2[mm]", z="-2[mm]")
            channel = a.insert("block", w="20[mm]", d="8[mm]", h="4[mm]")
            a.insert("union", input=[slab, channel], interior=True)
        a.prepare()
        a.interface("stationary")

        def assign(kind, ids, variant=None, **fields):
            return a.edit("assign", kind=kind, build=a.shape["build"], numbers=ids, variant=variant, fields=fields)

        entities = a.shape["entities"]
        fluid, = [d["number"] for d in entities["domain"] if d["bounds"][5] > .003]
        solid, = [d["number"] for d in entities["domain"] if d["bounds"][2] < -.001]

        def face(region, axis, position):
            result = [f["number"] for f in entities["boundary"] if f["up"] == [region] and
                      all(abs(f["bounds"][i] - position) < 1e-9 for i in (axis, axis+3))]
            assert len(result) == 1
            return result

        inlet, outlet = face(fluid, 0, 0), face(fluid, 0, .02)
        bottom, top = face(solid, 2, -.002), face(fluid, 2, .004)
        assert any("one domain" in issue for issue in a.science()["diagnostics"])
        assign("mp.nitf", [fluid], "conjugate")
        assign("material", [fluid], rho="1000", mu=".01", k=".6", Cp="4200")
        assign("material", [solid], rho="2700", k="1.2", Cp="900")
        start = assign("spf.inlet", inlet, "pressure", p0="0[Pa]")
        assign("spf.outlet", outlet, p0="0[Pa]")
        hot = assign("ht.temperature", bottom, T0="305[K]")
        cold = assign("ht.temperature", top, T0="300[K]")
        a.size("2.3[mm]")
        info = a.science()
        assert not info["diagnostics"]
        assert info["fluid_domains"] == [fluid]
        assert info["study_alternative"] == {"kind": "time"}
        wall = next(r for r in info["rows"] if r["kind"] == "spf.wall")
        shared, = [f["number"] for f in entities["boundary"] if len(f["up"]) == 2]
        assert shared in wall["effective"]
        mesh_job = run_job(a, "generate-mesh", component=info["component"])
        mesh = mesh_job["run"]
        if imported:
            assert mesh_job["intent"]["isolated_import"]

        def solve():
            job = run_job(a, "compute", study=info["study"], mesh=mesh)
            assert job["result"]["convergence"] == "converged"
            assert job["result"]["source"]["mesh_hash"] == mesh_job["result"]["artifact"]
            return job

        job = solve()
        source = job["result"]["source"]
        archive = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(archive), source) as sol:
            z = sol.topo.nodes[:, 2] * sol.scale
            expected = np.where(z <= 0, 304 - 500*z, 304 - 1000*z)
            np.testing.assert_allclose(sol.arrays(0)["temperature"], expected, atol=.001, rtol=0)
            reactions = sol.arrays(0)["temperature loads"]
            assert -reactions[sol._node_mask("boundary", top)].sum() == pytest.approx(.096, rel=.001)
            assert -reactions[sol._node_mask("boundary", bottom)].sum() == pytest.approx(-.096, rel=.001)
        a.edit("assign", node=start, build=a.shape["build"], numbers=inlet,
               kind="spf.inlet", variant="normal", fields={"U0":"3[mm/s]"})
        a.edit("remove-input", node=hot)
        a.edit("remove-input", node=cold)
        temperature_inlet = assign("ht.temperature", inlet, T0="300[K]")
        heat_input = assign("ht.heatflux", bottom, "general", q0="1000[W/m^2]")
        job = solve()
        report = job["result"]
        address = dict(run=job["run"], revision=job["revision"], artifact=report["source"]["artifact"])

        def field(name, component):
            record = next(f for f in report["fields"] if f["name"] == name)
            return dict(address, mesh=record["mesh"], checksum=record["hash"], field=name, name=component, derived=False)

        temperature = field("temperature", "temperature")
        ports = [a.call("evaluate-analysis", spec=dict(kind="integral", source=temperature,
                 level="boundary", entities=ids, revolved=False))["port"] for ids in (inlet, outlet)]
        assert ports[0]["mixed_K"] == pytest.approx(300)
        assert ports[1]["mixed_K"] > 300.05
        assert ports[1]["outward_m3_s"] == pytest.approx(-ports[0]["outward_m3_s"], rel=1e-6)
        carried = 1000*4200*ports[1]["outward_m3_s"]*(ports[1]["mixed_K"] - ports[0]["mixed_K"])
        heat = report["thermal_reaction"]
        assert heat["boundaries"] == inlet
        assert carried + heat["outward_W"] == pytest.approx(.16, abs=.0008)

        velocity = field("velocity", "x")
        line = a.call("evaluate-analysis", spec=dict(kind="profile", source=velocity,
                      start_m=[.01,.004,-.001], end_m=[.01,.004,.003], count=17))["primary"]
        assert line["samples"][0]["value"] is None and line["samples"][-1]["value"] > 0
        evaluation = {k: velocity[k] for k in ("field", "checksum", "name", "derived")}
        for cut in (None, dict(normal=[0,0,1], position=.5)):
            scene = Scene(version=1, op="scene", project=service.project, **address, evaluation=evaluation, cut=cut)
            packet = render_data(service, scene)
            header = 4+int.from_bytes(packet[:4], "little")
            metadata = json.loads(packet[4:header])
            assert metadata["fluidDomain"] == fluid
            xyz = np.frombuffer(packet, "<f8", count=3*metadata["points"], offset=header).reshape(-1, 3)
            assert xyz[:, 2].min() >= -1e-12
            if cut:
                np.testing.assert_allclose(xyz[:, 2], .002, atol=1e-12)

        study = info["study"]
        a.edit("change-study", study=study, kind="time")
        a.edit("configure-time", study=study, interval="0.5[s]", outputs=4, substeps=3, bdf="2")
        a.assign("ht.init", T0="300[K]")
        time_view = a.science()
        assert time_view["study_alternative"] == {"kind": "stationary"}
        assert time_view["fluid_domains"] == [fluid] and not time_view["diagnostics"], time_view["diagnostics"]
        startup = solve()
        rows = startup["result"]["series"]
        assert len(rows) == 4
        port_temperatures = []
        for index, row in enumerate(rows):
            assert row["thermal_reaction"]["boundaries"] == inlet
            assert np.isfinite(row["thermal_reaction"]["outward_W"])
            assert row["statistics"]["velocity"]["x"]["maximum"] > .99*.003
            record = next(f for f in row["fields"] if f["name"] == "temperature")
            address = dict(run=startup["run"], revision=startup["revision"], artifact=row["source"]["artifact"],
                           mesh=record["mesh"], checksum=record["hash"], field="temperature", name="temperature",
                           frame=index, derived=False)
            incoming, outgoing = [a.call("evaluate-analysis", spec=dict(kind="integral", source=address,
                                  level="boundary", entities=ids, revolved=False))["port"]
                                  for ids in (inlet, outlet)]
            assert incoming["mixed_K"] == pytest.approx(300)
            assert outgoing["outward_m3_s"] == pytest.approx(-incoming["outward_m3_s"], rel=1e-6)
            assert outgoing["outward_m3_s"] > 0
            port_temperatures.append(outgoing["mixed_K"])
        assert np.all(np.diff(port_temperatures) > 0) and port_temperatures[-1] > 300.001
        assert rows[-1]["thermal_reaction"]["outward_W"] > rows[0]["thermal_reaction"]["outward_W"] > 0
        verify_reaction_history(a, startup)

        # With no flow and all exteriors insulated, the domains store exactly Q V_s t.
        a.edit("assign", node=start, build=a.shape["build"], numbers=inlet, kind="spf.inlet",
               variant="pressure", fields={"p0": "0[Pa]"})
        for node in (temperature_inlet, heat_input):
            a.edit("remove-input", node=node)
        assign("ht.source", [solid], Q0="1e6[W/m^3]")
        assert not a.science()["diagnostics"]
        closed = solve()
        with pytest.raises(Error, match="heat-reaction-history-unavailable"):
            a.call("evaluate-analysis", spec=dict(kind="thermal-reaction", quantity="power",
                   source=dict(run=closed["run"], revision=closed["revision"], artifact=closed["result"]["source"]["artifact"])))
        row = closed["result"]["series"][0]
        record = next(f for f in row["fields"] if f["name"] == "temperature")
        address = dict(run=closed["run"], revision=closed["revision"], artifact=row["source"]["artifact"],
                       mesh=record["mesh"], checksum=record["hash"], field="temperature", name="temperature",
                       frame=0, derived=False)
        histories = []
        for region in (solid, fluid):
            history = a.call("evaluate-analysis", spec=dict(kind="integral", source=address, level="domain",
                             entities=[region], revolved=False, history_axis="time", reduction="mean"))
            histories.append([item["value"] for item in history["samples"]])
        solid_volume, fluid_volume = .02*.008*.002, .02*.008*.004
        for frame, (solid_mean, fluid_mean) in enumerate(zip(*histories, strict=True)):
            expected = 1e6*solid_volume*.5*(frame+1)
            stored = (2700*900*solid_volume*(solid_mean-300) + 1000*4200*fluid_volume*(fluid_mean-300))
            assert stored == pytest.approx(expected, rel=.005)
            assert solid_mean > fluid_mean > 300
        a.edit("change-study", study=study, kind="stationary")
        a.edit("change-study", study=study, kind="time")
        assert a.science()["time"]["outputs"] == 4
        assert a.science()["fluid_domains"] == [fluid]


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_conjugate_heat_in_sections(tmp_path, dimension):
    import numpy as np

    from studio.engineering.fields import solution_archive

    revolved = dimension == "2Daxi"
    radii = (.004, .006, .010)
    length = .02
    with Service.blank(tmp_path/"section-conjugate-channel") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        solid_shape = a.insert("rectangle", x="4[mm]", w="2[mm]", h="20[mm]")
        fluid_shape = a.insert("rectangle", x="6[mm]", w="4[mm]", h="20[mm]")
        a.insert("union", input=[solid_shape, fluid_shape], interior=True)
        a.prepare()
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.interface("mp.nitf")
        a.interface("stationary")
        entities = a.shape["entities"]
        solid, = [item["number"] for item in entities["domain"] if item["bounds"][0] < .005]
        fluid, = [item["number"] for item in entities["domain"] if item["bounds"][3] > .009]

        def boundary(region, axis, position):
            number, = [item["number"] for item in entities["boundary"] if item["up"] == [region]
                       and np.allclose(item["bounds"][axis::3], position, atol=1e-9)]
            return number

        hot, cold = boundary(solid, 0, radii[0]), boundary(fluid, 0, radii[-1])
        inlet, outlet = boundary(fluid, 1, 0), boundary(fluid, 1, length)
        shared, = [item["number"] for item in entities["boundary"] if len(item["up"]) == 2]
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], numbers=[fluid], variant="conjugate", fields={})
        a.assign("material", [solid], rho="2700", Cp="900", k="1.2")
        a.assign("material", [fluid], rho="1000", Cp="4200", mu=".01", k=".6")
        feed = a.edit("assign", kind="spf.inlet", build=a.shape["build"], numbers=[inlet],
                      variant="pressure", fields={"p0": "0[Pa]"})
        a.assign("spf.outlet", [outlet], p0="0[Pa]")
        thermostat = a.assign("ht.temperature", [hot], T0="305[K]")
        sink = a.assign("ht.temperature", [cold], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        a.size("0.55[mm]")
        view = a.science()
        assert view["fluid_domains"] == [fluid] and not view["diagnostics"], view["diagnostics"]
        wall = next(row for row in view["rows"] if row["kind"] == "spf.wall")
        assert shared in wall["effective"]
        study = view["study"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        steady = run_job(a, "compute", study=study, mesh=mesh)
        result = steady["result"]
        assert result["convergence"] == "converged"
        scope = {field["name"]: field["regions"] for field in result["fields"]}
        assert scope["velocity"] == [fluid] and set(scope["temperature"]) == {solid, fluid}
        assert result["statistics"]["velocity"]["y"]["maximum"] == pytest.approx(0., abs=1e-10)

        def profile(job, name, quantity=None, frame=None):
            output = job["result"] if frame is None else job["result"]["series"][frame]
            record = next(item for item in output["fields"] if item["name"] == name)
            evaluation = dict(run=job["run"], revision=job["revision"], artifact=output["source"]["artifact"],
                              mesh=record["mesh"], checksum=record["hash"], field=name, name=quantity or name,
                              frame=frame, derived=True)
            report = a.call("evaluate-analysis", spec=dict(kind="profile", source=evaluation, count=25,
                            start_m=[.004, .01, 0], end_m=[.01, .01, 0]))
            return record, report["primary"]["samples"]

        join_radius = radii[1]
        radial_coordinate = np.log if revolved else lambda r: r
        start, join, end = radial_coordinate(np.asarray(radii))
        rate_factor = 5/((join-start)/1.2 + (end-join)/.6)
        expected_power = length*rate_factor*(2*np.pi if revolved else 1)
        artifact = dict(version=1, project=service.project, run=steady["run"], artifact=result["source"]["artifact"])
        with solution_archive(service.artifact(artifact), result["source"]) as solution:
            radius = solution.topo.nodes[:, 0]*solution.scale
            position = radial_coordinate(radius)
            resistance = np.where(radius <= join_radius, (position-start)/1.2, (join-start)/1.2+(position-join)/.6)
            expected = 305-rate_factor*resistance
            native = solution.arrays(0)
            np.testing.assert_allclose(native["temperature"], expected, atol=.014, rtol=0)
            scale = 2*np.pi if revolved else 1
            for side, sign in [(hot, -1), (cold, 1)]:
                reaction = -scale*native["temperature loads"][solution._node_mask("boundary", [side])].sum()
                print(dimension, side, reaction, sign*expected_power)
                assert reaction == pytest.approx(sign*expected_power, rel=.004)
        record, gradient = profile(steady, "temperature_gradient", "x")
        assert record["regions"] == [fluid]
        assert gradient[2]["value"] is None
        for point in gradient[12:22]:
            radius = point["xyz_m"][0]
            reference = -rate_factor/.6/(radius if revolved else 1)
            assert point["value"] == pytest.approx(reference, rel=.018)

        a.edit("change-study", study=study, kind="time")
        a.edit("configure-time", study=study, interval=".5[s]", outputs=4, substeps=1, bdf="2")
        assert a.science()["study_alternative"] == {"kind": "stationary"}
        startup = run_job(a, "compute", study=study, mesh=mesh)
        source = {key: startup["result"]["source"][key] for key in ("run", "revision", "artifact")}
        report = a.call("evaluate-analysis", spec=dict(kind="thermal-reaction", source=source, quantity="power"))
        assert report["thermal_reaction"]["unit"] == ("W" if revolved else "W/m")
        values = []
        for index, frame in enumerate(startup["result"]["series"]):
            record = next(field for field in frame["fields"] if field["name"] == "temperature")
            evaluation = dict(source, mesh=record["mesh"], checksum=record["hash"], field="temperature",
                              name="temperature", frame=index, derived=False)
            total = 0.
            for domain, capacity in [(solid, 2700*900), (fluid, 1000*4200)]:
                measurement = a.call("evaluate-analysis", spec=dict(kind="integral", source=evaluation, level="domain",
                                     entities=[domain], revolved=revolved))
                total += (measurement["mean"]-300)*measurement["measure"]*capacity
            values.append(total)
        reactions = [sample["value"] for sample in report["samples"]]
        assert np.all(np.diff(values) > 0)
        for i in (2, 3):
            rate = (1.5*values[i]-2*values[i-1]+.5*values[i-2])/.5
            print(dimension, "startup energy rate", rate, -reactions[i])
            assert rate == pytest.approx(-reactions[i], rel=.005)
        local, local_profile = profile(startup, "local_temperature_rate", frame=3)
        material, material_profile = profile(startup, "material_temperature_rate", frame=3)
        assert set(local["regions"]) == {solid, fluid} and material["regions"] == [fluid]
        assert local_profile[2]["value"] > 0 and material_profile[2]["value"] is None
        for scalar, derivative in zip(local_profile[12:22], material_profile[12:22], strict=True):
            assert derivative["value"] == pytest.approx(scalar["value"], abs=1e-10)

        a.edit("change-study", study=study, kind="stationary")
        a.edit("assign", kind="spf.inlet", node=feed, build=a.shape["build"], numbers=[inlet],
               variant="pressure", fields={"p0": ".2[Pa]"})
        a.edit("remove-input", node=thermostat)
        a.edit("remove-input", node=sink)
        a.assign("ht.temperature", [inlet], T0="300[K]")
        a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=[hot],
               variant="general", fields={"q0": "1000[W/m^2]"})
        flow_job = run_job(a, "compute", study=study, mesh=mesh)
        flowing = flow_job["result"]
        balance = flowing["elmer_balance"]
        assert balance["density_kg_m3"] == 1000
        ports = {side["boundary"]: side for side in balance["boundaries"]}
        assert hot not in ports and shared in ports
        incoming, outgoing = ports[inlet], ports[outlet]
        assert outgoing["outward"] > 0
        assert incoming["outward"] == pytest.approx(-outgoing["outward"], rel=.002)
        assert incoming["mixed_K"] == pytest.approx(300.)
        assert outgoing["mixed_K"] > 300.03
        source_power = 1000*length*(2*np.pi*radii[0] if revolved else 1)
        carried = 1000*4200*outgoing["outward"]*(outgoing["mixed_K"]-incoming["mixed_K"])
        reaction = flowing["thermal_reaction"]["outward_W" if revolved else "outward_W_per_m"]
        print(dimension, "through-flow heat", outgoing["outward"], outgoing["mixed_K"],
              carried, reaction, source_power)
        assert carried + reaction == pytest.approx(source_power, rel=.015)
        record, advective = profile(flow_job, "advective_rate")
        power, heat_density = profile(flow_job, "heat_advection")
        assert power["regions"] == record["regions"] == [fluid]
        assert advective[2]["value"] is None and heat_density[2]["value"] is None
        assert advective[17]["value"] > 0
        for local, heat in zip(advective[12:22], heat_density[12:22], strict=True):
            assert heat["value"] == pytest.approx(4.2e6*local["value"], abs=1e-8)


def verify_reaction_history(a, job):
    import numpy as np

    result = job["result"]
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
    spec = dict(kind="thermal-reaction", source=source, quantity="power")
    power = a.call("evaluate-analysis", spec=spec)
    energy = a.call("evaluate-analysis", spec=dict(spec, quantity="energy"))
    series = result["series"]
    rates = [row["thermal_reaction"]["outward_W"] for row in series]
    times = [row["source"]["quantity"]["time_s"] for row in series]
    expected = np.r_[0., np.cumsum(np.diff(times)*(np.asarray(rates[1:])+rates[:-1])/2)]
    assert power["thermal_reaction"] == dict(label="Outward heat rate", unit="W", boundaries=series[0]["thermal_reaction"]["boundaries"])
    assert [row["coordinate"] for row in power["samples"]] == times
    assert [row["value"] for row in power["samples"]] == rates
    assert energy["thermal_reaction"]["unit"] == "J"
    np.testing.assert_allclose([row["value"] for row in energy["samples"]], expected, rtol=1e-13)
    assert power["time_statistics"]["integral"] == pytest.approx(expected[-1])
    assert [row["source"] for row in energy["samples"]] == [row["source"] for row in series]
    assert all(len(row["heat_reaction"]["checksum"]) == 64 for row in energy["samples"])
    return power, energy


def test_thermoviscous_channel(tmp_path):
    """Pressure-driven slit flow with viscosity linear in the transverse temperature."""
    with Service.blank(tmp_path / "thermoviscous-channel") as service:
        a = Author(service)
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.interface("mp.nitf")
        a.insert("block", w="120[mm]", d="12[mm]", h="6[mm]")
        a.prepare()
        a.interface("stationary")
        a.edit("define", kind="func.interp", name="fluidViscosity", argument="temperature", argument_unit="K",
               output_unit="Pa*s", table=[dict(x="290[K]", y=".005[Pa*s]"), dict(x="330[K]", y=".025[Pa*s]")])
        # Keep the thermal Peclet number low so finite-length port effects
        # do not obscure the transverse conductive reference profile.
        a.assign("material", [1], k="60[W/(m*K)]", Cp="1000[J/(kg*K)]", rho="1000[kg/m^3]", mu="fluidViscosity(T)")
        a.assign("ht.init", T0="300[K]")
        faces = a.shape["entities"]["boundary"]

        def at(axis, x):
            return [face["number"] for face in faces if max(abs(face["bounds"][i]-x) for i in (axis, axis+3)) < 1e-8]

        a.assign("ht.temperature", at(2, 0.), T0="300[K]")
        a.assign("ht.temperature", at(2, .006), T0="320[K]")
        a.edit("assign", kind="spf.inlet", build=a.shape["build"], numbers=at(0, 0.), variant="pressure",
               fields=dict(p0="3[Pa]"))
        a.assign("spf.outlet", at(0, .12), p0="0[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=at(1, 0.)+at(1, .012), variant="slip", fields={})
        a.size("2.5[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        verify_thermoviscous_channel(a, job)


def verify_thermoviscous_channel(a, job):
    import numpy as np
    from studio.engineering.fields import solution_archive

    result = job["result"]
    assert result["convergence"] == "converged"
    law, = result["thermal_laws"]
    assert law["property"] == "mu"
    assert law["interval_K"] == pytest.approx([300., 320.])
    source = result["source"]
    blob = a.s.artifact(dict(version=1, project=a.s.project, run=job["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        x, _, z = (sol.topo.nodes * sol.scale).T
        interior = (.04 < x) & (x < .08)
        u = sol.arrays(0)["velocity"][interior]
        temperature = sol.arrays(0)["temperature"][interior]
        z = z[interior]
        np.testing.assert_allclose(temperature, 300+20*z/.006, atol=.002, rtol=0)
        height, gradient, slope = .006, 25., .01/.006
        expected = gradient/slope*(height*np.log1p(slope*z/.01)/np.log(2)-z)
        error = np.abs(u[:, 0]-expected).max()
        print("Temperature-dependent viscosity peak velocity and max error (m/s)", u[:, 0].max(), error)
        assert error < .00015
        assert np.abs(u[:, 1:]).max() < .00006
        assert z[np.argmax(u[:, 0])] == pytest.approx(height*(1/np.log(2)-1), abs=.0002)

    viscosity = next(field for field in result["fields"] if field["name"] == "dynamic_viscosity")
    assert viscosity["unit"] == "Pa*s"
    stats = result["statistics"]["dynamic_viscosity"]["dynamic_viscosity"]
    assert [stats["minimum"], stats["maximum"]] == pytest.approx([.01, .02])
    address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                   field=viscosity["name"], name=viscosity["name"], checksum=viscosity["hash"],
                   mesh=viscosity["mesh"], derived=True)
    probe = a.call("spatial-samples", **address, start_m=[.06, .006, .003])
    assert probe["samples"][0]["value"] == pytest.approx(.015, abs=1e-6)


def test_convection(tmp_path):
    project = tmp_path/"channel"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", mu="0.01", Cp="1000", k="10")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2,3,4,5], variant="slip")
        with pytest.raises(Error, match="prescribed-heat-velocity"):
            a.assign("ht.fluid", [1], ux=".001", uy="0", uz="0")
        a.assign("ht.temperature", [1], T0="300[K]")
        # T = 300 + 100 x. Source balances advection. Conductive flux
        # enters the outlet and leaves the inlet at equal rates.
        a.assign("ht.source", [1], Q0="1e5[W/m^3]")
        a.edit("assign", kind="ht.heatflux", build=a.shape["build"], numbers=[6],
               variant="general", fields=dict(q0="1000[W/m^2]"))
        a.size("5[mm]")
        a.interface("stationary")
        assert "Nonisothermal" in str(a.science()["diagnostics"])
        a.interface("mp.nitf")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        check_advection(Author(service), job, result, "x", .4, False)
        print(result["convergence"], result["values"], result["statistics"]["velocity"]["x"])
        assert result["convergence"] == "converged"
        for end in ("minimum", "maximum"):
            assert result["statistics"]["velocity"]["x"][end] == pytest.approx(.001, rel=1e-6)
        for key, expected in (("minimum", 300), ("maximum", 304), ("volume_mean", 302)):
            assert result["values"][key] == pytest.approx(expected, abs=1e-6)


def test_buoyancy(tmp_path):
    with Service.blank(tmp_path/"vertical") as service:
        a = Author(service)
        a.interface("ht")
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("mp.nitf")
        a.insert("block", w="10[mm]", d="10[mm]", h="40[mm]")
        a.prepare()
        a.interface("stationary")
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="boussinesq",
               fields={"Tref": "300[K]"})
        assert "alpha" in a.science()["required"]
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="forced", fields={})
        assert "alpha" not in a.science()["required"]
        a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="boussinesq",
               fields={"Tref": "300[K]"})
        gravity = a.assign("spf.gravity", [1], gx="0", gy="0", gz="-9.81[m/s^2]")
        assert "Remove explicit gravity" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=gravity)
        a.assign("material", [1], rho="1000", mu="0.01", Cp="1000", k="10", alpha="1e-4[1/K]")
        faces = a.shape["entities"]["boundary"]
        top, = [i["number"] for i in faces if abs(i["bounds"][2]-.04)<1e-9]
        bottom, = [i["number"] for i in faces if abs(i["bounds"][5])<1e-9]
        a.assign("ht.temperature", [bottom], T0="310[K]")
        a.assign("spf.inlet", [bottom], U0=".001")
        a.assign("spf.outlet", [top], p0="1[Pa]")
        sides = [i["number"] for i in faces if i["number"] not in (bottom, top)]
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=sides, variant="slip")
        a.size("5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        pressure = result["statistics"]["pressure"]["pressure"]
        print(result["convergence"], pressure, result["values"])
        assert result["convergence"] == "converged"
        for end in ("minimum", "maximum"):
            assert result["values"][end] == pytest.approx(310, abs=1e-6)
            assert result["statistics"]["velocity"]["z"][end] == pytest.approx(.001, rel=1e-6)
        assert pressure["maximum"] == pytest.approx(1, abs=1e-6)
        assert pressure["minimum"] == pytest.approx(1 - 1000*1e-4*10*9.80665*.04, abs=1e-6)


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_section_heat(tmp_path, dimension):
    """Uniform plug, T=300+100y, with identical conductive rates at each end."""
    import numpy as np
    from studio.engineering.fields import solution_archive
    project = tmp_path/"heated"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for kind in (["ht", "spf"] if dimension == "2D" else ["spf", "ht"]):
            a.interface(kind)
        a.edit("configure-flow", formulation="stokes")
        a.insert("rectangle", w="5[mm]", h="40[mm]")
        a.prepare()
        build = a.shape["build"]
        a.assign("material", [1], rho="1000", mu=".01", Cp="1000", k="10")
        a.assign("spf.symmetry", [1])
        a.assign("spf.inlet", [2], U0=".001")
        a.assign("spf.outlet", [3], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=build, numbers=[4], variant="slip")
        a.assign("ht.temperature", [2], T0="300[K]")
        a.assign("ht.source", [1], Q0="1e5[W/m^3]")
        a.edit("assign", kind="ht.heatflux", build=build, numbers=[3],
               variant="general", fields=dict(q0="1000[W/m^2]"))
        a.size(".65[mm]")
        a.interface("stationary")
        a.interface("mp.nitf")
        with pytest.raises(Error, match="spatial-buoyancy-required"):
            a.edit("assign", kind="mp.nitf", build=build, variant="boussinesq", fields={"Tref": "300[K]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        ref = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(ref), source) as sol:
            y = sol.topo.nodes[:, 1]*sol.scale
            np.testing.assert_allclose(sol.arrays(0)["temperature"].flatten(), 300+100*y, rtol=0, atol=1e-5)
        ports = {row["boundary"]: row for row in result["elmer_balance"]["boundaries"]}
        gain = ports[3]["mixed_K"] - ports[2]["mixed_K"]
        area = .005 if dimension == "2D" else np.pi*.005**2
        check_advection(Author(service), job, result, "y", 1e5*area*.04, dimension == "2Daxi")
        assert gain == pytest.approx(4., abs=1e-5)
        assert 1e6*ports[3]["outward"]*gain == pytest.approx(1e5*area*.04, rel=5e-6)
        assert ports[4]["mixed_K"] is None

def check_advection(a, job, result, axis, power, revolved):
    expected = (("temperature_gradient", axis, 100.), ("advective_rate", "advective_rate", .1),
                ("heat_advection", "heat_advection", 1.e5))
    for field, quantity, value in expected:
        extrema = result["statistics"][field][quantity]
        print(field, extrema["minimum"], extrema["maximum"])
        for bound in ("minimum", "maximum"):
            assert extrema[bound] == pytest.approx(value, rel=5e-5)
    f = next(f for f in result["fields"] if f["name"] == "heat_advection")
    src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
               field=f["name"], name=f["name"], derived=True, mesh=f["mesh"], checksum=f["hash"])
    spec = dict(kind="integral", level="domain", entities=[], revolved=revolved, source=src)
    report = a.call("evaluate-analysis", spec=spec)
    assert report["integral_unit"] == ("W/m" if axis == "y" and not revolved else "W")
    assert report["integral"] == pytest.approx(power, rel=5e-6)
