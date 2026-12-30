"""Extruded strip using the legacy 1D kinetic controls and reaction-load tolerances."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from tests.test_electrochemistry import KINETICS, exact_current


@pytest.mark.parametrize("kin", [*KINETICS, "tafel_c"])
def test_strip(tmp_path, kin):
    with Service.blank(tmp_path/"electrolyte") as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6], phil0="0")
        voltage = -.1 if kin == "tafel_c" else .1
        fields = dict(phis=f"{voltage}[V]", Eeq="0")
        if kin != "primary":
            fields["i0"] = "50[A/m^2]"
            if kin.startswith("tafel"):
                fields["Aa" if kin == "tafel_a" else "Ac"] = "0.118[V]"
            else:
                fields.update(aa=".5", ac=".5", T="298.15[K]")
            if kin == "lim":
                fields["ilim"] = "100[A/m^2]"
        a.edit("assign", kind="cd.es", variant=kin, build=a.shape["build"], numbers=[1], fields=fields)
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        law = "tafel_a" if kin == "tafel_c" else kin
        expected = 1e4 if kin == "primary" else exact_current(KINETICS[law], .1, .0002, 20)
        if voltage < 0:
            expected *= -1
        measured = result["electrodes"][0]["current_A"]/1e-8
        print(kin, expected, measured, result["convergence"], flush=True)
        assert measured == pytest.approx(expected, rel=1e-9)
        assert result["convergence"] == "converged"
        assert result["statistics"]["phil"]["phil"]["maximum" if voltage > 0 else "minimum"] == pytest.approx(expected*.0002/20, rel=1e-8)


@pytest.mark.parametrize("density", [400., -250.])
@pytest.mark.parametrize("average", [False, True])
def test_current(tmp_path, density, average):
    import math
    from tests.test_electrochemistry import f
    project = tmp_path/"controlled"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        fields = dict(phis="0[V]", Eeq="0", Iset=f"{density*1e-8}[A]", aa=".5", ac=".5",
                      T="298.15[K]", i0="50[A/m^2]")
        target = dict(fields)
        if average:
            target.pop("Iset")
            target["iavg"] = f"{density}[A/m^2]"
        a.edit("assign", kind="cd.es", variant="avg_bv" if average else "current_bv",
               build=a.shape["build"], numbers=[1], fields=target)
        second = a.edit("assign", kind="cd.es", variant="current_bv", build=a.shape["build"], numbers=[6], fields=fields)
        assert "one electrode only" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=second)
        a.assign("cd.pot", [6], phil0="0")
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        run = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["run"]
    with Service(project) as service:
        result = Author(service).call("run", run=run)["result"]
        electrode, = result["electrodes"]
        expected = 2/f*math.asinh(density/100) + density*.0002/20
        print(expected, electrode, flush=True)
        assert result["convergence"] == "converged"
        if average:
            assert electrode["target_A_m2"] == density
            assert electrode["average_A_m2"] == pytest.approx(density, rel=1e-6)
        else:
            assert electrode["target_A"] == density*1e-8
        assert electrode["current_A"] == pytest.approx(density*1e-8, rel=1e-6)
        assert electrode["solved_V"] == pytest.approx(expected, abs=1e-6)


def test_current_source(tmp_path):
    with Service.blank(tmp_path/"source") as service:
        a = Author(service)
        a.interface("cd")
        a.insert("block", w="200[um]", d="100[um]", h="100[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [6], phil0="0")
        a.assign("cd.ncd", [1], **{"in": "100[A/m^2]"})
        a.assign("cd.source", [1], Ql="1e5[A/m^3]")
        a.assign("cd.sym", [2])
        a.assign("cd.init", phil0="-1[mV]")
        a.size("50[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        field = result["statistics"]["phil"]["phil"]
        print(field)
        assert result["convergence"] == "converged"
        length = .0002
        assert field["minimum"] == pytest.approx(0, abs=1e-10)
        assert field["maximum"] == pytest.approx((100*length + 1e5*length**2/2)/20, rel=1e-8)


@pytest.mark.parametrize("kin", ["primary", "linear", "bv"])
def test_film(tmp_path, kin):
    """Original extended strip. Surface film adds series resistance to L/sigma."""
    from studio.engineering.contracts import Error
    path = tmp_path/"film"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.insert("rectangle", w="100[um]", h="200[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [3], phil0="0")
        fields = dict(phis=".25[V]", Eeq="0")
        if kin != "primary":
            fields.update(i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]")
        for value in ("0", "-1[ohm*m^2]", "1[ohm]"):
            with pytest.raises(Error):
                a.edit("assign", kind="cd.es", variant="film_"+kin, numbers=[2],
                       build=a.shape["build"], fields=dict(fields, Rfilm=value))
        a.edit("assign", kind="cd.es", variant="film_"+kin, numbers=[2],
               build=a.shape["build"], fields=dict(fields, Rfilm="2e-5[ohm*m^2]"))
        a.size("20[um]")
    with Service(path) as service:
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        expected = exact_current(KINETICS[kin], .25, .0002+20*2e-5, 20)
        measured = result["electrodes"][0]["current_A_per_m"]/1e-4
        print(kin, expected, measured, flush=True)
        assert measured == pytest.approx(expected, rel=1e-7)
        entry = result["electrodes"][0]
        assert entry["dphi_film_V"] == pytest.approx([expected*2e-5]*2, rel=1e-6)
        assert entry["eta_eff_V"] == pytest.approx([.25-expected*3e-5]*2, rel=1e-6, abs=1e-10)


def test_competing(tmp_path):
    from studio.engineering.contracts import Error
    from studio.core.physics import F_CONST
    path = tmp_path/"competing"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.insert("rectangle", w="100[um]", h="200[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [3], phil0="0")
        a.edit("assign", kind="cd.es", variant="bv", numbers=[2], build=a.shape["build"],
               fields=dict(phis=".2[V]", Eeq="0", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]"))
        def row(kind):
            return next(r for r in a.science()["rows"] if r["kind"] == kind)
        parent = row("cd.es")["node"]
        side = dict(kind="cd.er", variant="tafel_a", build=a.shape["build"],
                    fields=dict(Eeq=".04[V]", i0="20[A/m^2]", Aa=".1[V]"))
        with pytest.raises(Error, match="kinetic-electrode-required"):
            a.edit("assign", electrode=row("cd.pot")["node"], **side)
        a.edit("assign", electrode=parent, **side)
        with pytest.raises(Error, match="remove-competing-reactions"):
            a.edit("assign", node=parent, kind="cd.es", variant="primary", numbers=[2],
                   build=a.shape["build"], fields=dict(phis=".2[V]", Eeq="0"))
        a.size("20[um]")
    with Service(path) as service:
        a = Author(service)
        assert row("cd.er")["electrode"] == parent
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        def side_current(eta):
            return 20*10**((eta-.04)/.1)
        total = exact_current(lambda eta: KINETICS["bv"](eta)+side_current(eta), .2, .0002, 20)
        eta = .2-total*1e-5
        main = KINETICS["bv"](eta)
        entry = result["electrodes"][0]
        print(total, entry)
        assert entry["current_A_per_m"] == pytest.approx(total*1e-4, rel=1e-8)
        assert entry["main_A_m2"] == pytest.approx([main]*2, rel=1e-7)
        assert entry["reactions"][0]["current_A_m2"] == pytest.approx([side_current(eta)]*2, rel=1e-7)
        assert entry["efficiency"] == pytest.approx([main/total]*2, rel=1e-7)
        assert entry["dissolution_m_s"] == pytest.approx([.055845*main/(2*F_CONST*7870)]*2, rel=1e-7, abs=0)


@pytest.mark.parametrize("law", ["pol(eta)", "100[A/m^2]*sinh(eta/0.05[V])"])
def test_polarization(tmp_path, law):
    import math
    import numpy as np
    from studio.engineering.contracts import Error
    pts = [(0., 0.), (.05, 40.), (.1, 150.), (.2, 600.), (.3, 2000.)]
    path = tmp_path/"polarization"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("cd")
        a.insert("rectangle", w="100[um]", h="200[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        a.assign("cd.pot", [3], phil0="0")
        if law == "pol(eta)":
            a.edit("define", kind="func.interp", name="pol", argument_unit="V", output_unit="A/m^2",
                   table=[dict(x=f"{x}[V]", y=f"{y}[A/m^2]") for x, y in pts])
        def assign(text):
            a.edit("assign", kind="cd.es", variant="expr", numbers=[2], build=a.shape["build"],
                   fields=dict(phis=".3[V]", Eeq="0", iexpr=text))
        for bad in ["1[A/m^2]", "eta", "eta*1[A/m^2]", "bad(eta)"]:
            with pytest.raises(Error):
                assign(bad)
        assign(law)
        a.size("20[um]")
    with Service(path) as service:
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        def density(eta):
            return float(np.interp(eta, *zip(*pts))) if law == "pol(eta)" else 100*math.sinh(eta/.05)
        expected = exact_current(density, .3, .0002, 20)
        measured = result["electrodes"][0]["current_A_per_m"]/1e-4
        print(law, expected, measured)
        assert measured == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize("control", ["primary", "bv", "current_bv", "avg_bv"])
def test_revolved_annulus(tmp_path, control):
    """An annular electrode facing an equipotential electrolyte plane at z=L."""
    import math
    from studio.engineering.contracts import Error
    from tests.test_electrochemistry import f

    inner, outer, length, sigma, voltage = .001, .004, .002, 20., .1
    area = math.pi * (outer**2 - inner**2)
    with Service.blank(tmp_path/"annulus") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("cd")
        a.insert("rectangle", x="1[mm]", w="3[mm]", h="2[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="20[S/m]")
        edges = a.shape["entities"]["boundary"]
        bottom, top = [next(e["number"] for e in edges if max(abs(e["bounds"][i]-y) for i in (1,4)) < 1e-9)
                       for y in (0., length)]
        a.assign("cd.pot", [top], phil0="0")
        with pytest.raises(Error, match="planar-component-required"):
            a.edit("assign", kind="cd.es", variant="moving_avg_bv", build=a.shape["build"], numbers=[bottom], fields={})
        props = dict(phis="0.1[V]", Eeq="0")
        if control != "primary":
            props.update(aa=".5", ac=".5", T="298.15[K]", i0="50[A/m^2]")
        if control == "current_bv":
            props.update(phis="0", Iset=f"{area*400}[A]")
        if control == "avg_bv":
            props.update(phis="0", iavg="-250[A/m^2]")
        a.edit("assign", kind="cd.es", variant=control, build=a.shape["build"], numbers=[bottom], fields=props)
        a.size("0.25[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        assert next(p for p in info["physics"] if p["kind"] == "cd")["studies"] == ["stationary"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert result["electrode_geometry"] == "2Daxi"
        entry, = result["electrodes"]
        density = {"primary": voltage*sigma/length, "bv": exact_current(KINETICS["bv"], voltage, length, sigma),
                   "current_bv": 400., "avg_bv": -250.}[control]
        print(control, density*area, entry, flush=True)
        assert entry["current_A"] == pytest.approx(density*area, rel=1e-6)
        if control in ("current_bv", "avg_bv"):
            assert entry["solved_V"] == pytest.approx(2/f*math.asinh(density/100) + density*length/sigma, abs=1e-6)
        if control == "avg_bv":
            assert entry["average_A_m2"] == pytest.approx(density, rel=1e-6)
        field, = [r for r in result["fields"] if r["name"] == "phil"]
        vector, = [r for r in result["fields"] if r["name"] == "electrolyte_current"]
        assert vector["unit"] == "A/m^2" and vector["mesh"] == field["mesh"]
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      field="phil", name="phil", derived=False, mesh=field["mesh"], checksum=field["hash"])
        spec = dict(kind="integral", source=source, level="boundary", entities=[bottom], revolved=True)
        ring = a.call("evaluate-analysis", spec=spec)
        assert ring["measure"] == pytest.approx(area, rel=1e-7)
        assert ring["mean"] == pytest.approx(density*length/sigma, rel=1e-6)
        spec["source"] = dict(source, field=vector["name"], name="y", checksum=vector["hash"])
        reaction = a.call("evaluate-analysis", spec=spec)
        assert reaction["outward"]["value"] == pytest.approx(-entry["current_A"], rel=1e-4)


def test_revolved_cell_authoring(tmp_path):
    from studio.engineering.contracts import Error
    with Service.blank(tmp_path/"revolved") as service:
        a = Author(service)
        choices = next(group for group in a.science()["guided"] if group["dimension"] == "2Daxi")
        cell, = [option for option in choices["options"] if "cd" in option["interfaces"]]
        assert cell["interfaces"] == ["cd"] and cell["studies"] == ["stationary"]
        with pytest.raises(Error, match="incompatible-guided-model"):
            a.edit("guided-model", dimension="2Daxi", interfaces=["cd"], study="time")
        a.edit("guided-model", dimension="2Daxi", interfaces=["cd"], study="stationary")
        a.insert("rectangle", x="1[mm]", w="3[mm]", h="2[mm]")
        a.prepare()
        a.assign("material", [1], sigma="20[S/m]")
        info = a.science()
        assert any(row["kind"] == "material" and row["label"] == "Custom material" for row in a.snap["nodes"])
        assignments = {item["kind"]: item for item in info["assignments"]}
        assert "cd.ies" not in assignments
        choices = {v["key"]: v for v in assignments["cd.es"]["variants"]}
        assert not any(key.startswith("moving") for key in choices)
        current = next(field for field in choices["current_bv"]["fields"] if field["key"] == "Iset")
        assert current["unit"] == "A" and "depth" not in current["label"]
