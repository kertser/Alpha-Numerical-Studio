"""One disposable native CAD evaluation. Receives only a snapshot and staged immutable assets."""
from __future__ import annotations

import ctypes as ct
import errno
import io
import os
import resource
import struct
import sys

import gmsh
import numpy as np
import numpy.ctypeslib  # load before restricting file access
import numpy.ma

from studio.core import geometry
from . import domain, modeling
from .contracts import Error, decode, digest, encode, require


def restrict():
    """Fail closed for file import. Landlock ABI 3, read-only staging, no network or exec."""
    libc = ct.CDLL(None, use_errno=True)
    sec = ct.CDLL("libseccomp.so.2")
    require(os.uname().machine == "x86_64" and libc.syscall(444, 0, 0, 1) >= 3, "sandbox-unavailable")
    mask = ct.c_uint64((1 << 15)-1)
    rules = libc.syscall(444, ct.byref(mask), 8, 0)
    folder = os.open(".", os.O_PATH)
    allow = ct.create_string_buffer(struct.pack("=Qi", 4 | 8, folder))
    require(rules >= 0 and not libc.syscall(445, rules, 1, allow, 0)
            and not libc.prctl(38, 1, 0, 0, 0) and not libc.syscall(446, rules, 0), "sandbox-unavailable")
    os.close(folder)
    os.close(rules)
    sec.seccomp_init.restype = ct.c_void_p
    ctx = ct.c_void_p(sec.seccomp_init(0x7fff0000))
    require(ctx.value, "sandbox-unavailable")
    for name in ("socket", "connect", "execve", "execveat", "ptrace", "process_vm_writev", "process_vm_readv",
                 "kill", "pidfd_getfd", "io_uring_setup"):
        nr = sec.seccomp_syscall_resolve_name(name.encode())
        require(nr >= 0 and not sec.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, nr, 0), "sandbox-unavailable")
    require(not sec.seccomp_load(ctx), "sandbox-unavailable")


def entity(geo, ids, level, num):
    sig = geo.signature(level, num)
    owners = sorted(ids[k] for k in sig[7].split("+") if k)
    return dict(number=num, owners=owners, signature=sig, bounds=geo.bbox_of[level][num],
                up=geo.adj_up[level].get(num, []), down=geo.adj_down[level].get(num, []), measure=sig[6])


def partition_edges(geo, entities):
    """Display hints only. Compare incident surface tangent planes along each
    fragmented curve. Never infer continuity from tessellation triangles."""
    hints = {}
    for edge in entities.get("edge", []):
        faces = edge["up"]
        if not faces or len(faces) > 8:
            continue
        number = edge["number"]
        tag = geo.tag_of["edge"][number]
        try:
            if len(faces) == 1:
                # Periodic parameter seam or degenerate curve of a closed face.
                face = geo.tag_of["boundary"][faces[0]]
                if sum(abs(t) == tag for _, t in gmsh.model.getBoundary(
                        [(2, face)], combined=False, oriented=True)) == 2:
                    hints[str(number)] = [[faces[0]]]
                continue
            groups = [entities["boundary"][i-1]["up"] for i in faces]
            if all(g == groups[0] for g in groups):
                continue  # preserve ordinary feature edges, including blends
            lo, hi = gmsh.model.getParametrizationBounds(1, tag)
            points = gmsh.model.getValue(1, tag, lo+(hi-lo)*np.array([.13, .37, .61, .87]))
            normals = []
            for i in faces:
                face = geo.tag_of["boundary"][i]
                uv = gmsh.model.getParametrization(2, face, points)
                normals.append(gmsh.model.getNormal(face, uv).reshape(4, 3))
            pairs = [[faces[i], faces[j]] for i in range(len(faces)) for j in range(i)
                     if groups[i] != groups[j] and np.all(
                         np.abs((normals[i]*normals[j]).sum(axis=1)) > 1-1e-12)]
            if pairs:
                hints[str(number)] = pairs
        except Exception:
            continue  # Uncertain continuity leaves the native edge available.
    return hints


def metric(dim, tag):
    """Native model coordinates. These optional readings never participate in identity."""
    out = dict(centroid=[], normal=[], radius=None)
    try:
        out["centroid"] = list(gmsh.model.occ.getCenterOfMass(dim, tag))
        kind = gmsh.model.getType(dim, tag)
        if dim == 2 and kind == "Plane":
            out["normal"] = list(gmsh.model.getNormal(tag, [0., 0.]))
        elif dim == 1 and kind == "Circle":
            low, high = gmsh.model.getParametrizationBounds(dim, tag)
            k = float(gmsh.model.getCurvature(dim, tag, (low+high)*.5)[0])
            if k > 0:
                out["radius"] = 1/k
    except Exception:
        pass  # Unsupported kernel query. Leave the corresponding reading absent.
    return out


