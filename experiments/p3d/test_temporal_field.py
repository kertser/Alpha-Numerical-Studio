import numpy as np
import pytest

from studio.engineering.temporal_field import statistics


def test_time_map_integrates_irregular_frames_and_preserves_small_fluctuations():
    times = [0.125, 0.25, 0.375, 1.125]
    samples = [np.array([10 + 4*time, 1e12 + time, 0.25]) for time in times]
    mean = statistics(iter(zip(times, samples)), 1., "mean")
    rms = statistics(iter(zip(times, samples)), 1., "fluctuation")
    assert mean == pytest.approx([12.5, 1e12 + .625, .25], rel=1e-15)
    assert rms == pytest.approx(np.array([4., 1., 0.]) / np.sqrt(12.), abs=1e-15)


def test_time_map_integrates_turning_point_before_taking_rms():
    values = [np.array([0.]), np.array([1.]), np.array([0.])]
    samples = list(zip([0., .1, 2.], values))
    assert statistics(iter(samples), 2., "mean")[0] == pytest.approx(.5)
    assert statistics(iter(samples), 2., "fluctuation")[0] == pytest.approx(1 / np.sqrt(12.))
