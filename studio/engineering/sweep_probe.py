"""Compare one physical point across sealed native sweep outputs."""
import numpy as np

from . import fields
from .analyses import verified_run
from .contracts import AnalysisRun, NodalStatistics, require


def choice(record):
    if (record["association"] != "point" or record["coordinates"] != "Cartesian"
            or fields.selection(record) != "all domains" or record["name"] in ("sound_level", "scattered_level")):
        return
    components = record["components"]
    if record["name"] == "acoustic_phasor":
        options = ["amplitude", "rms"]
    elif components == fields.XYZ:
        options = ["magnitude", *fields.XYZ]
    elif not components:
        options = ["value"]
    else:
        return
    return dict(field=record["name"], unit=record["unit"], dimension=record["dimension"], options=options)


def evaluate(service, command, report):
    spec = command.probe
    candidate = next((item for item in report["probe_fields"] if item["field"] == spec.field), None)
    require(candidate and spec.quantity in candidate["options"], "sweep-probe-field")
    require(candidate["dimension"] == 3 or spec.xyz_m[2] == 0, "sweep-probe-plane")
    label = "Acoustic pressure" if spec.field == "acoustic_phasor" else spec.field.replace("_", " ").capitalize()
    quantity = {"value": "", "rms": " · RMS"}.get(spec.quantity, " · " + spec.quantity)
    metric = dict(name=label + quantity + " · Point probe", unit=candidate["unit"])
    report["probe"] = spec.model_dump()
    report["probe_measure"] = metric
    for point in report["points"]:
        if not point["measures"]:
            continue
        frame = point["source"]["quantity"]["frame"] if report.get("coordinates_s") or report.get("frequencies_Hz") else None
        address = AnalysisRun(run=point["run"], revision=command.revision, artifact=point["artifact"])
        with service.tx(False) as db:
            result, blob, _ = verified_run(db, address, command.project)
        entry = fields.frame_result(result, frame)
        record = next((record for record in entry["fields"] if record["name"] == spec.field), None)
        if not record or choice(record) != candidate:
            point["probe_issue"] = "field-unavailable"
            continue
        query = NodalStatistics(version=1, project=command.project, op="nodal-statistics", **address.model_dump(),
                                frame=frame, field=spec.field, mesh=record["mesh"], checksum=record["hash"])
        with fields.verified_array(query, result, blob) as (solution, _, values, source):
            quantity = source["quantity"]
            require(not solution.moving and not solution.meta.get("axi")
                    and quantity["configuration"] == "undeformed"
                    and quantity["study"] in ("stationary", "time", "freq"), "sweep-probe-source")
            samples, valid = fields.interpolate(solution, record, values, np.asarray([spec.xyz_m], dtype=float))
            point["probe_checksum"] = record["hash"]
            point["probe_mesh"] = record["mesh"]
            if not valid[0]:
                point["probe_issue"] = "outside-mesh"
                continue
            value = samples[0]
            if spec.quantity in fields.XYZ:
                value = value[fields.XYZ.index(spec.quantity)]
            elif spec.quantity in ("magnitude", "amplitude", "rms"):
                value = np.hypot.reduce(value)
                if spec.quantity == "rms":
                    value /= np.sqrt(2)
            require(np.isfinite(value), "invalid-values")
            point["measures"].append(dict(**metric, value=float(value)))
    return report
