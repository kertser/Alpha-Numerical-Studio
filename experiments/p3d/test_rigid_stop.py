"""Rigid-stop qualification from the axial solution of a restrained elastic bar."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


@pytest.mark.parametrize("dimension,sign,loads", [
    ("2D", -1, [90_000]),
    ("3D", 1, [30_000, 90_000]),
    ("2Daxi", 1, [90_000]),
])
def test_rigid_stop(tmp_path, dimension, sign, loads):
    spatial, revolved = dimension == "3D", dimension == "2Daxi"
    normal = 1 if revolved else 0
    axis = "xyz"[normal]
    area = np.pi*.01**2 if revolved else .01**2 if spatial else .01
    length, clearance, modulus = .04, .00004, 1.2e6
    with Service.blank(tmp_path/("rigid-stop-"+dimension)) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        if spatial:
            a.insert("block", w="40[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", w="10[mm]" if revolved else "40[mm]", h="40[mm]" if revolved else "10[mm]")
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000[kg/m^3]")

        def face(axis, at):
            return next(item["number"] for item in a.shape["entities"]["boundary"]
                        if np.allclose(item["bounds"][axis::3], at, atol=1e-10, rtol=0))

        fixed, contact = [face(normal, at) for at in ((0, length) if sign > 0 else (length, 0))]
        a.assign("solid.fixed", [fixed])
        for tangent in range(3 if spatial else 2):
            if tangent == normal:
                continue
            component = "xyz"[tangent]
            a.edit("assign", kind="solid.disp", variant=component, build=a.shape["build"],
                   numbers=[face(tangent, at) for at in (0, .01)], fields={"u"+component: "0[m]"})
        a.assign("solid.stop", [contact], gap="40[um]")
        a.size("4[mm]")
        load = mesh = None
        for value in loads:
            fields = {"F"+d: f"{sign*value if d == axis else 0}[N/m^3]" for d in ("xyz" if spatial else "xy")}
            load = a.assign("solid.bodyload", [1], node=load, **fields)
            view = a.science()
            assert not view["diagnostics"], view["diagnostics"]
            if mesh is None:
                mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            result = job["result"]
            assert result["convergence"] == "converged"
            report = result["rigid_stop"]
            assert report["axis"] == axis and report["outward_sign"] == sign
            assert report["boundary"] == contact
            assert report["clearance_m"] == pytest.approx(clearance)
            assert report["measure"] == pytest.approx(area)
            pressure = max(0., value*length/2 - modulus*clearance/length)
            assert report["mean_pressure_Pa"] == pytest.approx(pressure, abs=1e-5)
            assert report["compressive_force"] == pytest.approx(area*pressure, abs=1e-9)
            assert report["status"] == ("engaged" if pressure else "open")
            assert report["minimum_gap_m"] == pytest.approx(max(0., clearance-value*length**2/(2*modulus)), abs=1e-11)
            assert report["force_unit"] == ("N/m" if dimension == "2D" else "N")
            source = result["source"]
            addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(addr), source) as sol:
                raw = sol.arrays(0)
                assert report["contact_load_sha256"] == digest(raw["displacement contact load"].astype("<f8").tobytes())
                assert report["displacement_sha256"] == digest(raw["displacement"].astype("<f8").tobytes())
                coordinate = sol.topo.nodes[:, normal]*sol.scale
                distance = coordinate if sign > 0 else length-coordinate
                expected = (value*length-pressure)/modulus*distance-value*distance**2/(2*modulus)
                np.testing.assert_allclose(sign*raw["displacement"][:, normal], expected, rtol=0, atol=2e-9)
            print(dimension, value, report["status"], report["compressive_force"], report["minimum_gap_m"], flush=True)
