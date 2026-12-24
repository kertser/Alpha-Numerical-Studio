"""Bounded model-only interchange. Never extract or resolve paths supplied by an archive."""
from __future__ import annotations

import io
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .contracts import Error, decode, digest, encode, require

LIMIT = 256 * 1024


def ingest(data):
    require(sys.platform == "linux", "unsupported-platform")
    require(isinstance(data, bytes) and len(data) <= LIMIT, "archive-limit")
    try:
        proc = subprocess.run([sys.executable, "-m", "studio.engineering.ingest"], input=data,
                              capture_output=True, timeout=20,
                              env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
    except subprocess.TimeoutExpired as exc:
        raise Error("import-interrupted") from exc
    require(proc.returncode == 0, "import-interrupted")
    reply = decode(proc.stdout)
    if "error" in reply:
        raise Error(reply["error"])
    return reply["state"], dict(archive=digest(data), format=reply["format"], warnings=reply["warnings"])


def export_copy(model, destination):
    """Publish a complete snapshot without replacing an existing file, even in a race."""
    from studio.core import project

    path = Path(destination)
    require(path.suffix == ".esm", "extension")
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        target = Path(scratch) / "snapshot.esm"
        project.save(model, str(target), None, include_solutions=False)
        with target.open("rb") as src:
            os.fsync(src.fileno())
        try:
            os.link(target, path)
        except FileExistsError as exc:
            raise Error("destination-exists") from exc
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return digest(target.read_bytes())


def unpack(data):
    from studio.core.solver_storage import relative_parts

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        require(1 <= len(entries) <= 2 and sum(i.file_size for i in entries) <= LIMIT, "archive-limit")
        files = {}
        for info in entries:
            name = info.filename
            require(info.orig_filename == name and relative_parts(name) == (name,)
                    and name in ("manifest.json", "model.json") and name not in files
                    and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                    and info.compress_type in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED)
                    and not info.flag_bits & 1, "unsupported-archive")
            with archive.open(info) as src:
                raw = src.read(LIMIT+1)
            require(len(raw) == info.file_size, "archive-limit")
            files[name] = decode(raw)
    manifest = files.get("manifest.json", {"format": 1})
    version = manifest["format"]
    require(type(version) is int and version in (1, 2) and not manifest.get("assets")
            and not manifest.get("files") and set(manifest) <= {"format", "solutions", "assets", "files"}
            and manifest.get("solutions", "excluded") in ("included", "excluded"), "unsupported-archive")
    if version == 2:
        require(manifest.get("assets") == {} and manifest.get("files") == {} and "solutions" in manifest,
                "unsupported-archive")
    return files["model.json"], version


def recognize(raw, version):
    """Validate the entire closed tutorial graph before evaluating any supplied expression."""
    from studio.core.model import Model

    from . import domain

    require(set(raw) <= {"root", "format", "schema", "version"}, "unsupported-model")
    model = Model.from_dict(raw)
    require(encode(model.root.to_dict()) == encode(raw["root"]), "lossy-model")
    expected = domain.reference()
    ec = expected.component.child("physics.ec")
    supplied = model.by_tag(ec.tag)
    extras = supplied.children[len(ec.children):]
    require(len(supplied.children) <= 10, "unsupported-model")
    for n in extras:
        require(n.kind == "ec.pot" and not n.enabled and not n.children and not expected.by_tag(n.tag)
                and n.tag in {f"pot{i}" for i in range(2, 7)} and len(n.label) <= 64, "unsupported-model")
        extra = expected.create("ec.pot", ec, tag=n.tag, label=n.label)
        extra.enabled = False

    manual = {}
    for node in expected.root.walk():
        other = model.by_tag(node.tag)
        require(other and node.kind == other.kind, "unsupported-model")
        if node.kind == "params":
            for a, b in zip(node.props["table"], other.props["table"]):
                if a["name"] in domain.PARAMETERS:
                    a["expr"] = b["expr"]
                    require(isinstance(a["expr"], str) and len(a["expr"]) <= 160, "expression-limit")
        for key in domain.PROPERTIES.get(node.kind, ()):
            value = other.props[key]
            require(isinstance(value, str) and len(value) <= 160, "expression-limit")
            node.props[key] = value
        if node.selection and (node.selection.entities or node.kind == "ec.pot"):
            sel = other.selection
            require(not sel.named and not sel.all and sel.level == node.selection.level, "invalid-selection")
            if node.kind in domain.CONTACTS:
                node.selection.entities = sel.entities
            manual[node.tag] = sel
            node.selection.sig = sel.sig
    require(encode(expected.root.to_dict()) == encode(raw["root"]), "unsupported-model")

    # Only the three independently identified bolt ends can be terminals.
    # Invalid non-geometric inputs must still be repairable on import.
    probe = domain.reference()
    for k, v in model.parameter_rows():
        if k == "wbb":
            domain.editing.set_parameters(probe.by_tag("param"), {k: v})
    try:
        width = domain.inputs(probe)["wbb"]["si"]
    except Error:
        width = .05
    geo, contacts = domain.geometry_at(width)
    warnings = ["model-only interchange has no signed model digest"]
    for tag, sel in manual.items():
        n = model.by_tag(tag)
        if n.kind == "ec.pot":
            require(len(sel.entities) == 1 and sel.entities[0] in contacts, "invalid-selection")
        if n.kind == "ec.ground":
            positive = model.by_tag("pot1").selection.entities
            require(sel.entities == sorted(set(contacts)-set(positive)), "invalid-selection")
        if not sel.sig:
            # Numeric-only legacy references must match the independently reconstructed fixture.
            require(n.kind != "ec.pot" or sel.entities == [contacts[-1]], "unsigned-selection")
            domain.editing.sign_selection(n, geo)
            warnings.append(f"{tag} verified against tutorial geometry without prior signatures")
        require(encode(sel.sig) == encode({str(i): geo.signature(sel.level, i) for i in sel.entities}),
                "stale-topology")
    domain.remap(model, geo)
    assessment = domain.diagnose(model)
    warnings.extend(assessment["diagnostics"])
    for key, fact in (assessment["inputs"] or {}).items():
        if fact["implicit_si"]:
            warnings.append(f"{key} uses the canonical SI unit by legacy convention")
    return dict(format=version, state=domain.initial(model), warnings=warnings)


if __name__ == "__main__":
    import resource

    for limit, size in [(resource.RLIMIT_AS, 2 * 1024**3), (resource.RLIMIT_CPU, 10),
                        (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_NOFILE, 64)]:
        resource.setrlimit(limit, (size, size))
    try:
        result = recognize(*unpack(sys.stdin.buffer.read(LIMIT+1)))
    except Error as exc:
        result = exc.payload()
    except Exception:
        result = dict(error="invalid-archive")
    print(encode(result))
