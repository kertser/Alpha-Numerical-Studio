"""Adiabatic transient energy balance and output identity across a restart."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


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
