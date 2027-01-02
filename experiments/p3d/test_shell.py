"""Quarter-cylinder membrane verification on the original curved shell mesh."""
import json
import struct

import numpy as np

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.fields import field_record, solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_pressurized_quarter_cylinder(tmp_path):
    project = tmp_path/"pressurized-shell"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("shell")
        a.insert("shellCylinder", r="250[mm]", h="600[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], E="70[GPa]", nu=".3", rho="2700[kg/m^3]")
        a.assign("shell.section", h="2.5[mm]")
        a.assign("shell.pressure", [1], p="30[kPa]")
        for i, axis in enumerate("xyz"):
            number, = [edge["number"] for edge in a.shape["entities"]["boundary"]
                       if max(abs(edge["bounds"][i]), abs(edge["bounds"][i+3])) < 1e-8]
            a.edit("assign", build=a.shape["build"], kind="shell.symmetry", variant=axis, numbers=[number], fields={})
        a.size("25[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        jobs = []
        for size in ("25[mm]", "15[mm]"):
            if jobs:
                a.size(size)
            mesh = run_job(a, "generate-mesh", component=view["component"])
            assert mesh["result"]["asset"]["family"] == "quadrilateral"
            assert mesh["result"]["asset"]["order"] == 1
            jobs.append(run_job(a, "compute", study=view["study"], mesh=mesh["run"]))
    with Service(project) as service:
        errors = [check_archive(service, job) for job in jobs]
        assert errors[1] < errors[0]


def check_archive(service, job):
    a = Author(service)
    result = a.call("run", run=job["run"])["result"]
    source = result["source"]
    blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
    with solution_archive(blob, source) as sol:
        records = {row["name"]: row for row in result["fields"]}
        actual, radial = field_record(sol, "shell_radial_displacement", records["shell_radial_displacement"]["component"],
                                      with_array=True)
        assert actual == records["shell_radial_displacement"]
        xyz = sol.topo.nodes*sol.scale
        radius, length, modulus, thickness, pressure = .25, .60, 70e9, .0025, 30e3
        np.testing.assert_allclose(np.hypot(*xyz[:, :2].T), radius, atol=1e-12)
        expected = pressure*radius**2/(modulus*thickness)
        np.testing.assert_allclose(radial, expected, rtol=.005, atol=0)
        u = sol.arrays(0)["u"]
        np.testing.assert_allclose(u[:, 2], -.3*pressure*radius/(modulus*thickness)*xyz[:, 2],
                                   rtol=.005, atol=1e-10)
        assert xyz[:, 2].max() == length
    packet = render_data(service, Scene(version=1, op="scene", project=service.project, revision=job["revision"],
                         run=job["run"], artifact=source["artifact"],
                         evaluation=dict(field=actual["name"], checksum=actual["hash"],
                                         name=actual["name"], derived=False),
                         deformation=dict(scale=1000, phase_deg=0, outline=True)))
    header_size, = struct.unpack_from("<I", packet)
    manifest = json.loads(packet[4:4+header_size])
    assert manifest["curvedShell"] and manifest["referenceLines"] > 0
    assert manifest["source"]["evaluation"]["checksum"] == actual["hash"]
    print(job["run"], result["mesh"]["elements"], radial.min(), radial.max(), u[:, 2].min())
    return np.max(np.abs(radial - expected))