def mapping(geo, ids, level, saved, current):
    if level == "object":
        matches = [x["number"] for x in current if x["owners"] == saved["owners"]]
    else:
        try:
            hit = domain.unique_match(geo, level, saved["signature"])
        except Error as exc:
            return dict(status=exc.code, previous=saved["number"])
        matches = [x["number"] for x in current if x["number"] == hit and x["owners"] == saved["owners"]]
    if len(matches) != 1 or not saved["owners"]:
        return dict(status="lost-selection", previous=saved["number"])
    num = matches[0]
    same = saved["number"] == num and saved["signature"] == current[num-1]["signature"]
    return dict(status="unchanged" if same else "remapped", previous=saved["number"], number=num)


def activity(stage, node=""):
    if _progress is not None:
        os.pwrite(_progress, stage + node.encode("ascii").ljust(32), 0)


_progress = None


class Builder(geometry.GeometryBuilder):
    def _number(self, object_names):
        activity(b"N")
        return super()._number(object_names)

    def _tessellate(self, res):
        activity(b"T")
        return super()._tessellate(res)

    def _build_feature(self, occ, f):
        activity(b"F", self.ids[f.tag])
        self.failed = f
        if self.ids[f.tag] in self.state["supports"]:
            support = self.state["supports"][self.ids[f.tag]]
            require(support["prefix"] == modeling.prefix(self.model, self.ids, f.parent, f.parent.children.index(f)),
                    "rebind-required", feature=f.label)
            occ.synchronize()
            if support["level"] in ("boundary", "edge"):
                # Same prefix ordering as the native face-plane builder.
                current = self._number(list(self.objects))
                level = support["level"]
                for item in support["entities"]:
                    sig = current.signature(level, item["number"])
                    require(sig and sig[:7] == item["signature"][:7], "rebind-required", feature=f.label)
                if level == "edge":
                    # The native operator indexes the sorted OCC edges of just the input solids.
                    # Map the verified global signature to that local ordering for this build only.
                    volumes = [dt for tag in f.get("input") for dt in self.objects[tag] if dt[0] == 3]
                    faces = gmsh.model.getBoundary(volumes, combined=False, oriented=False)
                    tags = sorted({abs(t) for _, t in gmsh.model.getBoundary(faces, combined=False, oriented=False)})
                    picks = [current.tag_of[level][item["number"]] for item in support["entities"]]
                    require(set(picks) <= set(tags), "wrong-edge-input")
                    original = f.get("edges")
                    f.props["edges"] = " ".join(str(tags.index(t)+1) for t in picks)
            else:
                # Native corner indices are ordered by local x,y over the sketch's faces only.
                points = {p for dts in self.objects.values() for d, t in dts if d == 2
                          for _, p in gmsh.model.getBoundary([(2, t)], combined=False, oriented=False, recursive=True)}
                xy = np.array([gmsh.model.getValue(0, p, [])[:2] for p in points])
                tol = max(np.ptp(xy, axis=0).max(), 1e-12)*1e-9
                order = sorted(xy, key=lambda v: tuple(np.round(v/tol)))
                for item in support["entities"]:
                    require(item["number"] <= len(order) and np.allclose(order[item["number"]-1],
                            item["signature"][:2], rtol=0, atol=1e-12), "rebind-required", feature=f.label)
        # The native Boolean APIs consume their arguments. Preserve originals by operating on copies.
        self.retain = f.kind in modeling.BOOLEANS and f.get("keep")
        try:
            super()._build_feature(occ, f)
        finally:
            if self.state["supports"].get(self.ids[f.tag], {}).get("level") == "edge":
                f.props["edges"] = original
        if f.kind not in geometry.GEOMETRIC_SELECTIONS:
            require(self.objects.get(f.tag), "empty-result", feature=f.label)
        require(sum(map(len, self.objects.values())) <= 512, "object-limit")
        self.failed = None

    def _take(self, names, keep=False):
        shapes = super()._take(names, keep)
        return gmsh.model.occ.copy(shapes) if self.retain and keep else shapes

    def _import(self, occ, f, path):
        activity(b"I", self.ids[f.tag])
        start = len(self.messages)
        shapes = super()._import(occ, f, path)
        require(all(d == self.sdim for d, t in shapes), "unsupported-import-dimension", feature=f.label)
        self.imports.append(dict(node=self.ids[f.tag], asset=path, heal=f.get("heal"), bodies=len(shapes),
                                 unit=self.unit, measure=sum(occ.getMass(d, t)*self.ufac**d for d, t in shapes),
                                 messages=self.messages[start:], tolerance=self.HEAL_RTOL))
        return shapes


