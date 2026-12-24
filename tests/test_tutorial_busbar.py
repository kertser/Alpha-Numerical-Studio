"""COMSOL 'Introduction to COMSOL Multiphysics', Example 2: the Busbar (Joule heating), built step by step.

Geometry follows Appendix A; physics, materials, mesh and study follow the tutorial chapter.
Run as a script for a report, or via pytest (needs Elmer for the solve checks).
"""
from __future__ import annotations

import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio.core.tutorial_busbar import PARAMS, bolt_contact_faces, build_model, setup_physics  # noqa: E402,F401
from studio.core.geometry import build_geometry  # noqa: E402


def report_geometry(m):
    geo = build_geometry(m, display=False)
    print(f"domains {geo.count('domain')}, boundaries {geo.count('boundary')}, edges {geo.count('edge')}")
    for d in geo.numbers["domain"]:
        print(f"  domain {d}: bbox [mm] {np.round(np.array(geo.bbox_of['domain'][d]) * 1000, 2).tolist()}")
    return geo


def solve(m, sweep_wbb=False):
    from studio.core.elmer import find_elmer
    from studio.core.results import Solution
    from studio.core.study_runner import StudyRunner
    st = m.studies()[0]
    if sweep_wbb:
        m.create("study.sweep", st, index=0, pname="wbb", pvalues="range(5,1,10)", punit="cm")
    folders = StudyRunner(m, st, tempfile.mkdtemp(prefix="es_busbar_"), find_elmer()).run()
    return [Solution(f) for f in folders]


def run(sweep=False):
    m = build_model()
    geo = report_geometry(m)
    faces = bolt_contact_faces(geo)
    print("bolt contact faces (ground, ground, potential):", faces)
    setup_physics(m, geo, faces)
    sols = solve(m, sweep)
    rows = []
    for s in sols:
        i = s.frame_index("last")
        T = s.evaluate("T", i)
        Tavg = s.integrate("T", i, "domain", None, average=True)
        rows.append((s.meta.get("sweep_value"), float(T.max()), Tavg, float(T.min())))
        print(f"wbb={s.meta.get('sweep_value')}  Tmax={T.max():.2f} K  Tavg={Tavg:.2f} K  nodes={len(s.topo.nodes)}")
    return geo, rows


def test_busbar_tutorial(elmer):
    """Checks only what the tutorial text states (it prints no computed temperature values)."""
    geo, rows = run(sweep=True)
    assert geo.count("domain") == 7                       # "The domains 2, 3, 4, 5, 6, and 7 are highlighted"
    wbb, tmax, tavg, tmin = rows[0]
    assert tmax > 300                                     # "substantially higher than the ambient temperature of 293 K"
    assert tmax - tmin < 10                              # "temperature difference in the device is less than 10 K"
    tavgs = [r[2] for r in rows]
    assert all(a > b for a, b in zip(tavgs, tavgs[1:])), tavgs  # "the average temperature decreases as the width increases"


if __name__ == "__main__":
    run(sweep="--sweep" in sys.argv)
