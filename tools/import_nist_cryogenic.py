"""Normalize NIST's log-polynomial cryogenic fits for the reference catalogue.

Run from a prepared checkout with: python tools/import_nist_cryogenic.py
No solver property is created. The display limit is the intersection of the
published data and equation ranges. Piecewise fits retain their separate bands.
"""
from hashlib import sha256
from html.parser import HTMLParser
import json
from math import isfinite, log10
from pathlib import Path
import re
from urllib.parse import quote
from subprocess import check_output

ROOT = "https://trc.nist.gov/cryogenics/materials/"
SOURCES = (
    ("al-5083-o", "Aluminium 5083-O", "Metals / Aluminium 5xxx", ["UNS A95083", "Aluminum 5083-O"], "5083 Aluminum/5083Aluminum_rev.htm"),
    ("al-6061-t6", "Aluminium 6061-T6", "Metals / Aluminium 6xxx", ["UNS A96061", "Aluminum 6061-T6"], "6061 Aluminum/6061_T6Aluminum_rev.htm"),
    ("al-6063-t5", "Aluminium 6063-T5", "Metals / Aluminium 6xxx", ["UNS A96063", "Aluminum 6063-T5"], "6063_T5 Alulminum/6063-T5Aluminum_rev.htm"),
    ("ss-304", "Stainless steel 304", "Metals / Stainless steel", ["UNS S30400", "AISI 304"], "304Stainless/304Stainless_rev.htm"),
    ("ss-304l", "Stainless steel 304L", "Metals / Stainless steel", ["UNS S30403", "AISI 304L"], "304LStainless/304LStainless_rev.htm"),
    ("ss-316", "Stainless steel 316", "Metals / Stainless steel", ["UNS S31600", "AISI 316"], "316Stainless/316Stainless_rev.htm"),
    ("inconel-718", "Inconel 718", "Metals / Nickel alloys", ["UNS N07718", "Alloy 718"], "Iconel 718/Inconel718_rev.htm"),
    ("ti-6al-4v", "Ti-6Al-4V", "Metals / Titanium alloys", ["UNS R56400"], "Ti6Al4V/Ti6Al4V_rev.htm"),
    ("ptfe", "PTFE", "Polymers / Fluoropolymers", ["Teflon", "Polytetrafluoroethylene"], "Teflon/Teflon_rev.htm"),
)


class PropertyTable(HTMLParser):
    """Capture rows from the first properties table and ignore all subsequent tables."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.state = "before"
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if self.state == "before" and tag == "table" and dict(attrs).get("class") == "properties":
            self.state = "table"
        if self.state == "table" and tag == "tr":
            self.rows.append([])
        if self.state == "table" and tag in ("th", "td"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.state == "table" and tag == "table":
            self.state = "after"
        if tag in ("th", "td") and self.cell is not None:
            self.rows[-1].append(" ".join("".join(self.cell).split()))
            self.cell = None


def bounds(text):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*", text)
    if not match:
        raise ValueError(f"Unexpected temperature range {text!r}")
    return [float(value) for value in match.groups()]


def fits(payload):
    table = PropertyTable()
    table.feed(payload.decode("cp1252"))
    if not table.rows:
        raise ValueError("Cryogenic property table missing")
    columns = table.rows[0][1:]
    data = {r[0].lower(): r[1:] for r in table.rows[1:] if r}
    for column, label in enumerate(columns):
        if label == "Thermal Conductivity":
            key, unit, expected = "k", "W/(m·K)", r"(?:units:\s*)?W/\(m[-·•]K\)"
        elif re.fullmatch(r"Specific Heat(?: [12])?", label):
            key, unit, expected = "Cp", "J/(kg·K)", r"J/\(kg[-·•]K\)"
        else:
            raise ValueError(f"Unreviewed property heading {label!r}")
        if not re.fullmatch(expected, data["units"][column]):
            raise ValueError(f"Unexpected unit {data['units'][column]!r}")
        coefficients = [float(data[key][column]) for key in "abcdefghi"]
        measured = bounds(data["data range"][column])
        equation = bounds(data["equation range"][column])
        low, high = max(measured[0], equation[0]), min(measured[1], equation[1])
        fit_error = float(data["curve fit % error relative to data"][column])
        if not (0 < low < high and all(map(isfinite, coefficients)) and 0 <= fit_error < 100):
            raise ValueError("Invalid fit values")
        for i in range(201):
            x = log10(low + (high-low)*i/200)
            exp = sum(a*x**power for power, a in enumerate(coefficients))
            if not isfinite(exp) or not 1e-5 < 10**exp < 100000:
                raise ValueError("Out-of-range fit")
        yield dict(key=key, label=label, unit=unit, coefficients=coefficients,
                   measured=measured, equation=equation, error=fit_error)


def generate():
    records = []
    for key, name, family, aliases, path in SOURCES:
        url = ROOT + quote(path)
        payload = check_output(["curl", "-fsSL", "--max-time", "20", "--max-filesize", "1000000", url])
        if len(payload) > 1_000_000:
            raise ValueError("Unexpected source size")
        records.append(dict(id=key, name=name, category=family, aliases=aliases,
                            url=url, sha256=sha256(payload).hexdigest(), fits=list(fits(payload))))
    return records


if __name__ == "__main__":
    output = Path(__file__).resolve().parents[1]/"web/src/nist-cryogenic.json"
    output.write_text(json.dumps(generate(), indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
