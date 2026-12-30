"""Equal node weights, extreme ranges, repeated threshold values and bin conventions."""
import numpy as np
import pytest

from studio.engineering.fields import sample_distribution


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
