"""Area-weighted diagnostics from native Foundation no-slip wall faces."""
import re

import numpy as np

from . import dicts


def _field(path, dimensions):
    text = dicts.read_text(path)
    match = re.search(r"\bdimensions\s+\[([^\]]*)\]\s*;", text)
    if match is None:
        raise ValueError("Missing OpenFOAM field dimensions")
    actual = tuple(float(number) for number in match[1].split())
    if actual != dimensions and (actual or any(dimensions)):
        raise ValueError("Incompatible OpenFOAM wall field dimensions")
    return text


def _statistics(values, weights, centres):
    minimum, maximum = float(values.min()), float(values.max())
    histogram, edges = np.histogram(values, bins=12 if maximum > minimum else [minimum, maximum],
                                    range=(minimum, maximum) if maximum > minimum else None, weights=weights)
    return dict(minimum=minimum, maximum=maximum, mean=float(np.average(values, weights=weights)),
                maximum_at_m=centres[values.argmax()].tolist(),
                area_histogram=dict(edges=edges.tolist(), fractions=(histogram/weights.sum()).tolist()))


def inspect(mesh, conditions, time, dimension, density, turbulent):
    """Keep face association and convert kinematic stress to physical tangential traction."""
    shear = dict(dicts.vector_patch_values(_field(time/"wallShearStress", (0, 2, -2, 0, 0, 0, 0))))
    yplus = {}
    if turbulent:
        _field(time/"yPlus", (0,)*7)
        yplus = {name: values for name, _, values in dicts.scalar_patches(time/"yPlus")}
    depth = float(np.ptp(mesh.points[:, 2])) if dimension == 2 else 1.
    if not np.isfinite([density, depth]).all() or min(density, depth) <= 0:
        raise ValueError("Invalid wall measure or material density")
    rows = []
    face_data = {key: [] for key in ("native_face", "boundary", "centre_m", "vertices_m", "measure",
                                     "kinematic_stress_m2_s2", "traction_Pa")}
    if turbulent:
        face_data["y_plus"] = []
    for wall in (row for row in conditions if row["kind"] == "wall"):
        name = f'bnd{wall["number"]}'
        patch = mesh.patch(name)
        faces = mesh.patch_faces(name)
        if not len(faces) or patch["type"] != "wall" or name not in shear:
            raise ValueError(f"{name}: missing native wall traction")
        nodes = mesh.points[mesh.faces[faces]]
        local = nodes - nodes[:, :1]
        normals = np.cross(local, np.roll(local, -1, axis=1)).sum(axis=1)
        twice_area = np.linalg.norm(normals, axis=1)
        if not np.isfinite(twice_area).all() or np.any(twice_area <= 0):
            raise ValueError(f"{name}: invalid wall face area")
        normal = normals / twice_area[:, None]
        centres = nodes.mean(axis=1)
        if dimension == 2:
            centres[:, 2] = 0.
        area = twice_area * .5 / depth
        if shear[name].shape not in ((3,), (len(faces), 3)):
            raise ValueError(f"{name}: native traction count differs from wall face count")
        kinematic = np.broadcast_to(shear[name], (len(faces), 3))
        values = kinematic * density
        tangent = values - np.einsum("ij,ij->i", values, normal)[:, None] * normal
        magnitude = np.linalg.norm(tangent, axis=1)
        if not np.isfinite(magnitude).all():
            raise ValueError(f"{name}: non-finite wall traction")
        row = dict(boundary=wall["number"], label=wall["label"], faces=len(faces),
                   measure=float(area.sum()), shear_Pa=_statistics(magnitude, area, centres),
                   mean_traction_Pa=np.average(tangent, weights=area, axis=0).tolist())
        arrays = dict(native_face=faces, boundary=np.full(len(faces), wall["number"], dtype=np.int64),
                      centre_m=centres, vertices_m=nodes, measure=area, kinematic_stress_m2_s2=kinematic,
                      traction_Pa=tangent)
        if turbulent:
            value = yplus.get(name)
            if value is None or np.shape(value) not in ((), (len(faces),)):
                raise ValueError(f"{name}: missing native y+")
            value = np.broadcast_to(value, (len(faces),))
            if not np.isfinite(value).all() or np.any(value < 0):
                raise ValueError(f"{name}: invalid native y+")
            row["y_plus"] = _statistics(value, area, centres)
            arrays["y_plus"] = value
        for key, array in arrays.items():
            face_data[key].append(array)
        rows.append(row)
    if not rows:
        raise ValueError("No native no-slip wall faces")
    return dict(status="available", time_directory=time.name, measure_unit="m" if dimension == 2 else "m^2",
                density_kg_m3=density, boundaries=rows), {key: np.concatenate(parts) for key, parts in face_data.items()}
