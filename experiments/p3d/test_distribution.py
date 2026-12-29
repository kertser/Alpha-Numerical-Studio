"""Gmsh edge counts and geometric progression through the scientific assignment path."""
import io

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.core.results import Topology
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


@pytest.mark.parametrize("planar", [True, False])
def test_distribution(tmp_path, planar):
    path = tmp_path/"graded"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="2D" if planar else "3D")
        a.edit("parameters", rows=[dict(name="segments", expr="10")])
        if planar:
            a.insert("rectangle", w="40[mm]", h="10[mm]")
        else:
            a.insert("block", w="40[mm]", h="10[mm]", d="10[mm]")
        a.prepare()
        a.size("4[mm]")
        level = "boundary" if planar else "edge"
        edge = max(a.shape["entities"][level], key=lambda item:item["bounds"][3]-item["bounds"][0])["number"]

        def grade(node=None, count="segments", ratio="2", reverse=False):
            return a.edit("assign", kind="mesh.distribution", variant="reverse_geometric" if reverse else "geometric",
                          fields=dict(n=count, ratio=ratio), numbers=[edge], node=node, build=a.shape["build"])

        with pytest.raises(Error, match="distribution-count"):
            grade(count="1.5")
        with pytest.raises(Error, match="dimension"):
            grade(ratio="1[m]")
        node = grade()
        with pytest.raises(Error, match="overlapping-distribution"):
            grade()
        for reverse in (False, True):
            if reverse:
                grade(node, reverse=True)
                assert not a.science()["mesh"]
            job = run_job(a, "generate-mesh", component=a.ids["comp1"])
            addr = dict(version=1, project=service.project, run=job["run"], artifact=job["result"]["artifact"])
            topo = Topology(io.BytesIO(service.artifact(addr)))
            xyz = topo.nodes*topo.scale
            bounds = a.shape["entities"][level][edge-1]["bounds"]
            mask = np.all(abs(xyz[:, 1:]-(np.array(bounds[1:3])+bounds[4:6])/2) < 1e-9, axis=1)
            corners = np.sort(xyz[mask,0])[::2]
            dx = np.diff(corners)
            print(planar, reverse, dx)
            assert len(dx) == 10
            assert max(dx)/min(dx) == pytest.approx(2,rel=1e-4)
            if reverse:
                assert np.allclose(dx, forward[::-1], rtol=1e-4, atol=1e-10)
            else:
                forward = dx
        a.edit("remove-input", node=node)
        assert not a.science()["mesh"]
        a.call("model-history", direction="undo", base=a.base, key=uid())
        a.refresh()
        assert a.science()["mesh"] == job["run"]
