"""Quasistatic electrical conduction coupled to transient heat."""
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


@pytest.mark.parametrize("drive", ["voltage", "current"])
def test_scheduled_joule_drive(tmp_path, drive):
    import numpy as np
    from studio.engineering.contracts import digest
    from studio.engineering.fields import solution_archive

    revolved = drive == "current"
    axis = int(revolved)
    start = 0. if revolved else .01
    length = .01
    volume = math.pi*(.02**2-.01**2)*length if revolved else length**2
    conductivity, capacity = 80., 1e6
    amplitude = conductivity/length if revolved else 1.
    unit = "A/m^2" if revolved else "V"
    kind, field = ("ec.ncd", "Jn") if revolved else ("ec.pot", "V0")
    with Service.blank(tmp_path/"driven-heater") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi" if revolved else "2D")
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        for physics in ("ec", "ht", "mp.jh", "stationary"):
            a.interface(physics)
        a.size("3[mm]")
        a.assign("material", [1], k="1", sigma="80[S/m]", rho="1000", Cp="1000")
        a.assign("ht.init", T0="300[K]")
        inlet, outlet = [next(face["number"] for face in a.shape["entities"]["boundary"]
                              if np.allclose(face["bounds"][axis::3], x, atol=1e-9)) for x in (start, start+length)]
        a.assign("ec.ground", [outlet])

        def define(stop):
            a.edit("define", kind="func.interp", name="heaterDrive", argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x="0[s]", y=f"{-amplitude}[{unit}]"),
                                           dict(x=f"{stop}[s]", y=f"{amplitude*(stop-1)}[{unit}]")])

        define(1.)
        node = a.assign(kind, [inlet], **{field: "heaterDrive(t)"})
        info = a.science()
        assert any(issue["code"] == "electrical-time-study" and issue["node"] == node and issue["field"] == field
                   for issue in info["issue_refs"].values())
        a.edit("change-study", study=info["study"], kind="time")
        a.edit("configure-time", study=info["study"], interval=".5[s]", outputs=4, substeps=16, bdf="2")
        assert any(issue["code"] == "electrical-time-coverage" and issue["node"] == node
                   for issue in a.science()["issue_refs"].values())
        definition = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "func.interp")
        a.edit("define", node=definition, kind="func.interp", name="heaterDrive", argument="time", argument_unit="s",
               output_unit=unit, table=[dict(x="0[s]", y=f"{-amplitude}[{unit}]"),
                                       dict(x="2[s]", y=f"{amplitude}[{unit}]")])
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        law, = result["electrical_schedules"]
        assert law["unit"] == unit and law["entities"] == [inlet]
        assert law["samples"] == [[0., -amplitude], [2., amplitude]]
        assert law["checksum"] == digest({key: value for key, value in law.items() if key != "checksum"})
        dt = .5/16
        offsets = [0.]
        for i in range(1, 65):
            warming = conductivity*((i*dt-1)/length)**2/capacity
            offsets.append(dt*warming if i == 1 else (4*offsets[-1]-offsets[-2]+2*dt*warming)/3)
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            coordinate = (sol.topo.nodes[:, axis]*sol.scale-start)/length
            for i, frame in enumerate(result["series"], 1):
                time = frame["source"]["quantity"]["time_s"]
                assert time == .5*i
                arrays = sol.arrays(i-1)
                np.testing.assert_allclose(arrays["potential"], (time-1)*(1-coordinate), atol=2e-6, rtol=0)
                np.testing.assert_allclose(arrays["temperature"], 300+offsets[16*i], atol=.00015, rtol=0)
                continuous = 300+.8*(time-time**2+time**3/3)
                assert abs(frame["values"]["volume_mean"]-continuous) < .0015
                heat = frame["bulk_joule_heat"]
                expected = volume*conductivity*((time-1)/length)**2
                assert heat["generated"] == pytest.approx(expected, rel=1e-5, abs=1e-10)
                assert heat["unit"] == ("W" if revolved else "W/m")
                assert heat["checksum"] == digest(arrays["joule heating"].astype("<f8").tobytes())
                print(drive, time, frame["values"]["volume_mean"], continuous, heat["generated"], flush=True)
        archived = a.call("run", run=job["run"])["result"]
        first = next(field for field in archived["series"][0]["fields"] if field["name"] == "native_joule_heat")
        address = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], mesh=first["mesh"],
                       checksum=first["hash"], field=first["name"], name=first["name"], derived=False, frame=0)
        history = a.call("evaluate-analysis", spec=dict(kind="integral", source=address, level="domain", entities=[1],
                                                        revolved=revolved, history_axis="time", reduction="integral"))
        reports = [entry["bulk_joule_heat"] for entry in archived["series"]]
        assert history["integration"]["unit"] == reports[0]["unit"]
        assert [sample["value"] for sample in history["samples"]] == pytest.approx([entry["generated"] for entry in reports])
        assert [sample["source"]["evaluation"]["checksum"] for sample in history["samples"]] == [
            entry["checksum"] for entry in reports
        ]
        assert history["time_statistics"]["integral"] == pytest.approx(volume*conductivity*.4375/length**2)
