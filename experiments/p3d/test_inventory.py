import subprocess
import sys
import json
from pathlib import Path

from .inventory import PINS


def test_pinned_coverage():
    ledger = json.loads(Path(__file__).with_name("ledger.json").read_text())
    assert ledger["pins"] == PINS
    rows = ledger["rows"]
    for pin, counts in zip(PINS, [(234, 99), (272, 110), (255, 105)]):
        assert tuple(sum(pin in row and key.startswith(prefix) for key, row in rows.items())
                     for prefix in ("node:", "feature:")) == counts
    for key in json.loads(subprocess.check_output([sys.executable, "-m", "experiments.p3d.inventory", "--extract", "studio"])):
        assert key in rows, key
    for key in json.loads(Path("experiments/p1/evidence/parity.json").read_text())["rows"]:
        assert "register:"+key in rows
    for row in rows.values():
        if row["state"].startswith("Verified"):
            assert all(row.get(k) for k in ("implementation", "ui", "scientific", "interaction"))
