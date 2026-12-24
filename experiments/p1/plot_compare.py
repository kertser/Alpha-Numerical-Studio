"""Compare the desktop plot builder to the direct filters used in the P1 trial."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from studio.core import builder  # register node definitions
from studio.core.model import Model
from studio.core.results import Solution
from studio.ui.plots import build_scene
from prepare import native, study


def compare(folder, manifest):
    first, scene = manifest["records"][0], manifest["scenes"][0]
    sol = Solution(str(folder))
    assert study(sol)["input"] == first["input"]
    model = Model.from_dict(json.loads((folder / "model.json").read_text()))
    grid = sol.bulk_grid()
    grid.point_data["T"] = sol.evaluate("T", first["frame"])
    grid.set_active_scalars("T")
    direct = native(grid, scene["iso"], scene["sectionY"])
    result = {"run": first["run"], "mesh": scene["mesh"], "source": manifest["source"]}
    for key, kind, props in [
        ("section", "plot.slice", dict(plane="zx", entry="coords", coords=str(scene["sectionY"]))),
        ("iso", "plot.isosurface", dict(levels=1)),
    ]:
        pg = model.create("pg3d", model.results)
        model.create(kind, pg, expr="T", unit="K", **props)
        desktop = build_scene(pg, sol, first["frame"], 3)
        field, _ = desktop.items[0]
        values = np.asarray(field.point_data["f"])
        assert np.isfinite(values).all()
        if key == "iso":
            assert np.max(np.abs(values - scene["iso"])) < 1e-9
            # Change only the input to the direct contour filter. The desktop
            # builder may silently fall back to the original grid on failure.
            subdivided = grid.tessellate(max_n_subdivide=1)
            subdivided.set_active_scalars("T")
            replay = native(subdivided, scene["iso"], scene["sectionY"])["iso"]
            replay.pop("ms")
            result["tessellatedDirectIso"] = replay
        else:
            assert np.max(np.abs(field.points[:, 1] - scene["sectionY"])) < 1e-9
        actual = dict(points=field.n_points, cells=field.n_cells, bounds=list(field.bounds),
                      range=[float(values.min()), float(values.max())])
        control = direct[key]
        control.pop("ms")
        for name in ("points", "cells", "bounds", "range"):
            np.testing.assert_allclose(control[name], scene["native"][key][name], rtol=0, atol=1e-9)
        result[key] = dict(settings=props, desktop=actual, direct=control,
                           maxBoundsDeltaM=float(np.max(np.abs(np.subtract(actual["bounds"], control["bounds"])))),
                           maxRangeDeltaK=float(np.max(np.abs(np.subtract(actual["range"], control["range"])))))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="50 mm tutorial solution directory")
    parser.add_argument("manifest", type=Path, help="Manifest from prepare.py for the same study")
    args = parser.parse_args()
    print(json.dumps(compare(args.folder, json.loads(args.manifest.read_text())), indent=2, allow_nan=False))
