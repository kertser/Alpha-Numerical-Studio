"""Bounded project assets and disposable native evaluation. No kernel work in writer transactions."""
from __future__ import annotations

import base64
import io
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import cad_transfer, domain
from .contracts import CadActivity, CadBuild, ValidationError, Error, decode, digest, encode, require
from .storage import load, transaction

LIMIT = 2 << 20  # Legacy JSON command only. The owner binary path uses the configured policy.


def assets(db, state):
    blobs = {}
    for n in domain.model_at(state).root.walk():
        if n.kind == "geom.import":
            name = n.get("file")
            require(re.fullmatch(r"[0-9a-f]{64}\.(step|stp|iges|igs|brep)", name), "asset-integrity")
            row = db.execute("SELECT data FROM assets WHERE name=?", (name,)).fetchone()
            require(row and digest(row[0]) == name.split(".")[0], "asset-integrity")
            blobs[name] = row[0]
    return blobs


def tetrahedral_mesh(root, state, model, fds, *, order=1):
    """Mesh the reviewed CAD in the isolated kernel process used for viewport evaluation."""
    import numpy as np

    from studio.core import meshing
    from studio.core.results import Topology

    scope = state["science"]
    with transaction(root, False) as db:
        blobs = assets(db, state)
    snapshot = dict(state, model=model.to_dict())
    with (tempfile.TemporaryDirectory() as temp, tempfile.TemporaryFile() as result,
          tempfile.TemporaryFile() as progress):
        for name, blob in blobs.items():
            (Path(temp)/name).write_bytes(blob)
        cmd = [sys.executable, "-m", "studio.engineering.cad_worker", temp,
               str(result.fileno()), str(progress.fileno())]
        try:
            completed = subprocess.run(cmd, input=encode([snapshot, {"op": "tetrahedral-mesh", "order": order}]).encode(),
                                       pass_fds=(result.fileno(), progress.fileno(), *fds),
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       timeout=45, env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                                        "PYTHONDONTWRITEBYTECODE": "1", "XDG_CACHE_HOME": temp})
        except (OSError, subprocess.SubprocessError) as exc:
            raise Error("cad-mesh-interrupted") from exc
        require(completed.returncode == 0, "cad-mesh-interrupted")
        result.seek(0)
        raw = result.read((19 << 20) + 1)
    require(4 <= len(raw) <= 19 << 20, "tetrahedral-mesh-limit")
    size, = struct.unpack("<I", raw[:4])
    require(0 < size <= 1 << 16 and len(raw) >= 4 + size, "cad-mesh-metadata")
    record = decode(raw[4:4+size])
    if "error" in record:
        raise Error(record["error"], **record["details"])
    require(record == {"inventory": scope["inventory"], "kernel": scope["kernel"]}, "stale-topology")
    topo = Topology(io.BytesIO(raw[4+size:]))
    groups = scope["entities"]
    domains = {1} if order == 1 else {item["number"] for item in groups["domain"]}
    require(topo.sdim == 3 and topo.order == order and set(topo.bulk) == domains
            and set(topo.bnd) == {item["number"] for item in groups["boundary"]}
            and topo.nodes.ndim == 2 and topo.nodes.shape[1] == 3 and 0 < len(topo.nodes) <= 100000
            and np.isfinite(topo.nodes).all() and math.isfinite(topo.scale) and 0 < topo.scale,
            "invalid-cad-mesh")
    families = ((4, 4), (2, 3)) if order == 1 else ((11, 10), (9, 6))
    for blocks, (family, width) in zip((topo.bulk, topo.bnd), families, strict=True):
        for entries in blocks.values():
            require(len(entries) == 1, "invalid-cad-mesh")
            kind, conn = entries[0]
            require(kind == family and conn.ndim == 2 and conn.shape[1] == width
                    and 0 < len(conn) <= 100000 and conn.dtype.kind in "iu"
                    and 0 <= conn.min() <= conn.max() < len(topo.nodes), "invalid-cad-mesh")
    counts = {region: len(entries[0][1]) for region, entries in topo.bulk.items()}
    cells = sum(counts.values())
    require(0 < cells <= 100000 and topo.quality.keys() == counts.keys(), "invalid-cad-mesh")
    for region, count in counts.items():
        q = topo.quality[region]
        require(q.shape == (count,) and np.isfinite(q).all() and q.max() <= 1 + 8*np.finfo(float).eps,
                "invalid-cad-mesh")
        require(q.min() > 0, "invalid-curved-mesh-quality" if order == 2 else "invalid-cad-mesh",
                minimum=float(q.min()))
        topo.quality[region] = np.minimum(q, 1.)
    quality = np.concatenate(list(topo.quality.values()))
    geo = reviewed_geometry(scope, topo)
    mesh = meshing.MeshResult(topo.sdim, topo.unit, topo.scale, topo.nodes, topo.bulk, topo.bnd,
                              topo.quality, topo.point_nodes, geometry=geo, order=topo.order)
    mesh.stats.update(nodes=len(topo.nodes), elements=cells, order=order,
                      types={"Tetrahedron" if order == 1 else "Tetrahedron 10": cells},
                      min_quality=float(quality.min()), mesher="Gmsh")
    if order == 2:
        mesh.stats.update(avg_quality=float(quality.mean()), boundary_elements=sum(len(entries[0][1]) for entries in topo.bnd.values()))
    return mesh


