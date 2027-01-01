"""Transient forced convection and buoyancy with independent thermal and pressure checks."""
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering import science, thermal
from studio.engineering.service import Service


def heating_reference(t):
    """1D plug flow with 300 K inlet, insulated outlet and 0.1 K/s heating.

    Divide distance by L and put T - 300 = exp(b x/L) v with b = u L/(2D).
    The transformed problem has exponentially weighted forcing and the
    outlet Robin condition v' + b v = 0. Project the source onto the sine
    eigenfunctions and average the solution back in physical coordinates.
    """
    length, speed, diffusion = .04, .001, 1e-5
    b = speed * length / (2 * diffusion)
    hi = np.arange(1, 513)*np.pi
    lo = hi - np.pi/2
    for _ in range(50):
        k = (lo + hi)/2
        side = k/np.tan(k) > -b
        lo, hi = np.where(side, k, lo), np.where(side, hi, k)
    norm = .5 - np.sin(2*k)/(4*k)
    decay = diffusion*(k**2+b**2)/length**2
    source = .1*k/((k**2+b**2)*norm)
    mean = (k + 2*b*np.exp(b)*np.sin(k))/(k**2+b**2)
    rise = -source*np.expm1(-decay*t)/decay
    outlet_rise = np.exp(b)*np.sum(rise*np.sin(k))
    return 300 + mean@rise, outlet_rise, mean@(source*np.exp(-decay*t))


def test_derivative():
    def sample(times):
        return SimpleNamespace(frames=[SimpleNamespace(value=t) for t in times],
                               topo=SimpleNamespace(nodes=[0]),
                               arrays=lambda i: {"temperature": np.array([300+3*times[i]+times[i]**2])})

    times = [.2, .4, .7, 1.5]
    for i, t in enumerate(times):
        assert thermal.local_rate(sample(times), i)[0] == pytest.approx(3+2*t)
    for i in range(2):
        assert thermal.local_rate(sample([1, 2]), i)[0] == 6
    assert thermal.local_rate(sample([1]), 0) is None
    assert thermal.local_rate(sample([1, 1, 2]), 0) is None
    for dimension in ("2D", "2Daxi", "3D"):
        assert "time" in science.study_options(["spf", "ht"], dimension)


