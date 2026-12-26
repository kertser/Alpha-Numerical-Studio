"""Cross-check the independent saved reports. Run with Python 3.12 without -O."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent


def read(path):
    return json.loads((root / path).read_text())


def audit(case, file, axis, settings):
    actual = read(file + ".json")
    review = read(file + "-review.json")
    inputs = read(f"inputs/{case}-inputs.json")
    original = read(f"../evidence/owner/{case}-inputs.json")
    assert actual["case"] == review["case"] == case
    for setting, row, check, before, prepared in zip(
        settings, actual["rows"], review["checks"], original["rows"], inputs["rows"], strict=True
    ):
        assert row[axis] == prepared[axis] == before[axis] == setting
        assert prepared["assignments"] == before["assignments"]
        assert prepared["deck"] == before["deck"]
        assert inputs["implementation"] == row["runtime"] == review["reader"]
        assert prepared["mesh"]["native"] == row["source"]["mesh_hash"] == check["mesh"]
        assert row["source"]["run"] == check["run"]
        assert check["returncode"] == 0 and row["convergence"] == "converged"
        assert check["historical"] == (setting != settings[-1])
        if case == "coupled":
            assert row["reference_deck"] == prepared["deck"]
            assert check["control"] == ("pass" if setting == 50 else "inconclusive")
            assert check["checks"] and all(check["checks"].values())
        else:
            left, right = row["outward_W"]
            assert max(row["max_error_K"], abs(left + .4), abs(right - .4), abs(left + right)) < 1e-5
    if case == "coupled":
        means = [r["values"]["volume_mean"] for r in actual["rows"]]
        assert all(a > b for a, b in zip(means, means[1:]))
    else:
        sizes = [r["stats"]["elements"] for r in actual["rows"]]
        outlet = [r["outward_W"][1] for r in actual["rows"]]
        assert all(a < b for a, b in zip(sizes, sizes[1:]))
        assert max(outlet) - min(outlet) < 1e-5
    print(case, settings, review["reader"]["source"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    audit("coupled", "widths", "width_mm", [50, 60, 70, 80, 90, 100])
    audit("heat", "heat", "h_mm", [10, 5, 2.5])
