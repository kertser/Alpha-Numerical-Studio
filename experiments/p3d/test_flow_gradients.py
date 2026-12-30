"""Manufactured velocity fields on curved and affine simplices."""
import numpy as np
import pytest
from studio.engineering.flow_gradients import recovered_gradient, invariants


@pytest.mark.parametrize("dimension", [2, 3])
@pytest.mark.parametrize("quadratic", [False, True])
def test_curved_solid_rotation(dimension, quadratic):
    x = np.array([[0.,0,0],[1.,0,0],[0,1.,0],[0,0,1.]])[:dimension+1, :dimension]
    if quadratic:
        edges = [[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]][:3 if dimension==2 else 6]
        x = np.vstack((x, x[edges].mean(axis=1)))
        x[dimension+1, 1] -= .04
    x *= .001
    x += [.01,.02,.03][:dimension]
    omega = 13.
    velocity = np.column_stack((-.5-omega*x[:,1], 1.+omega*x[:,0], np.zeros(len(x))))
    grad = recovered_gradient(x, np.arange(len(x))[None,:], velocity)
    fields = invariants(grad)
    np.testing.assert_allclose(fields["strain_rate"], 0, atol=1e-10)
    np.testing.assert_allclose(fields["velocity_divergence"], 0, atol=1e-10)
    np.testing.assert_allclose(fields["rotation_q"], omega**2, atol=1e-10)
    curl = fields["vorticity"][:,2] if dimension==3 else fields["vorticity_z"]
    np.testing.assert_allclose(curl, 2*omega, atol=1e-10)


def test_quadratic_shear_and_volume_weighting():
    x = np.array([[0.,0],[1,0],[0,1],[.5,0],[.5,.5],[0,.5]])
    y = x[:,1]
    velocity = np.column_stack((3*y*(1-y), np.zeros_like(y)))
    fields = invariants(recovered_gradient(x, np.arange(6)[None,:], velocity))
    np.testing.assert_allclose(fields["strain_rate"], 3*abs(1-2*y))
    np.testing.assert_allclose(fields["vorticity_z"], -3*(1-2*y))
    np.testing.assert_allclose(fields["rotation_q"], 0, atol=1e-12)
    nodes = np.array([[0.,0],[1,0],[0,1],[0,-2]])
    velocity = np.array([[0.,0],[0,0],[3,0],[-12,0]])
    gradient = recovered_gradient(nodes, np.array([[0,1,2],[1,0,3]]), velocity)
    np.testing.assert_allclose(gradient[:,0,1], [5,5,3,6])
