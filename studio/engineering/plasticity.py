"""Sealed Elmer J2 state and a nodal display of its cell values."""
import re

import numpy as np

from .contracts import digest, require

FIELD = "equivalent_plastic_strain"
LAYOUT = "Mean of incident Elmer UMAT cell values"


def state(sol, grid):
    require(sol.meta.get("j2_plasticity") and sol.kind == "study.time" and not sol.moving
            and len(sol.topo.bulk) == 1, "plastic-state-unavailable")
    domain, = sol.topo.bulk
    require(len(sol.topo.bulk[domain]) == 1, "plastic-state-unavailable")
    (family, expected), = sol.topo.bulk[domain]
    vtk_type = {2: 5, 9: 22, 4: 10, 11: 24}.get(family)
    values = grid.cell_data.get("umatstate 8")
    ids = grid.cell_data.get("GeometryIds")
    require(vtk_type is not None and values is not None and ids is not None
            and values.shape == ids.shape == (grid.n_cells,), "plastic-state-unavailable")
    mask = grid.celltypes == vtk_type
    cells = grid.cells_dict[vtk_type]
    cell_values = np.asarray(values[mask])
    require(cells.shape == expected.shape and mask.sum() == len(cells) and np.all(ids[mask] == domain)
            and cell_values.dtype == np.float64 and np.isfinite(cell_values).all() and (cell_values >= 0).all(),
            "plastic-state-unavailable")

    def connectivity(array):
        ordered = np.sort(array, axis=1)
        return ordered[np.lexsort(ordered.T)]

    require(np.array_equal(connectivity(cells), connectivity(expected)), "plastic-state-unavailable")
    return cells, cell_values


def nodal_state(sol, grid):
    cells, values = state(sol, grid)
    indices = cells.ravel()
    count = len(sol.topo.nodes)
    hits = np.bincount(indices, minlength=count)
    require((hits > 0).all(), "plastic-state-unavailable")
    return np.bincount(indices, weights=np.repeat(values, cells.shape[1]), minlength=count)/hits


def report(sol, frame):
    import pyvista as pv

    _, values = state(sol, pv.read(sol.frames[frame].file))
    return dict(cells=len(values), checksum=digest(values.astype("<f8").tobytes()),
                minimum=float(values.min()), maximum=float(values.max()))


def nonlinear_history(log, step_count):
    """Only accept runs with one completed native Newton solve per submitted time step."""
    iterations = re.findall(r"ElasticitySolver: Residual for nonlinear iterate\s+\d+:\s+(\S+)", log)
    completed = log.count("ElasticitySolver: Nonlinear iteration is terminated succesfully")
    require(completed == step_count and len(iterations) >= step_count
            and all(np.isfinite(float(value)) for value in iterations), "plastic-nonlinear-convergence")
    return dict(iteration_kind="ElasticSolver residual", steps=completed,
                final_residual=float(iterations[-1]))
