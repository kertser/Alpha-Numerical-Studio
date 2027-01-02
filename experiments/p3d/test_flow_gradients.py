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


def test_cell_gradients_with_second_neighbours():
    from studio.engineering.flow_gradients import cell_gradient
    xyz = np.array([[0.,0,0], [1,.1,0], [.3,1,.2], [.4,.2,1], [1,1,1]])*.001
    velocity = np.cross([2.,-1.,3.], xyz) + .7
    # Exterior cells see just the centre across one face.
    owner, neighbour = np.zeros(4, dtype=int), np.arange(1,5)
    gradient = cell_gradient(xyz, velocity, owner, neighbour, 3)
    curl = invariants(gradient)["vorticity"]
    np.testing.assert_allclose(curl, np.tile([4.,-2.,6.], (5,1)), atol=1e-10)
    # No information across the disconnected gap.
    assert cell_gradient(xyz, velocity, owner[:3], neighbour[:3], 3) is None


def test_cell_sections():
    from studio.engineering.cell_results import cell_section
    from studio.engineering.contracts import CellView
    view = CellView(index=0, normal=2, percent=50, edges=True, palette="Viridis")
    xyz = np.array([[0.,0,0],[1.,0,0],[0,1.,0],[0,0,1.],[0,0,-1.]])
    cells = np.array([[0,1,2,3],[2,1,0,4]])
    values = np.array([3.,-8.])
    shared = cell_section(xyz, cells, False, view, values)
    assert shared["polygons"] == [[0,3, 0,0, 1,0, 0,1]]
    view.percent = 25
    inner = cell_section(xyz, cells, False, view, values)
    assert inner["polygons"] == [[1,-8, 0,0, .5,0, 0,.5]]
    wedge = np.array([[0.,0,0],[1,0,0],[0,1,1],[0,0,1]])
    view.percent = 50
    assert cell_section(wedge, cells[:1], False, view, values[:1])["polygons"] == [
        [0,3, 0,0, .5,0, .5,.5, 0,.5]]
    view.through_cell = 1
    view.percent = 65
    located = cell_section(xyz, cells, False, view, values)
    assert located["offset"] == pytest.approx(-.25)
    assert located["polygons"] == [[1,-8, 0,0, .75,0, 0,.75]]


def test_cylindrical_extension():
    from studio.engineering.flow_gradients import cylindrical

    # Exact incompressible uniaxial extension u_r=-2r, u_y=4Y with hoop strain -2.
    radius = np.array([0., .001, .005])
    velocity = np.column_stack((-2*radius, [4., 6., 3.], np.zeros(3)))
    grad = np.tile(np.diag([-2., 4.]), (3,1,1))
    fields = cylindrical(grad, radius, velocity)
    np.testing.assert_allclose(fields["velocity_divergence"], 0)
    np.testing.assert_allclose(fields["rotation_q"], -12)
    np.testing.assert_allclose(fields["strain_rate"], np.sqrt(48))
    np.testing.assert_allclose(fields["vorticity_theta"], 0)
    grad[:,1,0] = -3
    np.testing.assert_allclose(cylindrical(grad, radius, velocity)["vorticity_theta"], [0,3,3])
    velocity[0,0] = .1
    assert not cylindrical(grad, radius, velocity)
    velocity[0] = [0,0,.1]
    assert not cylindrical(grad, radius, velocity)


def test_mechanical_pressure_uses_all_components_and_archived_density():
    from types import SimpleNamespace
    from studio.engineering.flow_gradients import pressure_fields

    sol = SimpleNamespace(meta={"physics": ["spf"]}, moving=False, kind="study.stationary",
                          topo=SimpleNamespace(nodes=np.zeros((2, 3)), bulk={1: []}))
    velocity = np.array([[3., 0., 4.], [0., -2., 0.]])
    p = np.array([-10., 25.])
    assert not pressure_fields(sol, velocity, p)
    sol.flow_density = 2.
    data = pressure_fields(sol, velocity, p)
    np.testing.assert_allclose(data["dynamic_pressure"], [25, 4])
    np.testing.assert_allclose(data["total_pressure"], [15, 29])
    sol.topo.bulk[2] = []
    assert not pressure_fields(sol, velocity, p)


def test_fluid_recovery_ignores_solid_elements_at_shared_nodes():
    from types import SimpleNamespace
    from studio.engineering.fields import material_constant
    from studio.engineering.flow_gradients import recover, pressure_fields

    xyz = np.array([[0.,0,0], [1,0,0], [0,1,0], [0,0,1], [0,0,-1]])
    block = SimpleNamespace(celltypes=np.array([10,10]), cell_connectivity=np.array([0,1,2,3,0,2,1,4]),
                            cell_data={"dom": np.array([2,1])})
    topo = SimpleNamespace(nodes=xyz, bulk={1: [], 2: []}, bulk_grid=lambda: block)
    sol = SimpleNamespace(sdim=3, scale=1., topo=topo, moving=False, kind="study.stationary",
                          meta={"physics":["spf","ht"], "var_domains":{"velocity":[2], "pressure":[2]}})
    velocity = np.cross([2.,-1.,3.], xyz)
    velocity[4] = 0
    fields = recover(sol, velocity)
    np.testing.assert_allclose(fields["vorticity"][:4], np.tile([4.,-2.,6.], (4,1)), atol=1e-12)
    np.testing.assert_array_equal(fields["vorticity"][4], np.zeros(3))
    deck = """Body 1
  Target Bodies(1) = 1
  Material = 1
End
Body 2
  Target Bodies(1) = 2
  Material = 2
End
Material 1
  Density = Real 2700
End
Material 2
  Density = Real 998.2
End
"""
    sol.flow_density = material_constant(deck, "Density", domain=2)
    assert sol.flow_density == 998.2 and material_constant(deck, "Density") is None
    p = np.r_[[-1., 2., 3., 4.], 0.]
    pressure = pressure_fields(sol, velocity, p)
    np.testing.assert_allclose(pressure["total_pressure"]-p, .5*998.2*(velocity**2).sum(axis=1))
