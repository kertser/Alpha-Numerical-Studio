"""Challenge the shared field contract with native fixtures outside editor scope."""
import json
import runpy
import sys
from pathlib import Path

import numpy as np

from studio.core import builder, particles
from studio.core.results import Solution
from studio.core.study_runner import StudyRunner
from studio.engineering import fields, jobs
from studio.engineering.contracts import digest

TESTS = Path(__file__).parents[2]/"tests"


def solve(model, folder, names):
    inst, profile = jobs.binding()
    path, = StudyRunner(model, model.studies()[0], str(folder), inst).run()
    sol = Solution(path)
    assert sol.meta["status"] == "converged" and sol.meta["returncode"] == 0 and not sol.meta["diagnostics"]
    comp = model.component
    inputs = digest(model.to_dict())
    scope = digest([inputs, comp.tag])[:32]
    records = [fields.field_record(sol, name, scope) for name in names]
    assert all(item["regions"] == [1] and item["component"] == scope for item in records)
    boundaries = {n.kind: n.selection.entities for p in builder.physics_nodes(model) for n in p.children
                  if n.selection and n.selection.level == "boundary" and not n.selection.all}
    return sol, dict(profile=profile, inputs=inputs, environment=sol.meta["computational_environment"],
                     status=sol.meta["status"], fields=records, boundaries=boundaries)


def channel(folder):
    model, geo = runpy.run_path(str(TESTS/"qualification/test_laminar_channel.py"))["_channel_model"]()
    sol, result = solve(model, folder, ["velocity", "pressure"])
    x = sol.topo.nodes[:, 0]*sol.scale
    assert result["boundaries"]["spf.inlet"] == geo.select("boundary", xmax=0)
    assert result["boundaries"]["spf.outlet"] == geo.select("boundary", xmin=.2)
    peak = float(sol.evaluate("velocity", 0)[np.isclose(x, .2), 0].max())
    flows = [float(1000*sol.integrate("spf.u", 0, "boundary", result["boundaries"][k]))
             for k in ("spf.inlet", "spf.outlet")]
    p = sol.evaluate("p", 0)
    drop = float(p[np.isclose(x, 0)].mean()-p[np.isclose(x, .2)].mean())
    result.update(peak_m_s=peak, reference_peak=.0015, flow_kg_per_m_s=flows, reference_flow=.01,
                  imbalance=flows[0]-flows[1], pressure="Elmer mechanical pressure, outlet reference",
                  nodal_mean_drop_Pa=drop)
    assert abs(peak/.0015-1) < .01 and all(abs(f/.01-1) < .01 for f in flows), result
    assert abs(result["imbalance"]) < .0001 and drop > 0
    return result


def rod(folder):
    model, geo, _, _ = runpy.run_path(str(TESTS/"qualification/test_structural_rod.py"))["_rod_model"](study="stationary")
    sol, result = solve(model, folder, ["displacement", "stress"])
    assert result["boundaries"] == {"solid.fixed": geo.select("boundary", xmax=0),
                                    "solid.roller": geo.select("boundary", ymax=0)+geo.select("boundary", ymin=.05),
                                    "solid.bload": geo.select("boundary", xmin=1.)}
    tip = np.isclose(sol.topo.nodes[:, 0]*sol.scale, 1)
    actual = float(sol.evaluate("solid.u_vec", 0)[tip, 0].mean())
    stress = sol.evaluate("solid.sx", 0)
    result.update(tip_m=actual, expected_m=1e6/200e9, stress_min_Pa=float(stress.min()),
                  stress_max_Pa=float(stress.max()), expected_Pa=1e6)
    assert abs(actual/result["expected_m"]-1) < 1e-4 and np.max(np.abs(stress/1e6-1)) < 1e-4, result
    return result


def tracks(folder):
    field = runpy.run_path(str(TESTS/"test_particles.py"))["field2d"]()
    run = particles.trace(field, particles.Release([[.1,.25],[.2,.75]]),
                          particles.TrackingSettings(max_time=2, max_step=.3, outlets=(2,), walls=(3,)))
    out = folder/"particles.csv"
    run.export_csv(out)
    records = []
    for p, expected in zip(run.trajectories, [.9, .8]):
        assert abs(p.residence_time-expected) < 1e-8 and p.status == "outlet" and p.boundary == 2
        assert p.position.shape == p.velocity.shape == (len(p.time), 3) and (np.diff(p.time)>0).all()
        records.append(dict(particle=int(p.particle_id), samples=len(p.time), residence_s=p.residence_time,
                            time=digest(p.time.tobytes()), positions=digest(p.position.tobytes())))
    return dict(association="particle", source="studio.core.particles.trace", unit="m", time_unit="s",
                components=fields.XYZ, artifact=digest(out.read_bytes()), records=records)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(parents=True)
    for case in (channel, rod, tracks):
        folder = root/case.__name__
        folder.mkdir()
        data = case(folder)
        (root/(case.__name__+".json")).write_text(json.dumps(data, indent=2)+"\n")
        print(case.__name__, "passed", flush=True)
