# P3D visual review

Captured in the running application on Linux. The Workbench used Chromium and
VTK.wasm with software rendering. Material comparison was checked at
1366 × 768. The Windows installer payload was built and inspected on Linux.
Physical Windows review is pending.

| Area | Captures |
| --- | --- |
| Studio Manager | [Projects](manager-projects.png), [Connections](manager-connections.png), [Solvers](manager-solvers.png) |
| Workbench authoring | [Add Physics](physics-selection.png), [Material Library](material-library.png) |
| Property charts | [Aluminium thermal conductivity](material-comparison.png), [Optical material selection](optical-material.png) |
| Boundary conditions | [Traction and fixed support](structural-boundaries.png), [Flow](flow-boundaries.png), [Heat flux and temperature](thermal-boundaries.png) |
| Mesh and Results | [Mesh quality and histogram](mesh-inspection.png), [Solved temperature field](thermal-results.png) |

The structural case applies a uniform +1 MPa Cartesian traction to 100 mm²,
giving a resultant of 100 N. The fixed support is visible through the beam
with the explicit viewport option enabled. The thermal display reopens the
same solved result after inspecting its mesh. The material charts compare
published fits within their individual validity ranges.
