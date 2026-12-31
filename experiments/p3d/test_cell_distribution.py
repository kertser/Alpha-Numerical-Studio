import numpy as np

from studio.engineering.cell_results import cell_distribution
from studio.engineering.contracts import CellDistribution, digest


def test_native_cell_measures_preserve_plateaus_and_histogram_edges():
    values = np.array([0., 1., 1., 2.])
    measures = np.array([1., 4., 2., 3.])
    report = cell_distribution(values, measures, CellDistribution(index=0, bins=2, threshold=1.))
    assert report['edges'] == [0., 1., 2.]
    assert report['intervals'] == [1., 9.]
    assert [report[key] for key in ('below', 'equal', 'above')] == [1., 6., 3.]
    assert report['values_sha256'] == digest(values.astype('<f8').tobytes())

    constant = cell_distribution(np.ones_like(values), measures, CellDistribution(index=0, bins=16, threshold=1.))
    assert constant['edges'] == [1., 1.]
    assert constant['intervals'] == [10.]
    assert constant['equal'] == 10.
