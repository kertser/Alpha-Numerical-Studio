"""Native Foundation channel checks against the legacy verification cases."""
import gzip
import io
import json
import zipfile

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest, uid
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("version", ["13", "14"])
def test_foam_channel(tmp_path, version):
    from studio.engineering import foam
    if version not in foam.choices():
        pytest.skip(f"OpenFOAM Foundation {version} is not installed")
    path = tmp_path/"foam"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], library="Water, liquid")
        a.interface("spf")
        a.interface("stationary")
        a.assign("spf.inlet", [1], U0="0.001[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        study = a.science()["study"]
        a.edit("flow-backend", study=study, backend="openfoam", cell_size_m=.0005, version=version)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["solver"]["solver"] == "openfoam"
        checked = None
        if "checkMesh" in foam.binding(version)[1]:
            preflight = run_job(a, "generate-mesh", component=view["component"])
            artifact = preflight["result"]["artifact"]
            checked = dict(run=preflight["run"], revision=preflight["revision"], artifact=artifact)
            assert preflight["intent"]["op"] == "mesh" and a.science()["mesh"] == preflight["run"]
            assert all(row["op"] == "mesh" for row in a.science()["runs"])
            quality = a.call("cell-evaluation", **checked)
            assert quality["count"] == 4000
            assert quality["mesh_quality"]["check_mesh"]["status"] == "passed"
            with pytest.raises(Error, match="native-cell-data-unavailable"):
                a.call("cell-evaluation", **checked, expressions=["speed"])
            blob = service.artifact(dict(version=1, project=service.project, run=preflight["run"], artifact=artifact))
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                assert digest(archive.read("log.checkMesh")) == quality["mesh_quality"]["check_mesh"]["log_hash"]
                assert not any(name.endswith(".vtu") for name in archive.namelist())
            request = Scene(version=1, project=service.project, op="scene", metric="edgeRatio", **checked)
            assert b'"elementFamily":"quad4"' in render_data(service, request)
        job = run_job(a, "solve-foam", study=study)
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        info = result["foam"]
        assert a.science()["foam"]["version"] == info["version"] == version
        print(info, flush=True)
        assert info["cells"] == 4000 and result["convergence"] == "converged"
        if "checkMesh" in job["intent"]["profile"]:
            check = info["mesh_check"]
            assert check["status"] == "passed"
            assert check["nonorthogonality"]["maximum_deg"] < 1e-5
            assert check["maximum_skewness"] < 1e-8
        balance = info["flow_balance"]
        assert balance["unit"] == "m^2/s"
        # Poiseuille pressure loss plus the entrance loss of the uniform inlet.
        assert .012 <= balance["pressure_drop_Pa"] <= .014
        assert abs(balance["net_outward"]) < 1e-10
        assert [row["outward"] for row in balance["boundaries"]] == pytest.approx([-1e-5, 1e-5])
        if "foamPostProcess" in job["intent"]["profile"]:
            wall = info["wall"]
            assert wall["status"] == "available" and wall["measure_unit"] == "m"
            assert wall["utility_hash"] == job["intent"]["profile"]["foamPostProcess"]
            assert wall["time_directory"] == info["time_directory"]
            assert [row["boundary"] for row in wall["boundaries"]] == [2, 3]
            for row in wall["boundaries"]:
                assert row["measure"] == pytest.approx(.1)
                assert row["faces"] == 200 and "y_plus" not in row
                expected_shear = 6 * .001002 * .001 / .01
                assert row["shear_Pa"]["minimum"] == pytest.approx(expected_shear, rel=.04)
                assert row["mean_traction_Pa"][0] < 0
                assert row["mean_traction_Pa"][1:] == pytest.approx([0, 0], abs=1e-13)
                assert sum(row["shear_Pa"]["area_histogram"]["fractions"]) == pytest.approx(1)
        assert all("reconstruction" in f["layout"] for f in result["fields"])
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        scene = render_data(service, Scene(**addr, op="scene", revision=job["revision"]))
        assert source["field_hash"].encode() in scene
        blob = service.artifact(addr)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            raw = archive.read("work/std1/sol_0_0/cells.npz")
            assert digest(raw) == info["cell_hash"]
            with np.load(io.BytesIO(raw)) as cells:
                np.testing.assert_allclose(cells["pressure_Pa"], cells["kinematic_pressure_m2_s2"]*998.2)
                assert cells["velocity_m_s"].shape == (4000,3)
            if info.get("wall", {}).get("status") == "available":
                raw_faces = archive.read("work/std1/sol_0_0/wall-faces.npz")
                assert digest(raw_faces) == info["wall"]["face_hash"]
                with np.load(io.BytesIO(raw_faces)) as faces:
                    assert faces["vertices_m"].shape == (400, 4, 3)
                    assert np.unique(faces["native_face"]).size == 400
                    downstream = faces["centre_m"][:,0] >= .08
                    assert -faces["traction_Pa"][downstream,0].mean() == pytest.approx(expected_shear, rel=.04)
                    np.testing.assert_allclose(faces["traction_Pa"][:,0], faces["kinematic_stress_m2_s2"][:,0]*998.2)
                spec = dict(kind="wall", source=dict(run=job["run"], revision=job["revision"],
                                                     artifact=source["artifact"]), boundary=2, quantity="shear")
                mapped = a.call("evaluate-analysis", spec=spec)
                assert mapped["axis"] == 0 and mapped["face_hash"] == info["wall"]["face_hash"]
                assert mapped["count"] == 200 and np.all(np.diff(np.asarray(mapped["faces"]["centre_m"])[:,0]) > 0)
        evaluated = a.call("cell-evaluation", run=job["run"], revision=job["revision"],
                           artifact=source["artifact"], expressions=["ux", "rho*ux", "p+speed", "1/0"])
        assert evaluated["association"] == "cell"
        assert evaluated["measure"] == pytest.approx(.1*.01)
        assert evaluated["measure_unit"] == "m^2"
        assert evaluated["mesh_quality"]["check_mesh"] == info.get("mesh_check")
        quality = evaluated["mesh_quality"]["edge_ratio"]
        assert sum(quality["histogram"]["counts"]) + quality["undefined"] == info["cells"]
        face = evaluated["mesh_quality"]["internal_faces"]["angle"]
        assert face["maximum"] == pytest.approx(0., abs=1e-8)
        assert face["geometry"]["planar"]
        assert len(face["geometry"]["cells"]) == 2
        face_query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                          metric="angle", minimum=0., maximum=1e-7)
        internal = a.call("mesh-face-range", **face_query, region="internal")
        next_page = a.call("mesh-face-range", **face_query, region="internal", page=1)
        assert internal["count"] == next_page["count"] == 7780
        assert internal["cell_hash"] == info["cell_hash"]
        if checked:
            compared = a.call("mesh-face-range", **face_query, region="internal", reference=checked)
            assert compared["reference"]["source"]["artifact"] == checked["artifact"]
            assert compared["reference"]["count"] == internal["count"]
        assert len(internal["faces"]) == internal["page_size"] == len(next_page["faces"])
        assert {row["face"] for row in internal["faces"]}.isdisjoint(row["face"] for row in next_page["faces"])
        outside = a.call("mesh-face-range", **face_query, region="boundary")
        assert outside["count"] == 440 and all(len(row["cells"]) == 1 for row in outside["faces"])
        assert all(np.shape(row["vertices_m"]) == (2, 2) for row in outside["faces"])
        ux, momentum, mismatch, undefined = evaluated["rows"]
        assert ux["weighted_mean"] == pytest.approx(.001, rel=.02)
        assert momentum["weighted_mean"] == pytest.approx(998.2*ux["weighted_mean"])
        assert "units" in mismatch["error"]
        assert "error" in undefined
        spec = dict(kind="cells", source=dict(run=job["run"], revision=job["revision"], artifact=source["artifact"]),
                    expressions=["curl_z", "shear_rate", "div_u", "rotation_q", "0.5*curl_z^2"],
                    view=dict(index=0, normal=2, percent=50, palette="Blue–red", edges=False))
        report = a.call("evaluate-analysis", spec=spec)["cells"]
        rectangles = np.array(report["section"]["rectangles"])
        assert rectangles.shape == (4000, 5)
        assert all(not row.get("error") for row in report["rows"])
        assert report["rows"][0]["unit"] == "1/s" and report["rows"][3]["unit"] == "1/s^2"
        # Fully developed channel curl, away from inlet and one-sided wall stencils.
        curl, x0, y0, x1, y1 = rectangles.T
        y = (y0+y1)*.5
        interior = (x0 > .08) & (x1 < .099) & (y > .0005) & (y < .0095)
        assert interior.sum() > 500
        expected = -6*.001/.01*(1-2*y[interior]/.01)
        relative = np.linalg.norm(curl[interior]-expected)/np.linalg.norm(expected)
        print("Interior curl relative L2", relative, flush=True)
        assert relative < .02
        with solution_archive(blob, source) as sol:
            outlet = np.isclose(sol.topo.nodes[:,0], .1, atol=1e-9)
            peak = sol.arrays(0)["velocity"][outlet,0].max()
            print(peak, flush=True)
            assert peak == pytest.approx(.0015, rel=.01)
        a.edit("flow-backend", study=study, backend="elmer")
        assert not a.science().get("foam")


