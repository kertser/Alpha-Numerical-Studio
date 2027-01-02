"""Measure the angular normalization used by native axisymmetric current assembly."""
import math

import numpy as np

from .elmer_mesh import ElmerMesh


def annular_probe():
    inner, outer, length, conductivity = .01, .02, .03, 6.
    mesh = ElmerMesh()
    mesh.nodes = np.array([[inner, 0, 0], [outer, 0, 0], [outer, length, 0], [inner, length, 0]])
    mesh.bulk = [(1, 303, np.array([[1, 2, 3], [1, 3, 4]]))]
    mesh.boundary = [(i, 202, np.array([edge])) for i, edge in enumerate(((1, 2), (2, 3), (3, 4), (4, 1)), 1)]
    sif = f'''Header
  Mesh DB "." "mesh"
  Results Directory "results"
End
Simulation
  Coordinate System = "Axi Symmetric"
  Simulation Type = "Steady State"
  Steady State Max Iterations = 1
End
Body 1
  Equation = 1
  Material = 1
End
Equation 1
  Active Solvers(1) = 1
End
Material 1
  Electric Conductivity = Real {conductivity}
End
Solver 1
  Equation = "Static Current"
  Procedure = "StatCurrentSolve" "StatCurrentSolver"
  Variable = Potential
  Variable DOFs = 1
  Vector Assembly = False
  Calculate Loads = True
  Linear System Solver = Direct
  Linear System Direct Method = UMFPack
End
Solver 2
  Equation = "Result Output"
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = "case"
  Vtu Format = True
  Single Precision = False
  Exec Solver = After Saving
End
Boundary Condition 1
  Target Boundaries(1) = 1
  Potential = Real 1.0
End
Boundary Condition 2
  Target Boundaries(1) = 3
  Potential = Real 0.0
End
'''
    return mesh, sif, conductivity*(outer**2-inner**2)/(2*length)


def axial_factor(file, expected):
    from pyvista import read

    grid = read(file)
    loads = grid.point_data.get("potential loads")
    if loads is None or loads.shape != (4,) or not np.isfinite(loads).all():
        return None
    z = grid.points[:, 1]
    low, high = (float(loads[z == end].sum()) for end in (z.min(), z.max()))
    for normalization in (1., math.tau):
        if np.allclose((low, high), (expected*normalization, -expected*normalization), rtol=1e-7, atol=0):
            return normalization
    return None
