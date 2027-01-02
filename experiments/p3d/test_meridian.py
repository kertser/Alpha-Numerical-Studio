"""Axisymmetric pressure-driven flow and full-ring flux."""
from math import factorial

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.meridian import line_weights
from studio.engineering.service import Service


def test_ring_weights():
    # Integrate u = r from zero to R, exactly, in both edge directions.
    points = np.array([[[0., 0], [2., 0]], [[2., 0], [0., 0]]])
    weights = line_weights(points, True)
    np.testing.assert_allclose(weights.sum(axis=1), 4*np.pi)
    np.testing.assert_allclose((points[:, :, 0]*weights).sum(axis=1), 16*np.pi/3)
    np.testing.assert_allclose(line_weights(points, False), 1)


def verify_pipe(editor, job):
    result = job["result"]
    assert result["convergence"] == "converged"
    balance = result["elmer_balance"]
    assert balance["revolved"] and balance["unit"] == "m^3/s"
    assert abs(balance["net_outward"]) < 1e-12
    inlet, outlet, wall = balance["boundaries"]
    assert inlet["outward"] < 0 and outlet["outward"] > 0 and wall["outward"] == pytest.approx(0.)
    assert outlet["measure"] == pytest.approx(np.pi*.005**2)
    source = result["source"]
    descriptor = next(f for f in result["fields"] if f["name"] == "velocity")
    names = {f["name"] for f in result["fields"]}
    assert {"strain_rate","vorticity_theta","rotation_q","velocity_divergence"} <= names
    assert not {"vorticity","vorticity_z"} & names
    ref = dict(run=job["run"], artifact=source["artifact"])
    address = dict(**ref, revision=job["revision"], mesh=descriptor["mesh"], checksum=descriptor["hash"],
                   field="velocity", name="y", derived=False)
    rate = editor.call("evaluate-analysis", spec=dict(kind="integral", level="boundary",
                       entities=[3], revolved=True, source=address))
    assert rate["integral"] == pytest.approx(outlet["outward"], rel=1e-9)
    assert rate["integral_unit"] == "m³/s"
    assert rate["outward"]["mass_unit"] == "kg/s"
    assert rate["outward"]["mass"] == pytest.approx(998.2*outlet["outward"], rel=1e-9)
    with solution_archive(editor.s.artifact(dict(version=1, project=editor.s.project, **ref)), source) as sol:
        r, z, _ = sol.topo.nodes.T
        data = sol.arrays(0)
        interior = (z > .025) & (z < .065)
        axial = data["velocity"][interior, 1]
        slope = np.polyfit(z[interior], data["pressure"].flatten()[interior], 1)[0]
        assert slope == pytest.approx(-.0256/.08, rel=.015)
        mu = float(editor.science()["materials"]["Water, liquid"]["mu"])
        expected = -slope*(.005**2-r[interior]**2)/(4*mu)
        assert outlet["outward"] == pytest.approx(-slope*np.pi*.005**4/(8*mu), rel=.01)
        from studio.engineering.fields import field_record
        for name in ("vorticity_theta", "strain_rate"):
            actual, values = field_record(sol, name, descriptor["component"], with_array=True)
            assert actual in result["fields"]
            domain = interior & (r < .0045)
            theory = -slope*r[domain]/(2*mu)
            relative = np.linalg.norm(values[domain]-theory)/np.linalg.norm(theory)
            assert relative < .01
            if name == "vorticity_theta":
                assert not values[r == 0].any()
        return np.linalg.norm(axial-expected)/np.linalg.norm(expected)


