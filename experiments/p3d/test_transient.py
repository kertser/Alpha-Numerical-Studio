"""Adiabatic transient energy balance and output identity across a restart."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_transient_heat_starts_from_archived_temperature(tmp_path):
    import math

    project = tmp_path/"heat-start"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block", w="20[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], rho="1000", Cp="1000", k="1")
        cold = a.assign("ht.temperature", [1], T0="300[K]")
        hot = a.assign("ht.temperature", [6], T0="320[K]")
        a.size("3[mm]")
        view = a.science()
        study = view["study"]
        coarse = run_job(a, "generate-mesh", component=view["component"])
        source = run_job(a, "compute", study=study, mesh=coarse["run"])
        assert source["result"]["values"]["volume_mean"] == pytest.approx(310)
        a.edit("change-study", study=study, kind="time")
        a.edit("remove-input", node=cold)
        a.edit("remove-input", node=hot)
        a.assign("ht.init", T0="290[K]")
        grid = dict(study=study, interval="0.5[s]", outputs=4, substeps=10, bdf="2")
        assert a.science()["initial_temperature"]["choices"] == [
            dict(run=source["run"], revision=source["revision"], interpolated=False)
        ]
        a.size("1.25[mm]")
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["result"]["artifact"] != coarse["result"]["artifact"]
        assert a.science()["initial_temperature"]["choices"] == [
            dict(run=source["run"], revision=source["revision"], interpolated=True)
        ]
        a.edit("configure-time", **grid, initial_temperature_run=mesh["run"])
        assert "initial-temperature-source" in [ref["code"] for ref in a.science()["issue_refs"].values()]
        with pytest.raises(Error, match="initial-temperature-source"):
            a.call("compute", key="0"*32, base=a.base, study=study, mesh=mesh["run"])
        a.edit("configure-time", **grid, initial_temperature_run=source["run"])
        assert not a.science()["diagnostics"]

    with Service(project) as service:
        a = Author(service)
        assert a.science()["initial_temperature"]["run"] == source["run"]
        a.edit("change-study", study=study, kind="stationary")
        a.edit("change-study", study=study, kind="time")
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        provenance = job["result"]["initial_temperature"]
        assert {key: provenance[key] for key in job["intent"]["initial_temperature"]} == job["intent"]["initial_temperature"]
        assert provenance["artifact"] == source["result"]["source"]["artifact"]
        assert provenance["field_hash"] == source["result"]["source"]["field_hash"]
        assert provenance["mesh_hash"] == coarse["result"]["artifact"]
        assert provenance["target_mesh_hash"] == mesh["result"]["artifact"]
        assert provenance["mapped_nodes"] == job["result"]["mesh"]["nodes"]
        assert len(provenance["mapped_field_hash"]) == 64
        assert 'Restart File = File "initial.result"' in job["result"]["deck"]
        for i, frame in enumerate(job["result"]["series"], 1):
            t = i * .5
            low = 310 - (80 / math.pi**2) * sum(
                math.exp(-(n * math.pi / .02)**2 * 1e-6 * t) / n**2 for n in range(1, 100, 2))
            assert frame["source"]["quantity"]["time_s"] == pytest.approx(t)
            assert frame["values"]["volume_mean"] == pytest.approx(310, abs=1e-7)
            assert frame["values"]["minimum"] == pytest.approx(low, abs=.055)
            assert frame["values"]["maximum"] == pytest.approx(620 - low, abs=.055)
        a.edit("configure-time", **grid, initial_temperature_run=None)
        assert a.science()["initial_temperature"]["run"] is None


@pytest.mark.parametrize("dimension", ["3D", "2D", "2Daxi"])
def test_adiabatic(tmp_path, dimension):
    project = tmp_path/"adiabatic"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("ht")
        if dimension == "3D":
            a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
        else:
            a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", Cp="1000", k="10")
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", [1], Q0="2e6[W/m^3]")
        a.size("4[mm]")
        a.interface("time")
        # Thermal expansion still requires a stationary study.
        revision = a.base
        with pytest.raises(Error, match="stationary-required"):
            a.interface("solid")
        assert a.call("snapshot")["revision"] == revision
        assert not any(node["kind"] == "physics.solid" for node in a.snap["nodes"])
        study = a.science()["study"]
        settings = dict(study=study, outputs=10, substeps=2, bdf="2")
        with pytest.raises(Error, match="dimension"):
            a.edit("configure-time", interval="50[mm]", **settings)
        a.edit("configure-time", interval="50[ms]", **settings)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        series = result["series"]
        print(result["convergence"], [d["values"]["volume_mean"] for d in series])
        assert len(series) == 10
        if dimension == "2Daxi":
            assert "domain_history" not in result
        else:
            assert len(result["domain_history"]) == 20
            assert job["intent"]["output_schedule"]["monitor"]["count"] == 20
            for i, (time, minimum, mean, maximum) in enumerate(result["domain_history"], 1):
                assert time == pytest.approx(i*.025)
                assert (minimum, mean, maximum) == pytest.approx((300+2*time,)*3)
        assert a.science()["time"]["seconds"] == .05
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, row in enumerate(series):
            t = (i+1)*.05
            field = row["fields"][0]
            assert field["name"] == "temperature"
            rates = row["statistics"]["local_temperature_rate"]["local_temperature_rate"]
            for bound in ("minimum", "maximum"):
                assert rates[bound] == pytest.approx(2., abs=1e-7)
            assert row["source"]["quantity"]["time_s"] == pytest.approx(t)
            assert field["axes"]["time_s"] == pytest.approx(t)
            for value in row["values"].values():
                assert value == pytest.approx(300+2*t, abs=1e-6)
        for i in (0,9):
            field = series[i]["fields"][0]
            query = dict(**addr, mesh=field["mesh"], field="temperature", checksum=field["hash"])
            with pytest.raises(Error, match="missing-frame"):
                a.call("nodal-statistics", **query)
            with pytest.raises(Error, match="field-mismatch"):
                a.call("nodal-statistics", **query, frame=9-i)
            stats = a.call("nodal-statistics", **query, frame=i)
            assert stats["statistics"]["temperature"]["maximum"]["value"] == pytest.approx(300+.1*(i+1), abs=1e-6)
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert field["hash"].encode() in packet


@pytest.mark.parametrize("dimension", ["2Daxi", "2D"])
def test_section_conduction(tmp_path, dimension):
    """Use the same section to distinguish a plane wall from a cylindrical wall."""
    import math
    project = tmp_path/dimension
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("ht")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", Cp="1000", k="10")
        a.assign("ht.temperature", [1], T0="300[K]")
        a.assign("ht.temperature", [4], T0="400[K]")
        a.size("0.25[mm]")
        a.interface("stationary")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        expected = 300+100*(4/3-.5/math.log(2)) if dimension == "2Daxi" else 350
        print(dimension, result["values"], result["volume_method"], expected)
        assert result["values"]["volume_mean"] == pytest.approx(expected, abs=.01)


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_prescribed_velocity(tmp_path, dimension):
    import math
    path = tmp_path/"advection"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("ht")
        if dimension == "2D":
            a.insert("rectangle", w="40[mm]", h="5[mm]")
        else:
            a.insert("block", w="40[mm]", d="5[mm]", h="5[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", Cp="1000", k="10")
        a.assign("ht.temperature", [1], T0="300[K]")
        a.assign("ht.temperature", [4 if dimension == "2D" else 6], T0="400[K]")
        other = dict(uy="0") if dimension == "2D" else dict(uy="0", uz="0")
        with pytest.raises(Error, match="dimension"):
            a.assign("ht.fluid", [1], ux="1[mm]", **other)
        flow = a.assign("ht.fluid", [1], ux="2[mm/s]", **other)
        a.assign("ht.fluid", [1], node=flow, ux="1[mm/s]", **other)
        with pytest.raises(Error, match="prescribed-heat-velocity|unsupported-planar-interface"):
            a.interface("spf")
        a.size("1[mm]")
        a.interface("stationary")
    with Service(path) as service:
        a = Author(service)
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        # Exact axial mean of exp(Pe*x/L) with fixed end temperatures.
        pe = 1000*1000*.001*.04/10
        expected = 300+100*(1/pe-1/math.expm1(pe))
        measured = job["result"]["values"]["volume_mean"]
        print(dimension, measured, expected)
        assert measured == pytest.approx(expected, abs=.01)
