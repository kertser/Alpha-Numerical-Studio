"""Reproduce the public 3-D tutorial, or project that test's preserved solution folders.

All binary files are generated outside version control. No private project input.
"""
import argparse
import gzip
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import vtk

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_tutorial_busbar as tutorial
from studio.core import headless, project
from studio.core.geometry import build_geometry
from studio.core.results import Solution


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()


def solve():
    m = tutorial.build_model()
    geo = build_geometry(m, display=False)
    tutorial.setup_physics(m, geo, tutorial.bolt_contact_faces(geo))
    return tutorial.solve(m, sweep_wbb=True)


def study(s):
    """Use exactly the temperature definitions in test_tutorial_busbar."""
    i = s.frame_index("last")
    t = s.evaluate("T", i)
    meta = s.meta
    assert meta["status"] == "converged" and meta["returncode"] == 0
    assert s.describe("T")[1] == "K" and np.isfinite(t).all()
    path = Path(s.folder)
    hashes = {f.name: digest(f.read_bytes()) for f in
              [path / "model.json", path / "mesh.npz", path / "meta.json", Path(s.frames[i].file)]}
    return dict(run="r-" + digest(encode(hashes))[:12], input=hashes, frame=i, attempt=1,
                status=meta["status"], width=round(meta["sweep_value"] * 1000, 9),
                mean=float(s.integrate("T", i, "domain", None, average=True)),
                low=float(t.min()), high=float(t.max()), nodes=len(t), elapsed=meta["elapsed"], solver=meta["computational_environment"], sweepIndex=meta["sweep_index"])


def native(grid, level, y):
    out = {}
    for name, alg in [("section", vtk.vtkCutter()), ("iso", vtk.vtkContourFilter())]:
        if name == "section":
            plane = vtk.vtkPlane()
            plane.SetOrigin(0, y, 0)
            plane.SetNormal(0, 1, 0)
            alg.SetCutFunction(plane)
        else:
            alg.SetValue(0, level)
        alg.SetInputData(grid)
        start = time.perf_counter()
        alg.Update()
        poly = alg.GetOutput()
        out[name] = dict(ms=(time.perf_counter()-start)*1000, cells=poly.GetNumberOfCells(),
                         points=poly.GetNumberOfPoints(), bounds=poly.GetBounds(), range=poly.GetPointData().GetScalars().GetRange())
    return out