def packet(geo, info):
    face = "boundary" if geo.sdim == 3 else "domain"
    edge = {1: "domain", 2: "boundary", 3: "edge"}[geo.sdim]
    coords, tris, faces, lines, curves = [], [], [], [], []
    offset = 0
    require(set(geo.display[edge if geo.sdim == 1 else face]) == set(geo.numbers[edge if geo.sdim == 1 else face]),
            "incomplete-tessellation")
    primitives = [(edge, lines, curves)]
    if geo.sdim > 1:
        primitives.insert(0, (face, tris, faces))
    for level, groups, numbers in primitives:
        for number, (xyz, cells) in geo.display[level].items():
            coords.append(xyz)
            groups.append(cells+offset)
            numbers.append(np.full(len(cells), number))
            offset += len(xyz)
    points = geo.numbers["point"]
    if points:
        coords.append(np.array([geo.display["point"][i] for i in points]))
        offset += len(points)
    require(coords and offset <= 250000, "scene-limit")
    xyz = np.concatenate(coords)*geo.scale
    arrays = [np.concatenate(x) if x else np.array([]) for x in (tris, faces, lines, curves)]
    tri, numbers, segments, tags = arrays
    require(len(numbers) <= 250000 and len(tags) <= 750000 and np.isfinite(xyz).all()
            and all(not a.size or (a.min() >= 0 and a.max() < offset) for a in [tri, segments]), "scene-limit")
    payload = xyz.astype("<f8").tobytes()+b"".join(a.astype("<i4").tobytes() for a in arrays)
    require(len(payload) <= 16 << 20, "scene-limit")
    items = info["entities"][face]
    header = encode(dict(**modeling.source(info), version=1, world="m", representation="Native CAD tessellation",
                         hash=digest(payload), run=None, artifact=None, source=None, terminals=[], cad=True,
                         domains=geo.count("domain"), boundaries=geo.count("boundary"), triangles=len(numbers),
                         points=offset, lines=len(tags), surface=face, vertices=len(points), curves=geo.count(edge),
                         owners={str(x["number"]): next(iter(x["owners"]), None) for x in items},
                         signatures={str(x["number"]): digest(x["signature"]) for x in items})).encode()
    require(len(header) <= 32768, "scene-limit")
    return struct.pack("<I", len(header))+header+payload


def evaluate(state, cmd):
    model, ids = domain.model_at(state), state["ids"]
    target = domain.resolve(model, ids, cmd["target"])
    comp = model.component_of(target)
    require(comp and target.is_active() and target.kind in modeling.FEATURES | {"geometry", "geom.finalize"},
            "invalid-build-target")
    model.set_active(comp)
    geom = comp.child("geometry")
    final = target.kind in ("geometry", "geom.finalize")
    local = target.parent.kind == "geom.workplane"
    parent = target.parent if local else geom
    stop = len(parent.children) if final else parent.children.index(target)+1
    stamp = modeling.prefix(model, ids, parent, stop)
    with geometry.session("CAD"):
        gb = Builder(model, geom)
        gb.state, gb.ids, gb.imports, gb.failed = state, ids, [], None
        if local:
            gb.sdim, gb.in_plane = 2, True
            gb.geom = NodeProxy(geom, parent.children)
        try:
            geo = gb.build(upto=None if final else target, finalize=final)
        except Error:
            raise
        except Exception as exc:
            if isinstance(exc.__cause__, Error):
                raise exc.__cause__
            feature = gb.failed or target
            reason = str(exc)[:200] if not any(n.kind == "geom.import" for n in geom.walk()) else "Check CAD format, units, repair and solid closure"
            raise Error("geometry-failed", node=ids[feature.tag], feature=feature.label, reason=reason) from exc
        activity(b"V")
        require(not final or geo.count("domain"), "no-domains")
        require(sum(map(len, geo.numbers.values())) <= 4096, "topology-limit")
        entities = {k: [entity(geo, ids, k, i) for i in nums] for k, nums in geo.numbers.items()}
        entities["object"] = [dict(number=i, owners=[ids[tag]], signature=[ids[tag]],
                                   down=geo.object_domains.get(tag, []), up=[], bounds=[], measure=None)
                              for i, tag in enumerate(geo.objects, 1)]
        metrics = {level: [metric(dim, geo.tag_of[level][i]) for i in geo.numbers[level]]
                   for level, dim in geometry.levels_for(geo.sdim).items() if dim}
        topology = digest(entities)
        build = digest([cmd["project"], cmd["base"], cmd["target"], topology, stamp, gmsh.__version__])
        info = dict(project=cmd["project"], component=ids[comp.tag], revision=cmd["base"], target=cmd["target"],
                    final=final, local=local, dimension=geo.sdim, unit=geo.unit, scale=geo.scale, prefix=stamp,
                    smooth=partition_edges(geo, entities),
                    topology=topology, build=build, metrics=metrics, entities=entities, messages=geo.messages,
                    named={k: dict(level=l, numbers=nums) for k, (l, nums) in geo.named.items()},
                    frames={ids[t]: [list(v) for v in w["frame"]] for t, w in gb.wp_objects.items()},
                    imports=gb.imports, mappings={}, kernel=gmsh.__version__)
        if geo.pairs:
            info["pairs"] = [dict(key=key, source=src, destination=dst, **(
                {"initial_clearance_m": geo.pair_clearance_m[key]} if key in geo.pair_clearance_m else {}))
                for key, src, dst in geo.pairs]
        for name, group in state["selections"].items():
            level = group["level"]
            if not final or group["source"]["component"] != ids[comp.tag] or level not in entities:
                continue
            results = [mapping(geo, ids, level, item, entities[level]) for item in group["entities"]]
            hits = [r["number"] for r in results if "number" in r]
            for result in results:
                if hits.count(result.get("number")) > 1:
                    result.pop("number")
                    result["status"] = "ambiguous-selection"
            info["mappings"][name] = results
        activity(b"E")
        raw = packet(geo, info)
        info["packet"] = digest(raw)
        return info, raw