def reviewed_geometry(scope, topo):
    from studio.core import geometry

    groups = scope["entities"]
    require(digest(groups) == scope["inventory"], "stale-topology")
    bounds = list(zip(*(item["bounds"] for item in groups["domain"]), strict=True))
    extent = tuple(min(axis) for axis in bounds[:3]) + tuple(max(axis) for axis in bounds[3:])
    geo = geometry.GeometryResult(topo.sdim, topo.unit, topo.scale, extent)
    geo.numbers = {key: [item["number"] for item in rows] for key, rows in groups.items()}
    for key, attr in (("up", "adj_up"), ("down", "adj_down"), ("measure", "measure"), ("bounds", "bbox_of")):
        setattr(geo, attr, {level: {item["number"]: item[key] for item in rows} for level, rows in groups.items()})
    geo.named = {name: (item["level"], item["numbers"]) for name, item in scope["named"].items()}
    return geo

class Evaluator:
    def __init__(self):
        self.guard = threading.Lock()
        self.policy = cad_transfer.Policy.configured()
        self.pending = None
        self.active = None
        self.cache = {}

    def upload(self, db, cmd):
        name = cmd.checksum+"."+cmd.format
        try:
            block = base64.b64decode(cmd.chunk, validate=True)
        except ValueError as exc:
            raise Error("invalid-chunk") from exc
        with self.guard:
            if not cmd.offset:
                self.pending = (name, bytearray())
            require(self.pending and self.pending[0] == name and len(self.pending[1]) == cmd.offset, "offset")
            data = self.pending[1]
            require(len(data)+len(block) <= min(LIMIT, self.policy.file), "asset-limit")
            data.extend(block)
            if not cmd.final:
                return dict(offset=len(data))
            self.pending = None
            require(digest(bytes(data)) == cmd.checksum, "asset-integrity")
            cad_transfer.reject_active(data)
            self.policy.check(db, name, len(data))
            db.execute("INSERT OR IGNORE INTO assets VALUES (?,?)", (name, data))
            return dict(name=name, size=len(data))

    def lookup(self, stamp, revision, binary=False):
        with self.guard:
            pair = self.cache.get(stamp)
            require(pair and pair[0]["revision"] == revision, "build-previous-feature")
            return pair[1] if binary else pair[0]

    def run(self, service, cmd):
        require(sys.platform == "linux", "unsupported-platform")
        with service.tx(False) as db:
            head, state = load(db)
            require(state.get("capability") == "cad-v1", "unsupported-capability")
            if cmd.op == "build-activity":
                with self.guard:
                    require(self.active and self.active[0] == cmd.attempt, "inactive")
                    require(self.active[3] == head == cmd.base, "stale")
                    # Only a fixed-size stage and native ID can cross the parser boundary.
                    record = os.pread(self.active[2], 33, 0)
                    stages = {b"F": "feature", b"I": "import", b"N": "topology",
                              b"T": "tessellation", b"V": "validation", b"E": "encoding"}
                    stage = stages.get(record[:1], "starting")
                    ref = record[1:].decode("ascii", "ignore")
                    node = ref if ref in state["ids"].values() else None
                    return CadActivity(attempt=cmd.attempt, revision=head, stage=stage, node=node).model_dump()
            if cmd.op == "cancel-build":
                with self.guard:
                    require(self.active and self.active[0] == cmd.attempt, "inactive")
                    self.active[1].kill()
                    self.active = None
                    return dict(cancelled=True)
            require(head == cmd.base, "stale", head=head)
            blobs = assets(db, state)
        # Stage stdin before publishing the process. A simultaneous cancellation
        # must never leave the writer sending a snapshot to a closed pipe.
        with (tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as output,
              tempfile.TemporaryFile() as request, tempfile.TemporaryFile() as progress):
            request.write(encode([state, cmd.model_dump()]).encode())
            request.seek(0)
            for name, data in blobs.items():
                (Path(tmp)/name).write_bytes(data)
            fd = output.fileno()
            with self.guard:
                require(self.active is None, "build-busy")
                proc = subprocess.Popen([sys.executable, "-m", "studio.engineering.cad_worker", tmp, str(fd), str(progress.fileno())],
                                        stdin=request, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        pass_fds=(fd, progress.fileno()), env=dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                                        PYTHONDONTWRITEBYTECODE="1", HOME=tmp))
                self.active = (cmd.attempt, proc, progress.fileno(), head)
            try:
                proc.communicate(timeout=35)
                with self.guard:
                    require(self.active and self.active[1] is proc, "cancelled")
                require(proc.returncode == 0, "native-build-interrupted")
                output.seek(0)
                raw = output.read(19 << 20)
                require(len(raw) >= 4, "native-build-interrupted")
                size = struct.unpack_from("<I", raw)[0]
                require(size <= 2 << 20, "inventory-limit")
                info, packet = decode(raw[4:4+size]), raw[4+size:]
                if "error" in info:
                    raise Error(info["error"], **info["details"])
                try:
                    CadBuild.model_validate_json(raw[4:4+size])
                except ValidationError as exc:
                    raise Error("invalid-scene") from exc
                levels = {"object", "domain", "boundary", "point"}
                if info["dimension"] == 3:
                    levels.add("edge")
                require(set(info["entities"]) == levels and digest(info["entities"]) == info["topology"]
                        and all(item["number"] == i for group in info["entities"].values()
                                for i, item in enumerate(group, 1)), "invalid-topology")
                require(info["project"] == service.project and info["revision"] == head
                        and info["target"] == cmd.target and digest(packet) == info["packet"], "invalid-scene")
                with service.tx(False) as db:
                    require(load(db)[0] == head, "stale")
                    with self.guard:
                        require(self.active and self.active[1] is proc, "cancelled")
                        self.cache[info["build"]] = info, packet
                        if len(self.cache) > 3:
                            del self.cache[next(iter(self.cache))]
                        self.active = None
                return decode(encode(info))
            except subprocess.TimeoutExpired as exc:
                proc.kill()
                proc.wait()
                raise Error("build-timeout") from exc
            finally:
                with self.guard:
                    if self.active and self.active[1] is proc:
                        self.active = None
