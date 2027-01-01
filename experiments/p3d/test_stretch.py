"""Single-step 3D counterpart to tests/test_gossamer_structures.py."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


def test_stretch(tmp_path):
    project = tmp_path/"stretch"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], E="1[MPa]", nu="0", rho="1000")
        a.assign("solid.fixed", [1])
        a.assign("solid.bload", [6], Fx="115500[Pa]", Fy="0", Fz="0")
        a.size("4[mm]")
        a.edit("configure-solid", kinematics="finite-deformation")
        with pytest.raises(Error, match="stationary-required"):
            a.interface("eigen")
        a.interface("stationary")
    with Service(project) as service:
        a = Author(service)
        assert a.science()["kinematics"] == "finite-deformation"
        mesh = run_job(a, "generate-mesh", component=a.science()["component"])
        # P = E/2 * lambda * (lambda^2 - 1), lambda = 1.1
        for theory, extension in (("finite-deformation", .1), ("small-strain", .1155)):
            if theory == "small-strain":
                a.edit("configure-solid", kinematics=theory)
            job = run_job(a, "compute", study=a.science()["study"], mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged"
            displacement = result["statistics"]["displacement"]["x"]["maximum"]
            print(theory, displacement, result["convergence"], flush=True)
            assert displacement/.04 == pytest.approx(extension, rel=1e-6, abs=1e-9)
            saved = a.call("run", run=job["run"])["result"]
            support = saved["support_reactions"]
            row, = support["values"]
            assert row["force_N"] == pytest.approx([-11.55, 0, 0], abs=1e-7)
            assert support.get("configuration") == ("deformed" if theory == "finite-deformation" else None)
            for field, value in (("small_strain", extension), ("green_strain", extension + extension**2/2)):
                for bound in ("minimum", "maximum"):
                    assert saved["statistics"][field]["xx"][bound] == pytest.approx(value, abs=2e-6)
            if theory == "finite-deformation":
                extrema = saved["statistics"]["volume_ratio"]["volume_ratio"]
                assert [extrema[bound] for bound in ("minimum", "maximum")] == pytest.approx([1+extension]*2, abs=2e-6)
            else:
                assert "volume_ratio" not in saved["statistics"]


@pytest.mark.parametrize("kinematics", ["finite-plane-strain", "finite-plane-stress", "finite-axisymmetric"])
def test_finite_extension_of_constrained_section(tmp_path, kinematics):
    import numpy as np
    from studio.engineering.fields import solution_archive

    stretch, nu, young, length = 1.12, .25, 1e6, .04
    revolved = kinematics == "finite-axisymmetric"
    plane_stress = kinematics == "finite-plane-stress"
    axis = 1 if revolved else 0
    section_modulus = young/(1-nu**2) if plane_stress else young*(1-nu)/((1+nu)*(1-2*nu))
    strain = .5*(stretch**2-1)
    traction = stretch*section_modulus*strain
    with Service.blank(tmp_path/"finite-section") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi" if revolved else "2D")
        a.interface("solid")
        a.edit("configure-solid", kinematics=kinematics)
        assert a.science()["kinematics"] == kinematics
        with pytest.raises(Error, match="stationary-required"):
            a.interface("freq")
        a.interface("stationary")
        if revolved:
            a.insert("rectangle", w="10[mm]", h="40[mm]")
        else:
            a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000")
        edges = a.shape["entities"]["boundary"]
        inlet, outlet = [next(row["number"] for row in edges
                              if np.allclose(row["bounds"][axis::3], x, atol=1e-9))
                         for x in (0., length)]
        a.assign("solid.fixed", [inlet])
        lateral = [row["number"] for row in edges if row["number"] not in (inlet, outlet)]
        a.edit("assign", kind="solid.disp", variant="x" if revolved else "y", build=a.shape["build"],
               numbers=lateral, fields={"ux" if revolved else "uy": "0[m]"})
        a.assign("solid.bload", [outlet], Fx="0[Pa]" if revolved else f"{traction}[Pa]",
                 Fy=f"{traction}[Pa]" if revolved else "0[Pa]")
        a.size("3[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = a.call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            x = sol.topo.nodes[:, axis]*sol.scale
            displacement = sol.arrays(0)["displacement"]
            print(kinematics, displacement[:,axis].max(), np.max(abs(displacement[:,axis]-(stretch-1)*x)))
            np.testing.assert_allclose(displacement[:,axis], (stretch-1)*x, atol=2e-8, rtol=0)
            np.testing.assert_allclose(displacement[:,1-axis], 0., atol=2e-9)
        support = result["support_reactions"]
        clamp = next(row for row in support["values"] if inlet in row["boundaries"])
        assert support["configuration"] == "deformed"
        if revolved:
            assert support["revolved"]
            assert clamp["force_N"] == [None, pytest.approx(-traction*np.pi*.01**2, rel=1e-9), None]
            assert clamp["moment_N_m"] == pytest.approx([0, 0, 0])
        else:
            assert support["per_depth"]
            assert clamp["force_N_per_m"][0] == pytest.approx(-traction*.01, rel=1e-9)
            assert clamp["moment_N_m_per_m"][2] == pytest.approx(traction*.01*.005, rel=1e-9)
        bounds = result["statistics"]["green_strain"]["Axial" if revolved else "xx"]
        for bound in ("minimum", "maximum"):
            assert bounds[bound] == pytest.approx(strain, abs=2e-6)
        if plane_stress:
            assert "volume_ratio" not in result["statistics"]
        else:
            extrema = result["statistics"]["volume_ratio"]["volume_ratio"]
            assert [extrema[bound] for bound in ("minimum", "maximum")] == pytest.approx([stretch]*2, abs=2e-6)
        normal_stress = result["statistics"]["stress"]["Axial" if revolved else "xx"]
        for bound in ("minimum", "maximum"):
            assert normal_stress[bound] == pytest.approx(traction, rel=1e-8)
            if plane_stress:
                assert result["statistics"]["stress"]["zz"][bound] == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize(("kinematics", "increments"), [
    ("finite-deformation", 1), ("finite-plane-strain", 1), ("finite-axisymmetric", 1), ("finite-deformation", 8),
])
def test_compressible_neo_hookean_affine_extension(tmp_path, kinematics, increments):
    import numpy as np
    from studio.engineering.fields import field_record, solution_archive

    revolved = kinematics == "finite-axisymmetric"
    planar = kinematics == "finite-plane-strain"
    axial, tangent = (1, 0) if revolved else (0, 1)
    length, width = .04, .01
    lam_axial, lam_side = (1.25, .9) if increments > 1 else (1.12, .975)
    young, nu = 1e6, .25
    stretches = np.full(3, lam_side)
    stretches[axial] = lam_axial
    if planar:
        stretches[2] = 1.
    jacobian = stretches.prod()
    shear = young/(2*(1+nu))
    lame = young*nu/((1+nu)*(1-2*nu))
    cauchy = (lame*(jacobian**2-1)/2 + shear*(stretches**2-1))/jacobian
    traction = cauchy[axial]*jacobian/lam_axial

    with Service.blank(tmp_path/"neo-hookean") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi" if revolved else "2D" if planar else "3D")
        a.interface("solid")
        if planar:
            with pytest.raises(Error, match="neo-hookean-plane-stress-unavailable"):
                a.edit("configure-solid", kinematics="finite-plane-stress", finite_material="neo-hookean")
        a.edit("configure-solid", kinematics=kinematics, finite_material="neo-hookean")
        a.interface("stationary")
        if revolved or planar:
            a.insert("rectangle", w="10[mm]" if revolved else "40[mm]", h="40[mm]" if revolved else "10[mm]")
        else:
            a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], E="1[MPa]", nu=".25", rho="1000")
        boundaries = a.shape["entities"]["boundary"]

        def face(axis, coordinate):
            return next(item["number"] for item in boundaries
                        if np.allclose(item["bounds"][axis::3], coordinate, atol=1e-9))

        def prescribe(axis, coordinate, value):
            direction = "xyz"[axis]
            a.edit("assign", kind="solid.disp", variant=direction, build=a.shape["build"],
                   numbers=[face(axis, coordinate)], fields={"u"+direction: f"{value}[m]"})

        prescribe(axial, 0., 0.)
        for axis in (tangent,) if planar or revolved else (1, 2):
            prescribe(axis, 0., 0.)
            prescribe(axis, width, width*(lam_side-1))
        area = width if planar else np.pi*width**2 if revolved else width**2
        outlet = face(axial, length)
        if planar or revolved:
            a.assign("solid.bload", [outlet],
                     **{"F"+axis: f"{cauchy[axial] if index == axial else 0.}[Pa]"
                        for index, axis in enumerate("xy")})
        else:
            a.edit("assign", kind="solid.bload", variant="total", build=a.shape["build"],
                   numbers=[outlet], fields={"Ftx": f"{traction*area}[N]", "Fty": "0[N]", "Ftz": "0[N]"})
        a.size("4[mm]")
        info = a.science()
        assert info["finite_material"] == "neo-hookean"
        assert not info["diagnostics"], info["diagnostics"]
        if increments > 1:
            a.edit("configure-solver", study=info["study"], interface="solid", load_increments=increments)
            assert a.science()["settings"][0]["load_increments"] == increments
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = a.call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged"
        assert result["finite_material"] == "neo-hookean"
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            if increments > 1:
                history = result["load_continuation"]
                assert sol.meta["load_continuation"] == history
                assert [row["factor"] for row in history] == [i/increments for i in range(1, increments+1)]
                assert all(row["iterations"] >= 2 and row["relative_change"] <= 1e-7 for row in history)
                print("Load continuation", history, flush=True)
            coordinates = sol.topo.nodes*sol.scale
            displacement = sol.arrays(0)["displacement"]
            np.testing.assert_allclose(displacement, coordinates*(stretches-1), atol=2e-8, rtol=0)
            record, ratio = field_record(sol, "volume_ratio", info["component"], with_array=True)
            assert record == next(field for field in result["fields"] if field["name"] == "volume_ratio")
            assert record["unit"] == "1" and not record["components"]
            np.testing.assert_allclose(ratio, jacobian, atol=2e-6, rtol=0)
        labels = ("Radial", "Axial", "Hoop") if revolved else ("xx", "yy", "zz")
        for i, label in enumerate(labels):
            stress = result["statistics"]["stress"][label]
            assert stress["minimum"] == pytest.approx(cauchy[i], abs=.2)
            assert stress["maximum"] == pytest.approx(cauchy[i], abs=.2)
        support = result["support_reactions"]
        restraint = next(row for row in support["values"] if face(axial, 0.) in row["boundaries"])
        force_key = "force_N_per_m" if planar else "force_N"
        assert restraint[force_key][axial] == pytest.approx(-traction*area, rel=1e-7)
        print(kinematics, cauchy.tolist(), restraint[force_key][axial], flush=True)
