"""Generate a wavy solid as an unpadded STEP source using a 201 × 201 B-spline net."""
import math
import sys

import gmsh

gmsh.initialize()
try:
    gmsh.model.add("smooth")
    n = 201
    occ = gmsh.model.occ
    points = [occ.addPoint(x*.5, y*.5, 10 + 2*math.sin(x*.04)*math.cos(y*.04))
              for y in range(n) for x in range(n)]
    face = occ.addBSplineSurface(points, n)
    occ.extrude([(2, face)], 0, 0, -10)
    occ.remove([(0, i) for i in points])
    occ.synchronize()
    gmsh.write(sys.argv[1])
finally:
    gmsh.finalize()