@pytest.mark.parametrize(("buoyant", "dimension"), [
    (False, "3D"), (True, "3D"), (False, "2D"), (True, "2D"), (False, "2Daxi"), (True, "2Daxi"),
])
def test_startup(tmp_path, buoyant, dimension):
    path = tmp_path/"channel"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("spf")
        if buoyant:
            a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.interface("mp.nitf")
        if dimension == "3D":
            a.insert("block", w="10[mm]" if buoyant else "40[mm]", d="10[mm]", h="40[mm]" if buoyant else "10[mm]")
        elif dimension == "2Daxi":
            a.insert("rectangle", x="5[mm]", w="10[mm]", h="40[mm]")
        elif buoyant:
            a.insert("rectangle", w="10[mm]", h="40[mm]")
        else:
            a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("time")
        if buoyant:
            a.edit("assign", kind="mp.nitf", build=a.shape["build"], variant="boussinesq", fields={"Tref": "300[K]"})
        a.assign("material", [1], rho="1000", mu="0.01", Cp="1000", k="10",
                 **({"alpha": "1e-4[1/K]"} if buoyant else {}))
        faces = a.shape["entities"]["boundary"]
        axis = 2 if buoyant and dimension == "3D" else 1 if buoyant or dimension == "2Daxi" else 0
        inlet, = [i["number"] for i in faces if abs(i["bounds"][axis+3]) < 1e-9]
        outlet, = [i["number"] for i in faces if abs(i["bounds"][axis]-.04) < 1e-9]
        sides = [i["number"] for i in faces if i["number"] not in (inlet, outlet)]
        velocity = {"u"+"xyz"[i]: ".001" if i == axis else "0" for i in range(3 if dimension == "3D" else 2)}
        a.assign("spf.init", **velocity, p0="1")
        a.assign("spf.inlet", [inlet], U0=".001")
        a.assign("spf.outlet", [outlet], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=sides, variant="slip")
        a.assign("ht.init", T0="300[K]")
        if not buoyant:
            a.assign("ht.temperature", [inlet], T0="300[K]")
        a.assign("ht.source", [1], Q0="1e5[W/m^3]")
        a.size("5[mm]" if dimension == "3D" else "2[mm]")
        a.edit("configure-time", study=a.science()["study"], interval="5[s]", outputs=6, substeps=5, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        if dimension != "3D":
            from studio.engineering import jobs
            from studio.engineering.contracts import decode

            with service.tx() as db:
                sealed = decode(jobs.get(db, job["run"])["result"])
            assert all("elmer_balance" in frame for frame in sealed["series"])
    with Service(path) as service:
        a = Author(service)
        verify_startup(a, a.call("run", run=job["run"]), buoyant, dimension)


def verify_startup(a, job, buoyant, dimension="3D"):
    rows = job["result"]["series"]
    assert len(rows) == 6
    for index, row in enumerate(rows):
        t = (index+1)*5
        assert row["source"]["quantity"]["time_s"] == t
        stats = row["statistics"]
        velocity = stats["velocity"]["z" if buoyant and dimension == "3D" else "y" if buoyant or dimension == "2Daxi" else "x"]
        for key in ("minimum", "maximum"):
            assert velocity[key] == pytest.approx(.001, abs=1e-9)
        if buoyant:
            pressure = stats["pressure"]["pressure"]
            assert pressure["minimum"] == pytest.approx(1-1000*1e-4*.1*t*9.80665*.04)
            assert pressure["maximum"] == pytest.approx(1)
            for key in ("minimum", "maximum"):
                assert row["values"][key] == pytest.approx(300+.1*t, abs=1e-7)
                for field in thermal.TEMPORAL:
                    assert stats[field][field][key] == pytest.approx(.1, abs=1e-7)
            continue
        mean, outlet_rise, derivative = heating_reference(t)
        assert row["values"]["volume_mean"] == pytest.approx(mean, abs=.003)
        if dimension != "3D":
            verify_section_ports(row, dimension == "2Daxi", outlet_rise)
        if index not in (0, 2, 5):
            continue
        rates = {}
        for name in (*thermal.TEMPORAL, "advective_rate"):
            f = next(f for f in row["fields"] if f["name"] == name)
            src = dict(run=job["run"], revision=job["revision"], artifact=row["source"]["artifact"],
                       name=name, field=name, checksum=f["hash"], mesh=f["mesh"], frame=index, derived=True)
            rates[name] = a.call("evaluate-analysis", spec=dict(kind="integral", source=src, level="domain",
                                                               entities=[], revolved=dimension == "2Daxi"))["mean"]
        assert rates["local_temperature_rate"] == pytest.approx(derivative, abs=.001)
        assert rates["advective_rate"] == pytest.approx(outlet_rise/40, abs=.0001)
        assert rates["material_temperature_rate"] == pytest.approx(rates["local_temperature_rate"] + rates["advective_rate"])
    if dimension != "3D":
        verify_section_port_history(a, job)
    if dimension == "2Daxi":
        verify_meridional_overlay(a, job)


def test_revolved_buoyancy_drives_open_annulus(tmp_path):
    inner, outer, length = .006, .010, .06
    with Service.blank(tmp_path/"thermosiphon-annulus") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", x="6[mm]", w="4[mm]", h="60[mm]")
        a.prepare()
        a.interface("spf")
        a.edit("configure-flow", formulation="stokes")
        a.interface("ht")
        a.interface("mp.nitf")
        a.interface("stationary")
        a.edit("assign", kind="mp.nitf", variant="boussinesq", fields={"Tref": "300[K]"}, build=a.shape["build"])
        a.assign("material", [1], rho="1000", mu=".01", Cp="1000", k="10", alpha="1e-4[1/K]")
        bottom, top = [next(side["number"] for side in a.shape["entities"]["boundary"]
                            if np.allclose(side["bounds"][1::3], axial, atol=1e-9)) for axial in (0, length)]
        a.edit("assign", kind="spf.inlet", variant="pressure", numbers=[bottom],
               fields={"p0": "0[Pa]"}, build=a.shape["build"])
        a.assign("spf.outlet", [top], p0="0[Pa]")
        thermostat = a.assign("ht.temperature", [bottom, top], T0="305[K]")
        a.size(".5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        discharges = []
        for temperature in (305, 295):
            if temperature == 295:
                a.assign("ht.temperature", [bottom, top], node=thermostat, T0="295[K]")
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["values"]["volume_mean"] == pytest.approx(temperature)
            force = 1000*1e-4*9.80665*(temperature-300)
            flux = np.pi*force/(8*.01)*(outer**4-inner**4-(outer**2-inner**2)**2/np.log(outer/inner))
            ports = {row["boundary"]: row for row in result["elmer_balance"]["boundaries"]}
            discharges.append(ports[top]["outward"])
            assert ports[top]["outward"] == pytest.approx(-ports[bottom]["outward"], rel=1e-5)
            record = next(f for f in result["fields"] if f["name"] == "velocity")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          name="y", field="velocity", checksum=record["hash"], mesh=record["mesh"], derived=False)
            profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                             start_m=[.00625, .03, 0], end_m=[.00975, .03, 0], count=19))["primary"]["samples"]
            radius = np.array([point["xyz_m"][0] for point in profile])
            axial = np.array([point["value"] for point in profile])
            expected = force/(4*.01)*(outer**2-radius**2 - (outer**2-inner**2)*np.log(outer/radius)/np.log(outer/inner))
            print(f"{temperature} K, upper port {ports[top]['outward']:.8g} m³/s, reference {flux:.8g} m³/s")
            assert ports[top]["outward"] == pytest.approx(flux, rel=.035)
            np.testing.assert_allclose(axial, expected, atol=1.4e-5, rtol=.02)
        assert discharges[0] == pytest.approx(-discharges[1], rel=1e-6)


