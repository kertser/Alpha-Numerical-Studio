"""DC potential coupled to transient heat, insulated except for volumetric Joule power."""
import math

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service


@pytest.mark.parametrize("dimension,feedback", [("2D", True), ("2D", False), ("2Daxi", False),
                                                 ("3D", False), ("3D-STEP", True)])
def test_joule_time(tmp_path, dimension, feedback):
    imported = dimension == "3D-STEP"
    path = tmp_path/"heater"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D" if imported else dimension)
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            asset = tmp_path/"heater.step"
            with geometry.session("Joule heater") as gmsh:
                gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
                gmsh.model.occ.synchronize()
                gmsh.write(str(asset))
            a.insert("import", file=upload(a, asset.read_bytes()))
        elif dimension == "3D":
            a.insert("block", w="10[mm]", d="10[mm]", h="10[mm]")
            ends = (1, 6)
        else:
            a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
            ends = (2, 3)
        a.prepare()
        if imported:
            edges = a.shape["entities"]["boundary"]
            ends = [next(edge["number"] for edge in edges if
                         max(abs(edge["bounds"][i] - x) for i in (0, 3)) < 1e-9)
                    for x in (0., .01)]
        for kind in (("ht", "time", "ec") if dimension == "2D" else
                     ("ec", "ht", "stationary" if imported else "time")):
            a.interface(kind)
        a.interface("mp.jh")
        a.size("3[mm]")
        if feedback:
            a.edit("define", kind="func.interp", name="testSigma", argument="temperature", argument_unit="K",
                   output_unit="S/m", table=[dict(x="295[K]", y="88[S/m]"), dict(x="310[K]", y="64[S/m]")])
        a.assign("material", [1], k="1", Cp="1000", rho="1000", sigma="testSigma(T)" if feedback else "80[S/m]")
        a.assign("ec.ground", [ends[0]])
        a.assign("ec.pot", [ends[1]], V0="1[V]")
        a.assign("ht.init", T0="300[K]")
        info = a.science()
        mesh = None
        preheat = None
        initial_kelvin = 305 if imported else 300
        if imported:
            mesh = run_job(a, "generate-mesh", component=info["component"])
            assert mesh["intent"]["isolated_import"]
            currents = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics.ec")
            heater = a.assign("ht.temperature", [ends[0]], T0=f"{initial_kelvin}[K]")
            a.edit("disable", node=currents)
            preheat = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
            assert preheat["result"]["values"]["volume_mean"] == pytest.approx(initial_kelvin)
            a.edit("enable", node=currents)
            a.edit("remove-input", node=heater)
            a.edit("change-study", study=info["study"], kind="time")
        a.edit("configure-time", study=info["study"], interval="0.5[s]", outputs=4, substeps=8 if feedback else 2,
               bdf="2", **({"initial_temperature_run": preheat["run"]} if preheat else {}))
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = mesh or run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        assert job["result"]["source"]["mesh_hash"] == mesh["result"]["artifact"]
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        if preheat:
            assert result["initial_temperature"]["run"] == preheat["run"]
            assert result["initial_temperature"]["field_hash"] == preheat["result"]["source"]["field_hash"]
        assert len(result["series"]) == 4
        for frame, row in enumerate(result["series"]):
            t = row["source"]["quantity"]["time_s"]
            fields = {f["name"]: f for f in row["fields"]}
            assert {"temperature", "potential", "conduction_current", "ohmic_loss", "electric_field",
                    "temperature_gradient"} <= fields.keys()
            assert all(f["frame"] == frame and f["axes"]["time_s"] == t for f in fields.values())
            # dT/dt = 0.8 - 0.016 (T-300) when conductivity falls linearly with temperature.
            expected = initial_kelvin - (350-initial_kelvin)*math.expm1(-.016*t) if feedback else 300+.8*t
            loss = 8e5*((350-initial_kelvin)/50)*math.exp(-.016*t) if feedback else 8e5
            for statistic in ("minimum", "maximum"):
                assert row["statistics"]["ohmic_loss"]["ohmic_loss"][statistic] == pytest.approx(loss, rel=1e-5)
            for value in row["values"].values():
                assert value == pytest.approx(expected, abs=.0002)

        f = fields["ohmic_loss"]
        src = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                   frame=frame, mesh=f["mesh"], field="ohmic_loss", name="ohmic_loss", checksum=f["hash"], derived=True)
        report = a.call("evaluate-analysis", spec=dict(kind="integral", source=src, level="domain",
                                                      entities=[], revolved=dimension == "2Daxi"))
        volume = {"2D": .01**2, "3D": .01**3, "3D-STEP": .01**3,
                  "2Daxi": math.pi*(.02**2-.01**2)*.01}[dimension]
        assert report["integral"] == pytest.approx(volume*loss, rel=1e-5)
        if feedback:
            assert result["thermal_laws"][0]["property"] == "sigma"
            verify_disabled_currents(a, initial_kelvin)
            return
        currents = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics.ec")
        a.edit("remove-input", node=currents)
        assert a.science()["time"]["outputs"] == 4
        assert not a.science()["diagnostics"]


def verify_disabled_currents(a, initial_kelvin):
    initial = a.science()
    before = a.snap["model_hash"]
    nodes = {n["kind"]: n["node"] for n in a.snap["nodes"]}
    currents = nodes["physics.ec"]
    a.edit("disable", node=currents)
    view = a.science()
    assert not view["diagnostics"], view["diagnostics"]
    assert view["mesh"] == initial["mesh"] and view["time"] == initial["time"]
    assert view["solve_scope"]["active_id"] == nodes["physics.ht"]
    assert all(node in a.ids.values() for node in nodes.values())
    job = run_job(a, "compute", study=view["study"], mesh=view["mesh"])
    assert job["intent"]["solve_scope"] == view["solve_scope"]
    for frame in job["result"]["series"]:
        assert not {"potential", "ohmic_loss"}.intersection(f["name"] for f in frame["fields"])
        assert frame["values"]["volume_mean"] == pytest.approx(initial_kelvin)
    a.edit("enable", node=currents)
    assert a.snap["model_hash"] == before
    assert "solve_scope" not in a.science()
    assert a.call("run", run=job["run"])["intent"]["solve_scope"]["node"] == currents
    a.edit("change-study", study=view["study"], kind="stationary")
    a.edit("disable", node=nodes["physics.ht"])
    assert "solve_scope" not in a.science()
    assert any("Enable Heat Transfer" in text for text in a.science()["diagnostics"])
