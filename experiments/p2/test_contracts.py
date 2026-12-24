"""Portable wire and scientific controls. No workspace or solver required."""
import json
from pathlib import Path

import pytest

from studio.engineering import contracts, evidence


def test_closed_command_boundary():
    solve = dict(version=1, project="a"*32, op="solve", study="b"*32, base=1, key="request")
    assert contracts.parse(solve).model_dump() == solve
    for extra in (dict(actor="owner"), dict(base=True), dict(command="other"), dict(version=2)):
        with pytest.raises(contracts.Error, match="malformed"):
            contracts.parse({**solve, **extra})
    with pytest.raises(contracts.Error, match="duplicate-field"):
        contracts.decode('{"base":1,"base":2}')


@pytest.mark.parametrize("field,bad", [("unit", "m"), ("association", "cell"), ("frame", 1)])
def test_reference_evidence_requires_exact_protocol(field, bad):
    path = Path(__file__).parent / "evidence" / "report-block.json"
    row = json.loads(path.read_bytes())
    contracts.Evidence.model_validate(row)
    assert evidence.check(evidence.PROTOCOL, row)["claim"]["supported"]
    assert row["block"]["source"] == row["source"] == row["claim"]["evidence"]
    assert row["block"]["data"] == [row["values"]]
    assert not evidence.check(evidence.PROTOCOL, dict(row, convergence="unknown"))["claim"]["supported"]
    row["source"]["quantity"][field] = bad
    with pytest.raises(contracts.Error, match="evidence-mismatch"):
        evidence.check(evidence.PROTOCOL, row)
