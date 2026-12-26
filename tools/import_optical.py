"""Rebuild the read-only optical shelf from a pinned refractiveindex.info checkout."""
import hashlib
import html
import io
import tarfile
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

PIN = "e6d15e364f70de1cad8a96a20f75689f2fba8b21"


def plain(text):
    text = re.sub(r'<a href="([^"]+)">', r"\1 ", text)
    return " ".join(html.unescape(re.sub("<[^>]*>", "", text)).split())


def generate(root):
    snapshot = subprocess.check_output(["git", "-C", root, "archive", PIN,
                                        "LICENSE", "database/catalog-nk.yml", "database/data/main"])
    archive = tarfile.open(fileobj=io.BytesIO(snapshot))
    paths = set(archive.getnames())

    def read(path):
        return archive.extractfile(path).read()


    def data(path):
        raw = read("database/"+path)
        if b"waived via CC0 1.0" not in raw[:200]:
            raise ValueError(path)
        return yaml.safe_load(raw)

    if not read("LICENSE").startswith(b"CC0 1.0 Universal"):
        raise ValueError("unexpected license")
    cards = {}
    shelf = next(s for s in data("catalog-nk.yml") if s.get("SHELF") == "main")
    for book in shelf["content"]:
        for page in book.get("content", []):
            path = page.get("data", "")
            if not path.startswith("main/"):
                continue
            key = path.split("/")[1]
            # The D2 record explicitly says its original source is unknown.
            if key == "D2" or key in cards:
                continue
            row = data("data/"+path)
            if not row.get("REFERENCES") or not row.get("DATA"):
                continue
            about = f"data/main/{key}/about.yml"
            names = (data(about).get("NAMES") if "database/"+about in paths else None) or [book["name"]]
            fields = {}
            for i, value in enumerate(row["DATA"], 1):
                kind = value["type"]
                if kind.startswith("tabulated "):
                    body = value["data"].strip()
                    header = "λ (µm), "+", ".join(kind.split()[1])
                    fields[f"{i} · {header}"] = body
                elif kind.startswith("formula "):
                    fields[f"{i} · RI.info {kind}"] = (
                        f'λ (µm) {value["wavelength_range"]}\nCoefficients {value["coefficients"]}')
                else:
                    raise ValueError(kind)
            symbol = "CO" if key == "CO1" else key
            cards[key] = dict(name=symbol+" · "+plain(str(names[0])),
                              category="Optics · "+("Elements" if re.fullmatch("[A-Z][a-z]?", key)
                                                   else "Molecules and compounds"),
                              aliases=[plain(str(n)) for n in names], note=plain(page["name"]),
                              optical=plain(row["REFERENCES"]), conditions=plain(row.get("COMMENTS","")),
                              metadata=json.dumps(row.get("CONDITIONS", {}), ensure_ascii=False),
                              path=path, digest=hashlib.sha256(read("database/data/"+path)).hexdigest(),
                              properties=fields)
    return list(cards.values())


if __name__ == "__main__":
    rows = generate(sys.argv[1])
    print(len(rows), sum(len(r["properties"]) for r in rows))
    target = Path(__file__).resolve().parents[1]/"web/src/optical.json"
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