def test_physics_rans_survives_study_settings_and_reopen(tmp_path):
    from studio.engineering import foam

    path = tmp_path / "rans"
    ras = dict(closure="k_omega_sst", intensity=.05, length_m=.001)
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.interface("spf")
        a.edit("configure-flow", formulation="rans", turbulence=ras)
        assert a.science()["flow_turbulence"] == ras
        assert not a.science().get("study")
        a.interface("stationary")
        view = a.science()
        assert view["foam"]["turbulence"] == ras and view["foam"]["version"] == "14"
        a.edit("flow-backend", study=view["study"], backend="openfoam", version="14", processes=2)
        assert a.science()["foam"]["turbulence"] == ras
    with Service(path) as service:
        a = Author(service)
        view = a.science()
        assert view["flow"] == "rans"
        assert view["foam"]["turbulence"] == ras and view["foam"]["processes"] == 2
        a.edit("configure-flow", formulation="laminar")
        assert a.science()["foam"]["turbulence"] is None
        a.edit("configure-flow", formulation="rans", turbulence=ras)
        assert a.science()["foam"]["processes"] == 2
        a.edit("configure-flow", formulation="stokes")
        assert a.science()["flow"] == "stokes" and not a.science().get("foam")
        assert foam.requires_foundation14("2D", dict(closure="realizable_k_epsilon"))


