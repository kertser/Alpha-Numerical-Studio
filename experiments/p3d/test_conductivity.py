import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


def test_stationary_wall_uses_conductivity_interpolated_at_temperature(tmp_path):
    with Service.blank(tmp_path/"wall") as service:
        a = Author(service)
        a.heat()
        material, = [row for row in a.science()["rows"] if row["kind"] == "material"]
        # k(T) = 1 + 0.1(T - 290) in the qualified interval.
        a.edit("define", kind="func.interp", name="wallK", argument="temperature", argument_unit="K",
               output_unit="W/(m*K)", table=[dict(x="285[K]", y="0.5[W/(m*K)]"),
                                                dict(x="315[K]", y="3.5[W/(m*K)]")])
        with pytest.raises(Error, match="conductivity-temperature-table"):
            a.assign("material", [1], node=material["node"], k="abs(T)", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        a.assign("material", [1], node=material["node"], k="wallK(T)",
                 rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert result["values"]["volume_mean"] == pytest.approx(301 + 2/3, abs=.03)
        law, = result["conductivity"]
        assert law["interval_K"] == pytest.approx([290, 310], abs=.01)
        assert law["valid_interval_K"] == [285., 315.]
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.topo.scale
            exact = 280 + 10*np.sqrt(9 - 8*x/.1)
            np.testing.assert_allclose(sol.evaluate("T", 0), exact, atol=.045, rtol=0)
        hot, = [row for row in view["rows"] if row["kind"] == "ht.temperature" and row["fields"]["T0"] == "310[K]"]
        a.assign("ht.temperature", hot["selection"]["entities"], node=hot["node"], T0="320[K]")
        issues = a.science()["issue_refs"].values()
        assert any(item["code"] == "conductivity-outside-table" and item["node"] == hot["node"]
                   and item["field"] == "T0" for item in issues)
