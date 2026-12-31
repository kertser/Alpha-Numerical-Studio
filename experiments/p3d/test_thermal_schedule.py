"""Check the native time-table load at saved Elmer times and its sealed provenance."""

import numpy as np

from experiments.p3b2.test_science import Author, run_job
from studio.engineering import quadrature
from studio.engineering.contracts import digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


def test_thermal_time_tables_control_flux_source_and_prescribed_temperature(tmp_path):
    with Service.blank(tmp_path / "thermal-schedules") as service:
        a = Author(service)
        a.block()
        a.interface("ht")
        a.interface("time")
        a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        a.size()
        study = a.science()["study"]
        config = dict(study=study, interval="0.5[s]", outputs=4, substeps=10, monitor=False, bdf="2")
        a.edit("configure-time", **dict(config, outputs=5))
        for name, unit, knots in (
            ("heater", "W/m^3", [(0, 16000), (2, 48000)]),
            ("surfaceFlux", "W/m^2", [(0, 400), (2, 800)]),
            ("wallCycle", "K", [(0, 300), (.7, 307), (2, 310)]),
        ):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x=f"{t}[s]", y=f"{v}[{unit}]") for t, v in knots])
        left, right = [
            next(face["number"] for face in a.shape["entities"]["boundary"]
                 if np.allclose(face["bounds"][::3], x, atol=1e-9))
            for x in (0., .1)
        ]
        a.assign("ht.source", [1], Q0="heater(t)")
        a.edit("assign", kind="ht.heatflux", variant="general", numbers=[right],
               build=a.shape["build"], fields={"q0": "surfaceFlux(t)"})
        assert [ref["code"] for ref in a.science()["issue_refs"].values()].count("thermal-time-coverage") == 2
        a.edit("configure-time", **config)
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]

        def archive(job):
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            return solution_archive(service.artifact(address), source)

        first = run_job(a, "compute", study=study, mesh=mesh)
        schedules = {law["table"]: law for law in first["result"]["heat_schedules"]}
        assert schedules.keys() == {"heater", "surfaceFlux"}
        assert schedules["surfaceFlux"]["entities"] == [right]
        assert schedules["heater"]["samples"] == [[0., 16000.], [2., 48000.]]
        for law in schedules.values():
            assert law["checksum"] == digest({key: val for key, val in law.items() if key != "checksum"})
        with archive(first) as sol:
            xyz = sol.topo.nodes * sol.scale
            domains = sol.topo.bulk[1]
            for i, frame in enumerate(sol.frames):
                total, volume = quadrature.integrate(xyz, domains, sol.arrays(i)["temperature"], False)
                assert abs(total/volume - (300 + (20000*frame.value + 9000*frame.value**2)/800000)) < 7e-5
        boundary = a.assign("ht.temperature", [left], T0="wallCycle(t)")
        a.edit("configure-time", **config, heat_monitors=[boundary])
        second = run_job(a, "compute", study=study, mesh=mesh)
        with archive(second) as sol:
            boundary_nodes = sol._node_mask("boundary", [left])
            for i, frame in enumerate(sol.frames):
                wanted = np.interp(frame.value, [0., .7, 2.], [300., 307., 310.])
                np.testing.assert_allclose(sol.arrays(i)["temperature"][boundary_nodes], wanted, atol=1e-8, rtol=0.)
        assert len(second["result"]["heat_monitors"][0]["samples"]) == 40