@pytest.mark.parametrize(("version", "processes"), [("13", 1), ("14", 2)])
def test_transient_foundation_channel(tmp_path, version, processes):
    from studio.engineering import foam
    from web.scene import Scene, render_data
    if version not in foam.choices():
        pytest.skip(f"OpenFOAM Foundation {version} is not installed")
    path = tmp_path/"pulse"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("time")
        a.assign("material", [1], library="Water, liquid")
        a.assign("spf.inlet", [1], U0="0.001[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        study = a.science()["study"]
        numerics = dict(linear_tolerance=1e-9, linear_iterations=300, nonorthogonal=1,
                        pressure_correctors=3, outer_correctors=1)
        a.edit("flow-backend", study=study, backend="openfoam", cell_size_m=.001, version=version, processes=processes,
               numerics=numerics)
        a.edit("configure-time", study=study, interval="1[s]", outputs=3, substeps=5, bdf="1")
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        job = run_job(a, "solve-foam", study=study)
    with Service(path) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert result["foam"]["version"] == version
        assert result["environment"]["processes"] == processes
        assert a.science()["foam"]["processes"] == processes
        assert result["criteria"]["lin_tol"] == 1e-9
        assert result["criteria"]["lin_maxit"] == 300
        assert result["criteria"]["pressure_correctors"] == 3
        assert result["criteria"]["nonorthogonal"] == 1
        assert result["foam"]["iterations"] == 15
        if "foamPostProcess" in job["intent"]["profile"]:
            wall = result["foam"]["wall"]
            assert wall["status"] == "available" and float(wall["time_directory"]) == 3.
            assert wall["measure_unit"] == "m"
            assert [entry["time_s"] for entry in wall["frames"]] == [1., 2., 3.]
            boundary = wall["boundaries"][0]
            spec = dict(kind="wall", boundary=boundary["boundary"], quantity="shear",
                        source=dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"]))
            history = a.call("evaluate-analysis", spec=dict(spec, history=True))
            samples = history["samples"]
            snapshots = [a.call("evaluate-analysis", spec=dict(spec, frame=index)) for index in range(3)]
            assert [row["coordinate"] for row in samples] == [1., 2., 3.]
            assert [row["value"] for row in samples] == pytest.approx(
                [np.average(row["faces"]["values"], weights=row["faces"]["measure"]) for row in snapshots])
            assert all(row["value"] > 0 for row in samples) and len({row["value"] for row in samples}) == 3
            assert [row["stress_hash"] for row in snapshots] == [row["native_wall"]["stress_hash"] for row in samples]
            assert len({row["stress_hash"] for row in snapshots}) == 3
            assert samples[-1]["value"] == pytest.approx(boundary["shear_Pa"]["mean"])
            assert history["time_statistics"]["integral"] == pytest.approx(
                .5*samples[0]["value"] + samples[1]["value"] + .5*samples[2]["value"])
            friction = a.call("evaluate-analysis", spec=dict(spec, history=True, quantity="friction_velocity"))
            density = wall["density_kg_m3"]
            assert [row["value"] for row in friction["samples"]] == pytest.approx([
                np.average(np.sqrt(np.asarray(row["faces"]["values"])/density), weights=row["faces"]["measure"])
                for row in snapshots])
        entries = result["series"]
        assert [frame["source"]["quantity"]["time_s"] for frame in entries] == [1., 2., 3.]
        source = result["source"]
        spec = dict(kind="foam-flow", source=dict(run=job["run"], revision=job["revision"], artifact=source["artifact"]),
                    quantity="flow", boundaries=[1])
        flow = a.call("evaluate-analysis", spec=spec)
        assert flow["native_flow"]["unit"] == "m^2/s"
        assert [row["value"] for row in flow["samples"]] == pytest.approx([-1e-5]*3, rel=1e-5)
        assert [entry["foam_balance"]["boundaries"][0]["outward"] for entry in entries] == [
            row["value"] for row in flow["samples"]
        ]
        assert [row["native_time"] for row in flow["samples"]] == ["1", "2", "3"]
        assert len({row["native_inputs"]["p"] for row in flow["samples"]}) == 3
        net = a.call("evaluate-analysis", spec=dict(spec, boundaries=[1, 4]))
        assert [row["value"] for row in net["samples"]] == pytest.approx([0]*3, abs=1e-9)
        drop = a.call("evaluate-analysis", spec=dict(spec, quantity="pressure-drop", boundaries=[1, 4]))
        assert all(row["value"] > 0 for row in drop["samples"])
        assert drop["samples"][-1]["value"] == pytest.approx(result["foam"]["flow_balance"]["pressure_drop_Pa"])
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(addr)
        native = result["foam"]["cell_frames"]
        assert [sample["time_s"] for sample in native] == [1., 2., 3.]
        assert len({sample["cell_hash"] for sample in native}) == 3
        cell_query = dict(kind="cells", source=spec["source"], expressions=["speed", "p"],
                          distribution=dict(index=0, bins=8))
        early, final = [a.call("evaluate-analysis", spec=dict(cell_query, frame=index))["cells"] for index in (0, 2)]
        assert early["source"] == entries[0]["source"] and final["source"] == entries[2]["source"]
        assert [early["cell_hash"], final["cell_hash"]] == [native[0]["cell_hash"], native[2]["cell_hash"]]
        assert early["time_directory"] == "1" and final["time_directory"] == "3"
        assert early["distribution"]["values_sha256"] != final["distribution"]["values_sha256"]
        assert sum(early["distribution"]["intervals"]) == pytest.approx(.001)
        assert early["rows"][1]["weighted_mean"] > final["rows"][1]["weighted_mean"]
        direct = a.call("cell-evaluation", **dict(spec["source"], expressions=["speed", "p"], frame=0))
        assert direct["rows"] == early["rows"]
        with pytest.raises(Error, match="native-cell-frame-unavailable"):
            a.call("evaluate-analysis", spec=dict(cell_query, frame=10))
        verify_cell_windows(a, cell_query["source"], result, blob)
        with solution_archive(blob, source) as sol:
            centre = np.logical_and(np.isclose(sol.topo.nodes[:,0], .05), np.isclose(sol.topo.nodes[:,1], .005))
            speeds = [sol.arrays(i)["velocity"][centre, 0].item() for i in range(len(entries))]
            assert .001 < speeds[0] < speeds[1] < speeds[2] < .0015
            print("Mid-channel centreline speeds (m/s):", speeds, flush=True)
        for i in (2, 0):
            scene = render_data(service, Scene(**addr, op="scene", revision=job["revision"], frame=i))
            assert entries[i]["source"]["field_hash"].encode() in scene


def verify_cell_windows(author, address, result, blob):
    root = "work/std1/sol_0_0/"
    files = [root + name for name in ("cells-frame-0000.npz", "cells-frame-0001.npz", "cells.npz")]
    pressures = []
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for filename in files:
            with np.load(io.BytesIO(archive.read(filename)), allow_pickle=False) as data:
                pressures.append(data["pressure_Pa"])
    start, mid, end = pressures
    mean = (start + 2*mid + end)/4
    d0, d1, d2 = start-mean, mid-mean, end-mean
    rms = np.sqrt((d0**2 + d0*d1 + 2*d1**2 + d1*d2 + d2**2)/6)
    spec = dict(kind="cells", source=address, expressions=["p"], distribution=dict(index=0, bins=8),
                view=dict(normal=2, percent=50, index=0, palette="Viridis", edges=False))
    window = dict(first=0, last=2, statistic="mean")
    sources = author.call("cell-analysis-sources", source=address, window=window)["targets"]
    assert next(target["window"] for target in sources if target["source"] == address) == window
    with pytest.raises(Error, match="temporal-field-window"):
        author.call("cell-analysis-sources", source=address, window=dict(window, last=63))
    for statistic, reference in (("mean", mean), ("fluctuation", rms)):
        report = author.call("evaluate-analysis", spec=dict(spec, window=dict(first=0, last=2, statistic=statistic)))["cells"]
        cells = np.asarray(report["section"]["rectangles"])
        np.testing.assert_allclose(cells[:, 0], reference, rtol=1e-11, atol=1e-13)
        assert report["rows"][0]["weighted_mean"] == pytest.approx(reference.mean())
        assert report["window"]["inputs"] == result["foam"]["cell_frames"]
        assert report["window"]["inputs_sha256"] == digest(result["foam"]["cell_frames"])
        assert report["window"]["values_sha256"] == report["distribution"]["values_sha256"]
    with pytest.raises(Error, match="native-cell-window-field"):
        author.call("evaluate-analysis", spec=dict(spec, expressions=["p_total"], window=dict(first=0, last=2, statistic="mean")))


@pytest.mark.parametrize("version", ["13", "14"])
def test_foundation_imported_step_duct(tmp_path, version):
    from experiments.p3b1.test_cad import upload
    from studio.core import geometry
    from studio.engineering import foam
    from web.scene import Scene, render_data

    if version not in foam.choices():
        pytest.skip(f"OpenFOAM Foundation {version} is not installed")
    cad = tmp_path/"duct.step"
    with geometry.session("Duct") as g:
        g.option.setString("Geometry.OCCTargetUnit", "MM")
        g.model.occ.addCylinder(0, 0, 0, 80, 0, 0, 5)
        g.model.occ.synchronize()
        g.write(str(cad))
    project = tmp_path/"duct"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("import", file=upload(a, cad.read_bytes()))
        a.prepare()
        a.interface("spf")
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        boundary = a.shape["entities"]["boundary"]
        for x, kind, values in ((0, "spf.inlet", {"U0": ".001[m/s]"}),
                                (.08, "spf.outlet", {"p0": "0[Pa]"})):
            faces = [b["number"] for b in boundary if np.allclose([b["bounds"][0], b["bounds"][3]], x, atol=1e-6)]
            assert len(faces) == 1
            a.assign(kind, faces, **values)
        study = a.science()["study"]
        assert version in a.science()["foam_versions"]
        a.edit("flow-backend", study=study, backend="openfoam", version=version, cell_size_m=.0015)
        assert a.science()["foam"]["version"] == version
        a.edit("configure-trace", release=dict(x=.01, y=0., z=0., duration=55., step=.2))
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        job = run_job(a, "solve-foam", study=study)
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert job["intent"]["profile"]["version"] == version
        assert job["intent"]["profile"]["checkMesh"]
        assert result["convergence"] == "converged"
        balance = result["foam"]["flow_balance"]
        assert balance["unit"] == "m^3/s"
        assert balance["pressure_drop_Pa"] == pytest.approx(.0256, rel=.35)
        assert abs(balance["net_outward"]) < 1e-10
        rate = np.pi * .005**2 * .001
        assert sorted(row["outward"] for row in balance["boundaries"]) == pytest.approx([-rate, rate], rel=.03)
        if "foamPostProcess" in job["intent"]["profile"]:
            wall = result["foam"]["wall"]
            assert wall["status"] == "available" and wall["measure_unit"] == "m^2"
            assert len(wall["boundaries"]) == 1
            assert wall["boundaries"][0]["measure"] == pytest.approx(2*np.pi*.005*.08, rel=.02)
            assert wall["boundaries"][0]["mean_traction_Pa"][0] < 0
            wall_spec = dict(kind="wall", boundary=wall["boundaries"][0]["boundary"], quantity="shear",
                             source=dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"]))
            mapped = a.call("evaluate-analysis", spec=wall_spec)
            assert mapped["axis"] is None and len(mapped["mesh"]["faces"]) == mapped["count"]
            assert np.average(mapped["faces"]["values"], weights=mapped["faces"]["measure"]) == pytest.approx(
                mapped["statistics"]["mean"])
        trajectory = result["trajectory"]
        assert trajectory["summary"]["termination_status"] == "outlet"
        assert trajectory["rtd"]["mean"] == pytest.approx(35., rel=.15)
        assert trajectory["position_m"][-1][0] == pytest.approx(.08)
        source = result["source"]
        evaluated = a.call("cell-evaluation", run=job["run"], revision=job["revision"], artifact=source["artifact"])
        quality = evaluated["mesh_quality"]
        for kind, neighbours in (("internal_faces", 2), ("boundary_faces", 1)):
            metric = quality[kind]["skewness"]
            geometry = metric["geometry"]
            assert len(geometry["cells"]) == neighbours and not geometry["planar"]
            assert [cell["cell"] for cell in geometry["cells"]] == metric["cells"]
            centre, intersection, normal = map(np.asarray,
                (geometry["centre_m"], geometry["intersection_m"], geometry["unit_normal"]))
            np.testing.assert_allclose(np.mean(geometry["face_m"], axis=0), centre)
            assert np.linalg.norm(normal) == pytest.approx(1.)
            assert np.dot(intersection - centre, normal) == pytest.approx(0., abs=1e-14)
            assert np.linalg.norm(intersection - centre) / geometry["reference_m"] == pytest.approx(metric["maximum"])
            # Both range bounds are inclusive and use the full precision metric.
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"],
                         region="internal" if neighbours == 2 else "boundary", metric="skewness",
                         minimum=metric["maximum"], maximum=metric["maximum"])
            isolated = a.call("mesh-face-range", **query)
            assert isolated["count"] >= 1 and len(isolated["faces"]) == isolated["count"]
            picked = isolated["faces"][0]
            assert picked["cells"] == metric["cells"] and picked["value"] == metric["maximum"]
            assert picked["vertices_m"] == geometry["face_m"]
            assert a.call("mesh-face-range", **query, inspect=picked["face"])["geometry"] == geometry
            none = a.call("mesh-face-range", **dict(query, minimum=metric["maximum"]+1, maximum=None))
            assert none["count"] == 0 and not none["faces"] and "selection_bounds_m" not in none
            with pytest.raises(Error, match="invalid-face-range"):
                a.call("mesh-face-range", **dict(query, minimum=metric["maximum"]+1))
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        blob = service.artifact(addr)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            raw = archive.read("work/std1/sol_0_0/cells.npz")
            with np.load(io.BytesIO(raw)) as cells:
                velocity = cells["velocity_m_s"]
                assert len(velocity) == result["foam"]["cells"]
                assert velocity[:, 0].max() == pytest.approx(.002, rel=.18)
        with solution_archive(blob, source) as sol:
            assert sol.topo.sdim == 3 and sol.topo.bulk[1][0][0] == 4
        scene = render_data(service, Scene(**addr, op="scene", revision=job["revision"]))
        assert source["field_hash"].encode() in scene and b"tri3" in scene
        cut = render_data(service, Scene(**addr, op="scene", revision=job["revision"],
                                         cut=dict(normal=[1, 0, 0], position=.5)))
        assert b"tet4 cut" in cut


def test_cancel_and_reject_unsupported(tmp_path):
    import time
    from studio.engineering import jobs
    from studio.engineering.contracts import uid
    path = tmp_path/"cancel"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        a.assign("spf.inlet", [1], U0=".001[m/s]")
        a.assign("spf.outlet", [4], p0="0")
        study = a.science()["study"]
        with pytest.raises(Error, match="openfoam-required"):
            a.call("solve-foam", study=study, base=a.base, key=uid())
        a.edit("flow-backend", study=study, backend="openfoam", cell_size_m=.00025)
        with pytest.raises(Error, match="independent-block-mesh"):
            a.call("generate-mesh", component=a.science()["component"], base=a.base, key=uid())
        gravity = a.assign("spf.gravity", [1], gx="1", gy="0")
        assert "Gravity" in str(a.science()["diagnostics"])
        with pytest.raises(Error, match="incomplete-model"):
            a.call("solve-foam", study=study, base=a.base, key=uid())
        a.edit("remove-input", node=gravity)
        run = a.call("solve-foam", study=study, base=a.base, key=uid())["run"]
        for _ in range(900):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE or (row["progress"] or {}).get("iteration"):
                break
            time.sleep(.1)
        assert row["status"] == "running" and row["progress"]["iteration"] > 0
        a.call("stop", run=run, key=uid())
    with Service(path) as service:
        a = Author(service)
        for _ in range(300):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE:
                break
            time.sleep(.1)
        assert row["status"] == "cancelled" and row["stop_requested"] and "result" not in row


@pytest.mark.parametrize("version,closure", [
    ("13", "k_epsilon"), ("13", "k_omega_sst"), ("14", "k_epsilon"), ("14", "k_omega_sst"),
    ("14", "rng_k_epsilon"), ("14", "realizable_k_epsilon"),
])
def test_rans(tmp_path, version, closure):
    from tests import test_openfoam_turbulence as control
    from studio.engineering import foam
    if version not in foam.choices():
        pytest.skip(f"OpenFOAM Foundation {version} is not installed")
    path = tmp_path/closure
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="800[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        water = a.science()["materials"]["Water, liquid"]
        nu = float(water["mu"])/float(water["rho"])
        speed = control.RE_B*nu/control.H
        a.assign("spf.inlet", [1], U0=f"{speed}[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        study = a.science()["study"]
        grid = dict(nx=control.NX, ny=control.NY, expansion_y=control.GROW)
        settings = dict(study=study, backend="openfoam", version=version,
                        turbulence=dict(closure=closure, intensity=.05))
        with pytest.raises(Error, match="even-y-distribution-required"):
            a.edit("flow-backend", distribution=grid | dict(ny=19), **settings)
        a.edit("flow-backend", distribution=grid, **settings)
        job = run_job(a, "solve-foam", study=study)
        report = job["result"]["foam"]
        assert report["cells"] == control.NX*control.NY and report["closure"] == closure
        assert report["version"] == version
        assert report["turbulence"]["k_m2_s2"][1] > 0
        if "foamPostProcess" in job["intent"]["profile"]:
            wall = report["wall"]
            assert wall["status"] == "available"
            for row in wall["boundaries"]:
                assert 30 <= row["y_plus"]["mean"] <= 65
                assert sum(row["y_plus"]["area_histogram"]["fractions"]) == pytest.approx(1)
                assert row["shear_Pa"]["mean"] > 0
        folder = path/job["attempt"]/"std1"/"sol_0_0"
        result = control.measure_channel(foam.installation(version)[0], str(folder), closure, nu)
        # Allow the realizable closure its measured wall-function bias relative to an empirical correlation.
        # Both independent measurements still have to agree to within 5%.
        dean_band = .15 if closure == "realizable_k_epsilon" else control.DEAN_BAND
        control.assert_channel_friction(closure, result, dean_band=dean_band)
        control.assert_first_cell(closure, result)
        control.assert_wall_range(closure, result)
        if "foamPostProcess" in job["intent"]["profile"]:
            saved_address = {key: job["result"]["source"][key] for key in ("run", "revision", "artifact")}
            query = dict(kind="wall", source=saved_address, boundary=2)
            shear = a.call("evaluate-analysis", spec=dict(query, quantity="shear"))
            velocity = a.call("evaluate-analysis", spec=dict(query, quantity="friction_velocity"))
            cf = a.call("evaluate-analysis", spec=dict(query, quantity="skin_friction", reference_speed_m_s=result["ub"]))
            density = wall["density_kg_m3"]
            assert velocity["density_kg_m3"] == density and velocity["unit"] == "m/s"
            assert velocity["face_hash"] == shear["face_hash"] == cf["face_hash"] == wall["face_hash"]
            assert cf["reference_pressure_Pa"] == pytest.approx(.5*density*result["ub"]**2)
            u_tau = np.asarray(velocity["faces"]["values"])
            weights = velocity["faces"]["measure"]
            np.testing.assert_allclose(u_tau**2*density, shear["faces"]["values"])
            assert velocity["statistics"]["mean"] == pytest.approx(np.average(u_tau, weights=weights))
            x = np.asarray(cf["faces"]["centre_m"])[:, 0]
            developed = (x > control.WIN[0]*control.H) & (x < control.WIN[1]*control.H)
            skin_cf = np.average(np.asarray(cf["faces"]["values"])[developed], weights=np.asarray(weights)[developed])
            assert skin_cf == pytest.approx(result["cf_wss"], rel=1e-10)
            assert skin_cf == pytest.approx(result["cf_dp"], rel=.05)
            with pytest.raises(Error, match="wall-reference-speed"):
                a.call("evaluate-analysis", spec=dict(query, quantity="skin_friction"))
    with Service(path) as service:
        assert Author(service).science()["foam"]["distribution"] == grid


def test_foundation_spalart_allmaras_channel(tmp_path):
    from tests import test_openfoam_turbulence as control
    from studio.engineering import foam

    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    path = tmp_path/"spalart-allmaras-channel"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="800[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        water = a.science()["materials"]["Water, liquid"]
        nu = float(water["mu"])/float(water["rho"])
        speed = control.RE_B*nu/control.H
        a.edit("configure-flow", formulation="rans",
               turbulence=dict(closure="spalart_allmaras", modified_viscosity_ratio=3.))
        a.edit("assign", build=a.shape["build"], kind="spf.inlet", numbers=[1], fields=dict(U0=f"{speed}[m/s]"),
               inlet_turbulence=dict(method="modified_viscosity_ratio", viscosity_ratio=4.))
        a.assign("spf.outlet", [4], p0="0[Pa]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        settings = dict(study=view["study"], backend="openfoam",
                        distribution=dict(nx=160, ny=60, expansion_y=100.),
                        numerics=dict(iterations=1800, residual_tolerance=1e-7, relaxation=.7))
        with pytest.raises(Error, match="turbulence-model-requires-foundation-14"):
            a.edit("flow-backend", version="13", **settings)
        a.edit("flow-backend", version="14", **settings)
        job = run_job(a, "solve-foam", study=view["study"])
        qualify_spalart_allmaras_channel(a, job, nu, path/job["attempt"]/"std1"/"sol_0_0")


def qualify_spalart_allmaras_channel(a, job, nu, folder):
    from tests import test_openfoam_turbulence as control
    from studio.core.backends.openfoam import dicts
    from studio.core.backends.openfoam.convert import _read_field
    from studio.core.backends.openfoam.polymesh import PolyMesh
    from studio.engineering import foam

    result = job["result"]
    report = result["foam"]
    assert result["convergence"] == "converged" and report["closure"] == "spalart_allmaras"
    assert set(report["turbulence"]) == {"nu_tilda_m2_s", "nut_m2_s"}
    inlet, = report["resolved_turbulence"]
    assert inlet["modified_viscosity_ratio"] == 4.
    assert inlet["values"]["nuTilda"] == pytest.approx([4*nu]*2)
    measured = control.measure_channel(foam.installation("14")[0], str(folder), "spalart_allmaras", nu)
    assert "Selecting RAS turbulence model SpalartAllmaras" in measured["log"]
    assert "Solving for nuTilda," in measured["log"]
    assert measured["re_b"] == pytest.approx(control.RE_B, rel=1e-3)
    assert measured["cf_wss"] == pytest.approx(measured["cf_dp"], rel=.05)
    assert measured["cf_wss"] == pytest.approx(control._dean(measured["re_b"]), rel=control.DEAN_BAND)
    u_plus, _, y_plus = measured["u_plus"]
    assert 0 < y_plus < 1.
    assert u_plus == pytest.approx(y_plus, rel=.05)

    case = folder/"foam"
    native_time = case/report["time_directory"]
    mesh = PolyMesh(case)
    modified = _read_field(str(native_time/"nuTilda"), 1, mesh.n_cells)
    eddy = _read_field(str(native_time/"nut"), 1, mesh.n_cells)
    chi = modified/nu
    # Foundation evaluates the damping factor before solving the last transport iterate.
    np.testing.assert_allclose(eddy, modified*chi**3/(chi**3+7.1**3), rtol=2e-6, atol=1e-17)
    patches = {name: (kind, values) for name, kind, values in dicts.scalar_patches(native_time/"nuTilda")}
    assert patches["bnd1"][0] == "fixedValue"
    np.testing.assert_allclose(patches["bnd1"][1], 4*nu, rtol=1e-12)
    for label in ("bnd2", "bnd3"):
        assert patches[label][0] == "fixedValue"
        assert np.all(patches[label][1] == 0.)
    source = {key: result["source"][key] for key in ("run", "revision", "artifact")}
    analysis = a.call("evaluate-analysis", spec=dict(kind="cells", source=source, expressions=["nuTilda", "nut"]))
    cells = analysis["cells"]
    assert cells["cell_hash"] == report["cell_hash"]
    for row, native in zip(cells["rows"], (modified, eddy), strict=True):
        assert row["minimum"]["value"] == pytest.approx(native.min())
        assert row["maximum"]["value"] == pytest.approx(native.max())
        assert row["unit"] == "m^2/s"


@pytest.mark.parametrize("dimension", ["2D", "3D"])
def test_foundation_spalart_allmaras_startup(tmp_path, dimension):
    from studio.core.backends.openfoam.convert import _read_field
    from studio.engineering import foam

    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    path = tmp_path/"spalart-allmaras-startup"
    spatial = dimension == "3D"
    length = .060 if spatial else .100
    grid = dict(nx=36, ny=24, nz=20, expansion_y=18., expansion_z=18.) if spatial else dict(
        nx=40, ny=32, expansion_y=40.)
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("spf")
        if spatial:
            a.insert("block", w="60[mm]", d="10[mm]", h="8[mm]")
        else:
            a.insert("rectangle", w="100[mm]", h="10[mm]")
        a.prepare()
        a.interface("time")
        a.assign("material", [1], library="Water, liquid")
        water = a.science()["materials"]["Water, liquid"]
        nu = float(water["mu"])/float(water["rho"])
        inlet_faces, outlet_faces = ([row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, rtol=0, atol=1e-8)] for x in (0., length))
        assert len(inlet_faces) == len(outlet_faces) == 1
        a.assign("spf.inlet", inlet_faces, U0="0.5[m/s]")
        a.assign("spf.outlet", outlet_faces, p0="0[Pa]")
        study = a.science()["study"]
        a.edit("flow-backend", study=study, backend="openfoam", version="14",
               distribution=grid,
               numerics=dict(linear_tolerance=1e-10, pressure_correctors=3, outer_correctors=2))
        a.edit("configure-flow", formulation="rans",
               turbulence=dict(closure="spalart_allmaras", modified_viscosity_ratio=5.))
        a.edit("configure-time", study=study, interval="2[ms]", outputs=3, substeps=1, bdf="1")
        assert not a.science()["diagnostics"]
        job = run_job(a, "solve-foam", study=study)
        result = job["result"]
        report = result["foam"]
        assert report["iterations"] == 3 and report["closure"] == "spalart_allmaras"
        assert report["block_distribution"] == grid
        if spatial:
            assert result["mesh"]["family"] == "hexahedron" and report["cells"] == 17280
            assert report["mesh_check"]["status"] == "passed"
            wall = report["wall"]
            assert wall["status"] == "available" and len(wall["frames"]) == 3
            assert len(wall["boundaries"]) == 4
            assert sum(row["measure"] for row in wall["boundaries"]) == pytest.approx(2*length*(.010+.008))
        inlet, = report["resolved_turbulence"]
        assert inlet["basis"] == "Inherited modified viscosity ratio" and inlet["modified_viscosity_ratio"] == 5.
        assert [frame["time_s"] for frame in report["cell_frames"]] == [.002, .004, .006]
        assert len({frame["cell_hash"] for frame in report["cell_frames"]}) == 3
        source = {key: result["source"][key] for key in ("run", "revision", "artifact")}
        native = path/job["attempt"]/"std1"/"sol_0_0"/"foam"
        previous = _read_field(str(native/"0"/"nuTilda"), 1, report["cells"])
        means = []
        for frame in report["cell_frames"]:
            case = native/frame["time_directory"]
            modified = _read_field(str(case/"nuTilda"), 1, report["cells"])
            eddy = _read_field(str(case/"nut"), 1, report["cells"])
            chi = previous/nu
            np.testing.assert_allclose(eddy, modified*chi**3/(chi**3+7.1**3), rtol=1e-12, atol=1e-17)
            previous = modified
            analysis = a.call("evaluate-analysis", spec=dict(kind="cells", source=source,
                              expressions=["nuTilda"], frame=frame["frame"]))["cells"]
            assert analysis["cell_hash"] == frame["cell_hash"]
            value, = analysis["rows"]
            assert value["maximum"]["value"] == pytest.approx(modified.max())
            means.append(value["weighted_mean"])
        assert len(set(means)) == 3
        flow = a.call("evaluate-analysis", spec=dict(kind="foam-flow", source=source, quantity="flow", boundaries=inlet_faces+outlet_faces))
        assert [row["value"] for row in flow["samples"]] == pytest.approx([0.]*3, abs=2e-8)
        print("Spalart–Allmaras startup", job["run"], dimension, means, flush=True)


@pytest.mark.parametrize("version", ["13", "14"])
def test_foundation_rough_wall(tmp_path, version):
    from tests import test_openfoam_turbulence as control
    from studio.core.backends.openfoam import dicts
    from studio.core.backends.openfoam.convert import _read_field
    from studio.core.backends.openfoam.polymesh import PolyMesh
    from studio.engineering import foam

    if version not in foam.choices():
        pytest.skip(f"OpenFOAM Foundation {version} is not installed")
    path = tmp_path/"rough-channel"
    height, constant, closure = 50e-6, .5, "k_epsilon"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("spf")
        a.insert("rectangle", w="800[mm]", h="10[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Water, liquid")
        water = a.science()["materials"]["Water, liquid"]
        nu = float(water["mu"])/float(water["rho"])
        speed = control.RE_B*nu/control.H
        a.assign("spf.inlet", [1], U0=f"{speed}[m/s]")
        a.assign("spf.outlet", [4], p0="0[Pa]")
        a.edit("assign", build=a.shape["build"], kind="spf.wall", variant="rough",
               numbers=[2, 3], fields={"Ks": "50[um]", "Cs": "0.5"})
        study = a.science()["study"]
        assert any(row["code"] == "rough-wall-rans-required" for row in a.science()["issue_refs"].values())
        settings = dict(study=study, backend="openfoam", version=version,
                        distribution=dict(nx=control.NX, ny=control.NY, expansion_y=control.GROW))
        a.edit("flow-backend", **settings)
        assert any("RANS closure for sand-grain" in str(row) for row in a.science()["diagnostics"])
        a.edit("flow-backend", **settings, turbulence=dict(closure=closure, intensity=.05))
        job = run_job(a, "solve-foam", study=study)
        report = job["result"]["foam"]
        assert [row["boundary"] for row in report["rough_walls"]] == [2, 3]
        assert all(row["height_m"] == pytest.approx(height) and row["constant"] == constant
                   for row in report["rough_walls"])
        folder = path/job["attempt"]/"std1"/"sol_0_0"
        measured = control.measure_channel(foam.installation(version)[0], str(folder), closure, nu)
        assert measured["meta"]["status"] == "converged"
        assert measured["re_b"] == pytest.approx(control.RE_B, rel=1e-3)
        assert measured["cf_wss"] == pytest.approx(measured["cf_dp"], rel=.05)
        assert measured["cf_wss"] > 1.15*control._dean(measured["re_b"])

        case = folder/"foam"
        native_time = max((entry for entry in case.iterdir() if entry.name.isdigit()), key=lambda entry: int(entry.name))
        mesh = PolyMesh(case)
        k = _read_field(str(native_time/"k"), 1, mesh.n_cells)
        viscosity = {name: (kind, values) for name, kind, values in dicts.scalar_patches(native_time/"nut")}
        for boundary in (2, 3):
            name = f"bnd{boundary}"
            kind, nut = viscosity[name]
            assert kind == "nutkRoughWallFunction"
            faces = mesh.patch_faces(name)
            centres = mesh.face_centres[faces]
            owner = mesh.owner[faces]
            developed = (centres[:, 0] > control.WIN[0]*control.H) & (centres[:, 0] < control.WIN[1]*control.H)
            u_star = .09**.25 * np.sqrt(k[owner[developed]])
            ks_plus = u_star * height / nu
            y_plus = u_star * np.abs(mesh.cell_centres[owner[developed], 1] - centres[developed, 1]) / nu
            assert np.all((2.25 < ks_plus) & (ks_plus < 90) & (y_plus > ks_plus))
            # Transitionally rough log law in the Foundation wall function, evaluated on archived cells.
            roughness_shift = np.sin(.4258 * np.log(ks_plus / 2.25)) * np.log(
                constant*ks_plus + (ks_plus-2.25)/87.75)
            expected = nu * (.41*y_plus / (np.log(9.8*y_plus) - roughness_shift) - 1)
            np.testing.assert_allclose(nut[developed], expected, rtol=.005)
            print(f"Foundation {version} boundary {boundary}: Ks+ {ks_plus.min():.3f}–{ks_plus.max():.3f}, "
                  f"wall viscosity error {np.max(np.abs(nut[developed]/expected - 1)):.3%}")
        if wall := report.get("wall"):
            assert wall["status"] == "available"
            assert [row["boundary"] for row in wall["boundaries"]] == [2, 3]


@pytest.mark.parametrize('collapse', (False, True), ids=('hydrostatic', 'collapse'))
def test_foundation_free_surface_tank(tmp_path, collapse):
    from studio.engineering import foam
    from tools.tutorial_models import author

    if '14' not in foam.choices():
        pytest.skip('OpenFOAM Foundation 14 is not installed')
    with Service.blank(tmp_path/'two-phase-tank') as service:
        author(service, 'tank-release')
        a = Author(service)
        study = a.science()['study']
        width = .12 if collapse else .32
        tank = dict(liquid_width=width, liquid_height=.12, gas_density=1.2,
                    gas_viscosity=1.8e-5, surface_tension=.072, gravity=9.81)
        options = dict(study=study, backend='openfoam', processes=1, cell_size_m=.01,
                       numerics=dict(linear_tolerance=1e-9, linear_iterations=500, pressure_correctors=3),
                       free_surface=tank)
        with pytest.raises(Error, match='free-surface-foundation'):
            a.edit('flow-backend', **options, version='13')
        if not collapse:
            a.edit('flow-backend', **options, version='14')
        assert not a.science()['diagnostics'], a.science()['diagnostics']
        job = run_job(a, 'solve-foam', study=study)
        result = job['result']
        assert result['convergence'] == 'converged'
        assert result['foam']['app'] == 'incompressibleVoF'
        history = result['foam']['tank']
        samples = history['samples']
        assert history['checksum'] == digest(samples)
        assert [entry['time_s'] for entry in samples] == pytest.approx(np.arange(6)*.03)
        assert [entry['liquid_area_m2'] for entry in samples] == pytest.approx([width*.12]*6, rel=2e-6)
        assert samples[0]['centroid_m'] == pytest.approx([width/2, .06])
        columns = history['column_grid']
        edges = columns['edges_m']
        assert columns['checksum'] == digest(edges)
        assert edges == pytest.approx(np.linspace(0, .32, 33))
        depths = [sample['column_depths_m'] for sample in samples]
        assert np.array(depths) @ np.diff(edges) == pytest.approx([sample['liquid_area_m2'] for sample in samples])
        wet_columns = round(100*width)
        assert depths[0] == pytest.approx([.12]*wet_columns + [0.]*(32-wet_columns))
        fields = {row['name']: row for row in result['fields']}
        assert set(fields) == {'liquid_fraction', 'pressure', 'velocity'}
        source = result['source']
        assert source['quantity']['field'] == 'liquid_fraction'
        assert result['statistics']['liquid_fraction']['liquid_fraction']['maximum'] <= 1.
        blob = service.artifact(dict(version=1, project=service.project, run=job['run'], artifact=source['artifact']))
        with zipfile.ZipFile(io.BytesIO(blob)) as archived:
            for sample in samples:
                name = next(n for n in archived.namelist() if n.endswith('/'+sample['native_entry']))
                assert digest(gzip.decompress(archived.read(name))) == sample['native_sha256']
            native_frame = result['foam']['cell_frames'][2]
            entry = next(n for n in archived.namelist() if n.endswith('/cells-frame-0002.npz'))
            cells = archived.read(entry)
            assert digest(cells) == native_frame['cell_hash']
            with np.load(io.BytesIO(cells)) as original:
                dynamic_pressure = .5*original['density_kg_m3']*np.sum(original['velocity_m_s']**2, axis=1)
        address = dict(run=job['run'], revision=job['revision'], artifact=source['artifact'])
        cell_report = a.call('cell-evaluation', **address, frame=2, expressions=['alpha', 'rho', 'q'])
        assert cell_report['cell_hash'] == native_frame['cell_hash']
        assert cell_report['count'] == 512
        assert cell_report['measure'] == pytest.approx(.32*.16)
        assert 'p_kinematic' not in {field['symbol'] for field in cell_report['quantities']}
        phase, density, dynamic = cell_report['rows']
        assert phase['integral'] == pytest.approx(samples[3]['liquid_area_m2'], abs=1e-10)
        assert density['weighted_mean'] == pytest.approx(1.2 + 998.8*phase['weighted_mean'])
        assert dynamic['weighted_mean'] == pytest.approx(dynamic_pressure.mean(), rel=1e-12, abs=1e-20)
        mapped = a.call('evaluate-analysis', spec=dict(kind='cells', source=address, frame=2,
                        expressions=['alpha'], view=dict(normal=2, percent=50, index=0, palette='Viridis', edges=True),
                        distribution=dict(index=0, bins=12, threshold=.5)))
        assert mapped['cells']['cell_hash'] == native_frame['cell_hash']
        assert sum(mapped['cells']['distribution']['intervals']) == pytest.approx(.32*.16)
        averaged = a.call('evaluate-analysis', spec=dict(kind='cells', source=address, expressions=['alpha'],
                          window=dict(first=0, last=4, statistic='mean')))['cells']
        areas = np.array([sample['liquid_area_m2'] for sample in samples[1:]])
        assert averaged['rows'][0]['integral'] == pytest.approx((areas[0]+2*areas[1:-1].sum()+areas[-1])/8)
        assert [item['cell_hash'] for item in averaged['window']['inputs']] == [
            item['cell_hash'] for item in result['foam']['cell_frames']]
        packet = render_data(service, Scene(version=1, project=service.project, op='scene', run=job['run'],
                             revision=job['revision'], artifact=source['artifact'], frame=4))
        assert source['field_hash'].encode() in packet
        if collapse:
            assert samples[-1]['centroid_m'][0] > .09
            assert samples[-1]['centroid_m'][1] < .04
            assert depths[-1][15] > .04
            assert depths[-1][31] < 5e-5
        else:
            assert samples[-1]['centroid_m'] == pytest.approx([.16, .06], abs=1e-6)
            assert depths[-1] == pytest.approx([.12]*32, abs=1e-8)
            for axis in 'xy':
                limits = result['statistics']['velocity'][axis]
                assert max(abs(limits['minimum']), abs(limits['maximum'])) < 1e-5
            pressure = fields['pressure']
            query = dict(run=job['run'], revision=source['revision'], artifact=source['artifact'], mesh=pressure['mesh'],
                         field='pressure', checksum=pressure['hash'], name='pressure', frame=4, derived=False)
            profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=query, count=3,
                             start_m=[.16, .025, 0.], end_m=[.16, .075, 0.]))
            p = [point['value'] for point in profile['primary']['samples']]
            assert p[0]-p[-1] == pytest.approx(1000*9.81*.05, abs=.02)


