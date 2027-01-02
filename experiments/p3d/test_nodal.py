"""Nodal extrema of derived quantities, independent of display interpolation."""
import numpy as np
import pytest

from studio.engineering.fields import nodal_statistics, POINT
from studio.engineering.contracts import Error


def evaluate(name, values):
    a = np.array(values, dtype=float)
    record = dict(name=name, components=POINT[name][2], dimension=3)
    xyz = np.zeros((len(a), 3))
    xyz[:, 0] = np.arange(len(a)) * .001
    return nodal_statistics(record, a, xyz)


def test_tensor_invariants_and_location():
    # Hydrostatic compression, pure shear, and a rotated uniaxial stress.
    result = evaluate("stress", [[-4, -4, -4, 0, 0, 0], [0, 0, 0, 0, 2, 0],
                                 [3, 3, 0, 3, 0, 0]])
    mises = result["von Mises stress"]
    assert mises["minimum"]["value"] == 0
    assert mises["maximum"] == dict(node=2, value=6., xyz_m=[.002, 0., 0.])
    assert result["Maximum principal stress"]["maximum"]["value"] == pytest.approx(6.)
    assert result["Minimum principal stress"]["minimum"]["value"] == -4
    assert result["Tresca equivalent stress"]["maximum"]["value"] == pytest.approx(6.)
    assert result["Mean normal stress (tension positive)"]["minimum"]["value"] == -4
    assert result["Mean normal stress (tension positive)"]["maximum"]["value"] == 2
    shear = evaluate("stress", [[0, 0, 0, 0, 0, 2]])
    assert shear["von Mises stress"]["maximum"]["value"] == pytest.approx(2*np.sqrt(3))
    assert shear["Minimum principal stress"]["minimum"]["value"] == -2


def test_vector_extrema_and_rejection():
    r = evaluate("velocity", [[3, 4, 0], [0, 0, -5]])
    assert r["Magnitude"]["maximum"] == dict(node=0, value=5., xyz_m=[0., 0., 0.])
    assert r["z"]["minimum"]["node"] == 1
    with pytest.raises(Error, match="field-mismatch"):
        evaluate("stress", [[1, 2, 3, 4]])