def scene(s, record, out):
    # Same Studio ordering as Solution. Never assume Elmer's raw VTU order.
    bulk, bnd = s.bulk_grid(), s.boundary_grid()
    assert set(bulk.celltypes) == {24} and set(bnd.celltypes) == {22}
    assert np.array_equal(bulk.points, bnd.points)
    t = s.evaluate("T", record["frame"])
    bulk.point_data["T"] = t
    bulk.set_active_scalars("T")
    lo, hi = record["low"], record["high"]
    level = (lo + hi) / 2
    y = -record["width"] / 2000
    stats = native(bulk, level, y)

    # Surface tessellation retains all six nodes, each child retains its source face.
    tri = bnd.cell_connectivity.reshape(-1, 6)
    surface = tri[:, [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]].reshape(-1, 3)
    face = np.repeat(bnd.cell_data["bnd"], 4)
    assert len(face) == len(surface) and surface.max() < len(t)
    # Feature lines at physical patch boundaries, never internal mesh edges.
    edges = np.concatenate([surface[:, [0, 1]], surface[:, [1, 2]], surface[:, [2, 0]]])
    edges.sort(axis=1)
    unique, inverse = np.unique(edges, axis=0, return_inverse=True)
    a, b = np.full(len(unique), face.max()+1), np.zeros(len(unique), dtype=int)
    np.minimum.at(a, inverse.ravel(), np.tile(face, 3))
    np.maximum.at(b, inverse.ravel(), np.tile(face, 3))
    arrays = {"xyz": bulk.points.astype("<f8"), "T": t.astype("<f8"),
              "tet10": bulk.cell_connectivity.astype("<i4"), "domain": bulk.cell_data["dom"].astype("<i4"),
              "lines": unique[a != b].astype("<i4"), "tri": surface.astype("<i4"), "face": face.astype("<i4")}
    desc, data = {}, bytearray()
    for key, values in arrays.items():
        desc[key] = dict(offset=len(data), length=values.size, type=values.dtype.str)
        data.extend(values.tobytes())
    key = digest(data)
    (out / f"{key}.bin").write_bytes(data)
    # Falsifiable transport comparison. Both encodings include identical arrays.
    js = encode({k: v.ravel().tolist() for k, v in arrays.items()})
    transport = {k: [len(v), len(gzip.compress(v, compresslevel=6))]
                 for k, v in [("typed", data), ("json", js)]}
    # The exact quantity is the backend integral. Compare against CLI's nodal statistic.
    cols, rows = headless._derived_table(s)
    assert cols[2] == "Temperature mean"
    model = json.loads((Path(s.folder) / "model.json").read_text())
    from studio.core.model import Model
    m = Model.from_dict(model)
    geo = build_geometry(m, overrides={"wbb": record["width"] / 1000}, display=False)
    contacts = tutorial.bolt_contact_faces(geo)
    labels = {}
    for n in m.root.walk():
        if n.kind in ("ec.ground", "ec.pot", "ht.heatflux"):
            for number in n.selection.entities:
                labels[number] = n.kind
    assert labels[contacts[-1]] == "ec.pot" and all(labels[x] == "ec.ground" for x in contacts[:2])
    assert set(face.tolist()) <= set(geo.numbers["boundary"])
    sig = {str(n): geo.signature("boundary", n) for n in geo.numbers["boundary"]}
    return dict(run=record["run"], topology=digest(encode(sig)), mesh=record["input"]["mesh.npz"],
                buffer=key, bytes=len(data), arrays=desc, component=m.component.tag, frame=record["frame"],
                faces={k: labels.get(int(k), "internal") for k in sig}, contacts=contacts,
                centers={str(n): sig[str(n)][:3] for n in contacts},
                domains=geo.count("domain"), cells=bulk.n_cells, triangles=len(surface),
                field={"id": "T", "association": "point", "unit": "K", "range": [lo, hi]},
                world="m", transfer="viridis-cuberoot", lod="four triangles per quadratic face",
                sectionY=y, iso=level, native=stats, transport=transport, cliNodalMean=rows[-1][2],
                maxFloat32ErrorK=float(np.max(abs(t - t.astype("f4")))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--from-study", type=Path, help="std1 folder of this exact tutorial sweep")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    sols = ([Solution(str(p)) for p in sorted(args.from_study.glob("sol_*_0"))]
            if args.from_study else solve())
    records = [study(s) for s in sols]
    assert [r["width"] for r in records] == [50, 60, 70, 80, 90, 100]
    scenes = [scene(s, r, args.out) for s, r in zip(sols, records)]
    first = records[0]
    checks = dict(sevenDomains=scenes[0]["domains"] == 7, peakAbove300K=first["high"] > 300,
                  spanBelow10K=first["high"] - first["low"] < 10,
                  decreasingMean=all(a["mean"] > b["mean"] for a, b in zip(records, records[1:])))
    assert all(checks.values()), checks
    # Preserve the actual solved snapshots through the archive path.
    from studio.core.model import Model
    m = Model.from_dict(json.loads((Path(sols[0].folder) / "model.json").read_text()))
    with tempfile.TemporaryDirectory() as scratch:
        path = str(Path(scratch) / "sweep.esm")
        work = Path(sols[0].folder).parent
        project.save(m, path, str(work))
        loaded, reopened = project.load(path)
        try:
            assert loaded.to_dict() == m.to_dict()
            assert [study(Solution(str(Path(reopened) / Path(s.folder).name))) for s in sols] == records
        finally:
            project.discard_workdir(reopened)
    import matplotlib
    lut = np.round(255*matplotlib.colormaps["viridis"](np.linspace(0, 1, 256))[:, :3]).astype(int)
    manifest = dict(schema="p1.busbar/1", project="tutorial-3d", fixture="tests/test_tutorial_busbar.py",
                    source="bf00a80", study="std1", solver=sols[0].meta["computational_environment"],
                    vtk=vtk.vtkVersion.GetVTKVersion(), archiveRoundTrip=True, checks=checks,
                    evaluation="T / K, all domains, stationary. Mean = volume integral divided by volume. "
                               "Extrema = nodal samples.", records=records, scenes=scenes, lut=lut.tolist())
    (args.out / "manifest.json").write_bytes(encode(manifest))
    print(checks, [r["mean"] for r in records])


if __name__ == "__main__":
    main()
