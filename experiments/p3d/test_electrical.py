"""Parallel plates on opposite faces with insulating sides."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("kind", ["es", "ec"])
def test_potential(tmp_path, kind):
    path = tmp_path/kind
    with Service.blank(path) as service:
        a = Author(service)
        a.interface(kind)
        with pytest.raises(Error, match="unsupported-combination"):
            a.interface("ec" if kind == "es" else "es")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("3[mm]")
        props = dict(epsr="4") if kind == "es" else dict(sigma="2[S/m]")
        assert a.science()["required"] == list(props)
        a.assign("material", [1], **props)
        a.assign(kind+".ground", [1])
        a.assign(kind+".terminal" if kind == "es" else kind+".pot", [6], V0="1[V]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        field = result["fields"][0]
        names = {f["name"] for f in result["fields"]}
        assert names == ({"terminal_potential", "electric_field", "electric_energy", "electric_displacement"}
                         if kind == "es" else {"potential", "electric_field", "ohmic_loss", "conduction_current"})
        assert field["unit"] == "V" and field["name"] == ("terminal_potential" if kind == "es" else "potential")
        addr = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"])
        render_data(service, Scene(version=1, project=service.project, op="scene", **addr))
        for f in result["fields"][1:]:
            quantity = f["name"]
            signed = bool(f["components"])
            src = dict(**addr, field=quantity, mesh=f["mesh"], checksum=f["hash"],
                       name="x" if signed else quantity, derived=True)
            analysis = a.call("evaluate-analysis", spec=dict(kind="integral", source=src,
                              level="domain", entities=[], revolved=False))
            eps = 8.8541878128e-12*4
            expected = {"electric_field": -25., "electric_displacement": -25.*eps,
                        "conduction_current": -50., "ohmic_loss": 1250., "electric_energy": .5*eps*25**2}
            assert analysis["mean"] == pytest.approx(expected[quantity], rel=1e-5, abs=0)
            if quantity == "electric_energy":
                assert analysis["integral_unit"] == "J"
                assert analysis["integral"] == pytest.approx(.5*result["capacitance_F"], rel=1e-5, abs=0)
            if quantity == "ohmic_loss":
                assert analysis["integral_unit"] == "W"
                assert analysis["integral"] == pytest.approx(.005, rel=1e-5)
        from studio.engineering.fields import solution_archive
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            import pyvista as pv
            voltage = pv.read(sol.frames[0].file).point_data[
                "potential ConstraintMode1" if kind == "es" else "potential"]
            error = abs(voltage-sol.topo.nodes[:,0]*sol.scale/.04).max()
            print(kind, "max voltage error", error, "C", result.get("capacitance_F"), flush=True)
            assert np.isfinite(voltage).all() and error < 1e-6
        if kind == "es":
            assert result["capacitance_F"] == pytest.approx(8.8541878128e-12*4*1e-4/.04, rel=1e-5, abs=0)


@pytest.mark.parametrize("kind", ["es", "ec"])
@pytest.mark.parametrize("mapped", [False, True])
def test_coaxial(tmp_path, kind, mapped):
    from studio.engineering.fields import solution_archive
    import pyvista as pv
    path = tmp_path/kind
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        with pytest.raises(Error, match="unsupported-axisymmetric-interface"):
            a.interface("solid")
        a.interface(kind)
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        if mapped:
            square_grid(a)
        else:
            a.size("0.5[mm]")
        a.assign("material", [1], **(dict(epsr="4") if kind == "es" else dict(sigma="2[S/m]")))
        a.assign(kind+".ground", [1])
        a.assign("es.terminal" if kind == "es" else "ec.pot", [4], V0="1[V]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            v = pv.read(sol.frames[0].file).point_data["potential ConstraintMode1" if kind == "es" else "potential"]
            err = abs(v-np.log(sol.topo.nodes[:,0]*sol.scale/.01)/np.log(2)).max()
            expected = 2*np.pi*8.8541878128e-12*4*.01/np.log(2)
            print(kind, err, result.get("capacitance_F"), expected)
            assert sol.meta["axi"] and err < 1e-5
            field = next(f for f in result["fields"] if f["name"] == (
                "terminal_potential" if kind == "es" else "potential"))
            address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                           field=field["name"], name=field["name"], derived=False, mesh=field["mesh"],
                           checksum=field["hash"])
            spec = dict(kind="integral", source=address, level="domain", entities=[], revolved=True)
            a = Author(service)
            volume = a.call("evaluate-analysis", spec=spec)
            assert volume["measure_unit"] == "m³"
            assert volume["measure"] == pytest.approx(np.pi * (.02**2 - .01**2) * .01)
            assert volume["mean"] == pytest.approx(4/3 - .5/np.log(2), abs=5e-4)
            edge = dict(spec, level="boundary", entities=[4])
            wall = a.call("evaluate-analysis", spec=edge)
            assert wall["measure_unit"] == "m²"
            assert wall["integral"] == pytest.approx(2*np.pi*.02*.01)
            segment = a.call("evaluate-analysis", spec=dict(edge, revolved=False))
            assert segment["measure_unit"] == "m" and segment["integral"] == pytest.approx(.01)
            for ids in ([], [4, 4], [4, 999]):
                with pytest.raises(Error, match="integration-selection"):
                    a.call("evaluate-analysis", spec=dict(edge, entities=ids))
            if kind == "es":
                assert result["capacitance_F_per_rad"] == sol.capacitance_matrix[0, 0]
                assert result["capacitance_F"] == pytest.approx(expected, rel=1e-5, abs=0)


def test_negative_radius(tmp_path):
    with Service.blank(tmp_path/"invalid") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("ec")
        a.insert("rectangle", x="-1[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        assert "Radius cannot be negative" in str(a.science()["diagnostics"])


def square_grid(a):
    a.assign("mesh.mapped")
    a.assign("mesh.distribution", [1, 2, 3, 4], n="20", ratio="1")


@pytest.mark.parametrize("dimension,mapped", [("2D", False), ("2Daxi", False), ("3D", False),
                                              ("2D", True), ("2Daxi", True), ("3D-STEP", False)])
def test_joule_profile(tmp_path, dimension, mapped):
    """For constant sigma and k, T-T0 = sigma V(1-V)/(2k) between 0 and 1 V."""
    from studio.engineering.fields import solution_archive
    imported = dimension == "3D-STEP"
    spatial = imported or dimension == "3D"
    path = tmp_path/"heater"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D" if imported else dimension)
        for kind in (("ec", "ht") if dimension == "2Daxi" else ("ht", "ec")):
            a.interface(kind)
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            step = tmp_path / "heater.step"
            with geometry.session("Joule heater") as gmsh:
                gmsh.model.occ.addBox(10, 0, 0, 10, 10, 10)
                gmsh.model.occ.synchronize()
                gmsh.write(str(step))
            a.insert("import", file=upload(a, step.read_bytes()))
        elif spatial:
            a.insert("block", x="10[mm]", w="10[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("mp.jh")
        a.interface("stationary")
        if mapped:
            square_grid(a)
        else:
            a.size("2.5[mm]" if spatial else "0.5[mm]")
        a.assign("material", [1], k="1[W/(m*K)]", Cp="1000[J/(kg*K)]", rho="1000[kg/m^3]", sigma="80[S/m]")
        edges = a.shape["entities"]["boundary"]
        start, end = [next(edge["number"] for edge in edges if np.allclose(edge["bounds"][::3], x, atol=1e-9))
                      for x in (.01, .02)]
        a.assign("ec.ground", [start])
        a.assign("ec.pot", [end], V0="1[V]")
        a.assign("ht.temperature", [start, end], T0="300[K]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        if imported:
            assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale/.01
            v = np.log(x)/np.log(2) if dimension == "2Daxi" else x-1
            dv = abs(v-sol.arrays(0)["potential"]).max()
            dt = abs(sol.evaluate("T", 0)-300-40*v*(1-v)).max()
            print(dimension, dv, dt)
            assert dv < 1e-5
            assert dt < (1e-3 if dimension == "2Daxi" else 1e-6)


def test_planar_capacitance(tmp_path):
    path = tmp_path/"plates"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("es")
        a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], epsr="4")
        a.assign("es.ground", [1])
        a.assign("es.terminal", [4], V0="1[V]")
        a.size("1[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        print(result["capacitance_F_per_m"])
        assert "capacitance_F" not in result
        assert result["capacitance_F_per_m"] == pytest.approx(8.8541878128e-12, rel=1e-5, abs=0)


def test_isolated_sphere(tmp_path):
    """The monopole Robin condition is exact on a concentric truncation surface."""
    from studio.engineering.fields import solution_archive
    import pyvista as pv
    path = tmp_path/"isolated"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("es")
        outer = a.insert("sphere", r="0.2[m]")
        inner = a.insert("sphere", r="0.1[m]")
        a.insert("difference", input=[outer], tools=[inner])
        a.prepare()
        a.interface("stationary")
        a.size("25[mm]")
        a.assign("material", [1], epsr="1")
        faces = sorted(a.shape["entities"]["boundary"], key=lambda b:b["measure"])
        assert len(faces) == 2
        a.assign("es.terminal", [faces[0]["number"]], V0="1[V]")
        a.assign("es.infinity", [faces[1]["number"]])
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            voltage = pv.read(sol.frames[0].file).point_data["potential ConstraintMode1"]
            radius = np.linalg.norm(sol.topo.nodes*sol.scale, axis=1)
            error = abs(voltage-.1/radius).max()
            print(error, result["capacitance_F"], flush=True)
            assert error < .003
            assert result["capacitance_F"] == pytest.approx(4*np.pi*8.8541878128e-12*.1, rel=.002, abs=0)


@pytest.mark.parametrize("feature", ["es.pot", "es.scd", "es.scharge", "ec.ncd"])
def test_prescribed_source(tmp_path, feature):
    """Linear or quadratic voltage on a grounded slab, including source sign."""
    from studio.engineering.fields import solution_archive
    path = tmp_path/"slab"
    kind = feature.split(".")[0]
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface(kind)
        a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.size("2[mm]")
        a.assign("material", [1], **(dict(epsr="4") if kind == "es" else dict(sigma="2[S/m]")))
        a.assign(kind+".ground", [1])
        fields = {"es.pot": dict(V0="1[V]"), "es.scd": dict(rs="8.8541878128e-10[C/m^2]"),
                  "es.scharge": dict(rv="4.4270939064e-8[C/m^3]"), "ec.ncd": dict(Jn="50[A/m^2]")}
        a.assign(feature, [1 if feature == "es.scharge" else 4], **fields[feature])
        a.assign(kind+".init", V0="375[mV]")
        view = a.science()
        initial, = [r for r in view["rows"] if r["kind"] == kind+".init"]
        assert initial["fields"]["V0"] == "375[mV]"
        natural, = [r for r in view["rows"] if r["kind"] in ("ec.ins", "es.zc")]
        assert natural["effective"] == ([2, 3, 4] if feature == "es.scharge" else [2, 3])
        assert view["defaults"][natural["node"]]["boundary"]
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(path) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        assert "Potential = Real 0.375" in result["deck"].split("Initial Condition 1")[-1].split("End")[0]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, 0]*sol.scale/.04
            expected = x*(2-x) if feature == "es.scharge" else x
            voltage = sol.arrays(0)["potential"]
            print(feature, voltage.min(), voltage.max(), abs(voltage-expected).max(), flush=True)
            assert abs(voltage-expected).max() < 1e-6


def test_revolved_current_density_source(tmp_path):
    from studio.engineering.fields import solution_archive

    with Service.blank(tmp_path/"radial-current") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", x="20[mm]", w="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("ec")
        a.interface("stationary")
        a.size("1.6[mm]")
        a.assign("material", [1], sigma="2[S/m]")
        faces = a.shape["entities"]["boundary"]
        inner, outer = [next(row["number"] for row in faces if all(
            abs(row["bounds"][i]-at) < 1e-9 for i in (0, 3))) for at in (.02, .04)]
        a.assign("ec.ncd", [inner], Jn="50[A/m^2]")
        a.assign("ec.ground", [outer])
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        source = job["result"]["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            radius = sol.topo.nodes[:, 0]*sol.scale
            expected = .5*np.log(.04/radius)
            assert np.max(abs(sol.arrays(0)["potential"]-expected)) < 1e-5


def test_infinity_scope(tmp_path):
    with Service.blank(tmp_path/"section") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("es")
        a.insert("rectangle")
        a.prepare()
        assert "es.infinity" not in [s["kind"] for s in a.science()["assignments"]]
        with pytest.raises(Error, match="unsupported-planar-feature"):
            a.assign("es.infinity", [1])
    with Service.blank(tmp_path/"offset") as service:
        a = Author(service)
        a.interface("es")
        a.insert("sphere", x="0.1[m]", r="0.2[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], epsr="1")
        a.assign("es.scharge", [1], rv="1e-10[C/m^3]")
        a.assign("es.infinity", [1])
        assert "centered at the origin" in str(a.science()["diagnostics"])


@pytest.mark.parametrize("kind", ["es", "ec"])
@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D", "3D-STEP"])
def test_layered_electrical(tmp_path, kind, dimension):
    """Two layers in series. The interface has continuous potential and normal flux."""
    from studio.engineering.fields import solution_archive
    import pyvista as pv

    radial = dimension == "2Daxi"
    imported = dimension == "3D-STEP"
    path = tmp_path/"stack"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D" if imported else dimension)
        a.interface(kind)
        planar = dimension in ("2D", "2Daxi")
        start, join, end = (.01, .02, .04) if radial else (0., .01, .03)
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            step = tmp_path / "stack.step"
            with geometry.session("electrical stack") as gmsh:
                gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
                gmsh.model.occ.addBox(10, 0, 0, 20, 10, 10)
                gmsh.model.occ.synchronize()
                gmsh.write(str(step))
            a.insert("import", file=upload(a, step.read_bytes()))
        else:
            shape = "rectangle" if planar else "block"
            args = dict(h="10[mm]") if planar else dict(h="10[mm]", d="10[mm]")
            pieces = [a.insert(shape, x=f"{x}[m]", w=f"{w}[m]", **args)
                      for x, w in ((start, .01), (join, .02))]
            if planar:
                a.insert("union", input=pieces)
        a.prepare()
        a.interface("stationary")
        a.size("0.8[mm]" if radial else "2[mm]")
        domains = a.shape["entities"]["domain"]
        assert len(domains) == 2
        for region in domains:
            value = "2" if region["bounds"][0] < join-.005 else "4"
            props = dict(epsr=value) if kind == "es" else dict(sigma=value+"[S/m]")
            a.assign("material", [region["number"]], **props)
        edges = a.shape["entities"]["boundary"]
        left, right = [next(e["number"] for e in edges if max(abs(e["bounds"][i]-x) for i in (0, 3)) < 1e-8)
                       for x in (start, end)]
        a.assign(kind+".ground", [right])
        a.assign("es.terminal" if kind == "es" else "ec.pot", [left], V0="1[V]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        if imported:
            assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        source = result["source"]
        balance = result["electrical_balance"]
        current = kind == "ec"
        section = dimension == "2D"
        area = 2*np.pi*.01 if radial else .01 if section else .0001
        drops = [np.log(join/start)/2, np.log(end/join)/4] if radial else [(join-start)/2, (end-join)/4]
        reference = (1 if current else 8.8541878128e-12)*area/sum(drops)
        integral = reference if current else .5*reference
        suffix = "/m" if section else ""
        tolerance = .004 if radial else 1e-6
        assert balance["unit"] == ("A" if current else "C")+suffix
        assert balance["integral_unit"] == ("W" if current else "J")+suffix
        assert balance.get("revolved", False) is radial
        assert balance["exterior_outward"] == pytest.approx(0, abs=reference*tolerance)
        assert balance["integral"] == pytest.approx(integral, rel=tolerance, abs=0)
        low, high = (region["number"] for region in sorted(domains, key=lambda region: region["bounds"][0]))
        domains_by_id = {domain["domain"]: domain for domain in balance["domains"]}
        assert set(domains_by_id) == {low, high}
        for domain, drop in zip((low, high), drops, strict=True):
            actual = domains_by_id[domain]
            assert actual["integral"] == pytest.approx(integral*drop/sum(drops), rel=tolerance, abs=0)
            assert actual["net_outward"] == pytest.approx(0, abs=reference*tolerance)
        sides = {(side["domain"], side["boundary"], side["neighbor"]): side["outward"]
                 for side in balance["boundaries"]}
        shared = next(e["number"] for e in edges if max(abs(e["bounds"][i]-join) for i in (0, 3)) < 1e-8)
        for side, expected in (((low, left, None), -reference), ((high, right, None), reference),
                               ((low, shared, high), reference), ((high, shared, low), -reference)):
            assert sides[side] == pytest.approx(expected, rel=tolerance, abs=0)
        potential = next(f for f in result["fields"] if f["name"] in ("potential", "terminal_potential"))
        assert balance["potential"] == dict(field=potential["name"], checksum=potential["hash"], mesh=source["mesh_hash"])
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            field = "potential ConstraintMode1" if kind == "es" else "potential"
            v = pv.read(sol.frames[0].file).point_data[field]
            x = sol.topo.nodes[:, 0] * sol.scale

            def width(lo, hi):
                return np.log(hi / lo) if radial else hi - lo

            resistance = width(start, join)/2 + width(join, end)/4
            drop = width(start, np.minimum(x, join))/2 + width(join, np.maximum(x, join))/4
            if imported:
                print(kind, "STEP layered potential max error (V)", np.max(np.abs(v-(1-drop/resistance))))
            np.testing.assert_allclose(v, 1-drop/resistance, rtol=0, atol=5e-5 if radial else 1e-6)
            if kind == "es":
                area = 2*np.pi*.01 if radial else .01 if planar else .0001
                key = "capacitance_F_per_m" if dimension == "2D" else "capacitance_F"
                assert result[key] == pytest.approx(8.8541878128e-12 * area / resistance, rel=2e-4, abs=0)
            elif imported:
                # Recover each layer's normal current from its own potential
                # slope and conductivity. A global nodal gradient mixes sides.
                for side, sigma in ((x < join - 1e-8, 2.), (x > join + 1e-8, 4.)):
                    slope = np.polynomial.polynomial.polyfit(x[side], v[side], deg=1)[1]
                    assert -sigma * slope == pytest.approx(1 / resistance, rel=1e-6)
        if not radial:
            check_angular_profile(a, job, planar)


def test_multibody_step_joule(tmp_path):
    """Two resistive inserts with the same thermal/electrical conductivity ratio."""
    from experiments.p3b1.test_cad import upload
    from studio.core import geometry
    from studio.engineering.fields import solution_archive

    step = tmp_path / "resistor.step"
    with geometry.session("Layered resistor") as gmsh:
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.addBox(10, 0, 0, 20, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step))
    with Service.blank(tmp_path / "resistor") as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.interface("ec")
        a.interface("ht")
        a.insert("import", file=upload(a, step.read_bytes()))
        a.prepare()
        a.interface("mp.jh")
        a.interface("stationary")
        a.size("2[mm]")
        domains = sorted(a.shape["entities"]["domain"], key=lambda item: item["bounds"][0])
        materials = []
        for item, therm, sigma, rho in zip(domains, (1, 2), (200, 400), (2000, 1000), strict=True):
            properties = dict(k=f"{therm}[W/(m*K)]", Cp="1000[J/(kg*K)]", rho=f"{rho}[kg/m^3]")
            node = a.assign("material", [item["number"]], sigma=f"{sigma}[S/m]", **properties)
            materials.append((item["number"], node, sigma, properties))
        edges = a.shape["entities"]["boundary"]
        left, right = [next(e["number"] for e in edges if max(abs(e["bounds"][i]-x) for i in (0, 3)) < 1e-8)
                       for x in (0., .03)]
        a.assign("ec.ground", [right])
        a.assign("ec.pot", [left], V0="1[V]")
        clamps = a.assign("ht.temperature", [left, right], T0="300[K]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        balance = result["electrical_balance"]
        assert balance["integral"] == pytest.approx(1., rel=1e-7)
        assert all(row["integral"] == pytest.approx(.5, abs=1e-7) for row in balance["domains"])
        assert result["thermal_reaction"]["outward_W"] == pytest.approx(1., rel=1e-6)
        assert set(result["thermal_reaction"]["boundaries"]) == {left, right}
        source = result["source"]
        with solution_archive(service.artifact(dict(version=1, project=service.project,
                                                   run=job["run"], artifact=source["artifact"])), source) as sol:
            x = sol.topo.nodes[:, 0] * sol.scale
            expected_v = np.where(x < .01, 1 - 50*x, .75 - 25*x)
            potential = sol.arrays(0)["potential"]
            temperature = sol.arrays(0)["temperature"]
            np.testing.assert_allclose(potential, expected_v, rtol=0, atol=1e-7)
            expected_t = 300 + 100*expected_v*(1-expected_v)
            print("Layered STEP stationary Joule heating maximum error (K)", np.max(np.abs(temperature-expected_t)))
            np.testing.assert_allclose(temperature, expected_t, rtol=0, atol=1e-6)

        a.edit("remove-input", node=clamps)
        a.assign("ht.init", T0="300[K]")
        for i, (domain, material, sigma, properties) in enumerate(materials, 1):
            name = f"ceramicSigma{i}"
            a.edit("define", kind="func.interp", name=name, argument="temperature", argument_unit="K",
                   output_unit="S/m", table=[dict(x="290[K]", y=f"{.8*sigma:g}[S/m]"),
                                              dict(x="350[K]", y=f"{2*sigma:g}[S/m]")])
            a.assign("material", [domain], node=material, sigma=f"{name}(T)", **properties)
        a.edit("change-study", study=info["study"], kind="time")
        a.edit("configure-time", study=info["study"], interval="1[s]", outputs=4, substeps=4, bdf="2")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        transient = run_job(a, "compute", study=info["study"], mesh=mesh["run"])["result"]
        assert transient["convergence"] == "converged"
        assert transient["source"]["mesh_hash"] == source["mesh_hash"]
        assert [law["property"] for law in transient["thermal_laws"]] == ["sigma", "sigma"]
        assert len(transient["series"]) == 4
        for entry in transient["series"]:
            time = entry["source"]["quantity"]["time_s"]
            # Equal power per heat capacity in both materials: 4 J/K total,
            # and conductivity feedback multiplies the initial 1 W by 1 + .02 (T-300).
            expected = 300 + np.expm1(.005*time)/.02
            maximum_error = max(abs(value-expected) for value in entry["values"].values())
            print("Layered STEP transient Joule heating maximum error (K)", time, maximum_error)
            assert maximum_error < .0002


def check_angular_profile(a, job, planar):
    """In the first layer the exact potential is 1 - 50 x with x in metres."""
    result = job["result"]
    field = next(f for f in result["fields"] if f["name"] in ("terminal_potential", "potential"))
    source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                  field=field["name"], name=field["name"], derived=False, mesh=field["mesh"], checksum=field["hash"])
    spec = dict(kind="profile", source=source, start_m=[.005, .005, 0. if planar else .005], count=73)
    for plane in (["xy"] if planar else ["xy", "yz", "zx"]):
        arc = dict(plane=plane, radius_m=.004, start_deg=-90, stop_deg=270)
        curve = a.call("evaluate-analysis", spec=dict(spec, arc=arc))["primary"]
        rows = curve["samples"]
        assert rows[0]["xyz_m"] == rows[-1]["xyz_m"]
        assert rows[0]["angle_deg"] == -90 and rows[-1]["angle_deg"] == 270
        theta = np.deg2rad(np.arange(-90, 271, 5))
        factor = {"xy": np.cos(theta), "yz": np.zeros_like(theta), "zx": np.sin(theta)}[plane]
        np.testing.assert_allclose([row["value"] for row in rows], .75 - .2 * factor, atol=4e-6, rtol=0)
        assert curve["line_statistics"]["integral"] == pytest.approx(.75 * .008 * np.pi, rel=2e-6)
    arc = dict(plane="xy", radius_m=.006, start_deg=0, stop_deg=180)
    partial = a.call("evaluate-analysis", spec=dict(spec, arc=arc))["primary"]
    assert partial["samples"][0]["value"] is not None and partial["samples"][36]["value"] is None
    assert "line_statistics" not in partial
    for stop in (0, -30, 361):
        with pytest.raises(Error, match="analysis-arc"):
            a.call("evaluate-analysis", spec=dict(spec, arc=dict(arc, stop_deg=stop)))


@pytest.mark.parametrize("kind", ["es", "ec"])
def test_separate_electrical_domains(tmp_path, kind):
    with Service.blank(tmp_path/"gap") as service:
        a = Author(service)
        a.interface(kind)
        for x in ("0[m]", "11[mm]"):
            a.insert("block", x=x, w="10[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        assert any("Join electrical domains" in error for error in a.science()["diagnostics"])