@pytest.mark.parametrize('collapse', (False, True), ids=('hydrostatic', 'collapse'))
def test_foundation_atmospheric_tank(tmp_path, collapse):
    from studio.engineering import foam
    from tools.tutorial_models import author

    if '14' not in foam.choices():
        pytest.skip('OpenFOAM Foundation 14 is not installed')
    with Service.blank(tmp_path/'atmospheric-tank') as service:
        author(service, 'tank-release')
        a = Author(service)
        a.prepare()
        study = a.science()['study']
        edges = a.shape['entities']['boundary']
        top = next(edge['number'] for edge in edges if all(abs(edge['bounds'][i]-.16) < 1e-8 for i in (1, 4)))
        bottom = next(edge['number'] for edge in edges if all(abs(edge['bounds'][i]) < 1e-8 for i in (1, 4)))
        a.edit('assign', build=a.shape['build'], kind='spf.outlet', variant='traction', numbers=[bottom],
               fields=dict(p0='75[Pa]'))
        assert 'on the top edge' in str(a.science()['diagnostics'])
        a.call('undo', base=a.base, key=uid())
        a.refresh()
        a.edit('assign', build=a.shape['build'], kind='spf.outlet', variant='traction', numbers=[top],
               fields=dict(p0='75[Pa]'))
        expected_area = .0144 if collapse else .0384
        if not collapse:
            tank = dict(liquid_width=.32, liquid_height=.12, gas_density=1.2, gas_viscosity=1.8e-5,
                        surface_tension=.072, gravity=9.81)
            a.edit('flow-backend', study=study, backend='openfoam', version='14', processes=1, cell_size_m=.01,
                   numerics=dict(linear_tolerance=1e-9, linear_iterations=500, pressure_correctors=3), free_surface=tank)
        assert not a.science()['diagnostics'], a.science()['diagnostics']
        job = run_job(a, 'solve-foam', study=study)
        result, source = job['result'], job['result']['source']
        tank = result['foam']['tank']
        assert tank['vent_boundary'] == top
        assert tank['vent_pressure_Pa'] == 75.
        assert tank['samples'][-1]['liquid_area_m2'] == pytest.approx(expected_area, rel=2e-6)
        blob = service.artifact(dict(version=1, project=service.project, run=job['run'], artifact=source['artifact']))
        with zipfile.ZipFile(io.BytesIO(blob)) as archived:
            vent = tank['vent_source']
            raw = archived.read(next(name for name in archived.namelist() if name.endswith('/'+vent['entry'])))
            assert digest(raw) == vent['checksum']
            with np.load(io.BytesIO(raw)) as data:
                assert data['liquid_m3_s'].shape == (5, 32)
                gas = (data['mixture_m3_s'] - data['liquid_m3_s'])/data['extrusion_depth_m']
        assert [row['vent_flux']['gas_out_m2_s'] for row in tank['samples'][1:]] == pytest.approx(
            np.maximum(gas, 0).sum(axis=1))
        assert [row['vent_flux']['gas_in_m2_s'] for row in tank['samples'][1:]] == pytest.approx(
            -np.minimum(gas, 0).sum(axis=1))
        if collapse:
            assert gas.max() > .0001 and gas.min() < -.0001
            assert tank['samples'][-1]['centroid_m'][0] > .09
        else:
            assert np.abs(gas).max() < 1e-8
            pressure = next(row for row in result['fields'] if row['name'] == 'pressure')
            profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=dict(
                run=job['run'], revision=source['revision'], artifact=source['artifact'], mesh=pressure['mesh'],
                field='pressure', checksum=pressure['hash'], name='pressure', frame=4, derived=False),
                count=3, start_m=[.16, .025, 0.], end_m=[.16, .075, 0.]))
            p = [point['value'] for point in profile['primary']['samples']]
            assert p == pytest.approx(75+1.2*9.81*.04+1000*9.81*np.linspace(.095, .045, 3), abs=.02)


