"""Small, fixed-width SaveScalars histories, independent of field output cadence."""
import math
from pathlib import Path

from .contracts import Error, require


def read(solution, plan, *, partial=False):
    """Only complete rows can reach a heartbeat. Publication also requires names and every step."""
    labels = ["1: value: time scalar variable",
              *(f"{i}: {op}: {plan['field']}" for i, op in enumerate(("min", "int mean", "max"), 2))]
    return read_scalars(solution, "monitor.dat", plan, labels, lambda row: row[1] <= row[3], partial=partial)


def read_heat(solution, plan, *, partial=False):
    index = plan["index"]
    labels = ["1: value: time scalar variable", f"2: boundary sum: temperature loads over bc studio heat monitor {index}"]
    rows = read_scalars(solution, f"heat-monitor-{index}.dat", plan, labels, partial=partial)
    scale = math.tau if plan.get("revolved") else 1.
    history = [[time, -scale*reaction] for time, reaction in rows]
    if not all(math.isfinite(rate) for _, rate in history):
        require(partial, "monitor-mismatch")
        return []
    return history


def read_scalars(solution, name, plan, labels, valid=lambda _: True, *, partial=False):
    directory = Path(solution)/"results"
    try:
        path = directory/name
        require(not path.is_symlink() and path.is_file() and not directory.is_symlink(), "missing-monitor")
        with path.open("rb") as f:
            raw = f.read(128*1024+1)
        require(len(raw) <= 128*1024, "monitor-mismatch")
        if partial:
            raw = raw[:raw.rfind(b"\n")+1]
        else:
            names = directory/(name + ".names")
            require(not names.is_symlink() and names.is_file() and names.stat().st_size < 8192, "missing-monitor")
            columns = names.read_text().split("Variables in columns of matrix:")[-1].strip().splitlines()
            require([" ".join(c.lower().split()) for c in columns] == labels, "monitor-mismatch")
        values = []
        for i, line in enumerate(raw.splitlines(), 1):
            row = [float(token) for token in line.split()]
            require(len(row) == len(labels) and all(map(math.isfinite, row)) and valid(row)
                    and math.isclose(row[0], plan["interval_s"]*i, rel_tol=1e-9), "monitor-mismatch")
            values.append(row)
        require(len(values) <= plan["count"] and (partial or len(values) == plan["count"]), "monitor-mismatch")
        return values
    except (OSError, ValueError, Error) as exc:
        if partial:
            return []
        if isinstance(exc, Error):
            raise
        raise Error("monitor-mismatch") from exc
