"""Project display history must never advance the solver input revision."""
from pathlib import Path

import pytest

from experiments.p3b2.test_science import Author
from studio.engineering.contracts import Error, PlotDisplay, uid
from studio.engineering.plots import validate
from studio.engineering.service import Service


CAMERA = dict(position=[3., 2., 1.], target=[0., 0., 0.], up=[0., 0., 1.], scale=.2,
              angle=30., parallel=True, fitSpan=[.3, .2])


@pytest.mark.parametrize("options,reason", [
    (dict(title="  "), "invalid-plot-title"),
    (dict(camera=dict(CAMERA, position=[0, 0, 0])), "invalid-plot-camera"),
    (dict(camera=dict(CAMERA, position=[0, 0, 1])), "invalid-plot-camera"),
    (dict(plane=dict(normal=[1,0,0], position=.5, contours=8, outline=True, level=300)), "invalid-isosurface"),
    (dict(limits=[1, 1]), "invalid-range"),
    (dict(limits=[2**54, 2**54+1]), "invalid-range"),
    (dict(limits=[-1e308, 1e308]), "invalid-range"),
    (dict(limits=[0, 1], palette="Blue–red", center=1), "invalid-center"),
    (dict(plane=dict(normal=[0, 0, 0], position=.5, contours=8, outline=True)), "invalid-plane"),
])
def test_invalid_display(options, reason):
    with pytest.raises(Error, match=reason):
        validate(PlotDisplay(**options))


def check_history(path):
    with Service(path) as service:
        a = Author(service)
        run, = [r for r in a.science()["runs"] if r["op"] == "solve"]
        result = a.call("run", run=run["run"])["result"]
        stress, = [f for f in result["fields"] if f["name"] == "stress"]
        addr = dict(run=run["run"], revision=run["rev"], field="stress", checksum=stress["hash"],
                    artifact=result["source"]["artifact"], mesh=stress["mesh"],
                    name="von Mises stress", derived=True)
        history = a.call("plot-history", **addr)["revisions"]
        previous = history[0]["version"] if history else 0
        display = dict(palette="Cividis", plane=dict(normal=[1, 0, 0], position=.5, contours=0,
                                                   outline=False), limits=[900000, 1100000])
        request = dict(**addr, previous=previous, display=display, key=uid())
        with pytest.raises(Error, match="field-mismatch"):
            a.call("save-plot", **dict(request, previous=0, checksum="0"*64))
        entry = a.call("save-plot", **request)
        assert a.call("save-plot", **request) == entry
        with pytest.raises(Error, match="stale-plot"):
            a.call("save-plot", **dict(request, key=uid()))
        assert entry["version"] == previous+1
        shape = dict(palette="Cividis", deformation=dict(scale=5000, phase_deg=0, outline=True),
                     title="Bracket deformation", camera=CAMERA, edges=True, axes=False)
        shape_entry = a.call("save-plot", **dict(addr, previous=entry["version"], display=shape, key=uid()))
        assert shape_entry["version"] == entry["version"] + 1
        snapshot = a.snap
    with Service(path) as service:
        a = Author(service)
        assert a.snap["model_hash"] == snapshot["model_hash"] and a.base == snapshot["revision"]
        latest, section, *_ = a.call("plot-history", **addr)["revisions"]
        assert latest == dict(version=previous+2, display=shape)
        assert section == dict(version=previous+1, display=display)
        assert a.call("plot-history", **addr, before=section["version"])["revisions"] == history[:32]
        named, legacy = a.call("project-plots")["plots"][:2]
        assert named["title"] == shape["title"] and legacy["title"] is None
        for record, style in ((named, shape), (legacy, display)):
            reference = dict(plot=record["plot"], version=record["version"])
            archived = a.call("project-plots", entry=reference)
            assert archived["display"] == style
            source = archived["source"]
            assert source["run"] == addr["run"] and source["revision"] == addr["revision"]
            assert source["evaluation"]["checksum"] == addr["checksum"]
        with pytest.raises(Error, match="plot-unavailable"):
            a.call("project-plots", entry=dict(plot=named["plot"], version=previous+3))


if __name__ == "__main__":
    import sys
    check_history(Path(sys.argv[1]))
