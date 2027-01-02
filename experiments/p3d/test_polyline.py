"""A profile must pass through all specified turns, also after reopening."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
from studio.engineering.fields import polyline_points, sampled_path_coverage
from studio.engineering.service import Service


def test_vertex_samples():
    a, b, c = [0,0,0], [0,0,4], [3,0,4]
    distances, points, vertices = polyline_points(a, [b,c], a, 13)
    np.testing.assert_allclose(distances, np.arange(13))
    assert vertices == [0,4,7,12]
    np.testing.assert_allclose(points[vertices], [a,b,c,a])
    for via in ([a], [b,b], [c], [b,a,b]):
        with pytest.raises(Error, match="analysis-polyline"):
            polyline_points(a, via, c, 4)


def test_profile_coverage_only_connects_valid_samples():
    distances = [0., .01, .02, .035, .055, .075, .1]
    values = [2., 3., None, 4., 5., None, 6.]
    samples = [dict(distance_m=d, value=v) for d, v in zip(distances, values, strict=True)]
    coverage = sampled_path_coverage(samples)
    assert coverage["length_m"] == .1
    assert coverage["sampled_m"] == pytest.approx(.03)
    assert coverage["fraction"] == pytest.approx(.3)
    assert coverage["ranges_m"] == [[0., .01], [.035, .055]]
    assert sampled_path_coverage(samples[:1]) is None
    outside = [dict(sample, value=None) for sample in samples]
    assert sampled_path_coverage(outside) == dict(length_m=.1, sampled_m=0., fraction=0., ranges_m=[])


def store_path(editor, job):
    result = job["result"]
    field = next(r for r in result["fields"] if r["name"] == "temperature")
    ref = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
               name="temperature", field="temperature", mesh=field["mesh"], checksum=field["hash"], derived=False)
    spec = dict(kind="profile", source=ref, start_m=[0,.005,.005], end_m=[.1,.015,.005], count=34,
                via_m=[[.025,.005,.005],[.025,.015,.005]])
    with pytest.raises(Error, match="analysis-polyline"):
        editor.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Too short", spec=dict(spec, count=3))
    return editor.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Bent temperature path", spec=spec)


def verify_path(editor, saved):
    restored = next(row for row in editor.call("analyses")["analyses"] if row["analysis"] == saved["analysis"])
    assert restored["spec"] == saved["spec"]
    profile = editor.call("evaluate-analysis", spec=restored["spec"])["primary"]
    samples = profile["samples"]
    assert len(samples) == 34
    coordinates = [row["xyz_m"] for row in samples]
    assert [coordinates[i] for i in profile["vertices"][1:-1]] == saved["spec"]["via_m"]
    for row in samples:
        assert row["value"] == pytest.approx(310 - 200*row["xyz_m"][0], abs=1e-5)
    helix = dict(kind="profile", source=saved["spec"]["source"], start_m=[0,.01,.005], count=129,
                 curve=dict(minimum=0, maximum=1, x="100*s", y="4*cos(4*pi*s)", z="4*sin(4*pi*s)", unit="mm"))
    turn = editor.call("evaluate-analysis", spec=helix)["primary"]
    assert turn["line_statistics"]["mean"] == pytest.approx(300., abs=1e-6)
    for sample in turn["samples"]:
        assert sample["value"] == pytest.approx(310 - 20*sample["parameter"], abs=1e-6)
    stats = profile["line_statistics"]
    assert stats["length_m"] == pytest.approx(.11)
    assert stats["mean"] == pytest.approx((300*.1 + 305*.01)/.11, abs=1e-5)
    assert profile["sampled_coverage"]["ranges_m"] == [[0., stats["length_m"]]]
    assert profile["sampled_coverage"]["fraction"] == 1.


def test_bent_profile(tmp_path):
    path = tmp_path/"heat"
    with Service.blank(path) as service:
        editor = Author(service)
        editor.heat()
        info = editor.science()
        mesh = run_job(editor, "generate-mesh", component=info["component"])
        job = run_job(editor, "compute", study=info["study"], mesh=mesh["run"])
        saved = store_path(editor, job)
    with Service(path) as service:
        verify_path(Author(service), saved)


@pytest.mark.parametrize("dim", [2, 3])
def test_affine_quadratic(dim):
    from types import SimpleNamespace
    import pyvista as pv
    from studio.engineering.fields import interpolate

    vertices = np.vstack((np.zeros(3), np.eye(3)[:dim]))
    pairs = [(0,1), (1,2), (2,0), (0,3), (1,3), (2,3)][:3 if dim == 2 else 6]
    nodes = np.vstack((vertices, vertices[np.asarray(pairs)].mean(axis=1)))
    grid = pv.UnstructuredGrid(np.r_[len(nodes), np.arange(len(nodes))], [22 if dim == 2 else 24], nodes)
    sol = SimpleNamespace(bulk_grid=lambda: grid, scale=.001)

    def analytic(xyz):
        x, y, z = xyz.T
        return np.column_stack((310-20*x*y+z**2, 7*x**2+3*y*z))

    locations = np.array([[.23,.34,.11 if dim == 3 else 0.], [.17,.83,0.], [.17,.83001,0.]])
    values, valid = interpolate(sol, {}, analytic(nodes), locations*.001)
    np.testing.assert_array_equal(valid, [True, True, False])
    np.testing.assert_allclose(values[:2], analytic(locations[:2]), rtol=0, atol=1e-11)


def test_helix():
    from studio.engineering.contracts import ProfileCurve
    from studio.engineering.fields import parametric_points
    curve = ProfileCurve(minimum=0, maximum=1, x="100*s", y="4*cos(4*pi*s)", z="4*sin(4*pi*s)", unit="mm")
    errors = []
    for count in (33, 65, 129):
        distance, xyz, s = parametric_points([0,.01,.005], curve, count)
        np.testing.assert_allclose(xyz[:,0], .1*s)
        np.testing.assert_allclose(np.hypot(xyz[:,1]-.01, xyz[:,2]-.005), .004)
        errors.append(abs(distance[-1]/np.hypot(.1, .004*4*np.pi)-1))
    assert errors[-1] < 1e-4 and errors[-1] < errors[1]/3 < errors[0]/9
    for x in ("1[mm]", "other", "sqrt(-s)", "1/(s-0.5)", "__name__"):
        with pytest.raises(Error):
            parametric_points([0,0,0], curve.model_copy(update=dict(x=x)), 65)