@pytest.mark.parametrize(('collapse', 'vented', 'processes'),
                         [(False, True, 1), (True, False, 1), (True, True, 2)],
                         ids=('vented-hydrostatic', 'closed-collapse', 'vented-collapse-mpi'))
def test_foundation_spatial_free_surface_tank(tmp_path, collapse, vented, processes):
    from studio.engineering import foam

    if '14' not in foam.choices():
        pytest.skip('OpenFOAM Foundation 14 is not installed')
    with Service.blank(tmp_path/'spatial-tank') as service:
        a = Author(service)
        a.edit('component', dimension='3D')
        a.insert('block', w='320[mm]', d='160[mm]', h='80[mm]')
        a.prepare()
        a.interface('spf')
        a.interface('time')
        a.assign('material', [1], rho='1000[kg/m^3]', mu='1e-3[Pa*s]')
        if vented:
            top = next(row['number'] for row in a.shape['entities']['boundary']
                       if all(abs(row['bounds'][i]-.16) < 1e-8 for i in (1, 4)))
            a.edit('assign', build=a.shape['build'], kind='spf.outlet', variant='traction', numbers=[top],
                   fields=dict(p0='25[Pa]'))
        width = .12 if collapse else .32
        study = a.science()['study']
        a.edit('flow-backend', study=study, backend='openfoam', version='14', processes=processes, cell_size_m=.02,
               numerics=dict(linear_tolerance=1e-9, linear_iterations=500, pressure_correctors=3),
               free_surface=dict(liquid_width=width, liquid_height=.12, gas_density=1.2, gas_viscosity=1.8e-5,
                                 surface_tension=.072, gravity=9.81))
        a.edit('configure-time', study=study, interval='30[ms]', outputs=5, substeps=30, bdf='1')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        if collapse and not vented:
            mesh = run_job(a, 'generate-mesh', component=view['component'])
            assert mesh['result']['mesh']['family'] == 'hexahedron'
            assert mesh['result']['foam_mesh']['mesh_check']['status'] == 'passed'
            mesh_packet = render_data(service, Scene(version=1, project=service.project, op='scene', run=mesh['run'],
                                      revision=mesh['revision'], artifact=mesh['result']['artifact']))
            assert b'nativeHexEdges' in mesh_packet
        job = run_job(a, 'solve-foam', study=study)
        result, source = job['result'], job['result']['source']
        assert result['environment']['processes'] == processes
        assert result['mesh']['family'] == 'hexahedron' and result['mesh']['elements'] == 512
        tank = result['foam']['tank']
        assert tank['dimension'] == 3
        samples = tank['samples']
        volume = width*.12*.08
        volumes = [row['liquid_volume_m3'] for row in samples]
        assert volumes == pytest.approx([volume]*6, rel=2e-5 if vented and collapse else 2e-6)
        assert samples[0]['centroid_m'] == pytest.approx([width/2, .06, .04])
        column_grid = tank['column_grid']
        assert column_grid['span_m'] == .08
        widths = np.diff(column_grid['edges_m'])
        assert np.dot(widths, samples[-1]['column_depths_m'])*.08 == pytest.approx(volumes[-1])
        address = dict(run=job['run'], revision=job['revision'], artifact=source['artifact'])
        report = a.call('evaluate-analysis', spec=dict(kind='cells', source=address, frame=2, expressions=['alpha'],
                        view=dict(normal=2, percent=50, index=0, palette='Viridis', edges=True),
                        distribution=dict(index=0, bins=12, threshold=.5)))['cells']
        assert not report['planar'] and report['measure_unit'] == 'm^3'
        assert report['rows'][0]['integral'] == pytest.approx(samples[3]['liquid_volume_m3'])
        assert sum(report['distribution']['intervals']) == pytest.approx(.32*.16*.08)
        assert len(report['section']['polygons']) == 16*8
        assert report['section']['offset'] == pytest.approx(.04)
        packet = render_data(service, Scene(version=1, project=service.project, op='scene', frame=4, **address))
        assert source['field_hash'].encode() in packet
        cut = render_data(service, Scene(version=1, project=service.project, op='scene', frame=4, **address,
                          cut=dict(normal=[0, 0, 1], position=.5)))
        end = 4+int.from_bytes(cut[:4], 'little')
        section = json.loads(cut[4:end])
        assert section['representation'] == 'Linearized hex8 cut'
        assert section['section']['area'] == pytest.approx(.32*.16)
        if collapse and vented:
            assert tank['vent_boundary'] == top
            assert tank['vent_pressure_Pa'] == 25.
            rates = [0.]+[row['vent_flux']['liquid_out_m3_s']-row['vent_flux']['liquid_in_m3_s']
                          for row in samples[1:]]
            observed_loss = volumes[0]-volumes[-1]
            assert observed_loss > 0.
            assert observed_loss == pytest.approx(np.trapezoid(rates, [row['time_s'] for row in samples]),
                                                   abs=2e-9)
            assert samples[-1]['vent_flux']['gas_in_m3_s'] > .001
            assert samples[-1]['vent_flux']['gas_out_m3_s'] > .001
            blob = service.artifact(dict(version=1, project=service.project, run=job['run'], artifact=source['artifact']))
            vent = tank['vent_source']
            with zipfile.ZipFile(io.BytesIO(blob)) as archived:
                raw = archived.read(next(name for name in archived.namelist() if name.endswith('/'+vent['entry'])))
            assert digest(raw) == vent['checksum']
            with np.load(io.BytesIO(raw)) as data:
                assert data['liquid_m3_s'].shape == (5, 64)
                gas = data['mixture_m3_s'] - data['liquid_m3_s']
            assert [row['vent_flux']['gas_in_m3_s'] for row in samples[1:]] == pytest.approx(
                -np.minimum(gas, 0).sum(axis=1))
            assert [row['vent_flux']['gas_out_m3_s'] for row in samples[1:]] == pytest.approx(
                np.maximum(gas, 0).sum(axis=1))
        if collapse:
            assert samples[-1]['centroid_m'][0] > .09
            assert samples[-1]['centroid_m'][1] < .04
        else:
            assert tank['vent_pressure_Pa'] == 25.
            assert samples[-1]['vent_flux']['gas_in_m3_s'] < 1e-7
            assert samples[-1]['centroid_m'] == pytest.approx([.16, .06, .04], abs=1e-7)
            record = next(row for row in result['fields'] if row['name'] == 'pressure')
            query = dict(**address, mesh=record['mesh'], field='pressure', checksum=record['hash'], name='pressure',
                         frame=4, derived=False)
            profile = a.call('evaluate-analysis', spec=dict(kind='profile', source=query, count=3,
                             start_m=[.16, .025, .04], end_m=[.16, .075, .04]))
            p = [point['value'] for point in profile['primary']['samples']]
            assert p == pytest.approx(25+1.2*9.81*.04+1000*9.81*np.linspace(.095, .045, 3), abs=.02)


