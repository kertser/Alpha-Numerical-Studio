"""Prepare a named bar and check the edited project after the rendered replay."""
from pathlib import Path
import sys

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service


def seed(path):
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="30[mm]", d="10[mm]", h="10[mm]")
        scene = a.build()
        faces = scene["entities"]["boundary"]
        ends = {x: next(b["number"] for b in faces if max(abs(b["bounds"][i]-x) for i in (0, 3)) < 1e-9)
                for x in (0, .03)}
        a.edit("selection", name="LoadedEnd", build=scene["build"], level="boundary", numbers=[ends[.03]])
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="100[GPa]", nu="0", rho="7800")
        a.assign("solid.fixed", [ends[0]])
        a.assign("solid.bload", named="LoadedEnd", Fx="1[MPa]", Fy="0", Fz="0")
        a.size("2[mm]")
        assert not a.science()["diagnostics"]
        print(a.base, ends, a.ids.keys())


def check(path, solve):
    with Service(path) as service:
        a = Author(service)
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        rows = {r["kind"]: r for r in info["rows"]}
        load = rows["solid.bload"]
        assert load["assignment"]["named"] == "LoadedEnd"
        assert info["named"]["LoadedEnd"]["numbers"] == load["selection"]["entities"]
        assert rows["material"]["evaluated"]["E"]["si"] == 1e11
        scene = a.build()
        assert scene["mappings"]["LoadedEnd"][0]["status"] == "unchanged"
        for kind, x in (("solid.fixed", 0), ("solid.bload", .04)):
            number, = rows[kind]["selection"]["entities"]
            face = scene["entities"]["boundary"][number-1]
            assert max(abs(face["bounds"][i]-x) for i in (0, 3)) < 1e-9
        if solve:
            mesh = run_job(a, "generate-mesh", component=info["component"])
            row = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
            stats = row["result"]["statistics"]
            u = stats["displacement"]["x"]["maximum"]
            stress = stats["stress"]["xx"]["minimum"]
            print(u, stress)
            assert u == pytest.approx(.04*1e6/1e11, rel=1e-5)
            assert stress == pytest.approx(1e6, rel=1e-4)


if __name__ == "__main__":
    command, folder = sys.argv[1:]
    if command == "seed":
        seed(Path(folder))
    else:
        check(Path(folder), command == "solve")