def check_bar(project):
    """Run against the solved single-domain case from P3C test_stationary[solid]."""
    from experiments.p3b2.test_science import Author
    from studio.engineering.service import Service
    with Service(project) as service:
        a = Author(service)
        run, = [r for r in a.science()["runs"] if r["op"] == "solve"]
        result = a.call("run", run=run["run"])["result"]
        stress, = [f for f in result["fields"] if f["name"] == "stress"]
        query = dict(run=run["run"], revision=run["rev"], field="stress", checksum=stress["hash"],
                     artifact=result["source"]["artifact"], mesh=stress["mesh"])
        data = a.call("nodal-statistics", **query)
        assert data["descriptor"] == stress
        from web.scene import Scene, render_data
        import struct
        import json
        selected = data["statistics"]["von Mises stress"]["source"]
        view = Scene(version=1, op="scene", project=service.project, revision=run["rev"],
                     run=run["run"], artifact=query["artifact"], evaluation=selected["evaluation"])
        for cut in (None, dict(normal=[1., 0., 0.], position=.5)):
            request = Scene.model_validate(dict(view.model_dump(), cut=cut))
            raw = render_data(service, request)
            length, = struct.unpack("<I", raw[:4])
            manifest = json.loads(raw[4:4+length])
            assert manifest["source"] == selected
            if cut:
                assert manifest["section"]["mean"] == pytest.approx(1e6, rel=1e-4)
                assert manifest["section"]["area"] == pytest.approx(1e-4, rel=1e-6)
        surface = render_data(service, view)
        header_size, = struct.unpack("<I", surface[:4])
        original = json.loads(surface[4:4+header_size])
        reference = np.frombuffer(surface, dtype="<f8", count=3*original["points"], offset=4+header_size)
        for scale, shift in [(0., 0.), (1., 4e-7), (5000., 2e-3), ("auto", 4e-3)]:
            request = Scene.model_validate(dict(view.model_dump(), deformation=dict(scale=scale)))
            packet = render_data(service, request)
            size, = struct.unpack("<I", packet[:4])
            manifest = json.loads(packet[4:4+size])
            assert manifest["source"] == selected
            xyz = np.frombuffer(packet, dtype="<f8", count=len(reference), offset=4+size)
            assert np.max(np.abs(xyz-reference)) == pytest.approx(shift, abs=1e-12)
        for bad in (dict(checksum="0"*64), dict(derived=False), dict(name="unknown")):
            evaluation = dict(selected["evaluation"], **bad)
            with pytest.raises(Error, match="field-mismatch"):
                render_data(service, Scene.model_validate(dict(view.model_dump(), evaluation=evaluation)))
        for point in ("minimum", "maximum"):
            row = data["statistics"]["von Mises stress"][point]
            assert row["value"] == pytest.approx(1e6, rel=1e-4)
            assert 0 <= row["xyz_m"][0] <= .04 + 1e-12
        with pytest.raises(Error, match="field-mismatch"):
            a.call("nodal-statistics", **dict(query, checksum="0"*64))
        displacement, = [f for f in result["fields"] if f["name"] == "displacement"]
        address = dict(query, field=displacement["name"], checksum=displacement["hash"],
                       mesh=displacement["mesh"], name="x", derived=False)
        start, end = [-.01, 0., 0.], [.05, 0., 0.]
        profile = a.call("spatial-samples", **address, start_m=start, end_m=end, count=7)
        assert profile["descriptor"] == displacement
        assert profile["samples"][0]["value"] is None and profile["samples"][-1]["value"] is None
        assert profile["samples"][3]["value"] == pytest.approx(2e-7, rel=1e-4)
        return data["statistics"]["von Mises stress"]


if __name__ == "__main__":
    from pathlib import Path
    import sys
    print(check_bar(Path(sys.argv[1])))


def test_native_order_at_serialization_boundary():
    from studio.engineering.fields import require_native_order
    mesh = np.array([[0., 0., 0.], [.5000000005, 0., 0.], [1., 0., 0.]])
    points = mesh.copy()
    points[1, 0] -= 2e-16
    assert not np.array_equal(np.round(points*1e9), np.round(mesh*1e9))
    require_native_order(points, mesh, 1)
    shifted = mesh.copy()
    shifted[1, 0] += 1e-11
    for invalid in (points[::-1], shifted, points[:-1], points*np.nan):
        with pytest.raises(Error, match="field-mismatch"):
            require_native_order(invalid, mesh, 1)


def test_field_menu_matches_evaluated_columns():
    from studio.engineering.fields import quantity_names, nodal_columns
    for key, (_, _, components) in POINT.items():
        record = dict(name=key, components=components, dimension=3)
        array = np.ones((2,len(components)) if components else (2,))
        columns = nodal_columns(record, array, np.zeros((2,3)))
        assert [name for name, _, _ in columns] == quantity_names(record)


@pytest.mark.parametrize("field", ["pressure", "total_pressure", "potential"])
def test_comparison_removes_independent_offsets(field):
    from studio.engineering.analyses import drop_profile

    def profile(data):
        return dict(method="Linear", samples=[dict(distance_m=x, value=y) for x,y in enumerate(data)])

    a, b = profile([9., 7., 1.]), profile([-21., -23., -29.])
    for curve in (a,b):
        drop_profile(curve, field)
        assert [s["value"] for s in curve["samples"]] == [0., 2., 8.]
    assert a["drop"]["initial"] == 9. and b["drop"]["initial"] == -21.
    assert a["line_statistics"] == b["line_statistics"]
    gap = profile([1., None, 5.])
    drop_profile(gap, field)
    assert "line_statistics" not in gap and gap["samples"][1]["value"] is None
    with pytest.raises(Error, match="analysis-drop-start"):
        drop_profile(profile([None, 4.]), field)
