"""Smitc stationary plate controls, with legacy dimensions and tolerances."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from tests.test_plate import A, H, Q, stiffness


@pytest.mark.parametrize("edge", ["clamped", "simple"])
def test_square(tmp_path, edge):
    project = tmp_path/"plate"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("plate")
        a.insert("rectangle", w="1[m]", h="1[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700")
        a.assign("plate.load", [1], q="1[kPa]")
        a.assign("plate."+edge, [1,2,3,4])
        assert "thickness" in str(a.science()["diagnostics"])
        lemm = a.assign("plate.lemm", h="10[mm]")
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        assert mesh["result"]["asset"]["order"] == 1
        cases = []
        for h in ([H, 2*H] if edge == "clamped" else [H]):
            if h != H:
                a.assign("plate.lemm", node=lemm, h=str(h))
            cases.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))
    with Service(project) as service:
        a = Author(service)
        values = []
        for job in cases:
            result = a.call("run", run=job["run"])["result"]
            assert [r["unit"] for r in result["fields"]] == ["m", "rad", "rad", "1/m", "N", "Pa", "Pa", "J/m^2"]
            if edge == "simple":
                check_moments(a, job, result)
            values.append(result["statistics"]["deflection"]["deflection"]["maximum"])
        exact = (.001265 if edge == "clamped" else .004062)*Q*A**4/stiffness()
        print(edge, values, exact, flush=True)
        assert values[0] == pytest.approx(exact, rel=.015)
        if edge == "clamped":
            assert values[0]/values[1] == pytest.approx(8., rel=.01)


def test_prescribed_tip(tmp_path):
    from web.scene import Scene, render_data
    project = tmp_path/"strip"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("plate")
        a.insert("rectangle", w="1[m]", h="0.2[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="70[GPa]", nu="0", rho="2700")
        a.assign("plate.lemm", h="10[mm]")
        a.assign("plate.clamped", [1])
        node = a.assign("plate.disp", [4], w0="2[mm]")
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        addr = dict(version=1, project=service.project, op="scene", revision=a.base, run=mesh["run"],
                    artifact=mesh["result"]["artifact"])
        assert render_data(service, Scene(**addr, metric="quality"))
        def solve():
            return run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        bend = solve()
        a.edit("assign", build=a.shape["build"], node=node, kind="plate.disp", variant="thx", numbers=[4],
               fields=dict(thx0="0.005[rad]"))
        rotate = solve()
    with Service(project) as service:
        for job in [bend, rotate]:
            result = Author(service).call("run", run=job["run"])["result"]
            data = result["statistics"]
            maximum = data["deflection"]["deflection"]["maximum"]
            print(maximum, data["rotation_x"]["rotation_x"]["maximum"])
            if job == bend:
                assert maximum == pytest.approx(.002, rel=1e-9)
            else:
                assert data["rotation_x"]["rotation_x"]["maximum"] == pytest.approx(.005, rel=1e-9)
                assert maximum == pytest.approx(.0025, rel=.01)
            assert render_data(service, Scene(version=1, project=service.project, op="scene",
                               revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))


@pytest.mark.parametrize("edge", ["simple", "clamped"])
def test_plate_modes(tmp_path, edge):
    import math
    from tests.test_plate import RHO
    from studio.engineering.contracts import Error
    from web.scene import Scene, render_data
    project = tmp_path/"modes"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("plate")
        a.insert("rectangle", w="1[m]", h="1[m]")
        a.prepare()
        a.interface("eigen")
        study = a.science()["study"]
        with pytest.raises(Error, match="unloaded-plate-required"):
            a.edit("configure-eigen", study=study, modes=4, shift="0", analysis="buckling")
        a.edit("configure-eigen", study=study, modes=4, shift="0[Hz]")
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700")
        a.assign("plate."+edge, [1,2,3,4])
        law = a.assign("plate.lemm", h="10[mm]")
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        jobs = [run_job(a, "compute", study=study, mesh=mesh["run"])]
        if edge == "simple":
            a.assign("plate.lemm", node=law, h="20[mm]")
            jobs.append(run_job(a, "compute", study=study, mesh=mesh["run"]))
    with Service(project) as service:
        frequencies = []
        for job in jobs:
            result = Author(service).call("run", run=job["run"])["result"]
            series = result["series"]
            assert len(series) == 4
            check_shape(service, job, 0)
            frequencies.append([row["source"]["quantity"]["frequency_Hz"] for row in series])
            print(edge, frequencies[-1], flush=True)
            for i,row in enumerate(series):
                assert row["fields"][0]["unit"] == "a.u."
                packet = render_data(service, Scene(version=1, project=service.project, op="scene",
                                    revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"], frame=i))
                assert row["source"]["field_hash"].encode() in packet
        f0 = math.sqrt(stiffness()/(RHO*H))/A**2
        if edge == "simple":
            assert frequencies[0] == pytest.approx([math.pi/2*f0*k for k in (2,5,5,8)], rel=.01)
            assert frequencies[1][0]/frequencies[0][0] == pytest.approx(2., rel=.01)
        else:
            assert frequencies[0][0] == pytest.approx(35.99/(2*math.pi)*f0, rel=.015)


def check_shape(service, job, frame=None):
    import json
    import struct
    import numpy as np
    from studio.engineering.contracts import Error
    from web.scene import Scene, render_data

    result = job["result"]
    source = (result["series"][frame] if frame is not None else result)["source"]
    def project(shape):
        request = Scene(version=1, project=service.project, op="scene", revision=job["revision"],
                        run=job["run"], artifact=source["artifact"], frame=frame, deformation=shape)
        packet = render_data(service, request)
        size, = struct.unpack("<I", packet[:4])
        info = json.loads(packet[4:4+size])
        assert info["source"] == source
        points = np.frombuffer(packet, "<f8", offset=4+size, count=3*info["points"]).reshape(-1, 3)
        return info, points

    _, flat = project(None)
    info, bent = project(dict(scale="auto", outline=True))
    assert info["deformationField"] == ("plate_mode" if frame is not None else "deflection")
    assert info["referenceLines"] > 0 and len(bent) > len(flat)
    np.testing.assert_array_equal(bent[:len(flat), :2], flat[:, :2])
    assert np.abs(bent[:, 2]).max() == pytest.approx(.1*np.ptp(flat, axis=0).max())
    assert not bent[len(flat):, 2].any()
    with pytest.raises(Error, match="deformation-unavailable"):
        project(dict(scale=1, phase_deg=90))

def check_moments(a, job, result):
    # Odd terms of the Navier sine series for uniform pressure, evaluated at the centre.
    m = np.arange(1., 200, 2)
    n = m[:, None]
    coeff = np.sin(np.pi*m/2)*np.sin(np.pi*n/2)/(m*n*(m*m+n*n)**2)
    exact = -16*Q*A*A/np.pi**4*np.sum(coeff*(m*m+.3*n*n))
    f = next(item for item in result["fields"] if item["name"] == "plate_moment")
    for axis in ("xx", "yy"):
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      field=f["name"], name=axis, derived=True, mesh=f["mesh"], checksum=f["hash"])
        spec = dict(kind="profile", source=source, start_m=[A/2, 0, 0], end_m=[A/2, A, 0], count=3)
        centre = a.call("evaluate-analysis", spec=spec)["primary"]["samples"][1]["value"]
        print(axis, centre, exact)
        assert centre == pytest.approx(exact, rel=.02)


def test_bending():
    from studio.engineering import fields, plate
    deck = ('Procedure = "Smitc" "SmitcSolver"\nMaterial 1\n Youngs Modulus = Real 12\n'
            ' Poisson Ratio = Real 0\n Thickness = Real 1\nEnd\n')
    assert plate.material(deck, fields.material_constant) == (12, 0, 1)
    for bad in (deck*2, deck.replace("Real 0", "Real .5"), deck.replace("Real 1\n", "Real -1\n"),
                deck.replace("SmitcSolver", "Other")):
        assert plate.material(bad, fields.material_constant) is None
    g = np.array([[[1., 2.], [4., 0.]], [[0., 1.], [-1., 0.]]])
    r = plate.bending(g, 12, 0, 1)
    np.testing.assert_allclose(r["plate_moment"], [[1., 0., 3.], [0., 0., 0.]])
    np.testing.assert_allclose(r["plate_top"], -r["plate_bottom"])
    np.testing.assert_allclose(r["plate_bending_energy"], [9.5, 0.])
    vm = plate.invariants("plate_top", r["plate_top"])["von Mises stress"]
    np.testing.assert_allclose(vm, [6*np.sqrt(28), 0])
