"""A load-only parameter change preserves the build and the verified mesh."""

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_dependency_reuse(tmp_path):
    def change(load="10", radius="2", size="1"):
        a.edit("parameters", rows=[
            dict(name="radius", expr=radius+"[mm]"), dict(name="span", expr="2*radius"),
            dict(name="stepSize", expr=size+"[mm]"), dict(name="element", expr="stepSize/2"),
            dict(name="rise", expr=load+"[K]")])

    path = tmp_path/"reuse"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        change()
        a.insert("rectangle", w="span", h="span")
        a.prepare()
        a.interface("ht")
        a.interface("stationary")
        a.assign("material", [1], k="10", rho="1000", Cp="800")
        a.assign("ht.temperature", [1], T0="300[K]+rise")
        a.size("element")
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])
        change(load="20")
        assert a.science()["mesh"] == mesh["run"]

    with Service(path) as service:
        a = Author(service)
        view = a.science()
        assert not view["diagnostics"]
        assert view["mesh"] == mesh["run"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        assert job["result"]["source"]["mesh_hash"] == mesh["result"]["artifact"]
        assert job["result"]["statistics"]["temperature"]["temperature"]["minimum"] == pytest.approx(320)
        change(load="20", size=".6")
        assert a.science()["ready"] and not a.science().get("mesh")
        with pytest.raises(Error, match="stale-mesh"):
            run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        refined = run_job(a, "generate-mesh", component=view["component"])
        change(load="25", size=".6")
        assert a.science()["mesh"] == refined["run"]
        change(load="25")
        assert a.science()["mesh"] == mesh["run"]
        change(load="25", radius="3")
        assert a.science()["diagnostics"] == ["stale-geometry"]
        assert a.call("run", run=job["run"])["historical"]