class NodeProxy:
    """Local sketch keeps the enclosing geometry's unit and angle conventions."""
    def __init__(self, geom, children):
        self.get = geom.get
        self.children = children


def main():
    global _progress
    _progress = int(sys.argv[3])
    os.chdir(sys.argv[1])
    for key, cap in [(resource.RLIMIT_AS, 4 << 30), (resource.RLIMIT_CPU, 30),
                     (resource.RLIMIT_FSIZE, 19 << 20), (resource.RLIMIT_CORE, 0)]:
        resource.setrlimit(key, (cap, cap))
    state, cmd = decode(sys.stdin.buffer.read())
    try:
        if cmd.get("op") == "tetrahedral-mesh":
            # Load Python and NumPy's archive writer while imports are still unrestricted.
            from studio.core import acoustics, meshing, results
            np.savez_compressed(io.BytesIO(), test=np.zeros(1))
        imports = [n.get("file") for n in domain.model_at(state).root.walk() if n.kind == "geom.import"]
        if any(name.endswith((".igs", ".iges")) for name in imports):
            # In a fresh 4.15.2 process, IGES can fail to set the target unit until
            # the OCC exchange drivers initialize. Register them with a private
            # point export, discard it and clear the model before reading any asset.
            with geometry.session("initialize exchange") as g:
                g.model.occ.addPoint(0, 0, 0)
                g.model.occ.synchronize()
                g.write("initialize.step")
                os.unlink("initialize.step")
                g.clear()
        if imports:
            restrict()
        if cmd.get("op") == "tetrahedral-mesh":
            model = domain.model_at(state)
            order = cmd.get("order", 1)
            require(order in (1, 2), "invalid-cad-mesh")

            def create_builder(model, geom, overrides):
                gb = Builder(model, geom, overrides)
                gb.state, gb.ids, gb.imports, gb.failed = state, state["ids"], [], None
                return gb

            mesh = meshing.Mesher(model).run(geometry_builder=create_builder, optimize_high_order=order == 2)
            geo = mesh.geometry
            groups = {level: [entity(geo, state["ids"], level, i) for i in geo.numbers[level]]
                      for level in state["science"]["entities"]}
            require(digest(groups) == state["science"]["inventory"], "stale-topology")
            require(mesh.sdim == 3 and mesh.order == order and len(mesh.nodes) <= 100000
                    and sum(len(c) for items in mesh.bulk.values() for _, c in items) <= 100000,
                    "tetrahedral-mesh-limit")
            buffer = io.BytesIO()
            results.topology_to_npz(mesh, buffer)
            info, packet_bytes = dict(inventory=digest(groups), kernel=gmsh.__version__), buffer.getvalue()
        else:
            info, packet_bytes = evaluate(state, cmd)
    except Error as exc:
        info, packet_bytes = exc.payload(), b""
    header = encode(info).encode()
    with os.fdopen(int(sys.argv[2]), "wb") as f:
        f.write(struct.pack("<I", len(header))+header+packet_bytes)


if __name__ == "__main__":
    main()
