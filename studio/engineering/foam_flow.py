"""Read boundary histories sealed with native Foundation output frames."""
import io
import math
import re
import zipfile

from studio.core.backends.openfoam.case import time_name

from . import fields
from .contracts import decode, digest, require
from .foam import BOUNDARY_FLOW_HISTORY


def selection(spec, result):
    foam = result.get("foam", {})
    require(foam.get("flow_history_hash") and result.get("series"), "foam-flow-history-unavailable")
    final = foam.get("flow_balance") or {}
    available = {row["boundary"]: row for row in final.get("boundaries", ())}
    require(len(set(spec.boundaries)) == len(spec.boundaries) and set(spec.boundaries) <= available.keys()
            and (not spec.plot_scale or not spec.plot_scale.frequency)
            and (spec.quantity != "pressure" or len(spec.boundaries) == 1)
            and (spec.quantity != "pressure-drop" or len(spec.boundaries) == 2), "foam-flow-selection")
    return foam["flow_history_hash"], final["unit"], available


def saved_history(result, blob, checksum):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(BOUNDARY_FLOW_HISTORY in archive.namelist() and
                archive.getinfo(BOUNDARY_FLOW_HISTORY).file_size <= 4 << 20, "foam-flow-history-unavailable")
        raw = archive.read(BOUNDARY_FLOW_HISTORY)
    require(digest(raw) == checksum, "foam-flow-history-mismatch")
    saved = decode(raw)
    times, _ = fields.series_axis(result, "time")
    require(len(saved) == len(times), "foam-flow-history-mismatch")
    return zip(times, result["series"], saved, strict=True)


def evaluate(spec, result, blob):
    checksum, flow_unit, available = selection(spec, result)
    history = saved_history(result, blob, checksum)
    labels = [available[boundary]["label"] for boundary in spec.boundaries]
    units = flow_unit if spec.quantity == "flow" else "Pa"
    label = {"flow": "Signed boundary flow", "pressure": "Mean static pressure",
             "pressure-drop": "Static pressure drop"}[spec.quantity]
    samples = []
    for index, (time, frame, archived) in enumerate(history):
        text = archived.get("time_directory", "")
        require(archived["frame"] == index and archived["time_s"] == time and text == time_name(time),
                "foam-flow-history-mismatch")
        item = dict(frame=index, coordinate=time, source=frame["source"], value=None,
                    issue="Native boundary data unavailable", native_time=text)
        if balance := archived.get("balance"):
            hashes = archived.get("hashes") or {}
            require(set(hashes) == {"p", "phi"} and all(re.fullmatch(r"[a-f0-9]{64}", value) for value in hashes.values())
                    and balance["unit"] == flow_unit, "foam-flow-history-mismatch")
            records = {row["boundary"]: row for row in balance["boundaries"]}
            require(len(records) == len(balance["boundaries"]) and records.keys() == available.keys()
                    and all(row["label"] == available[key]["label"] for key, row in records.items()),
                    "foam-flow-history-mismatch")
            chosen = [records[number] for number in spec.boundaries]
            if spec.quantity == "flow":
                value = sum(row["outward"] for row in chosen)
            elif spec.quantity == "pressure":
                value = chosen[0]["pressure_Pa"]
            else:
                value = chosen[0]["pressure_Pa"] - chosen[1]["pressure_Pa"]
            require(math.isfinite(value), "foam-flow-history-mismatch")
            item.update(value=value, issue=None, native_inputs=hashes)
        samples.append(item)
    require(any(item["value"] is not None for item in samples), "foam-flow-history-unavailable")
    method = ("Native Foundation face flux φ summed with outward sign." if spec.quantity == "flow" else
              "Area-weighted native boundary pressure converted from kinematic units with the archived density.")
    if flow_unit == "m^2/s" and spec.quantity == "flow":
        method += " Reported per metre of out-of-plane depth."
    if spec.quantity == "pressure-drop":
        method += " The second boundary pressure is subtracted from the first."
    report = dict(kind="series", axis="time", axis_unit="s", source=result["source"], samples=samples, method=method,
                  native_flow=dict(label=label, unit=units, boundaries=spec.boundaries, labels=labels, checksum=checksum))
    if stats := fields.time_statistics(samples):
        report["time_statistics"] = stats
    return report


def domain_selection(spec, result):
    foam = result.get("foam", {})
    final = foam.get("flow_balance") or {}
    interfaces = final.get("interfaces", {}).get("rows", ())
    require(foam.get("flow_history_hash") and interfaces and result.get("series"), "foam-domain-history-unavailable")
    pairs = {(row["a"], row["b"]) for row in interfaces}
    require(tuple(spec.domains) in pairs and (not spec.plot_scale or not spec.plot_scale.frequency), "foam-domain-selection")
    return foam["flow_history_hash"], final["unit"], pairs


def evaluate_domains(spec, result, blob):
    checksum, unit, pairs = domain_selection(spec, result)
    pair = tuple(spec.domains)
    key, label = {"net": ("net_a_to_b", "Net domain flow · A to B"), "a-to-b": ("a_to_b", "Domain flow · A to B"),
                  "b-to-a": ("b_to_a", "Domain flow · B to A")}[spec.quantity]
    samples = []
    for index, (time, frame, archived) in enumerate(saved_history(result, blob, checksum)):
        native_time = archived.get("time_directory")
        require(archived["frame"] == index and archived["time_s"] == time and native_time == time_name(time),
                "foam-flow-history-mismatch")
        item = dict(frame=index, coordinate=time, source=frame["source"], native_time=native_time,
                    value=None, issue="Native domain flow unavailable")
        if balance := archived.get("balance"):
            layers = balance.get("interfaces", {})
            native_hash = layers.get("phi_sha256", "")
            require(re.fullmatch(r"[a-f0-9]{64}", native_hash)
                    and native_hash == (archived.get("hashes") or {}).get("phi") and balance["unit"] == unit,
                    "foam-flow-history-mismatch")
            ordered = layers.get("rows", ())
            transfers = {(row["a"], row["b"]): row[key] for row in ordered}
            require(transfers.keys() == pairs and len(transfers) == len(ordered)
                    and math.isfinite(transfers[pair]), "foam-flow-history-mismatch")
            item.update(value=transfers[pair], issue=None, native_inputs={"phi": native_hash})
        samples.append(item)
    require(any(item["value"] is not None for item in samples), "foam-domain-history-unavailable")
    method = "Native internal face flux summed by domain pair. A and B identify the two adjacent fluid domains."
    if unit == "m^2/s":
        method += " Reported per metre of out-of-plane depth."
    report = dict(kind="series", axis="time", axis_unit="s", source=result["source"], samples=samples, method=method,
                  native_flow=dict(label=label, unit=unit, domains=spec.domains, boundaries=[], labels=[], checksum=checksum))
    if stats := fields.time_statistics(samples):
        report["time_statistics"] = stats
    return report