def verify_startup(editor, job):
    result = job["result"]
    frames = result["series"]
    source = result["source"]
    ref = dict(run=job["run"], artifact=source["artifact"])
    radius = .005
    fluid = editor.science()["materials"]["Water, liquid"]
    viscosity, density = (float(fluid[key]) for key in ("mu", "rho"))
    centre_steady = (.0256/.08)*radius**2/(4*viscosity)
    # The first four zeros of J0 suffice after 2 s for this pipe. Higher
    # modes decay beyond the solver tolerance. Evaluate the short series
    # independently of the solver and any FE gradient or flux recovery.
    roots = np.array([2.404825557695773, 5.520078110286311, 8.653727912911013, 11.79153443901428])
    j1 = (roots/2)*np.polynomial.polynomial.polyval((roots/2)**2,
             [(-1)**k/(factorial(k)*factorial(k+1)) for k in range(28)])
    with solution_archive(editor.s.artifact(dict(version=1, project=editor.s.project, **ref)), source) as sol:
        r, z, _ = (sol.topo.nodes * sol.scale).T
        interior = (z > .02) & (z < .06)
        scaled_radius = r[interior]/radius
        j0 = np.polynomial.polynomial.polyval((np.outer(scaled_radius, roots)/2)**2,
                                             [(-1)**k/factorial(k)**2 for k in range(28)])
        flow_rates = []
        for i, (frame, time) in enumerate(zip(frames, (2., 4., 6., 8.), strict=True)):
            assert frame["source"]["quantity"]["time_s"] == time
            decay = np.exp(-(roots/radius)**2*(viscosity/density)*time)
            expected = centre_steady*(1-scaled_radius**2 - j0@(8*decay/(roots**3*j1)))
            velocity = sol.arrays(i)["velocity"][interior, 1]
            assert np.linalg.norm(velocity-expected)/np.linalg.norm(expected) < .015
            balance = frame["elmer_balance"]
            assert balance["revolved"] and balance["density_kg_m3"] == density
            assert abs(balance["net_outward"]) < 1e-12
            inlet, outlet, wall = balance["boundaries"]
            assert inlet["label"] and outlet["label"] and wall["outward"] == 0
            assert outlet["measure"] == pytest.approx(np.pi*radius**2)
            theory = centre_steady*np.pi*radius**2*.5*(1-32*np.sum(decay/roots**4))
            assert outlet["outward"] == pytest.approx(theory, rel=.015)
            flow_rates.append(outlet["outward"])
        velocity = next(f for f in frames[-1]["fields"] if f["name"] == "velocity")
        address = dict(ref, revision=job["revision"], mesh=velocity["mesh"], checksum=velocity["hash"],
                       field="velocity", name="y", derived=False, frame=3)
        series = editor.call("evaluate-analysis", spec=dict(kind="integral", level="boundary",
                             entities=[3], revolved=True, source=address, history_axis="time", reduction="integral"))
        np.testing.assert_allclose([point["value"] for point in series["samples"]], flow_rates, rtol=1e-10)


def test_pipe(tmp_path):
    path = tmp_path/"pipe"
    with Service.blank(path) as service:
        editor = Author(service)
        editor.edit("component", dimension="2Daxi")
        editor.interface("spf")
        with pytest.raises(Error, match="planar-component-required"):
            editor.edit("configure-flow", formulation="k_epsilon")
        editor.edit("configure-flow", formulation="stokes")
        editor.insert("rectangle", w="5[mm]", h="80[mm]")
        editor.prepare()
        editor.interface("stationary")
        editor.assign("material", [1], library="Water, liquid")
        editor.edit("assign", kind="spf.inlet", variant="pressure", fields=dict(p0=".0256[Pa]"),
                    numbers=[2], build=editor.shape["build"])
        editor.edit("assign", kind="spf.outlet", variant="normal", fields=dict(p0="0[Pa]"),
                    numbers=[3], build=editor.shape["build"])
        assert "Symmetry" in str(editor.science()["diagnostics"])
        editor.assign("spf.symmetry", [1])
        view = editor.science()
        assert not view["diagnostics"]
        assert not view.get("foam_versions")
        size, errors = None, []
        for h in (".5", ".25"):
            size = editor.assign("mesh.size", node=size, hmax=h+"[mm]", hmin=".05[mm]", hcurve=".3")
            mesh = run_job(editor, "generate-mesh", component=view["component"])
            job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
            errors.append(verify_pipe(editor, job))
            if h == ".5":
                study = view["study"]
                editor.edit("change-study", study=study, kind="time")
                editor.edit("configure-time", study=study, interval="2[s]", outputs=4, substeps=8, bdf="2")
                assert not editor.science()["diagnostics"]
                assert editor.science()["study_alternative"] == {"kind": "stationary"}
                startup = run_job(editor, "compute", study=study, mesh=mesh["run"])
                verify_startup(editor, startup)
                editor.edit("change-study", study=study, kind="stationary")
                editor.edit("change-study", study=study, kind="time")
                assert editor.science()["time"]["outputs"] == 4
                editor.edit("change-study", study=study, kind="stationary")
        assert errors[1] < .001 and errors[1] < errors[0]
    with Service(path) as service:
        editor = Author(service)
        assert editor.science()["flow"] == "stokes"
        assert verify_pipe(editor, editor.call("run", run=job["run"])) == pytest.approx(errors[1])
        verify_startup(editor, editor.call("run", run=startup["run"]))