def test_closed_planar_buoyant_cavity(tmp_path):
    from studio.engineering.fields import solution_archive
    from tools.tutorial_models import author

    # De Vahl Davis, Table V, Ra = 1000 and Pr = 0.71.
    length, density, viscosity, capacity = .020, 1., 1.5e-5, 1000.
    conductivity = viscosity*capacity/.71
    diffusivity = conductivity/(density*capacity)
    expansion = 1/300
    delta = 1000*(viscosity/density)*diffusivity/(9.80665*expansion*length**3)
    with Service.blank(tmp_path/"heated-square-cavity") as service:
        author(service, "buoyant-cavity")
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        walls = {row["label"]: row["selection"]["entities"][0]
                 for row in view["rows"] if row["kind"] == "ht.temperature"}
        hot, cold = walls["Hot wall"], walls["Cold wall"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        assert result["convergence"] == "converged"
        balance = result["elmer_balance"]
        assert all(abs(row["outward"]) < 1e-12 for row in balance["boundaries"])
        assert balance["pressure_reference_m"] == [0., 0., 0.]
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as solution:
            gauge = np.argmin(np.linalg.norm(solution.topo.nodes, axis=1))
            assert solution.arrays(0)["pressure"][gauge] == pytest.approx(0, abs=1e-9)
        wall = {row["boundary"]: row for row in result["conductive_heat_balance"]["boundaries"]}
        nusselt = -wall[hot]["outward_W_per_m"]/(conductivity*delta)
        assert wall[cold]["outward_W_per_m"]/(conductivity*delta) == pytest.approx(1.118, abs=.022)
        assert nusselt == pytest.approx(1.118, abs=.022)
        velocity = next(f for f in result["fields"] if f["name"] == "velocity")
        for axis, start, end, reference in [
            ("x", [.01, 0, 0], [.01, .02, 0], 3.649),
            ("y", [0, .01, 0], [.02, .01, 0], 3.697),
        ]:
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], field="velocity",
                         name=axis, checksum=velocity["hash"], mesh=velocity["mesh"], derived=False)
            profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=query,
                             start_m=start, end_m=end, count=81))["primary"]["samples"]
            peak = max(point["value"] for point in profile)*length/diffusivity
            print(f"Cavity Nu {nusselt:.6f}, dimensionless {axis} peak {peak:.6f}")
            assert peak == pytest.approx(reference, rel=.035)


