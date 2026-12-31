"""Advection and diffusion of one solute in an initially clean 40 mm duct."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from experiments.p3d.test_transient_convection import heating_reference
from studio.engineering import quadrature, science
from studio.engineering.contracts import Error, digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_two_species_transient_molar_balances(tmp_path, dimension):
    with Service.blank(tmp_path/"two-tracer-pulse") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="100[mm]", h="20[mm]")
        else:
            a.insert("block", w="100[mm]", d="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("tds")
        a.interface("time")
        a.edit("interface", kind="tds", second_species=True)
        view = a.science()
        assert not view.get("output_schedule", {}).get("monitor")
        study = view["study"]
        a.edit("configure-time", study=study, interval="0.5[s]", outputs=5, substeps=10, bdf="2")
        left, = [face["number"] for face in a.shape["entities"]["boundary"]
                 if np.allclose(face["bounds"][::3], 0, atol=1e-9)]

        def assign(owner, kind, entities, **fields):
            a.edit("assign", kind=kind, species_interface=owner, build=a.shape["build"],
                   numbers=entities, fields=fields)

        flux_unit = "mol/(m^2*s)"
        for item, diffusivity, start, flux, source in zip(
                view["species"], (.0001, .0004), (1.2, 3.5), ((.01, .03), (.04, 0)), (.2, .1), strict=True):
            owner, symbol = item["node"], item["symbol"]
            table = symbol+"feed"
            a.edit("define", kind="func.interp", name=table, argument="time", argument_unit="s", output_unit=flux_unit,
                   table=[dict(x=f"{time}[s]", y=f"{value}[{flux_unit}]") for time, value in zip((0, 2), flux)])
            zeros = dict(ux="0", uy="0")
            if dimension == "3D":
                zeros["uz"] = "0"
            assign(owner, "tds.tp", [], D=str(diffusivity), **zeros)
            assign(owner, "tds.init", [], c0=str(start))
            assign(owner, "tds.flux", [left], N0=f"{table}(t)")
            assign(owner, "tds.reac", [1], k="0", R0=str(source))
        assert [ref["code"] for ref in a.science()["issue_refs"].values()].count("species-time-coverage") == 2
        a.edit("configure-time", study=study, interval="0.5[s]", outputs=4, substeps=10, bdf="2")
        a.size("15[mm]")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        schedules = {law["species"]: law for law in result["species_schedules"]}
        assert set(schedules) == {"c", "c2"}
        assert schedules["c"]["samples"] == [[0, .01], [2, .03]]
        assert schedules["c2"]["samples"] == [[0, .04], [2, 0]]
        for law in schedules.values():
            assert law["checksum"] == digest({key: value for key, value in law.items() if key != "checksum"})
        for entry in result["series"]:
            t = entry["source"]["quantity"]["time_s"]
            records = {record["name"]: record for record in entry["fields"]}
            assert set(records) == {"concentration", "concentration_c2"}
            for name, start, linear, quadratic in (
                    ("concentration", 1.2, .3, .05), ("concentration_c2", 3.5, .5, -.1)):
                f = records[name]
                assert entry["projections"][name][name]["hash"] == f["hash"]
                src = dict(run=job["run"], revision=job["revision"], artifact=entry["source"]["artifact"],
                           checksum=f["hash"], mesh=f["mesh"], frame=f["frame"], field=name,
                           name=name, derived=False)
                report = a.call("evaluate-analysis", spec=dict(kind="integral", source=src, revolved=False,
                                                               level="domain", entities=[]))
                dt = .05
                error = 1.5*quadratic*dt**2*(1-3.**(-round(t/dt)))
                assert report["mean"] == pytest.approx(start+linear*t+quadratic*t*t+error, abs=1e-8)


@pytest.mark.parametrize("variant", ["flow_galerkin", "flow_supg"])
def test_transient_species(tmp_path, variant):
    with Service.blank(tmp_path/"channel") as service:
        a = Author(service)
        a.interface("spf")
        a.interface("time")
        a.interface("tds")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", mu=".01")
        a.assign("spf.init", ux=".001", uy="0", uz="0", p0="1")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2, 3, 4, 5], variant="slip")
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant=variant, fields=dict(D="1e-5[m^2/s]"))
        a.assign("tds.init", c0="0")
        a.assign("tds.conc", [1], c0="0")
        a.assign("tds.outflow", [6])
        a.assign("tds.reac", [1], k="0", R0="0.1[mol/(m^3*s)]")
        a.size("5[mm]")
        a.edit("configure-time", study=a.science()["study"], interval="5[s]", outputs=6, substeps=5, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        verify_species(a, job)


def verify_species(a, job):
    for dim in ("2D", "2Daxi", "3D"):
        assert ("time" in science.study_options(["spf", "tds"], dim)) == (dim == "3D")
    frames = job["result"]["series"]
    assert len(frames) == 6
    for index, row in enumerate(frames):
        # Identical scalar PDE to the heated plug, with zero inlet and initial value.
        mean, outlet, derivative = heating_reference(5*(index+1))
        fields = {f["name"]: f for f in row["fields"]}

        def integrate(name, port=None):
            f = fields[name]
            src = dict(run=job["run"], revision=job["revision"], artifact=row["source"]["artifact"],
                       checksum=f["hash"], mesh=f["mesh"], frame=index, field=name,
                       name="x" if port else name, derived=bool(port))
            return a.call("evaluate-analysis", spec=dict(kind="integral", source=src, revolved=False,
                          level="boundary" if port else "domain", entities=[port] if port else []))

        assert integrate("concentration")["mean"] == pytest.approx(mean-300, abs=.003)
        if index not in (0, 5):
            continue
        totals = []
        for face in (1, 6):
            adv, diff, total = [integrate(key, face)["outward"]["value"]
                                for key in ("convective_flux", "diffusive_flux", "species_flux")]
            assert adv == pytest.approx(0 if face == 1 else outlet*1e-7, abs=5e-10)
            assert total == pytest.approx(adv + diff, abs=1e-15)
            totals.append(total)
        # FluxSolver is a projected nodal flux. Compare against source minus accumulation.
        assert sum(totals) == pytest.approx((.1-derivative)*4.e-6, rel=.04)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_species_time_tables_control_molar_balance_and_prescribed_concentration(tmp_path, dimension):
    with Service.blank(tmp_path/"scheduled-tracer") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if dimension == "2D":
            a.insert("rectangle", w="100[mm]", h="20[mm]")
        else:
            a.insert("block", w="100[mm]", d="20[mm]", h="10[mm]")
        a.prepare()
        a.interface("tds")
        a.interface("time")
        a.assign("tds.tp", D="1e-4[m^2/s]", ux="0", uy="0", **({"uz": "0"} if dimension == "3D" else {}))
        a.assign("tds.init", c0="1.2[mol/m^3]")
        a.size()
        study = a.science()["study"]
        schedule = dict(study=study, interval="0.5[s]", outputs=4, substeps=10, bdf="2", monitor=False)
        a.edit("configure-time", **dict(schedule, outputs=5))
        for name, unit, samples in (
            ("feedFlux", "mol/(m^2*s)", [(0., .01), (2., .03)]),
            ("feedSource", "mol/(m^3*s)", [(0., .2), (2., .4)]),
            ("bath", "mol/m^3", [(0., 1.2), (.7, 2.4), (2., 1.8)]),
        ):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s", output_unit=unit,
                   table=[dict(x=f"{time}[s]", y=f"{value}[{unit}]") for time, value in samples])
        left, right = [next(face["number"] for face in a.shape["entities"]["boundary"]
                             if np.allclose(face["bounds"][::3], x, atol=1e-9)) for x in (0., .1)]
        a.assign("tds.flux", [left], N0="feedFlux(t)")
        a.assign("tds.reac", [1], k="0", R0="feedSource(t)")
        assert [ref["code"] for ref in a.science()["issue_refs"].values()].count("species-time-coverage") == 2
        a.edit("configure-time", **schedule)
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])["run"]

        def archive(job):
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            return solution_archive(service.artifact(address), source)

        job = run_job(a, "compute", study=study, mesh=mesh)
        schedules = {law["table"]: law for law in job["result"]["species_schedules"]}
        assert schedules.keys() == {"feedFlux", "feedSource"}
        assert schedules["feedFlux"]["entities"] == [left]
        for law in schedules.values():
            assert law["checksum"] == digest({key: value for key, value in law.items() if key != "checksum"})
        with archive(job) as solution:
            for index, frame in enumerate(solution.frames):
                total, measure = quadrature.integrate(solution.topo.nodes*solution.scale, solution.topo.bulk[1],
                                                     solution.arrays(index)["concentration"], False)
                analytic = 1.2 + .3*frame.value + .1*frame.value**2
                # Backward Euler starts the BDF2 sequence. The initial .1*dt^2
                # error evolves by e[n] = (4*e[n-1] - e[n-2])/3.
                dt = .05
                steps = round(frame.value / dt)
                start_error = .15 * dt**2 * (1 - 3.**(-steps))
                assert total/measure == pytest.approx(analytic + start_error, abs=1e-9)
        a.assign("tds.conc", [right], c0="bath(t)")
        job = run_job(a, "compute", study=study, mesh=mesh)
        with archive(job) as solution:
            nodes = solution._node_mask("boundary", [right])
            for index, frame in enumerate(solution.frames):
                expected = np.interp(frame.value, [0., .7, 2.], [1.2, 2.4, 1.8])
                np.testing.assert_allclose(solution.arrays(index)["concentration"][nodes], expected, atol=1e-8, rtol=0.)


def test_axisymmetric_concentration_schedule(tmp_path):
    with Service.blank(tmp_path/"radial-tracer") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", w="20[mm]", h="40[mm]")
        a.prepare()
        a.interface("tds")
        a.interface("time")
        a.assign("tds.tp", D="1e-4[m^2/s]", ux="0", uy="0")
        a.assign("tds.init", c0="1.2[mol/m^3]")
        a.size("4[mm]")
        view = a.science()
        a.edit("configure-time", study=view["study"], interval="0.5[s]", outputs=2, substeps=10, bdf="2")
        outer, = [edge["number"] for edge in a.shape["entities"]["boundary"] if np.allclose(edge["bounds"][::3], .02)]
        for name, peak in (("invalidBath", -1.), ("bath", 2.5)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s", output_unit="mol/m^3",
                   table=[dict(x=f"{time}[s]", y=f"{concentration}[mol/m^3]") for time, concentration in (
                       (0., 1.2), (.35, peak), (1., .8))])
        with pytest.raises(Error, match="negative-concentration"):
            a.assign("tds.conc", [outer], c0="invalidBath(t)")
        a.assign("tds.conc", [outer], c0="bath(t)")
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        source = job["result"]["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as solution:
            assert solution.meta["axi"]
            nodes = solution._node_mask("boundary", [outer])
            for index, frame in enumerate(solution.frames):
                expected = np.interp(frame.value, [0., .35, 1.], [1.2, 2.5, .8])
                np.testing.assert_allclose(solution.arrays(index)["concentration"][nodes], expected, atol=1e-8, rtol=0.)


def test_axisymmetric_molar_time_tables_preserve_revolved_balance(tmp_path):
    with Service.blank(tmp_path/"annular-tracer") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.insert("rectangle", x="10[mm]", w="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("tds")
        a.interface("time")
        a.assign("tds.tp", D="1e-4[m^2/s]", ux="0", uy="0")
        a.assign("tds.init", c0="1.2[mol/m^3]")
        a.size("4[mm]")
        view = a.science()
        a.edit("configure-time", study=view["study"], interval="0.5[s]", outputs=4, substeps=10, bdf="2")
        outer, = [edge["number"] for edge in a.shape["entities"]["boundary"] if np.allclose(edge["bounds"][::3], .03)]
        for name, unit, base, slope in (("wallFeed", "mol/(m^2*s)", .002, .002), ("volumeFeed", "mol/(m^3*s)", .2, .1)):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s", output_unit=unit,
                   table=[dict(x=f"{time:.14g}[s]", y=f"{base+slope*time:.14g}[{unit}]") for time in np.linspace(0, 2, 64)])
        a.assign("tds.flux", [outer], N0="wallFeed(t)")
        a.assign("tds.reac", [1], k="0", R0="volumeFeed(t)")
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh)
        source = job["result"]["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(address), source) as solution:
            assert solution.meta["axi"]
            for index, frame in enumerate(solution.frames):
                amount, volume = quadrature.integrate(solution.topo.nodes*solution.scale, solution.topo.bulk[1],
                                                     solution.arrays(index)["concentration"], True)
                assert volume == pytest.approx(np.pi*(.03**2-.01**2)*.02)
                # The wall surface over the annular volume is 75 m^-1.
                dt = .05
                time = frame.value
                start_error = .1875 * dt**2 * (1 - 3.**(-round(time/dt)))
                assert amount/volume == pytest.approx(1.2 + .35*time + .125*time**2 + start_error, abs=1e-9)


@pytest.mark.parametrize("removed", ["spf", "tds"])
def test_uncouple_flow(tmp_path, removed):
    with Service.blank(tmp_path/"uncoupled") as service:
        a = Author(service)
        a.interface("tds")
        a.interface("time")
        a.interface("spf")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant="flow_supg", fields=dict(D="1e-5[m^2/s]"))
        initial = a.science()
        node = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics."+removed)
        a.edit("remove-input", node=node)
        view = a.science()
        assert view["time"] == initial["time"]
        assert view["study"] == initial["study"]
        assert removed in [entry["kind"] for entry in view["interfaces"]]
        if removed == "spf":
            assert "Set the diffusion coefficient and velocity" in str(view["diagnostics"])
            law = next(r for r in view["rows"] if r["kind"] == "tds.tp")
            assert law["fields"]["D"] == "1e-5[m^2/s]"
            a.assign("tds.tp", node=law["node"], D=law["fields"]["D"], ux="0", uy="0", uz="0")
            assert "Set the diffusion coefficient and velocity" not in str(a.science()["diagnostics"])
