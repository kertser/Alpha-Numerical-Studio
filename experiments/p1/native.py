"""Reference timings on the same surface and a deliberately coarse LOD error probe."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import pyvista as pv
import vtk


def stats(samples):
    return dict(n=len(samples), p50=sorted(samples)[math.ceil(len(samples)*0.5)-1],
                p95=sorted(samples)[math.ceil(len(samples)*0.95)-1], samples=samples)


def measure(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    scene = manifest["scenes"][0]
    raw = (folder / (scene["buffer"] + ".bin")).read_bytes()
    assert sha256(raw).hexdigest() == scene["buffer"]

    def array(key, size):
        a = scene["arrays"][key]
        return np.frombuffer(raw, a["type"], a["length"], a["offset"]).reshape(-1, size)

    points, tri = array("xyz", 3), array("tri", 3)
    t, face = array("T", 1).ravel(), array("face", 1).ravel()
    # Reverse the four-triangle subdivision. Compare the values a single
    # flat facet per patch element would produce at the original mid-edge nodes.
    groups = tri.reshape(-1, 4, 3)
    corners = groups[:, [0, 1, 2], [0, 1, 2]]
    mids = groups[:, 3, :]
    err = np.abs(t[mids] - (t[corners] + np.roll(t[corners], -1, axis=1))/2)
    displacement = np.linalg.norm(points[mids] -
                                  (points[corners]+np.roll(points[corners], -1, axis=1))/2, axis=2)
    result = dict(vtk=vtk.vtkVersion.GetVTKVersion(), source=scene["buffer"],
                  lod=dict(coarseCells=len(groups), displayedCells=len(tri),
                           maxMidpointErrorK=float(err.max()), maxMidpointOffsetM=float(displacement.max()),
                           p95ErrorK=float(np.percentile(err, 95))))
    surface = pv.PolyData.from_regular_faces(points, tri)
    surface.point_data["T"] = t
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(surface)
    mapper.SetScalarRange(*scene["field"]["range"])
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().LightingOff()
    renderer = vtk.vtkRenderer()
    renderer.AddActor(actor)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetMultiSamples(0)
    win.SetSize(850, 676)
    win.AddRenderer(renderer)
    camera = renderer.GetActiveCamera()
    camera.SetPosition(0.86, -1.4, -0.8)
    camera.SetViewUp(0, 0, 1)
    camera.ParallelProjectionOn()
    renderer.ResetCamera()
    camera.Zoom(0.98)
    win.Render()
    win.WaitForCompletion()
    result.update(size=win.GetSize(), window=win.GetClassName(),
                  driver=[line.strip() for line in win.ReportCapabilities().splitlines()
                          if "OpenGL renderer" in line or "OpenGL version" in line])
    picker = vtk.vtkCellPicker()
    picker.SetTolerance(0.00001)
    pick_ms, frame_ms = [], []
    for idx in scene["contacts"]*10:
        renderer.SetWorldPoint(*scene["centers"][str(idx)], 1)
        renderer.WorldToDisplay()
        x, y, _ = renderer.GetDisplayPoint()
        start = perf_counter()
        assert picker.Pick(x, y, 0, renderer)
        assert face[picker.GetCellId()] == idx
        pick_ms.append((perf_counter()-start)*1000)
    for i in range(40):
        start = perf_counter()
        camera.Azimuth(1 if i < 20 else -1)
        renderer.ResetCameraClippingRange()
        win.Render()
        win.WaitForCompletion()
        frame_ms.append((perf_counter()-start)*1000)
    result.update(contacts=scene["contacts"], pickMs=stats(pick_ms), frameMs=stats(frame_ms))
    win.Finalize()
    return result


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
