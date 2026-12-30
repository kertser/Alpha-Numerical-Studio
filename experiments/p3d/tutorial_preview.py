"""Render gallery previews from a completed tutorial's native solution."""
from pathlib import Path

import numpy as np


def render(key, solution, destination):
    from matplotlib.figure import Figure
    if key == "light-guide":
        from studio.core.optics import OpticalResult
        result = OpticalResult.load(solution / "result.npz")
        grid = result.metadata["case"]["evaluation_grid"]
        mean, _ = result.grid_values("fluence_rate")
        x, y, z = grid["shape"]
        dx, dy, _ = grid["spacing"]
        values = mean.reshape(x, y, z)[:, :, z // 2].T / 1000
        fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
        axes = fig.add_axes([.02, .26, .96, .72])
        axes.set_axis_off()
        plot = axes.imshow(values, origin="lower", extent=(0, x * dx, 0, y * dy),
                           interpolation="nearest", cmap="viridis", vmin=0)
        return save(fig, plot, 0., values.max(), "kW/m²", destination / f"{key}.png")
    from matplotlib.tri import Triangulation
    from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
    from vtkmodules.util.numpy_support import vtk_to_numpy

    field, frame, label = {
        "labyrinth": ("concentration", 1, "mol/m³"),
        "pot-magnet": ("magnetic flux density", 1, "|B| · mT"),
        "comb-cell": ("phil", 1, "Potential · mV"),
        "splitter": ("velocity", 1, "Speed · mm/s"),
        "bushing": ("potential", 1, "Potential · kV"),
        "copper-link": ("temperature", 1, "Temperature · K"),
        "heat-sink": ("temperature", 1, "Temperature · K"),
        "bracket": ("displacement", 1, "Displacement · µm"),
        "silencer": ("pressure wave", 3, "286 Hz · Pa"),
    }[key]
    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(solution / f"case_t{frame:04d}.vtu"))
    reader.Update()
    data = reader.GetOutput()
    x, y, _ = vtk_to_numpy(data.GetPoints().GetData()).T
    values = vtk_to_numpy(data.GetPointData().GetArray(field))
    if key == "comb-cell":
        values = values * 1e3
    if key == "pot-magnet":
        values = np.linalg.norm(values, axis=1) * 1e3
    if key == "splitter":
        values = np.linalg.norm(values, axis=1) * 1e3
    if key == "bracket":
        values = np.linalg.norm(values, axis=1) * 1e6
    if key == "silencer":
        values = np.linalg.norm(values[:, :2], axis=1)
    # Retain the node values on all four subtriangles of each quadratic triangle.
    triangles = []
    for i in range(data.GetNumberOfCells()):
        if data.GetCellType(i) == 5:
            cell = data.GetCell(i)
            triangles.append(tuple(cell.GetPointId(j) for j in range(3)))
        elif data.GetCellType(i) == 22:
            cell = data.GetCell(i)
            a, b, c, d, e, f = (cell.GetPointId(j) for j in range(6))
            triangles.extend([(a, d, f), (d, b, e), (f, e, c), (d, e, f)])
    if key == "bushing":
        # Mirror the two radial halves of the meridional plane along the bore.
        n = len(x)
        x, y = np.r_[y, y], np.r_[x, -x]
        triangles = np.vstack((triangles, np.array(triangles)[:, ::-1] + n))
        values = np.tile(values, 2) / 1e3
    grid = Triangulation(x, y, triangles)
    fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
    axes = fig.add_axes([.02, .26, .96, .72])
    axes.set_aspect("equal")
    axes.set_axis_off()
    plot = axes.tripcolor(grid, values, cmap="viridis", shading="gouraud")
    axes.tricontour(grid, values, levels=7, colors="white", linewidths=.45, alpha=.55)
    if key == "pot-magnet":
        # Reflect the magnitude of the meridional solution. Each half has its own axis nodes.
        mirror = Triangulation(-x, y, np.asarray(triangles)[:, ::-1])
        axes.tripcolor(mirror, values, cmap="viridis", shading="gouraud")
        axes.tricontour(mirror, values, levels=7, colors="white", linewidths=.45, alpha=.55)
        axes.set_xlim(-.036, .036)
        axes.set_ylim(-.011, .041)
    axes.margins(.03)
    save(fig, plot, values.min(), values.max(), label, destination / f"{key}.png")


def save(fig, plot, lo, hi, label, destination):
    legend = fig.add_axes([.14, .15, .72, .036])
    fig.colorbar(plot, cax=legend, orientation="horizontal", ticks=[])
    legend.set_frame_on(False)
    for pos, text in ((.14, f"{lo:.4g}"), (.5, label), (.86, f"{hi:.4g}")):
        fig.text(pos, .032, text, fontsize=7, ha="center", color="#233447")
    fig.savefig(destination)


if __name__ == "__main__":
    import sys
    render(sys.argv[1], Path(sys.argv[2]), Path("web/public/tutorials"))
