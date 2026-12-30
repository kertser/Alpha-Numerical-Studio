"""Mixed temperature on straight-sided P1 and P2 end faces."""
import numpy as np
import pytest

from studio.engineering.fields import port_flux


@pytest.mark.parametrize("normal, x, sign", [("+X", 1., 1), ("-X", 0., -1)])
def test_port_quadrature(normal, x, sign):
    # Unit right triangle in the YZ plane. The last point sets the interior side.
    xyz = np.array([[x, 0, 0], [x, 1, 0], [x, 0, 1], [x, .5, 0], [x, .5, .5], [x, 0, .5], [1-x, 0, 0]])
    for kind, count, power, flow, rise in ((2, 3, 1, 1/6, .5), (9, 6, 2, 1/12, .4)):
        groups = [(kind, np.arange(count)[None, :])]
        velocity = np.zeros_like(xyz)
        velocity[:, 0] = xyz[:, 1]**power
        t = 300 + velocity[:, 0]
        port = port_flux(xyz, groups, t, velocity)
        assert port["normal"] == normal and not port["bidirectional"]
        assert port["outward_m3_s"] == pytest.approx(sign*flow)
        assert port["mixed"] == pytest.approx(300+rise, abs=1e-11)
        velocity[:, 0] -= 2*flow
        balanced = port_flux(xyz, groups, t, velocity)
        assert balanced["bidirectional"] and balanced["mixed"] is None
        assert port_flux(xyz, groups, t, velocity*0)["mixed"] is None
    xyz[3, 1] += .01
    assert port_flux(xyz, groups, t, velocity) is None
    assert port_flux(xyz, [(2, np.array([[0, 1, 6], [0, 2, 6]]))], t, velocity) is None


def test_oblique_flux_and_zero_net_flow():
    # Rotate the +X port and reverse the triangle winding independently.
    direction = np.array([.6, .8, 0])
    transverse = np.array([-.8, .6, 0])
    points = np.array([[0.,0,0], transverse, [0.,0,1], -direction])
    concentration = points @ transverse
    velocity = (concentration-1/3)[:, None]*direction
    for order in ([0,1,2], [0,2,1]):
        report = port_flux(points, [(2, np.array([order]))], concentration, velocity)
        assert report["mixed"] is None and report["bidirectional"]
        assert report["flux"] == pytest.approx(1/12-1/18)
        assert report["outward_m3_s"] == pytest.approx(0, abs=1e-15)