@pytest.mark.parametrize(('version', 'transient'), [('14', False), ('13', True)],
                         ids=('stationary-14-mpi', 'transient-13-mpi'))
def test_foundation_conforming_spatial_flow_domains(tmp_path, version, transient):
    from studio.engineering import foam
    from studio.core.backends.openfoam import dicts

    if version not in foam.choices():
        pytest.skip(f'OpenFOAM Foundation {version} is not installed')
    with Service.blank(tmp_path/'split-channel') as service:
        a = Author(service)
        a.edit('component', dimension='3D')
        left = a.insert('block', w='40[mm]', d='10[mm]', h='10[mm]')
        right = a.insert('block', x='40[mm]', w='40[mm]', d='10[mm]', h='10[mm]')
        a.insert('union', input=[left, right], interior=True)
        a.prepare()
        a.interface('spf')
        a.interface('time' if transient else 'stationary')
        domains = sorted(a.shape['entities']['domain'], key=lambda row: row['bounds'][0])
        assert len(domains) == 2
        first, second = [row['number'] for row in domains]
        a.assign('material', [first, second], rho='1000[kg/m^3]', mu='1e-3[Pa*s]')
        boundaries = a.shape['entities']['boundary']

        def aligned(axis, position):
            return [row['number'] for row in boundaries if np.allclose(
                [row['bounds'][axis], row['bounds'][axis+3]], position, atol=1e-8, rtol=0)]

        shared, = aligned(0, .04)
        assert next(row for row in boundaries if row['number'] == shared)['up'] == sorted([first, second])
        a.assign('spf.inlet', aligned(0, 0.), U0='.002[m/s]')
        a.assign('spf.outlet', aligned(0, .08), p0='0[Pa]')
        a.assign('spf.symmetry', aligned(2, 0.)+aligned(2, .01))
        study = a.science()['study']
        a.edit('flow-backend', study=study, backend='openfoam', version=version, processes=2, cell_size_m=.0025)
        if transient:
            a.edit('configure-time', study=study, interval='200[ms]', outputs=3, substeps=4, bdf='1')
        assert not a.science()['diagnostics'], a.science()['diagnostics']
        job = run_job(a, 'solve-foam', study=study)
        result = job['result']
        assert result['environment']['processes'] == 2
        assert result['mesh']['family'] == 'tetrahedron'
        assert result['foam']['mesh_check']['status'] == 'passed'
        balance = result['foam']['flow_balance']
        exchange, = balance['interfaces']['rows']
        assert (exchange['a'], exchange['b']) == tuple(sorted([first, second]))
        direction = 1 if first < second else -1
        flow = direction*exchange['net_a_to_b']
        assert flow == pytest.approx(2e-7, abs=2e-12)
        assert sum(row['outward'] < 0 for row in balance['boundaries']) == 1
        np.testing.assert_allclose(sorted(row['outward'] for row in balance['boundaries']), [-flow, flow], atol=2e-12)
        if transient:
            assert [frame['source']['quantity']['time_s'] for frame in result['series']] == pytest.approx([.2, .4, .6])
            for frame in result['series']:
                sample, = frame['foam_balance']['interfaces']['rows']
                assert direction*sample['net_a_to_b'] == pytest.approx(flow, abs=2e-11)
            assert len({frame['foam_balance']['interfaces']['phi_sha256'] for frame in result['series']}) == 3
        else:
            assert balance['pressure_drop_Pa'] == pytest.approx(.0192, rel=.35)
        source = result['source']
        blob = service.artifact(dict(version=1, project=service.project, run=job['run'], artifact=source['artifact']))
        if transient:
            address = dict(run=job['run'], revision=job['revision'], artifact=source['artifact'])
            spec = dict(kind='foam-domain-flow', source=address, domains=[exchange['a'], exchange['b']])
            history = a.call('evaluate-analysis', spec=spec)
            assert history['native_flow']['unit'] == 'm^3/s'
            assert history['time_statistics']['integral'] == pytest.approx(direction*flow*.4, abs=2e-12)
            for reading, frame in zip(history['samples'], result['series'], strict=True):
                assert reading['native_inputs']['phi'] == frame['foam_balance']['interfaces']['phi_sha256']
                assert reading['coordinate'] == frame['source']['quantity']['time_s']
            with pytest.raises(Error, match='foam-domain-selection'):
                a.call('evaluate-analysis', spec=dict(spec, domains=list(reversed(spec['domains']))))
            wall = result['foam'].get('wall', {})
            if wall.get('status') == 'available' and len(wall.get('frames', ())) > 1:
                query = dict(kind='wall', source=address, boundary=wall['boundaries'][0]['boundary'], quantity='shear')
                target, = a.call('wall-analysis-sources', spec=query)['targets']
                assert target['source'] == address
                assert target['frames'] == [{key: frame[key] for key in ('frame', 'time_s')} for frame in wall['frames']]
                all_times, = a.call('wall-analysis-sources', spec=dict(query, history=True))['targets']
                assert all_times['frames'] == [dict(frame=None, time_s=source['quantity']['time_s'])]
                with pytest.raises(Error, match='wall-quantity-unavailable'):
                    a.call('wall-analysis-sources', spec=dict(query, boundary=shared))
        faces_source = balance['interfaces']['face_source']
        with zipfile.ZipFile(io.BytesIO(blob)) as archived:
            raw = archived.read('work/std1/sol_0_0/'+faces_source['entry'])
        assert digest(raw) == faces_source['checksum']
        native = tmp_path/'split-channel'/job['attempt']/'std1'/'sol_0_0'/'foam'
        mesh = native/'constant'/'polyMesh'
        zones = dicts.read_cell_zones(mesh/'cellZones')
        assert set(zones) == {f'dom{first}', f'dom{second}'}
        owner = dicts.read_list(mesh/'owner', 1, np.int64)
        neighbour = dicts.read_list(mesh/'neighbour', 1, np.int64)
        assert f'bnd{shared}' not in [patch['name'] for patch in dicts.read_boundary(mesh/'boundary')]
        faces = np.flatnonzero(np.isin(owner[:len(neighbour)], zones[f'dom{exchange["a"]}']) &
                               np.isin(neighbour, zones[f'dom{exchange["b"]}']))
        phi = native/result['foam']['time_directory']/'phi'
        flux, uniform = dicts.read_internal_field(phi, 1)
        assert uniform is None and len(faces) == exchange['faces']
        assert exchange['net_a_to_b'] == pytest.approx(flux[faces].sum(), abs=1e-15)
        assert balance['interfaces']['phi_sha256'] == digest(phi.read_bytes())
        with np.load(io.BytesIO(raw)) as data:
            np.testing.assert_array_equal(data['faces'], faces)
            np.testing.assert_array_equal(data['phi_m3_s'], flux[faces])
            np.testing.assert_array_equal(data['a_to_b_sign'], np.ones(len(faces), dtype=int))
            np.testing.assert_array_equal(data['domain_pairs'], [[exchange['a'], exchange['b']]])
            np.testing.assert_array_equal(data['pair_offsets'], [0, len(faces)])


