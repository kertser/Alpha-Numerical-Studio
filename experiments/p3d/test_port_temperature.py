"""Mixed temperature on straight-sided P1 and P2 end faces."""
import numpy as np
import pytest

from studio.engineering.fields import port_temperature


@pytest.mark.parametrize("normal, x, sign", [("+X", 1., 1), ("-X", 0., -1)])
def test_port_quadrature(normal, x, sign):
    # Unit right triangle in the YZ plane. The last point sets the interior side.
    xyz = np.array([[x, 0, 0], [x, 1, 0], [x, 0, 1], [x, .5, 0], [x, .5, .5], [x, 0, .5], [1-x, 0, 0]])
    for kind, count, power, flow, rise in ((2, 3, 1, 1/6, .5), (9, 6, 2, 1/12, .4)):
        groups = [(kind, np.arange(count)[None, :])]
        velocity = np.zeros_like(xyz)
        velocity[:, 0] = xyz[:, 1]**power
        t = 300 + velocity[:, 0]
        port = port_temperature(xyz, groups, t, velocity)
        assert port["normal"] == normal and not port["bidirectional"]
        assert port["outward_m3_s"] == pytest.approx(sign*flow)
        assert port["mixed_K"] == pytest.approx(300+rise, abs=1e-11)
        velocity[:, 0] -= 2*flow
        balanced = port_temperature(xyz, groups, t, velocity)
        assert balanced["bidirectional"] and balanced["mixed_K"] is None
        assert port_temperature(xyz, groups, t, velocity*0)["mixed_K"] is None
    xyz[3, 1] += .01
    assert port_temperature(xyz, groups, t, velocity) is None
    assert port_temperature(xyz, [(2, np.array([[0, 1, 6], [0, 2, 6]]))], t, velocity) is None
