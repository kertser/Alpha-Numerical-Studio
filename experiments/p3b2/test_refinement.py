"""Real refinement of a Cartesian solid using the typed command path."""
import pytest

from experiments.p3b2.test_science import author, run_job
from studio.engineering.contracts import Error


def test_local_levels(author):
    a = author
    a.block()
    a.assign("mesh.size", hmax="8[mm]", hmin="0.5[mm]", hcurve="0.3")
    def mesh():
        return run_job(a, "generate-mesh", component=a.science()["component"])["result"]
    initial = mesh()
    for level in ("point", "edge", "boundary"):
        f = a.edit("assign", kind="local.size", target_level=level, build=a.shape["build"],
                   numbers=[1], fields={"hmax": "1[mm]"})
        row = next(r for r in a.science()["rows"] if r["node"] == f)
        assert row["selection"]["level"] == level and not a.science()["mesh"]
        if level == "boundary":
            smaller = mesh()
            print("Tetrahedra", initial["stats"]["elements"], smaller["stats"]["elements"])
            assert smaller["stats"]["elements"] > initial["stats"]["elements"]
            assert smaller["artifact"] != initial["artifact"]
        a.edit("remove-input", node=f)
        assert a.science()["mesh"]
    with pytest.raises(Error, match="unsupported-level"):
        a.edit("assign", kind="material", target_level="edge", build=a.shape["build"],
               numbers=[1], fields={})
