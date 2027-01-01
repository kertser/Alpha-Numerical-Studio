"""Render gallery previews from a completed tutorial's native solution."""
from pathlib import Path

import numpy as np


def render(key, solution, destination):
    from matplotlib.figure import Figure
    if key == "tracer-conversion":
        import pyvista as pv
        from matplotlib.tri import Triangulation

        grid = pv.read(solution / "case_t0001.vtu")
        grid.cell_data.clear()
        section = grid.slice(normal="z", origin=(0., 0., .005)).triangulate()
        x, y = section.points[:, :2].T
        triangles = section.faces.reshape(-1, 4)[:, 1:]
        triangulation = Triangulation(x, y, triangles)
        figure = Figure(figsize=(2, 1.04), dpi=120, facecolor="#edf2f6")
        names = ("concentration", "concentration_c2")
        lo = float(min(grid[name].min() for name in names))
        hi = float(max(grid[name].max() for name in names))
        for position, name, title in zip((.035, .517), names, ("Precursor", "Product"), strict=True):
            axes = figure.add_axes([position, .26, .448, .62])
            plot = axes.tripcolor(triangulation, section[name].ravel(), cmap="viridis", shading="gouraud",
                                  vmin=lo, vmax=hi)
            axes.set_aspect("equal")
            axes.set_axis_off()
            axes.set_title(title, fontsize=8, color="#233447", pad=2)
        return save(figure, plot, lo, hi, "Concentration · mol/m³", destination / f"{key}.png")
    if key == "tank-release":
        from matplotlib.collections import PolyCollection

        with np.load(solution/"cells.npz") as cells:
            xy = cells["points_m"][cells["hexahedra"][:, :4], :2]
            alpha = cells["liquid_fraction"]
        figure = Figure(figsize=(2, 1.04), dpi=120, facecolor="#edf2f6")
        axes = figure.add_axes([.02, .26, .96, .72])
        plot = PolyCollection(xy, cmap="viridis", edgecolors="face", linewidths=.15)
        plot.set_array(alpha)
        plot.set_clim(0, 1)
        axes.add_collection(plot)
        axes.autoscale_view()
        axes.set(aspect="equal")
        axes.set_axis_off()
        return save(figure, plot, 0., 1., "Liquid fraction · 150 ms", destination / f"{key}.png")
    if key == "conjugate-plate":
        import pyvista as pv
        from matplotlib.collections import PolyCollection
        from matplotlib.tri import Triangulation

        grid = pv.read(solution / "case_t0001.vtu")
        mesh = grid.extract_cells(grid.celltypes == pv.CellType.QUADRATIC_TETRA)
        solids = mesh.extract_cells(mesh.cell_data["GeometryIds"] != 2)
        skin = solids.extract_surface(nonlinear_subdivision=1, algorithm="dataset_surface").triangulate()
        faces = skin.points[skin.faces.reshape(-1, 4)[:, 1:]]
        camera = np.array([-.48, -.8, 1.])
        camera /= np.linalg.norm(camera)
        right = np.cross([0,0,1], camera)
        right /= np.linalg.norm(right)
        basis = np.array([right, np.cross(camera, right)]).T
        faces = faces[np.argsort(faces.mean(axis=1) @ camera)]
        normals = np.cross(faces[:,1]-faces[:,0], faces[:,2]-faces[:,0])
        size = np.linalg.norm(normals, axis=1)
        intensity = np.abs(normals @ camera) / np.maximum(size, np.finfo(float).tiny)
        colors = np.column_stack([.22+.47*intensity, .31+.49*intensity, .39+.47*intensity])
        figure = Figure(figsize=(2, 1.04), dpi=120, facecolor="#edf2f6")
        ax = figure.add_axes([.01,.26,.49,.72])
        ax.add_collection(PolyCollection(faces @ basis, facecolors=colors, edgecolors=colors, linewidths=.24))
        ax.autoscale_view()
        ax.set(aspect="equal")
        ax.set_axis_off()

        section = mesh.slice(normal="z", origin=(0,0,.0015)).triangulate()
        x, y, _ = section.points.T
        triangles = section.faces.reshape(-1,4)[:, 1:]
        values = section["temperature"].ravel() - 300.
        section_axes = figure.add_axes([.51,.26,.48,.72])
        section_axes.set(aspect="equal")
        section_axes.set_axis_off()
        triangulation = Triangulation(x, y, triangles)
        plot = section_axes.tripcolor(triangulation, values, cmap="inferno", shading="gouraud")
        section_axes.tricontour(triangulation, values, levels=[.5, 1., 1.5, 2.], colors="white", linewidths=.37, alpha=.7)
        fin_cells = section.extract_cells(section.cell_data["GeometryIds"] != 2)
        edges = fin_cells.extract_surface(algorithm="dataset_surface").extract_feature_edges(
            boundary_edges=True, feature_edges=False, manifold_edges=False, non_manifold_edges=False)
        if edges.n_cells:
            nodes = edges.points[edges.lines.reshape(-1,3)[:,1:]]
            section_axes.plot(nodes[:, :, 0].T, nodes[:, :, 1].T, color="#e8eef4", linewidth=.38)
        return save(figure, plot, values.min(), values.max(), "T − 300 K", destination / f"{key}.png")
    if key == "cyclone":
        import pyvista as pv
        from matplotlib.collections import PolyCollection
        from matplotlib.tri import Triangulation

        grid = pv.read(solution / "case_t0001.vtu")
        fluid = grid.extract_cells(grid.celltypes == pv.CellType.QUADRATIC_TETRA)
        fluid.cell_data.clear()
        skin = fluid.extract_surface(nonlinear_subdivision=1, algorithm="dataset_surface").triangulate()
        faces = skin.points[skin.faces.reshape(-1, 4)[:, 1:]]
        camera = np.array([-.6, -1., .65])
        camera /= np.linalg.norm(camera)
        right = np.cross([0, 0, 1], camera)
        right /= np.linalg.norm(right)
        projection = np.array([right, np.cross(camera, right)]).T
        faces = faces[np.argsort(faces.mean(axis=1) @ camera)]
        normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        normals /= np.maximum(lengths[:, None], np.finfo(float).tiny)
        shade = .4 + .56 * np.abs(normals @ camera)
        colors = np.column_stack([.1 + .32*shade, .23 + .42*shade, .32 + .5*shade])
        figure = Figure(figsize=(2, 1.04), dpi=120, facecolor="#edf2f6")
        shape = figure.add_axes([.04, .24, .51, .74])
        shape.add_collection(PolyCollection(faces @ projection, facecolors=colors, edgecolors=colors, linewidths=.25))
        shape.autoscale_view()
        shape.set_aspect("equal")
        shape.set_axis_off()

        section = fluid.slice(normal="y", origin=(0,0,0)).triangulate()
        x, _, z = section.points.T
        speed = section.point_data["velocity"][:, 2] * 1e3
        peak = abs(speed).max()
        axes = figure.add_axes([.55, .24, .41, .74])
        axes.set_aspect("equal")
        axes.set_axis_off()
        tri = Triangulation(x, z, section.faces.reshape(-1, 4)[:, 1:])
        plot = axes.tripcolor(tri, speed, cmap="RdBu_r", shading="gouraud", vmin=-peak, vmax=peak)
        axes.tricontour(tri, speed, levels=[0], colors="#233447", linewidths=.4)
        return save(figure, plot, -peak, peak, "Axial · mm/s", destination / f"{key}.png")
    if key == "twin-driver":
        import pyvista as pv
        from matplotlib.collections import PolyCollection
        from matplotlib.tri import Triangulation
        grid = pv.read(solution / "case_t0003.vtu")
        fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
        # Draw the actual enclosure boundary behind the pistons, omitting the air sphere.
        skin = grid.extract_cells(grid.celltypes == pv.CellType.QUADRATIC_TRIANGLE)
        polygons = skin.points[skin.cells.reshape(-1, 7)[:, 1:]]
        cabinet = polygons[np.linalg.norm(polygons, axis=2).max(axis=1) < .2]
        faces = cabinet[:, [[0,3,5], [3,1,4], [4,2,5], [3,4,5]]].reshape(-1,3,3)
        camera = np.array([.38, -.8, 1.2])
        camera /= np.linalg.norm(camera)
        side = np.cross([0, 1, 0], camera)
        side /= np.linalg.norm(side)
        projection = np.array([side, np.cross(camera, side)]).T
        faces = faces[np.argsort(faces.mean(axis=1) @ camera)]
        normals = np.cross(faces[:,1]-faces[:,0], faces[:,2]-faces[:,0])
        normals /= np.linalg.norm(normals, axis=1)[:,None]
        colors = np.where(np.min(faces[:,:,2], axis=1) > .08199, "#008885",
                          np.where(abs(normals[:,2]) > .9, "#b7cad5",
                                   np.where(abs(normals[:,1]) > .9, "#45657a", "#20384c")))
        view = fig.add_axes([.025, .24, .5, .74])
        view.add_collection(PolyCollection(faces @ projection, facecolors=colors, edgecolors=colors, linewidths=.32))
        view.autoscale_view()
        view.set_aspect("equal")
        view.set_axis_off()
        air = grid.extract_cells(grid.celltypes == pv.CellType.QUADRATIC_TETRA)
        air.cell_data.clear()
        section = air.slice(normal="y", origin=(0,0,0)).triangulate()
        x, _, z = section.points.T
        pressure = 1e3*np.hypot(section["pressure wave 1"], section["pressure wave 2"])
        axes = fig.add_axes([.49,.24,.51,.74])
        axes.set_aspect("equal")
        axes.set_axis_off()
        tri = Triangulation(x, z, section.faces.reshape(-1,4)[:,1:])
        plot = axes.tripcolor(tri, pressure, cmap="viridis", shading="gouraud", vmin=0)
        axes.tricontour(tri, pressure, levels=6, colors="white", linewidths=.35, alpha=.6)
        return save(fig, plot, 0, pressure.max(), "|p| · mPa", destination / f"{key}.png")
    if key in ("offset-bend", "cold-plate", "thermal-flexure", "gas-mixer", "cooled-coupon"):
        import pyvista as pv
        from matplotlib.tri import Triangulation
        grid = pv.read(solution / "case_t0001.vtu")
        grid = grid.extract_cells(np.isin(grid.celltypes, [pv.CellType.TETRA, pv.CellType.QUADRATIC_TETRA]))
        grid.cell_data.clear()
        if key == "cooled-coupon":
            section = grid.slice(normal="y", origin=(0, .0065, 0)).triangulate()
            x, _, y = section.points.T
        else:
            middle = (grid.bounds[4] + grid.bounds[5]) / 2
            section = grid.slice(normal="z", origin=(0, 0, middle)).triangulate()
            x, y, _ = section.points.T
        triangles = section.faces.reshape(-1, 4)[:, 1:]
        fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
        axes = fig.add_axes([.02, .26, .96, .72])
        axes.set_aspect("equal")
        axes.set_axis_off()
        tri = Triangulation(x, y, triangles)
        if key == "gas-mixer":
            concentration = section.point_data["concentration"].ravel()
            plot = axes.tripcolor(tri, concentration, cmap="viridis", shading="gouraud")
            axes.tricontour(tri, concentration, levels=[.025, .05, .075], colors="white", linewidths=.5, alpha=.8)
            axes.margins(.01)
            return save(fig, plot, concentration.min(), concentration.max(), "mol/m³", destination / f"{key}.png")
        if key == "cooled-coupon":
            rise = 1000*(section.point_data["temperature"].ravel()-293.15)
            plot = axes.tripcolor(tri, rise, cmap="inferno", shading="gouraud", vmin=0)
            axes.tricontour(tri, rise, levels=5, colors="white", linewidths=.35, alpha=.55)
            axes.margins(.02)
            return save(fig, plot, 0, rise.max(), "Rise · mK", destination / f"{key}.png")
        if key == "cold-plate":
            temperature = section.point_data["temperature"].ravel() - 293.15
            plot = axes.tripcolor(tri, temperature, cmap="inferno", shading="gouraud", vmin=0)
            axes.tricontour(tri, temperature, levels=[.25, .5, 1], colors="white", linewidths=.35, alpha=.55)
            axes.margins(.015)
            return save(fig, plot, 0, temperature.max(), "Rise · K", destination / f"{key}.png")
        if key == "thermal-flexure":
            ux, uy, _ = section.point_data["displacement"].T
            deformed = Triangulation(x+60*ux, y+60*uy, triangles)
            temperature = section.point_data["temperature"].ravel()
            edges = tri.triangles[:, [[0,1],[1,2],[2,0]]].reshape(-1,2)
            unique, count = np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
            boundary = unique[count==1]
            axes.plot(x[boundary].T,y[boundary].T,color="#657991",lw=.55,zorder=0)
            plot = axes.tripcolor(deformed, temperature, cmap="viridis", shading="gouraud",
                                  vmin=293.15, vmax=333.15)
            axes.margins(.02)
            return save(fig, plot, 293.15, 333.15, "K · 60×", destination / f"{key}.png")
        speed = 1000 * np.linalg.norm(section.point_data["velocity"], axis=1)
        plot = axes.tripcolor(tri, speed, cmap="viridis", shading="gouraud", vmin=0)
        axes.tricontour(tri, speed, levels=[5, 10, 15], colors="white", linewidths=.42, alpha=.55)
        axes.margins(.02)
        return save(fig, plot, 0, speed.max(), "Speed · mm/s", destination / f"{key}.png")
    if key == "flow-cell":
        from matplotlib.collections import PolyCollection
        from itertools import combinations
        # Cut each linear cell independently. Keep the native finite-volume
        # value on its polygon, with no averaging across the window support.
        with np.load(solution / "cells.npz") as data:
            xyz = data["points_m"]
            cells = xyz[data["tetrahedra"]]
            speed = np.linalg.norm(data["velocity_m_s"], axis=1) * 1e3
        z = (xyz[:, 2].min() + xyz[:, 2].max()) / 2
        polygons, values = [], []
        for cell, value in zip(cells, speed, strict=True):
            points = []
            for a, b in combinations(cell, 2):
                if min(a[2], b[2]) <= z < max(a[2], b[2]):
                    points.append(a[:2] + (b[:2] - a[:2]) * ((z - a[2]) / (b[2] - a[2])))
            if len(points) < 3:
                continue
            points = np.unique(points, axis=0)
            if len(points) < 3:
                continue
            x, y = (points - points.mean(axis=0)).T
            polygons.append(points[np.argsort(np.arctan2(y, x))])
            values.append(value)
        fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
        axes = fig.add_axes([.02, .26, .96, .72])
        axes.set_aspect("equal")
        axes.set_axis_off()
        plot = PolyCollection(polygons, array=np.array(values), cmap="viridis", antialiaseds=False)
        axes.add_collection(plot)
        axes.autoscale_view()
        axes.margins(.01)
        return save(fig, plot, min(values), max(values), "Speed · mm/s", destination / f"{key}.png")
    if key in ("light-guide", "solar-trough", "turbidity-monitor"):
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
        image = np.ma.masked_less_equal(values, 0) if key == "turbidity-monitor" else values
        plot = axes.imshow(image, origin="lower", extent=(0, x * dx, 0, y * dy),
                           interpolation="nearest", cmap="viridis", vmin=0)
        if key == "turbidity-monitor":
            origin = np.array(grid["origin"][:2])
            for detector in result.metadata["case"]["metadata"]["detectors"]:
                faces = result.mesh.faces[np.isin(result.mesh.face_labels, detector["boundaries"])]
                xy = result.mesh.points[faces, :2].reshape(-1, 2) - origin
                axes.plot(*np.stack((xy.min(axis=0), xy.max(axis=0))).T, color="#087a84",
                          linewidth=1.3, solid_capstyle="round", clip_on=False)
        if key == "solar-trough":
            # Project representative native histories through the extruded cavity.
            origin = np.array(grid["origin"][:2])
            for x0 in np.linspace(-.038, .038, 13):
                path = min(result.histories, key=lambda p: abs(p[0, 0]-x0))
                path = path[np.isfinite(path[:, 0]), :2] - origin
                axes.plot(*path.T, color="#fff4c4", linewidth=.55, alpha=.78)
            axes.set(xlim=(0, x*dx), ylim=(0, y*dy))
        return save(fig, plot, 0., values.max(), "kW/m²", destination / f"{key}.png")
    from matplotlib.tri import Triangulation
    from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
    from vtkmodules.util.numpy_support import vtk_to_numpy

    field, frame, label = {
        "gapped-core": ("az re", 4, "|Az| · µWb/m"),
        "drive-shaft": ("u", 1, "Prandtl · u"),
        "vent-panel": ("deflection", 1, "Deflection · µm"),
        "labyrinth": ("concentration", 1, "mol/m³"),
        "pot-magnet": ("magnetic flux density", 1, "|B| · mT"),
        "comb-cell": ("phil", 1, "Potential · mV"),
        "ion-throat": ("concentration", 1, "Ion · mol/m³"),
        "sleeve-cell": ("temperature", 1, "Bath · K"),
        "oil-heater": ("temperature", 1, "Oil · K"),
        "capillary-jacket": ("temperature", 1, "Temperature · K"),
        "sleeve-pulse": ("displacement", 8, "Axial travel · µm"),
        "elastomer-bushing": ("displacement", 1, "Radial travel · mm"),
        "buoyant-cavity": ("temperature", 1, "Temperature · K"),
        "pressure-adapter": ("stress_zz", 1, "Hoop · MPa"),
        "metering-sleeve": ("velocity", 1, "Speed · mm/s"),
        "splitter": ("velocity", 1, "Speed · mm/s"),
        "bushing": ("potential", 1, "Potential · kV"),
        "foil-heater": ("temperature", 10, "2 s · K"),
        "copper-link": ("temperature", 1, "Temperature · K"),
        "heat-sink": ("temperature", 1, "Temperature · K"),
        "laminated-spreader": ("temperature", 1, "Temperature · K"),
        "clamped-thermal-joint": ("temperature", 1, "Temperature · K"),
        "bracket": ("displacement", 1, "Displacement · µm"),
        "silencer": ("pressure wave", 3, "286 Hz · Pa"),
        "vented-source-cavity": ("pressure wave", 3, "280 Hz · Pa"),
    }[key]
    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(solution / f"case_t{frame:04d}.vtu"))
    reader.Update()
    data = reader.GetOutput()
    x, y, _ = vtk_to_numpy(data.GetPoints().GetData()).T
    values = vtk_to_numpy(data.GetPointData().GetArray(field))
    if key == "gapped-core":
        values = np.hypot(values, vtk_to_numpy(data.GetPointData().GetArray("az im"))) * 1e6
    if key == "vent-panel":
        values = values[:, 0] * 1e6
    if key == "comb-cell":
        values = values * 1e3
    if key == "pot-magnet":
        values = np.linalg.norm(values, axis=1) * 1e3
    if key in ("splitter", "metering-sleeve"):
        values = np.linalg.norm(values, axis=1) * 1e3
    if key == "bracket":
        values = np.linalg.norm(values, axis=1) * 1e6
    if key == "sleeve-pulse":
        values = values[:, 1] * 1e6
    if key == "elastomer-bushing":
        x, y = x + values[:, 0], y + values[:, 1]
        values = values[:, 0] * 1e3
    if key in ("silencer", "vented-source-cavity"):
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
    if key == "pressure-adapter":
        values = values / 1e6
    if key in ("bushing", "metering-sleeve", "pressure-adapter", "oil-heater", "ion-throat", "sleeve-cell",
               "capillary-jacket", "sleeve-pulse"):
        # Mirror the two radial halves of the meridional plane along the bore.
        n = len(x)
        x, y = np.r_[y, y], np.r_[x, -x]
        triangles = np.vstack((triangles, np.array(triangles)[:, ::-1] + n))
        values = np.tile(values, 2) / (1e3 if key == "bushing" else 1)
    if key == "elastomer-bushing":
        n = len(x)
        x, y = np.r_[x, -x], np.r_[y, y]
        triangles = np.vstack((triangles, np.array(triangles)[:, ::-1] + n))
        values = np.tile(values, 2)
    grid = Triangulation(x, y, triangles)
    fig = Figure(figsize=(2, 1.04), dpi=100, facecolor="#edf2f6")
    axes = fig.add_axes([.02, .26, .96, .72])
    axes.set_aspect("equal")
    axes.set_axis_off()
    plot = axes.tripcolor(grid, values, cmap="viridis", shading="gouraud")
    # Keep roundoff at the isothermal inlet out of the contours.
    levels = np.linspace(values.min(), values.max(), 9)[1:-1] if key in ("oil-heater", "ion-throat", "sleeve-cell") else 7
    axes.tricontour(grid, values, levels=levels, colors="white", linewidths=.45, alpha=.55)
    if key == "capillary-jacket":
        for radius in (-.006, .006):
            axes.plot([x.min(), x.max()], [radius, radius], color="#25394b", linewidth=.65)
    if key == "gapped-core":
        # Trace the actual material interfaces on the quadratic mesh.
        from matplotlib.collections import LineCollection
        ids = vtk_to_numpy(data.GetCellData().GetArray("GeometryIds"))
        sides = {}
        interfaces = []
        for i in range(data.GetNumberOfCells()):
            if data.GetCellType(i) != 22:
                continue
            cell = data.GetCell(i)
            for j in range(3):
                a, b = sorted((cell.GetPointId(j), cell.GetPointId((j + 1) % 3)))
                if sides.setdefault((a, b), ids[i]) != ids[i]:
                    interfaces.append([(x[k], y[k]) for k in (a, cell.GetPointId(j+3), b)])
        axes.add_collection(LineCollection(interfaces, colors="#132838", linewidths=.65))
        axes.set_xlim(-.042, .042)
        axes.set_ylim(-.032, .032)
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
