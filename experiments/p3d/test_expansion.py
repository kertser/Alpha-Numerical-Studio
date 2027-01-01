"""Hydrostatic thermal stress with all outer surfaces restrained."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


@pytest.mark.parametrize("imported", [False, True], ids=["block", "STEP"])
def test_expansion(tmp_path, imported):
    project = tmp_path/"heated"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("ht")
        a.interface("solid")
        if imported:
            from experiments.p3b1.test_cad import upload
            from studio.core import geometry

            step = tmp_path/"restrained-block.step"
            with geometry.session("restrained block") as gmsh:
                gmsh.model.occ.addBox(0, 0, 0, 20, 20, 20)
                gmsh.model.occ.synchronize()
                gmsh.write(str(step))
            a.insert("import", file=upload(a, step.read_bytes()))
        else:
            a.insert("block", w="20[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        with pytest.raises(Error, match="stationary-required"):
            a.interface("time")
        a.interface("stationary")
        # A rigid 1 µm offset retains zero strain and gives the relative solver
        # convergence test a nonzero displacement norm.
        a.edit("assign", build=a.shape["build"], kind="solid.disp", variant="xyz",
               numbers=list(range(1, 7)), fields=dict(ux="1e-6[m]", uy="0", uz="0"))
        a.assign("ht.temperature", [1], T0="313.15[K]")
        material = dict(E="200[GPa]", nu="0.25", rho="7850", k="50", Cp="480")
        node = a.assign("material", [1], **material)
        problems = str(a.science()["diagnostics"])
        assert "alpha" in problems and "Thermal Expansion" in problems
        a.assign("material", [1], node=node, alpha="1e-5[1/K]", **material)
        a.interface("mp.te")
        with pytest.raises(Error, match="dimension"):
            a.assign("mp.te", Tref="1[Pa]")
        a.assign("mp.te", Tref="303.15[K]")
        a.size("16[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        if imported:
            assert mesh["intent"]["isolated_import"]
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged", result["criteria"]
        stats = result["statistics"]
        expected = -200e9*1e-5*10/(1-2*.25)
        print(stats["stress"])
        for end in ("minimum", "maximum"):
            assert stats["displacement"]["x"][end] == pytest.approx(1e-6, rel=1e-6)
            for axis in ("xx", "yy", "zz"):
                assert stats["stress"][axis][end] == pytest.approx(expected, rel=1e-6)
            for shear in ("xy", "yz", "xz"):
                assert stats["stress"][shear][end] == pytest.approx(0, abs=.1)


@pytest.mark.parametrize("case", ["plane-stress", "plane-strain", "2Daxi", "restrained"])
def test_uniform_heating(tmp_path, case):
    dimension = "2Daxi" if case == "2Daxi" else "2D"
    project = tmp_path/"expansion"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("solid")
        assert any(p["kind"] == "ht" and p["admitted"] for p in a.science()["physics"])
        a.interface("ht")
        if case == "plane-stress":
            a.edit("configure-solid", kinematics=case)
        a.interface("mp.te")
        a.interface("stationary")
        a.insert("rectangle", w="10[mm]", h="20[mm]")
        a.prepare()
        a.assign("mp.te", Tref="300[K]")
        a.assign("material", [1], E="200[GPa]", nu=".25", rho="7850", k="50", Cp="480", alpha="1e-5[1/K]")
        a.assign("ht.temperature", [3], T0="310[K]")
        restrained = case == "restrained"
        if restrained:
            a.edit("assign", kind="solid.disp", variant="xy", numbers=[1,2,3,4], build=a.shape["build"],
                   fields=dict(ux="1e-6[m]", uy="0"))
        for edge, axis in enumerate("" if restrained else "xy", 1):
            a.edit("assign", kind="solid.disp", variant=axis, numbers=[edge], build=a.shape["build"],
                   fields={"u"+axis: "0"})
        a.size("2[mm]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert result["convergence"] == "converged", result["criteria"]
        stats = result["statistics"]
        for name, stress in stats["stress"].items():
            expected = -20e6 if case == "plane-strain" and name == "zz" else 0
            if restrained and name != "xy":
                expected = -40e6
            for key in ("minimum", "maximum"):
                assert stress[key] == pytest.approx(expected, abs=.1)
        field = next(f for f in result["fields"] if f["name"] == "stress")
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="stress", checksum=field["hash"])
        editor = Author(service)
        mises = editor.call("nodal-statistics", **query)["statistics"]["von Mises stress"]
        profile = editor.call("evaluate-analysis", spec=dict(kind="profile",
                    source=dict(**query, name="von Mises stress", derived=True),
                    start_m=[0.,0.,0.], end_m=[.01,.02,0.], count=33))["primary"]
        target = 20e6 if case == "plane-strain" else 0.
        assert mises["maximum"]["value"] == pytest.approx(target, abs=.1)
        assert all(s["value"] == pytest.approx(target, abs=.1) for s in profile["samples"])
        if restrained:
            assert stats["displacement"]["x"]["maximum"] == pytest.approx(1e-6)
            return
        factor = 1.25 if case == "plane-strain" else 1.
        for i, axis in enumerate("xy", 1):
            assert stats["displacement"][axis]["maximum"] == pytest.approx(i*1e-6*factor, rel=1e-6)
