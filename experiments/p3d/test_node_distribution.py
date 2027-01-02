"""Equal node weights, extreme ranges, repeated threshold values and bin conventions."""
from types import SimpleNamespace

import numpy as np
import pytest

from studio.engineering.fields import sample_distribution
from studio.engineering.spatial_distribution import below_level, report as spatial_distribution


def test_intervals_and_threshold_are_independent():
    values = [-2, -1, 0, 0, 0, 1, 2]
    report = sample_distribution(values, 4, 0)
    assert report["counts"] == [1, 1, 3, 2]
    assert report["edges"] == [-2, -1, 0, 1, 2]
    assert report["quantiles"] == [-2, 0, 2]
    assert (report["below"], report["equal"], report["above"]) == (2, 3, 2)
    assert report["rms"] == pytest.approx(np.sqrt(10/7))
    assert report["deviation"] == pytest.approx(report["rms"])
    assert report["mean"] == 0
    assert sample_distribution(values, 7, 1.1)["above"] == 1


def test_constant_and_high_offset():
    report = sample_distribution([300.] * 70, 32, 300)
    assert report["counts"] == [70] and report["equal"] == 70
    assert report["rms"] == report["mean"] == 300
    assert report["deviation"] == 0
    lo = 1e16
    near = sample_distribution([lo, lo + 2], 20, None)
    assert near["counts"] == [2] and near["deviation"] == pytest.approx(1)
    large = sample_distribution([-1e308, 0, 1e308], 4, None)
    assert large["counts"] == [1, 0, 1, 1]
    assert large["rms"] == pytest.approx(1e308 * np.sqrt(2/3))


@pytest.mark.parametrize("dimension,kind,measure", [(2,2,.5), (3,4,1/6)])
def test_spatial_distribution_on_an_affine_simplex(dimension, kind, measure):
    points = np.vstack((np.zeros(3), np.eye(3)[:dimension]))
    topo = SimpleNamespace(nodes=points, scale=1., sdim=dimension,
                           bulk={1: [(kind, np.arange(dimension+1)[None,:])]})
    result = spatial_distribution(topo, points[:, 0], [1], 4, .5)
    stats = result["spatial"]
    assert stats["measure"] == pytest.approx(measure)
    assert sum(stats["intervals"]) == pytest.approx(measure)
    assert stats["below"] / measure == pytest.approx(1-.5**dimension)
    assert stats["equal"] == 0.
    assert result["mean"] == pytest.approx(1/(dimension+1))
    assert result["rms"] == pytest.approx(np.sqrt(2/((dimension+1)*(dimension+2))))
    assert result["quantiles"][1] == pytest.approx(1-.5**(1/dimension), rel=1e-8)


def test_two_sided_tetrahedral_clip_and_plateau_mass():
    assert below_level(np.array([[0., 0., 1., 1.]]), .25).item() == pytest.approx(.15625)
    points = np.array([[0.,0,0], [1,0,0], [0,1,0], [2,0,0], [4,0,0], [2,1,0]])
    topo = SimpleNamespace(nodes=points, scale=1., sdim=2,
                           bulk={1: [(2, np.array([[0,1,2]]))], 2: [(2, np.array([[3,4,5]]))]})
    values = np.array([0.,0.,0.,-1.,0.,1.])
    both = spatial_distribution(topo, values, [1,2], 4, 0)
    assert both["spatial"]["intervals"] == pytest.approx([.125,.375,.875,.125])
    assert both["spatial"]["equal"] == pytest.approx(.5)
    assert both["spatial"]["above"] == pytest.approx(.5)
    single = spatial_distribution(topo, values, [1], 4, 0)
    assert single["spatial"]["intervals"] == [.5]
    assert single["quantiles"] == [0., 0., 0.]


def test_revolved_distribution_integrates_radius_at_clipped_edges():
    points = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
    topo = SimpleNamespace(nodes=points, scale=1., sdim=2, bulk={1: [(2, np.array([[0, 1, 2]]))]})
    volume = np.pi/3
    cuts = np.arange(5)/4
    cumulative = 3*cuts**2-2*cuts**3
    for radial_field in (points[:, 0], 1-points[:, 0]):
        call = spatial_distribution(topo, radial_field, [1], 4, .25, revolved=True)
        stats = call['spatial']
        assert stats['revolved'] and stats['measure_unit'] == 'm^3'
        assert stats['measure'] == pytest.approx(volume)
        assert stats['intervals'] == pytest.approx(volume*np.diff(cumulative))
        assert (stats['below'], stats['equal'], stats['above']) == pytest.approx((volume*cumulative[1], 0, volume*(1-cumulative[1])))
        assert call['mean'] == pytest.approx(.5)
        assert call['rms'] == pytest.approx(np.sqrt(.3))
        assert call['deviation'] == pytest.approx(np.sqrt(.05))
        assert call['quantiles'][1] == pytest.approx(.5, abs=1e-9)

    plateau = spatial_distribution(topo, np.full(3, 2.), [1], 4, 2., revolved=True)
    assert plateau['spatial']['equal'] == pytest.approx(volume)
    assert plateau['spatial']['intervals'] == pytest.approx([volume])
