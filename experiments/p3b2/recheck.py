"""Read the preserved attempts with the candidate reader. Never resubmit or relabel a job."""
import json
from pathlib import Path
import sys

from studio.engineering import domain, evidence, fields, jobs, native, science
from studio.engineering.contracts import digest
from studio.engineering.service import Service
from studio.engineering.storage import load
from web.scene import solution

from .qualify import normalized
from .test_science import Author


def recheck(root):
    report = json.loads((root/"qualification.json").read_text())
    checked = []
    with Service(root) as service:
        a = Author(service)
        for recorded in report["rows"]:
            source = recorded["source"]
            receipt = a.call("run", run=source["run"])
            assert receipt["status"] == "completed" and not receipt["stop_requested"]
            result, intent = receipt["result"], receipt["intent"]
            assert intent["implementation"] == recorded["runtime"] and intent["profile"] == jobs.binding()[1]
            assert result["source"] == source and result["values"] == recorded["values"]
            assert result["convergence"] == "converged" and not result["diagnostics"]
            with service.tx(False) as db:
                _, state = load(db, receipt["revision"])
                assert digest(state) == intent["input_hash"]
            model = domain.model_at(state)
            assert not science.issues(state, model)
            mesh = native.build(root, model, state, intent)
            path = root/receipt["attempt"]/"std1"/"sol_0_0"
            sol, samples = evidence.temperature(path, model, mesh,
                                                ["ec", "ht"] if report["case"] == "coupled" else ["ht"])
            for descriptor in result["fields"]:
                assert fields.field_record(sol, descriptor["name"], intent["component"]) == descriptor
            blob = service.artifact(dict(version=1, project=service.project, run=source["run"],
                                         artifact=source["artifact"]))
            _, archived = solution(blob, source)
            assert (archived == samples).all()
            if "volume_method" in result:
                values, method = native.heat_values(sol, samples, native.revolved_volume_weights(sol))
                assert method == result["volume_method"]
                assert values == recorded["values"]
            else:
                # Older receipts used the VTK-derived volume mean.
                assert float(sol.integrate("T", 0, "domain", None, average=True)) == recorded["values"]["volume_mean"]
            checked.append(dict(revision=receipt["revision"], historical=receipt["historical"],
                                run=source["run"], mesh=source["mesh_hash"], fields=result["fields"],
                                convergence=result["criteria"], returncode=result["returncode"]))
            if report["case"] == "coupled":
                # Independent protocol application to the preserved case. Never
                # mutate the receipt or set a verification flag on the native run.
                assert digest(normalized(result["deck"])) == recorded["reference_deck"]
                assert result["deck"] == (path/"case.sif").read_text()
                facts = domain.inputs(model)
                width = recorded["width_mm"]
                assert width == evidence.WIDTHS[len(checked)-1] and facts["wbb"]["si"] == width*.001
                _, (left, right, top) = domain.geometry_at(width*.001)
                currents = model.component.child("physics.ec")
                assert currents.child("ec.pot").selection.entities == [top]
                assert currents.child("ec.ground").selection.entities == sorted([left, right])
                conditions = {k: facts[k]["si"] for k in ("V0", "h", "T0", "Text")}
                conditions["terminal"] = "upper"
                assert conditions == evidence.PROTOCOL["reference"]
                control = dict(result, protocol=evidence.PROTOCOL, conditions=conditions,
                               values=dict(result["values"], width_mm=width))
                finding = evidence.check(evidence.PROTOCOL, control)
                assert finding["verification"] == ("pass" if width == 50 else "inconclusive")
                assert all(finding["checks"].values())
                checked[-1].update(conditions=conditions, width_mm=width, control=finding["verification"],
                                   checks=finding["checks"])
    if report["case"] == "coupled":
        assert [item["width_mm"] for item in checked] == list(evidence.WIDTHS)
        means = [r["values"]["volume_mean"] for r in report["rows"]]
        assert all(a > b for a, b in zip(means, means[1:]))
    return dict(reader=jobs.implementation(), case=report["case"], checks=checked)


if __name__ == "__main__":
    print(json.dumps(recheck(Path(sys.argv[1]).resolve()), indent=2))
