"""Solve the editable engineering lessons and check their native Elmer fields."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from tools.tutorial_models import TUTORIALS, author


def field(project, name, frame=1):
    from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
    from vtkmodules.util.numpy_support import vtk_to_numpy

    source, = project.glob(f"*/std1/sol_0_0/results/case_t{frame:04d}.vtu")
    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(source))
    reader.Update()
    grid = reader.GetOutput()
    xyz = vtk_to_numpy(grid.GetPoints().GetData())
    values = vtk_to_numpy(grid.GetPointData().GetArray(name))
    assert np.isfinite(values).all()
    return grid, xyz, values


def check_sink(project):
    grid, xyz, temp = field(project, "temperature")
    length = power = 0.
    for i in range(grid.GetNumberOfCells()):
        if grid.GetCellType(i) != 21:  # VTK_QUADRATIC_EDGE
            continue
        edge = grid.GetCell(i)
        a, b, c = (edge.GetPointId(j) for j in range(3))
        if abs(xyz[c, 1]) < 1e-9:  # heated base
            continue
        dl = np.linalg.norm(xyz[b] - xyz[a])
        length += dl
        power += 40 * dl * ((temp[a] + temp[b] + 4 * temp[c]) / 6 - 293.15)
    assert length == pytest.approx(.300)
    assert power == pytest.approx(480., rel=1e-5)


def check_bracket(project):
    _, xyz, u = field(project, "displacement")
    tip = u[np.isclose(xyz[:, 0], .12), 1]
    assert tip.mean() == pytest.approx(-2.10e-6, rel=.02)
    for y in (.015, .065):
        fixed = np.isclose(np.hypot(xyz[:, 0] - .012, xyz[:, 1] - y), .005)
        assert fixed.sum() > 4 and np.abs(u[fixed]).max() < 1e-10


def check_link(project):
    _, xyz, temp = field(project, "temperature")
    _, _, potential = field(project, "potential")
    assert potential[np.isclose(xyz[:, 0], .14)] == pytest.approx(.02)
    assert temp.max() == pytest.approx(307.25, abs=1e-3)
    # With constant material properties and insulated side walls, the
    # potential-temperature relation holds even around the bores.
    rise = 58e6 * potential * (.02 - potential) / (2 * 400)
    np.testing.assert_allclose(temp - 300, rise, rtol=0, atol=1e-3)


def check_splitter(project):
    _, xyz, v = field(project, "velocity")

    def flux(x, centre, width):
        mask = np.isclose(xyz[:, 0], x) & (np.abs(xyz[:, 1] - centre) <= width/2 + 1e-9)
        y = xyz[mask, 1]
        order = np.argsort(y)
        u = v[mask, 0][order]
        assert len(u) >= 10 and np.ptp(y) == pytest.approx(width)
        # Exact signed integral of the linear edge interpolant.
        return np.dot(np.diff(y[order]), (u[1:] + u[:-1])/2)

    inlet = flux(0., 0., .012)
    upper, lower = (flux(.18, y, .006) for y in (.030, -.030))
    assert upper == pytest.approx(lower, rel=.002)
    assert upper + lower == pytest.approx(inlet, rel=.002)
    assert inlet == pytest.approx(1.94e-4, rel=.02)


def check_bushing(project):
    _, xyz, voltage = field(project, "potential")
    r, z, _ = xyz.T
    assert voltage[np.isclose(r, .010)] == pytest.approx(10000.)
    assert voltage[np.isclose(r, .054)] == pytest.approx(0.)
    # Compare the nearly cylindrical centre to the long-coax limit.
    centre = np.abs(z) < .005
    assert centre.sum() > 100
    limit = 10000 * np.log(.040 / r[centre]) / np.log(4)
    np.testing.assert_allclose(voltage[centre], limit, rtol=0, atol=3)
    end = (np.abs(z) > .080) & (np.abs(r - .02) < .0005)
    assert end.sum() > 5 and voltage[end].mean() > 5300


def check_silencer(project):
    for frame, freq in enumerate((100, 200, 286, 350, 450, 572, 650), 1):
        _, xyz, p = field(project, "pressure wave", frame)
        amplitude = np.linalg.norm(p[:, :2], axis=1)

        def section(length, area_ratio):
            phase = 2 * np.pi * freq * length / 343.2
            c, s = np.cos(phase), 1j * np.sin(phase)
            return np.array([[c, s / area_ratio], [s * area_ratio, c]])

        # Plane waves with a matched load. The 2D solution also includes
        # evanescent modes at the two area changes.
        pair = section(.15, 1) @ section(.30, 3) @ section(.15, 1) @ [1, 1]
        assert amplitude[xyz[:, 0] < 1e-9] == pytest.approx(1.)
        assert amplitude[xyz[:, 0] > .599999].mean() == pytest.approx(1 / abs(pair[0]), rel=.08)


@pytest.mark.parametrize("key,check", [("heat-sink", check_sink), ("bracket", check_bracket),
                                       ("silencer", check_silencer), ("copper-link", check_link),
                                       ("bushing", check_bushing), ("splitter", check_splitter)])
def test_engineering_lesson(tmp_path, key, check):
    project = tmp_path / key
    assert TUTORIALS[key].category == "Engineering tutorials"
    with Service.blank(project) as service:
        author(service, key)
        editor = Author(service)
        view = editor.science()
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        check(project)


def test_offset_light_guide(tmp_path):
    """Two neutral spectral bands, independent detector and energy balance checks."""
    with Service.blank(tmp_path/"light-guide") as service:
        author(service, "light-guide")
        editor = Author(service)
        info = editor.science()
        job = run_job(editor, "trace-rays", study=info["study"])
        report = job["result"]["optical"]
        balance = report["balance"]
        assert abs(balance["closure_W"]) < 1e-10
        assert balance["numerically_lost_W"] == balance["event_limited_W"] == 0
        assert balance["volume_absorbed_W"] == pytest.approx(0., abs=1e-12)
        reading, = report["detectors"]
        assert reading["area_m2"] == pytest.approx(.012 * .008)
        assert reading["power"] == pytest.approx(.622, abs=.006)
        assert reading["power"] + balance["surface_absorbed_W"] == pytest.approx(1., abs=1e-10)
        source = dict(run=job["run"], artifact=job["result"]["artifact"])
        spectrum = editor.call("optical-spectrum", **source, detector=0)
        assert spectrum["wavelengths_nm"] == [450, 630]
        np.testing.assert_allclose(report["emitted_W"], [.6, .4], atol=1e-10, rtol=0)
        efficiency = np.array(spectrum["band_W"]) / report["emitted_W"]
        sigma = np.array(spectrum["band_se_W"]) / report["emitted_W"]
        assert abs(efficiency[0] - efficiency[1]) < 5 * sum(sigma)
        volume = editor.call("optical-volume", **source, quantity="fluence_rate")
        assert volume["shape"] == [80, 33, 8]
        rate = np.reshape(volume["mean"], volume["shape"])
        assert rate[1, 3, 4] > 0 and rate[78, 27, 4] > 0
        assert rate[1, 27, 4] == rate[78, 3, 4] == 0