def test_foundation_spherical_capillary_drop(tmp_path):
    from studio.engineering import foam

    if '14' not in foam.choices():
        pytest.skip('OpenFOAM Foundation 14 is not installed')
    radius, tension = .012, .072
    center = [.0203, .0192, .0211]
    volume = 4*np.pi*radius**3/3
    with Service.blank(tmp_path/'capillary-drop') as service:
        a = Author(service)
        a.edit('component', dimension='3D')
        a.insert('block', w='40[mm]', d='40[mm]', h='40[mm]')
        a.prepare()
        a.interface('spf')
        a.interface('time')
        a.assign('material', [1], rho='1000[kg/m^3]', mu='1e-3[Pa*s]')
        study = a.science()['study']
        settings = dict(study=study, backend='openfoam', version='14', processes=2, cell_size_m=.00125,
                        numerics=dict(linear_tolerance=1e-9, linear_iterations=500, pressure_correctors=3))
        drop = dict(gas_density=1.2, gas_viscosity=1.8e-5, surface_tension=tension, gravity=0.)
        a.edit('flow-backend', **settings, free_surface=dict(drop, initial_drop=dict(center_m=[.005,.02,.02], radius_m=radius)))
        assert any('whole initial droplet' in line for line in a.science()['diagnostics'])
        a.edit('flow-backend', **settings, free_surface=dict(drop, initial_drop=dict(center_m=center, radius_m=radius)))
        a.edit('configure-time', study=study, interval='2[ms]', outputs=3, substeps=10, bdf='1')
        view = a.science()
        assert not view['diagnostics'], view['diagnostics']
        job = run_job(a, 'solve-foam', study=study)
        result, source = job['result'], job['result']['source']
        assert result['mesh']['elements'] == 32768
        tank = result['foam']['tank']
        assert tank['initial_drop_volume_m3'] == pytest.approx(volume)
        assert tank['capillary_reference_Pa'] == pytest.approx(12.)
        volumes = [row['liquid_volume_m3'] for row in tank['samples']]
        drops = [row['phase_pressure_difference_Pa'] for row in tank['samples'][1:]]
        speeds = [row['peak_cell_speed_m_s'] for row in tank['samples'][1:]]
        print('capillary drop', volumes, drops, speeds)
        assert volumes[0] == pytest.approx(volume, rel=.0005)
        assert volumes[-1] == pytest.approx(volumes[0], rel=1e-6)
        # Native VOF curvature retains a measurable bias on this grid.
        np.testing.assert_allclose(drops, [12.]*3, rtol=.2, atol=0)
        assert tank['samples'][-1]['centroid_m'] == pytest.approx(center, abs=5e-5)
        blob = service.artifact(dict(version=1, project=service.project, run=job['run'], artifact=source['artifact']))
        with zipfile.ZipFile(io.BytesIO(blob)) as archived:
            raw = archived.read(next(name for name in archived.namelist() if name.endswith('/cells.npz')))
        assert digest(raw) == result['foam']['cell_hash']
        with np.load(io.BytesIO(raw)) as cell:
            pressure, phase = cell['pressure_Pa'], cell['liquid_fraction']
            native_jump = pressure[phase>=.95].mean()-pressure[phase<=.05].mean()
            assert native_jump == pytest.approx(drops[-1], abs=1e-10)
            assert np.linalg.norm(cell['velocity_m_s'], axis=1).max() == pytest.approx(speeds[-1])
        assert max(speeds) < .25


