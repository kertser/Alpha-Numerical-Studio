"""Write a conforming linear Gmsh tetrahedral mesh as Foundation polyMesh."""
from pathlib import Path

import numpy as np

from . import dicts


def cells_from_mesh(mesh):
    if mesh.order != 1 or not mesh.bulk:
        raise ValueError("OpenFOAM needs linear tetrahedra for this CAD mesh.")
    domains, groups = [], []
    for domain, blocks in sorted(mesh.bulk.items()):
        (kind, conn), = blocks
        if kind != 4 or not len(conn):
            raise ValueError("OpenFOAM needs linear tetrahedra in every fluid domain.")
        domains.append(np.full(len(conn), domain, dtype=np.int64))
        groups.append(conn)
    nodes = mesh.nodes * mesh.scale
    cells = np.concatenate(groups)
    relative = nodes[cells[:, 1:]] - nodes[cells[:, :1]]
    determinants = np.linalg.det(relative)
    if not np.isfinite(determinants).all() or np.any(determinants == 0):
        raise ValueError("The tetrahedral mesh contains a degenerate cell.")
    reverse = determinants < 0
    cells[reverse, 1:3] = cells[reverse, 1:3][:, ::-1]
    return np.concatenate(domains), cells, nodes


def write(mesh, patch_types, folder):
    if not set(patch_types) <= mesh.bnd.keys():
        raise ValueError("The tetrahedral flow mesh is missing a reviewed exterior boundary.")
    domains, cells, nodes = cells_from_mesh(mesh)

    exterior, interfaces, internal, neighbour = {}, {}, [], []
    shared = set()
    for i, (a, b, c, d) in enumerate(cells):
        # With positive volume these triangles point out of the owner.
        for face in ((b, c, d), (a, d, c), (a, b, d), (a, c, b)):
            key = tuple(sorted(face))
            if key in shared:
                raise ValueError("The tetrahedral mesh has a nonmanifold shared face.")
            previous = exterior.pop(key, None)
            if previous is None:
                exterior[key] = (face, i)
            else:
                internal.append(previous)
                neighbour.append(i)
                shared.add(key)
                owner = previous[1]
                if domains[owner] != domains[i]:
                    interfaces[key] = {domains[owner], domains[i]}
    paired = sorted(zip(internal, neighbour), key=lambda item: (item[0][1], item[1]))
    faces = [pair[0] for pair in paired]
    neighbours = [pair[1] for pair in paired]

    patches = []
    for number, groups in sorted(mesh.bnd.items()):
        (kind, triangles), = groups
        if kind != 2 or not len(triangles):
            raise ValueError(f"CAD boundary {number} has no linear surface mesh.")
        if number not in patch_types:
            adjacent = set(mesh.geometry.adj_up["boundary"].get(number, ()))
            for face in triangles:
                if interfaces.pop(tuple(sorted(face)), None) != adjacent:
                    raise ValueError(f"CAD boundary {number} is not a conforming interface between its two fluid domains.")
            continue
        start = len(faces)
        for face in triangles:
            hit = exterior.pop(tuple(sorted(face)), None)
            if hit is None:
                raise ValueError(f"CAD boundary {number} contains a duplicate or internal triangle.")
            faces.append(hit)
        patches.append(f"bnd{number}\n{{\ntype {patch_types[number]};\nnFaces {len(triangles)};\nstartFace {start};\n}}")
    if exterior or interfaces:
        raise ValueError("The tetrahedral mesh contains faces outside the reviewed CAD boundaries or interfaces.")

    path = Path(folder)/"constant"/"polyMesh"
    path.mkdir(parents=True)

    def write_list(name, cls, count, rows):
        with (path/name).open("w", encoding="ascii", newline="\n") as stream:
            stream.write(dicts.header(cls, name, "constant/polyMesh"))
            stream.write(f"{count}\n(\n")
            for item in rows:
                stream.write(f"{item}\n")
            stream.write(")\n")

    write_list("points", "vectorField", len(nodes),
               ("("+" ".join(format(x, ".17g") for x in row)+")" for row in nodes))
    write_list("faces", "faceList", len(faces),
               ("3("+" ".join(map(str, face))+")" for face, _ in faces))
    write_list("owner", "labelList", len(faces), (i for _, i in faces))
    write_list("neighbour", "labelList", len(neighbours), neighbours)
    write_list("boundary", "polyBoundaryMesh", len(patches), patches)

    def zones():
        for domain in sorted(mesh.bulk):
            labels = np.flatnonzero(domains == domain)
            yield (f"dom{domain}\n{{\ncellLabels List<label>\n{len(labels)}\n("
                   + " ".join(map(str, labels)) + ");\n}")

    write_list("cellZones", "cellZoneList", len(mesh.bulk), zones())
    return cells
