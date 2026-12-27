"""Extract only explicitly attributed engineering constants from the pinned Standard tree."""
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

import yaml

TREE = "a753246dfd070aa72a21c32cccf16f83d85fb105"
CDA = "https://copper.org/publications/pub_list/pdf/144-8-mechanical.pdf"
UNITS = {
    "Density": ("rho", {"kg/m^3": 1}),
    "YoungsModulus": ("E", {"MPa": 10**6, "GPa": 10**9}),
    "PoissonRatio": ("nu", {"": 1}),
    "ThermalExpansionCoefficient": ("alpha", {"m/m/K": 1, "µm/m/K": "0.000001"}),
    "ThermalConductivity": ("k", {"W/m/K": 1}),
    "SpecificHeat": ("Cp", {"J/kg/K": 1}),
    "ElectricalConductivity": ("sigma", {"MS/m": 10**6}),
}


def extract(root, tree):
    assert tree["sha"] == TREE
    for item in tree["tree"]:
        path = item["path"]
        if not path.startswith(("Metal/Steel/", "Metal/Aluminum/", "Metal/Copper/")):
            continue
        raw = (root/path).read_bytes()
        assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == item["sha"]
        record = yaml.safe_load(raw)
        general = record["General"]
        if general.get("License") != "LGPL-2.0-or-later":
            continue
        assert general.get("Author") in (None, "M. Münch", "Joe Da Silva")
        copper = general.get("Author") == "Joe Da Silva"
        assert general.get("SourceURL") == (CDA if copper else None)
        model = record["Models"]
        standard = model["MaterialStandard"]
        properties = {}
        for section in model.values():
            for key in section.keys() & UNITS.keys():
                field, scales = UNITS[key]
                literal, _, unit = str(section[key]).partition(" ")
                properties[field] = format(Decimal(literal)*Decimal(scales[unit]), "f")
        grade = [standard.get(k) for k in ("MaterialNumber", "StandardCode")]
        yield dict(name=general["Name"], category="Metals / "+("Copper alloys" if copper else standard["KindOfMaterial"]),
                   grade=" · ".join(filter(None, grade)), aliases=general.get("Tags", []),
                   properties=properties, file=path, blob=item["sha"], author=general.get("Author", "Unspecified"),
                   source=general.get("SourceURL"), license=general["License"],
                   conditions="295 K" if copper and "295°K" in general["Description"] else "Conditions unspecified")


if __name__ == "__main__":
    grades = list(extract(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())))
    assert len(grades) == len({g["name"] for g in grades})
    target = Path(__file__).parents[2]/"studio/engineering/grades.json"
    target.write_text("[\n"+",\n".join(json.dumps(g, ensure_ascii=False, sort_keys=True) for g in grades)+"\n]\n")
    print(len(grades), Counter(g["category"] for g in grades))
    print(Counter(k for g in grades for k in g["properties"]))
    print({r: sum(set(keys) <= set(g["properties"]) for g in grades)
           for r, keys in {"solid": ("rho", "E", "nu"), "heat": ("rho", "k", "Cp"),
                           "joule": ("rho", "k", "Cp", "sigma")}.items()})
