"""Open-ended thick cylinder. Positive tensile hoop stress, no axial load."""
import json

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


def check_open_tube(a, job):
    result = job["result"]
    source = result["source"]
    stress = next(f for f in result["fields"] if f["name"] == "stress")
    assert stress["components"] == ["Radial", "Axial", "Hoop", "Radial–axial shear"]
    query = dict(run=job["run"], artifact=source["artifact"], revision=job["revision"])
    spec = dict(kind="profile", count=41, start_m=[.01,.015,0], end_m=[.02,.015,0],
                source=dict(**query, checksum=stress["hash"], mesh=stress["mesh"],
                            name="Hoop", field="stress", derived=False))
    profile = a.call("evaluate-analysis", spec=spec)["primary"]
    actual = np.array([p["value"] for p in profile["samples"]])
    # Lamé solution, inner/outer radii 10/20 mm, internal pressure 3 MPa.
    expected = 1e6 + 400/np.linspace(.01,.02,41)**2
    np.testing.assert_allclose(actual, expected, rtol=.005)
    for name in ("small_strain", "green_strain"):
        field = next(f for f in result["fields"] if f["name"] == name)
        spec["source"].update(checksum=field["hash"], field=name, derived=True)
        profile = a.call("evaluate-analysis", spec=spec)["primary"]
        hoop = (.75e6 + 500/np.linspace(.01, .02, 41)**2)/200e9
        if name == "green_strain":
            hoop += .5*hoop**2
        np.testing.assert_allclose([p["value"] for p in profile["samples"]], hoop, rtol=.001)
    addr = dict(version=1, project=a.s.project, run=job["run"], artifact=source["artifact"])
    with solution_archive(a.s.artifact(addr), source) as sol:
        xyz = sol.topo.nodes*sol.scale
        r, axial, _ = xyz.T
        data = sol.arrays(0)
        vector = data["displacement"]
        np.testing.assert_allclose(vector[:,0], (.75e6*r+500/r)/200e9, atol=5e-11)
        np.testing.assert_allclose(vector[:,1], -.5e6*axial/200e9, atol=5e-11)
        radial, y, hoop, shear = data["stress"][:,:4].T
        np.testing.assert_allclose(radial, 1e6-400/r**2, atol=4e4)
        np.testing.assert_allclose(hoop, 1e6+400/r**2, atol=1.5e4)
        assert np.max(np.abs([y, shear])) < 1.5e4
    evaluation = dict(field="stress", name="Hoop", checksum=stress["hash"], derived=False)
    for scale in (1., "auto"):
        scene = Scene(op="scene", **addr, revision=job["revision"], evaluation=evaluation,
                      deformation=dict(scale=scale, outline=True))
        packet = render_data(a.s, scene)
        end = 4 + int.from_bytes(packet[:4], "little")
        manifest = json.loads(packet[4:end])
        assert manifest["referenceLines"] > 0 and manifest["deformationField"] == "displacement"
        factor = manifest["deformationFactor"]
        assert factor == pytest.approx(.003/np.linalg.norm(vector,axis=1).max() if scale == "auto" else 1.)
        points = np.frombuffer(packet, "<f8", xyz.size, end).reshape(xyz.shape)
        np.testing.assert_allclose(points, xyz+factor*vector, atol=1e-14)


def test_open_tube(tmp_path):
    path = tmp_path/"tube"
    with Service.blank(path) as s:
        a = Author(s)
        a.edit("component", dimension="2Daxi")
        a.interface("solid")
        for kinematics in ("plane-stress", "finite-deformation"):
            with pytest.raises(Error, match="unsupported-kinematics"):
                a.edit("configure-solid", kinematics=kinematics)
        a.insert("rectangle", x="10[mm]", w="10[mm]", h="30[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material",[1], E="200[GPa]", nu=".25", rho="7850")
        a.edit("assign", kind="solid.bload", variant="pressure", numbers=[1],
               build=a.shape["build"], fields=dict(p="3[MPa]"))
        assert "axial displacement" in str(a.science()["diagnostics"])
        a.edit("assign", kind="solid.disp", variant="y", numbers=[2],
               build=a.shape["build"], fields=dict(uy="0"))
        a.assign("mesh.size", hmax="1[mm]", hmin=".1[mm]", hcurve=".3")
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a,"generate-mesh",component=view["component"])
        job = run_job(a,"compute",study=view["study"],mesh=mesh["run"])
    with Service(path) as s:
        a = Author(s)
        check_open_tube(a, a.call("run", run=job["run"]))


def test_axis_of_solid(tmp_path):
    with Service.blank(tmp_path/"rod") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("solid")
        a.insert("rectangle", w="10[mm]", h="30[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material",[1], E="200[GPa]", nu=".25", rho="7850")
        a.assign("solid.roller", [2])
        a.assign("solid.bload", [3], Fx="0", Fy="1[MPa]")
        a.size("2[mm]")
        assert "radius zero" in str(a.science()["diagnostics"])
        a.assign("solid.symmetry", [1])
        info = a.science()
        assert not info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        stress = job["result"]["statistics"]["stress"]
        for name, limits in stress.items():
            expected = 1e6 if name == "Axial" else 0.
            for key in ("minimum", "maximum"):
                assert limits[key] == pytest.approx(expected, abs=2)
        result = a.call("run", run=job["run"])["result"]
        for name, expected in (("Hoop", -1.25e-6), ("Axial", 5e-6), ("Radial", -1.25e-6)):
            limits = result["statistics"]["small_strain"][name]
            for key in ("minimum", "maximum"):
                assert limits[key] == pytest.approx(expected, abs=2e-10)
