"""Mixed named-set repair after deleting one of two bodies."""
from pathlib import Path
import sys

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service


def seed(path):
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("ht")
        first = a.insert("block")
        a.insert("block", x="3[m]")
        build = a.build()["build"]
        a.edit("selection", name="Metals", build=build, level="domain", numbers=[1, 2])
        a.edit("selection", name="HotEnds", build=a.build()["build"], level="boundary", numbers=[1, 7])
        a.prepare()
        a.assign("material", named="Metals", library="Copper")
        a.assign("ht.temperature", named="HotEnds", T0="310[K]")
        a.size("0.35[m]")
        a.interface("stationary")
        a.edit("delete", node=first)
        print(a.base)


def solve(path):
    with Service(path) as service:
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        for kind, name in (("material", "Metals"), ("ht.temperature", "HotEnds")):
            row, = [r for r in view["rows"] if r["kind"] == kind]
            assert row["assignment"]["named"] == name
            assert view["named"][name]["numbers"] == row["selection"]["entities"] == [1]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        result = run_job(a, "compute", study=view["study"], mesh=mesh["run"])["result"]
        print(result["values"])
        for value in result["values"].values():
            assert value == pytest.approx(310, abs=1e-6)


if __name__ == "__main__":
    {"seed": seed, "solve": solve}[sys.argv[1]](Path(sys.argv[2]))