@pytest.mark.parametrize("dimension", ["2Daxi", "3D"])
def test_closed_cavity_pressure_references(tmp_path, dimension):
    from studio.engineering.fields import solution_archive

    length, depth, radius = .02, .003, .5
    revolved = dimension == "2Daxi"
    start = radius if revolved else 0.
    density, viscosity, capacity, expansion = 1., 1.5e-5, 1000., 1/300
    conductivity = viscosity*capacity/.71
    diffusivity = conductivity/(density*capacity)
    difference = 1000*(viscosity/density)*diffusivity/(9.80665*expansion*length**3)
    with Service.blank(tmp_path/"buoyant-enclosure") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if revolved:
            a.insert("rectangle", x="500[mm]", w="20[mm]", h="20[mm]")
        else:
            a.insert("block", w="20[mm]", d="3[mm]", h="20[mm]")
        a.prepare()
        for interface in ("spf", "ht", "mp.nitf", "stationary"):
            a.interface(interface)
        a.edit("assign", kind="mp.nitf", variant="boussinesq", fields={"Tref": "300[K]"}, build=a.shape["build"])
        a.assign("material", [1], rho=str(density), mu=str(viscosity), Cp=str(capacity), k=str(conductivity), alpha=str(expansion))
        sides = a.shape["entities"]["boundary"]
        hot, cold = [next(row["number"] for row in sides if np.allclose(row["bounds"][::3], x, atol=1e-9))
                     for x in (start, start+length)]
        a.assign("ht.temperature", [hot], T0=f"{300+difference/2:.16g}[K]")
        a.assign("ht.temperature", [cold], T0=f"{300-difference/2:.16g}[K]")
        a.assign("ht.init", T0="300[K]")
        if not revolved:
            symmetry = [row["number"] for row in sides if np.ptp(row["bounds"][1::3]) < 1e-9]
            assert len(symmetry) == 2
            a.assign("spf.symmetry", symmetry)
        a.size(".55[mm]" if revolved else "1.5[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        result = job["result"]
        assert result["convergence"] == "converged"
        position = result["pressure_reference_m"]
        assert position == pytest.approx([start, 0., 0.], abs=1e-10)
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as solution:
            gauge = np.argmin(np.linalg.norm(solution.topo.nodes*solution.scale-position, axis=1))
            assert solution.arrays(0)["pressure"][gauge] == pytest.approx(0, abs=1e-9)
        wall = {row["boundary"]: row["outward_W"] for row in result["conductive_heat_balance"]["boundaries"]}
        conduction_only = conductivity*difference*(2*np.pi*length/np.log1p(length/radius) if revolved else depth)
        assert -wall[hot]/conduction_only == pytest.approx(1.118, abs=.03)
        assert wall[cold]/conduction_only == pytest.approx(1.118, abs=.03)
        field = next(record for record in result["fields"] if record["name"] == "velocity")
        evaluation = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], mesh=field["mesh"],
                          checksum=field["hash"], field="velocity", name="y" if revolved else "z", derived=False)
        y, z = (length/2, 0.) if revolved else (depth/2, length/2)
        profile = a.call("evaluate-analysis", spec=dict(kind="profile", source=evaluation, count=81,
                         start_m=[start, y, z], end_m=[start+length, y, z]))["primary"]["samples"]
        rates = np.array([point["value"] for point in profile])*length/diffusivity
        assert max(rates) == pytest.approx(3.697, rel=.06)
        assert min(rates) == pytest.approx(-3.697, rel=.06)
        print(f"{dimension} gauge at {position}, hot/cold Nusselt {-wall[hot]/conduction_only:.6f} "
              f"and {wall[cold]/conduction_only:.6f}, vertical peaks {min(rates):.6f}, {max(rates):.6f}")


def verify_section_ports(frame, revolved, outlet_rise):
    report = frame["elmer_balance"]
    assert report["unit"] == ("m^3/s" if revolved else "m^2/s")
    assert report["heat_capacity_J_kg_K"] == 1000
    cross_section = np.pi*(.015**2-.005**2) if revolved else .01
    discharge = .001*cross_section
    assert abs(report["net_outward"]) < 1e-10*discharge
    inlet = min(report["boundaries"], key=lambda side: side["outward"])
    outlet = max(report["boundaries"], key=lambda side: side["outward"])
    assert inlet["outward"] == pytest.approx(-discharge, rel=1e-9)
    assert outlet["outward"] == pytest.approx(discharge, rel=1e-9)
    assert inlet["mixed_K"] == pytest.approx(300.)
    assert outlet["mixed_K"] == pytest.approx(300.+outlet_rise, abs=.003)
    assert outlet["temperature_flow"] - 300*discharge == pytest.approx(discharge*outlet_rise, abs=.003*discharge)
    assert report["inputs"]["mesh_sha256"] == frame["source"]["mesh_hash"]
    for field in ("pressure", "temperature", "velocity"):
        original = next(item for item in frame["fields"] if item["name"] == field)
        assert report["inputs"][f"{field}_sha256"] == original["hash"]


