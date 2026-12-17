"""Refresh the public, asset-free sample files from built-in synthetic models."""
import json
from pathlib import Path
from zipfile import ZipFile

from elmerstudio.core import project
from elmerstudio.core.examples import EXAMPLES
from elmerstudio.core.optics import Case, Material, OpticalMesh, Settings, Source

ATTACHMENTS = Path(__file__).resolve().parents[2] / "docs/modules/ROOT/attachments"


def main():
    for name in ("heat_sink", "busbar", "particle_cylinder"):
        path = ATTACHMENTS / f"{name.replace('_', '-')}.esm"
        project.save(EXAMPLES[name][1](), str(path), None, include_solutions=False)
        with ZipFile(path) as saved:
            assert set(saved.namelist()) == {"model.json", "manifest.json"}
            assert not json.loads(saved.read("manifest.json"))["assets"]
    mesh = OpticalMesh.box(divisions=(2, 2, 2))
    materials = {int(domain): Material(absorption=2.) for domain in set(mesh.domains)}
    source = Source(power=[.25, .75], angular="collimated", position=[.125, .34, .73])
    Case(mesh, materials, [source], [254., 320.],
         settings=Settings(packets=64, batches=4, threads=2)).save(ATTACHMENTS / "absorbing-slab.npz")


if __name__ == "__main__":
    main()