def test_foundation_spatial_graded_block_duct(tmp_path):
    from studio.engineering import foam

    if "14" not in foam.choices():
        pytest.skip("OpenFOAM Foundation 14 is not installed")
    path = tmp_path/"graded-square-duct"
    length = .20
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("guided-model", dimension="3D", interfaces=["spf"], study="stationary")
        a.insert("block", w="200[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000[kg/m^3]", mu="0.001[Pa*s]")
        inlet, outlet = ([row["number"] for row in a.shape["entities"]["boundary"] if np.allclose(
            [row["bounds"][0], row["bounds"][3]], x, rtol=0, atol=1e-8)] for x in (0., length))
        assert len(inlet) == len(outlet) == 1
        a.edit("assign", build=a.shape["build"], kind="spf.inlet", numbers=inlet,
               variant="pressure", fields=dict(p0="0.1[Pa]"))
        a.assign("spf.outlet", outlet, p0="0[Pa]")
        view = a.science()
        grid = dict(nx=64, ny=20, nz=24, expansion_y=3., expansion_z=4.)
        config = dict(study=view["study"], backend="openfoam", version="14", processes=2,
                      numerics=dict(iterations=1200, residual_tolerance=1e-8, relaxation=.7))
        with pytest.raises(Error, match="even-z-distribution-required"):
            a.edit("flow-backend", **config, distribution=dict(grid, nz=23))
        a.edit("flow-backend", **config, distribution=grid)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert view["foam"]["distribution"] == grid
        job = run_job(a, "solve-foam", study=view["study"])
        qualify_spatial_graded_duct(service, job, grid)


def qualify_spatial_graded_duct(service, job, grid):
    from studio.core.backends.openfoam.convert import _read_field
    from studio.core.backends.openfoam.polymesh import PolyMesh

    length, width, density, viscosity = .20, .01, 1000., .001
    result = job["result"]
    assert result["convergence"] == "converged"
    assert result["mesh"]["family"] == "hexahedron"
    report = result["foam"]
    assert report["mesh_check"]["status"] == "passed"
    source = result["source"]
    assert service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
    case = service.root/job["attempt"]/"std1"/"sol_0_0"/"foam"
    mesh = PolyMesh(case)
    assert mesh.n_cells == grid["nx"]*grid["ny"]*grid["nz"]
    for axis, count, ratio in ((1, grid["ny"], grid["expansion_y"]), (2, grid["nz"], grid["expansion_z"])):
        vertices = np.sort(mesh.points[:, axis])
        exact_planes = vertices[np.r_[True, np.diff(vertices) > 1e-9*width]]
        sizes = np.diff(exact_planes)
        assert len(sizes) == count
        np.testing.assert_allclose(sizes, sizes[::-1], rtol=1e-10)
        assert sizes.max()/sizes.min() == pytest.approx(ratio, rel=1e-10)
    output = case/report["time_directory"]
    pressure = density*_read_field(str(output/"p"), 1, mesh.n_cells)
    velocity = _read_field(str(output/"U"), 3, mesh.n_cells)
    centres = mesh.cell_centres
    interior = (centres[:, 0] > length*.35) & (centres[:, 0] < length*.65)
    volume = np.prod(np.ptp(mesh.points[mesh.hexes], axis=1), axis=1)[interior]
    x = centres[interior, 0]
    gradient = -np.polyfit(x, pressure[interior], 1, w=np.sqrt(volume))[0]
    # Separation of variables for laminar, fully developed flow in a square no-slip duct.
    odd = np.arange(1, 80, 2)
    factor = (1-192/np.pi**5*np.sum(np.tanh(odd*np.pi/2)/odd**5))/12
    expected = factor*gradient*width**2/viscosity
    mean = np.average(velocity[interior, 0], weights=volume)
    assert mean == pytest.approx(expected, rel=.012)
    assert np.max(abs(velocity[interior, 1:])) < .01*mean
    balance = report["flow_balance"]
    ports = [row["outward"] for row in balance["boundaries"]]
    assert abs(sum(ports)) < 1e-10
    if "foamPostProcess" in job["intent"]["profile"]:
        wall = report["wall"]
        address = {key: source[key] for key in ("run", "revision", "artifact")}
        query = dict(kind="wall", source=address, quantity="shear", boundary=wall["boundaries"][0]["boundary"])
        a = Author(service)
        whole = a.call("evaluate-analysis", spec=query)
        original = whole["faces"]
        centres = np.asarray(original["centre_m"])[:, 0]
        lower, upper = np.unique(centres.round(14))[[24, 38]]
        lower = float(centres[np.argmin(abs(centres-lower))])
        upper = float(centres[np.argmin(abs(centres-upper))])
        band = dict(axis="x", lower_m=lower, upper_m=upper)
        selected = a.call("evaluate-analysis", spec=dict(query, band=band))
        keep = (centres >= lower) & (centres <= upper)
        assert 1 < keep.sum() < len(centres)
        area = np.asarray(original["measure"])[keep]
        assert selected["band"] == band and selected["count"] == keep.sum()
        assert selected["face_hash"] == whole["face_hash"] == wall["face_hash"]
        assert selected["measure"] == pytest.approx(area.sum())
        assert selected["statistics"]["mean"] == pytest.approx(np.average(np.asarray(original["values"])[keep], weights=area))
        assert selected["faces"]["native_face"] == np.asarray(original["native_face"])[keep].tolist()
        ids, frequencies = np.unique(np.asarray(selected["mesh"]["faces"])[:, 0], return_counts=True)
        np.testing.assert_array_equal(ids, np.arange(1, selected["count"]+1))
        np.testing.assert_array_equal(frequencies, np.full(selected["count"], 2))
        with pytest.raises(Error, match="wall-face-range-empty"):
            a.call("evaluate-analysis", spec=dict(query, band=dict(axis="x", lower_m=length, upper_m=2*length)))
    print("Graded square duct", job["run"], mesh.n_cells, gradient, mean, expected, ports, flush=True)