def verify_section_port_history(a, job):
    result = job["result"]
    frames = result["series"]
    outlet = max(frames[0]["elmer_balance"]["boundaries"], key=lambda side: side["outward"])
    source = {key: result["source"][key] for key in ("run", "revision", "artifact")}
    spec = dict(kind="section-port", source=source, boundary=outlet["boundary"])
    for quantity, key in (("temperature", "mixed_K"), ("pressure", "pressure_Pa"), ("flow", "outward")):
        report = a.call("evaluate-analysis", spec={**spec, "quantity": quantity})
        for sample, frame in zip(report["samples"], frames, strict=True):
            balance = frame["elmer_balance"]
            side, = [side for side in balance["boundaries"] if side["boundary"] == outlet["boundary"]]
            assert sample["value"] == side[key] and sample["section_inputs"] == balance["inputs"]
        if quantity == "flow":
            assert report["time_statistics"]["integral"] == pytest.approx(25*outlet["outward"])

    heat = a.call("evaluate-analysis", spec={**spec, "quantity": "heat", "reference_temperature_K": 299})
    assert heat["section_port"]["reference_temperature_K"] == 299
    revolved = frames[0]["elmer_balance"]["revolved"]
    assert heat["section_port"]["unit"] == ("W" if revolved else "W/m")
    for sample, frame in zip(heat["samples"], frames, strict=True):
        balance = frame["elmer_balance"]
        side, = [side for side in balance["boundaries"] if side["boundary"] == outlet["boundary"]]
        assert sample["value"] == pytest.approx(1e6*side["outward"]*(side["mixed_K"]-299))
        assert sample["section_inputs"] == balance["inputs"]
        assert sample["section_properties"] == {"density_kg_m3": 1000, "heat_capacity_J_kg_K": 1000}
    values = np.array([sample["value"] for sample in heat["samples"]])
    times = [sample["coordinate"] for sample in heat["samples"]]
    total = sum((values[:-1]+values[1:])*np.diff(times)/2)
    assert heat["time_statistics"]["integral"] == pytest.approx(total)


def verify_meridional_overlay(a, job):
    series = job["result"]["series"]
    field = "material_temperature_rate"
    record = next(item for item in series[0]["fields"] if item["name"] == field)
    source = dict(run=job["run"], revision=job["revision"], artifact=series[0]["source"]["artifact"],
                  frame=0, mesh=record["mesh"], field=field, checksum=record["hash"], name=field, derived=True)
    spec = dict(kind="profile", source=source, start_m=[.01, 0., 0.], end_m=[.01, .045, 0.], count=19)
    report = a.call("evaluate-analysis", spec={**spec, "overlay_frames": [0, 5]})
    assert report["kind"] == "profile-overlay"
    for curve, frame in zip(report["curves"], (0, 5), strict=True):
        assert curve["coordinates"] == "Radius X and axial Y in metres"
        origin = next(item for item in series[frame]["fields"] if item["name"] == field)
        single = a.call("evaluate-analysis", spec={**spec, "source": dict(source, frame=frame, checksum=origin["hash"])})
        assert curve == single["primary"]
        assert curve["samples"][-1]["value"] is None
    assert report["curves"][0]["samples"][8]["value"] != report["curves"][1]["samples"][8]["value"]


@pytest.mark.parametrize("first,second", [("spf", "ht"), ("ht", "spf")])
def test_switch_transient_pair(tmp_path, first, second):
    with Service.blank(tmp_path/"switch") as service:
        a = Author(service)
        a.interface(first)
        a.interface("time")
        study = a.science()["study"]
        a.edit("configure-time", study=study, interval="2[s]", outputs=7, substeps=2, bdf="2")
        assert second in [entry["kind"] for entry in a.science()["interfaces"]]
        a.interface(second)
        a.interface("mp.nitf")
        node = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics."+second)
        a.edit("remove-input", node=node)
        view = a.science()
        assert view["study"] == study
        assert view["time"]["outputs"] == 7 and view["time"]["seconds"] == 2
        assert second in [entry["kind"] for entry in view["interfaces"]]
