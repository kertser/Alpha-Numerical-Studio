"""Verify open and engaged mortar contact against the axial solution."""
import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


@pytest.mark.parametrize("size,loads", [("1.6[mm]", (-.0001, .0001)), ("0.8[mm]", (-.0001,))])
def test_planar_frictionless_contact(tmp_path, size, loads):
    with Service.blank(tmp_path/"planar-frictionless-contact") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.insert("rectangle", x="10[mm]", w="20[mm]", h="10[mm]")
        finalizer = next(row["node"] for row in a.snap["nodes"] if row["kind"] == "geom.finalize")
        a.edit("configure", node=finalizer, fields={"action": "none"})
        a.prepare()
        a.interface("solid")
        a.interface("stationary")
        for domain, modulus in zip(
                sorted(a.shape["entities"]["domain"], key=lambda row: row["bounds"][0]), (2, 1), strict=True):
            a.assign("material", [domain["number"]], E=f"{modulus}[MPa]", nu=".25", rho="1000[kg/m^3]")
        a.size(size)

        def faces(axis, coordinate):
            return [row["number"] for row in a.shape["entities"]["boundary"]
                    if np.allclose(row["bounds"][axis::3], coordinate, atol=1e-10, rtol=0)]

        a.edit("assign", kind="solid.disp", variant="x", build=a.shape["build"],
               numbers=faces(0, 0), fields={"ux": "0[m]"})
        drive = mesh = None
        for distance in loads:
            drive = a.edit("assign", kind="solid.disp", variant="x", node=drive,
                           build=a.shape["build"], numbers=faces(0, .03), fields={"ux": f"{distance}[m]"})
            if mesh is None:
                view = a.science()
                assert any(row.get("code") == "structural-contact-restraints" for row in view["issue_refs"].values())
                a.edit("assign", kind="solid.disp", variant="y", build=a.shape["build"],
                       numbers=faces(1, 0)+faces(1, .01), fields={"uy": "0[m]"})
                view = a.science()
                assert not view["diagnostics"], view["diagnostics"]
                mesh = run_job(a, "generate-mesh", component=view["component"])["run"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh)
            assert job["result"]["convergence"] == "converged"
            contact, = job["result"]["mechanical_contacts"]
            pressure = max(0., -distance/(.01/2.4e6+.02/1.2e6))
            assert contact["length_m"] == pytest.approx(.01)
            assert contact["mean_pressure_Pa"] == pytest.approx(pressure, abs=1e-5)
            assert contact["compressive_force_N_per_m"] == pytest.approx(.01*pressure, abs=1e-7)
            assert contact["status"] == ("engaged" if pressure else "open")
            for key in ("minimum_gap_m", "maximum_gap_m"):
                assert contact[key] == pytest.approx(max(0., distance), abs=1e-9)
            assert contact["active_nodes"] == (contact["nodes"] if pressure else 0)
            source = job["result"]["source"]
            query = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], pair=contact["pair"])
            profile = a.call("mechanical-contact-profile", **query)
            assert profile["mesh_hash"] == source["mesh_hash"] and profile["inputs"] == contact["inputs"]
            assert profile["axis"] == "y" and profile["edge"] == contact["source"][0]
            samples = profile["samples"]
            assert samples[0]["coordinate_m"] == 0 and samples[-1]["coordinate_m"] == pytest.approx(.01)
            assert sum(row["weight_m"]*row["pressure_Pa"] for row in samples) == pytest.approx(
                contact["compressive_force_N_per_m"])
            assert [row["gap_m"] for row in samples] == pytest.approx([max(0., distance)]*len(samples), abs=1e-9)
            with pytest.raises(Error, match="analysis-source-changed"):
                a.call("mechanical-contact-profile", **dict(query, artifact="0"*64))
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(address), source) as sol:
                arrays = sol.arrays(0)
                for key, name in (("gap", "distance"), ("pressure", "normalload"), ("weight", "weight"),
                                  ("active", "active"), ("contact_load", "load")):
                    assert contact["inputs"][key] == digest(
                        arrays["displacement contact "+name].astype("<f8").tobytes())
                support_force = [arrays["displacement loads"][sol._node_mask("boundary", ids), 0].sum()
                                 for ids in (faces(0, 0), faces(0, .03))]
                force = contact["compressive_force_N_per_m"]
                assert support_force == pytest.approx([force, -force], rel=1e-7, abs=1e-7)
            print(distance, contact["status"], contact["compressive_force_N_per_m"],
                  contact["minimum_gap_m"], job["run"], flush=True)
