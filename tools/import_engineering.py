"""Rebuild the offline material references. See experiments/p3b2/workflow/materials.md."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import CoolProp
import CoolProp.CoolProp as cp
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
FLUID_REV = "98b3523d5daa98454618d381d2ae53f7471d216b"
ELASTIC = "8c3b342f75da7e7baa1b769b59554485fd647f4cb1da9318d0d1ba3b3b838183"
STONE = "0a7ff1f3df8041863014de01f587f63ae3a3827d094ea85fe52e74461ddcbdf4"


def checked(path: Path, checksum: str) -> Path:
    if sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError(f"Unexpected source revision: {path}")
    return path


def fluids():
    """One HEOS evaluation per substance. No extrapolation to enable missing fields."""
    if CoolProp.__version__ != "7.2.0" or CoolProp.__gitrevision__ != FLUID_REV:
        raise ValueError("Expected CoolProp 7.2.0")
    for name in sorted(cp.FluidsList()):
        if not cp.PropsSI("Tmin", name) <= 293.15 <= cp.PropsSI("Tmax", name):
            continue
        args = ("T", 293.15, "P", 101325, "HEOS::"+name)
        phase = cp.PhaseSI(*args)
        if phase not in ("liquid", "gas", "supercritical_gas"):
            raise ValueError(f"Check phase {phase} of {name}")
        props = {}
        for key, output in (("rho", "Dmass"), ("Cp", "Cpmass"), ("k", "conductivity"),
                            ("mu", "viscosity"), ("c", "speed_of_sound")):
            try:
                value = cp.PropsSI(output, *args)
            except ValueError:
                if key in ("rho", "Cp"):
                    raise
                continue
            props[key] = format(value, ".8g")

        def attr(key):
            return cp.get_fluid_param_string(name, key)

        refs = {key: attr("BibTeX-"+key) for key in ("EOS", "VISCOSITY", "CONDUCTIVITY")}
        aliases = set(attr("aliases").split(",")) - {"", name}
        formula = re.sub(r"_\{(\d+)\}", lambda m: "" if m[1] == "1" else m[1], attr("formula"))
        if formula != "N/A":
            aliases.add(formula)
        yield dict(name=name, id=attr("CAS"), phase=phase, properties=props,
                   aliases=sorted(aliases), refs={k: v for k, v in refs.items() if v})


def crystals(path):
    """Use only de Jong et al.'s CC0 scalar data, one structure per formula."""
    with gzip.open(checked(path, ELASTIC)) as f:
        data = json.load(f)
    seen = set()
    for values in sorted(data["data"], key=lambda r: int(r[0].split("-")[1])):
        row = dict(zip(data["columns"], values, strict=True))
        formula = row["formula"]
        if formula in seen:
            continue
        seen.add(formula)
        props = {k: format(row[v], ".8g") for k, v in
                 (("bulk", "K_VRH"), ("shear", "G_VRH"), ("nu", "poisson_ratio"))}
        yield dict(name=formula, id=row["material_id"], group=row["space_group"], properties=props)


def stones(path):
    """Only the RTU sample block, excluding adjacent commercial and standards compilations."""
    book = openpyxl.load_workbook(checked(path, STONE), read_only=True, data_only=True)
    try:
        sheet = book["Historic material all countries"]
        if sheet["R174"].value != "RTU measurements as part of RIBuild":
            raise ValueError("Expected RTU sample series")
        for i, row in enumerate(sheet.iter_rows(min_row=174, max_row=179, max_col=7, values_only=True), 174):
            _, _, label, rho, porosity, heat, k = row
            name, specimen = label.rsplit(" ", 1)
            yield dict(name=name.replace('"', ''), id=specimen, row=i,
                       properties=dict(rho=str(rho), k=str(k), Cp=format(heat*1000, ".8g"),
                                       porosity=str(porosity)))
    finally:
        book.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elastic", type=Path)
    parser.add_argument("stone", type=Path)
    files = parser.parse_args()
    records = dict(crystals=list(crystals(files.elastic)), fluids=list(fluids()), stones=list(stones(files.stone)))
    sources = dict(
        crystals=dict(doi="10.5061/dryad.h505v", via="10.6084/m9.figshare.7108787.v2",
                      license="CC0-1.0 (Dryad scalar data)", sha256=ELASTIC),
        fluids=dict(version="CoolProp 7.2.0 HEOS", revision=FLUID_REV, license="MIT", K=293.15, Pa=101325),
        stones=dict(doi="10.5281/zenodo.3834309", rows=[174, 179], license="CC-BY-4.0", sha256=STONE),
    )
    for group, rows in records.items():
        if len({r["id"] for r in rows}) != len(rows) or len({r["name"] for r in rows}) != len(rows):
            raise ValueError(f"Duplicate in {group}")
        for r in rows:
            if not all(0 < float(x) < math.inf for x in r["properties"].values()):
                raise ValueError(f"Invalid {group} value for {r['name']}")
        sources[group].update(records=len(rows), coverage=Counter(k for r in rows for k in r["properties"]))
    out = ROOT/"web/src/engineering.json"
    out.write_bytes((json.dumps(records, ensure_ascii=False, indent=2)+"\n").encode("utf-8"))
    manifest = dict(sources=sources, sha256=sha256(out.read_bytes()).hexdigest())
    (ROOT/"experiments/p3b2/workflow/engineering.json").write_bytes((json.dumps(manifest, indent=2)+"\n").encode("utf-8"))


if __name__ == "__main__":
    main()
