"""One native reference point for changes to material and stationary input handling."""
import json
import sys
from pathlib import Path

from experiments.p3b2.qualify import Timed, coupled_points, normalized
from studio.engineering import domain, evidence
from studio.engineering.contracts import digest
from studio.engineering.service import Service
from studio.engineering.storage import load


def reference(folder):
    with Service.blank(folder) as service:
        row = next(coupled_points(Timed(service)))
    with Service(folder) as service:
        receipt = Timed(service).call("run", run=row["source"]["run"])
        with service.tx(False) as db:
            _, state = load(db, receipt["revision"])
        assert digest(state) == receipt["intent"]["input_hash"]
        facts = domain.inputs(domain.model_at(state))
        conditions = {k: facts[k]["si"] for k in ("V0", "h", "T0", "Text")}
        conditions["terminal"] = "upper"
        assert conditions == evidence.PROTOCOL["reference"]
        result = receipt["result"]
        assert row["width_mm"] == 50 and row["values"] == result["values"]
        assert digest(normalized(result["deck"])) == row["reference_deck"]
        control = dict(result, protocol=evidence.PROTOCOL, conditions=conditions,
                       values=dict(row["values"], width_mm=50))
        finding = evidence.check(evidence.PROTOCOL, control)
        assert finding["verification"] == "pass" and all(finding["checks"].values())
        return dict(values=row["values"], conditions=conditions, checks=finding["checks"],
                    source=row["source"], implementation=row["runtime"], deck=row["reference_deck"],
                    delta_K=row["difference_K"], convergence=row["convergence"], physical_validation="unknown")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    (root/"reference.json").write_text(json.dumps(reference(root), indent=2)+"\n")
