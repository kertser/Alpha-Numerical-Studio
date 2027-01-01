import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


def test_stationary_wall_uses_conductivity_interpolated_at_temperature(tmp_path):
    with Service.blank(tmp_path/"wall") as service:
        a = Author(service)
        a.heat()
        material, = [row for row in a.science()["rows"] if row["kind"] == "material"]
        # k(T) = 1 + 0.1(T - 290) in the qualified interval.
        a.edit("define", kind="func.interp", name="wallK", argument="temperature", argument_unit="K",
               output_unit="W/(m*K)", table=[dict(x="285[K]", y="0.5[W/(m*K)]"),
                                                dict(x="315[K]", y="3.5[W/(m*K)]")])
        with pytest.raises(Error, match="conductivity-temperature-table"):
            a.assign("material", [1], node=material["node"], k="abs(T)", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        a.assign("material", [1], node=material["node"], k="wallK(T)",
                 rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        assert result["values"]["volume_mean"] == pytest.approx(301 + 2/3, abs=.03)
        law, = result["conductivity"]
        assert law["interval_K"] == pytest.approx([290, 310], abs=.01)
        assert law["valid_interval_K"] == [285., 315.]
        source = result["source"]
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"]))
        with solution_archive(blob, source) as sol:
            x = sol.topo.nodes[:, 0]*sol.topo.scale
            exact = 280 + 10*np.sqrt(9 - 8*x/.1)
            np.testing.assert_allclose(sol.evaluate("T", 0), exact, atol=.045, rtol=0)
        balance = result["conductive_heat_balance"]
        assert balance["domains"][0]["conductivity_law"] == "temperature_table"
        clamps = {face: row["fields"]["T0"] for row in view["rows"] if row["kind"] == "ht.temperature"
                  for face in row["selection"]["entities"]}
        # Integrating k(T) from 290 to 310 K gives 40 W/m at both ends.
        for side in balance["boundaries"]:
            direction = {"290[K]": 1, "310[K]": -1}.get(clamps.get(side["boundary"]), 0)
            assert side["outward_W"]/side["area_m2"] == pytest.approx(direction*400, abs=7)
        hot, = [row for row in view["rows"] if row["kind"] == "ht.temperature" and row["fields"]["T0"] == "310[K]"]
        a.assign("ht.temperature", hot["selection"]["entities"], node=hot["node"], T0="320[K]")
        issues = a.science()["issue_refs"].values()
        assert any(item["code"] == "conductivity-outside-table" and item["node"] == hot["node"]
                   and item["field"] == "T0" for item in issues)


def test_transient_heat_capacity_uses_the_temperature_table(tmp_path):
    with Service.blank(tmp_path/"heating") as service:
        a = Author(service)
        a.interface("ht")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("time")
        a.size("5[mm]")
        a.edit("define", kind="func.interp", name="wallCp", argument="temperature", argument_unit="K",
               output_unit="J/(kg*K)", table=[dict(x="295[K]", y="500[J/(kg*K)]"),
                                                dict(x="320[K]", y="3000[J/(kg*K)]")])
        a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="wallCp(T)")
        a.assign("ht.init", T0="300[K]")
        a.assign("ht.source", [1], Q0="3e6[W/m^3]")
        a.edit("configure-time", study=a.science()["study"], interval="0.5[s]", outputs=10, substeps=5, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        frames = result["series"]
        for frame in frames:
            t = frame["source"]["quantity"]["time_s"]
            # Integral of (1000 + 100(T − 300)) dT from the initial temperature.
            expected = 290 + np.sqrt(100 + 60*t)
            limits = frame["statistics"]["temperature"]["temperature"]
            assert limits["minimum"] == pytest.approx(expected, abs=.04)
            assert limits["maximum"] == pytest.approx(expected, abs=.04)
        law, = result["thermal_laws"]
        assert law["property"] == "Cp" and law["valid_interval_K"] == [295., 320.]
        assert law["interval_K"][1] == pytest.approx(310, abs=.04)
        a.assign("ht.init", T0="321[K]")
        assert any(issue["code"] == "heat-capacity-outside-table" and issue["field"] == "T0"
                   for issue in a.science()["issue_refs"].values())


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_conductivity_feedback(tmp_path, dimension):
    with Service.blank(tmp_path/"resistor") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        for kind in (("ec", "ht") if dimension == "2Daxi" else ("ht", "ec")):
            a.interface(kind)
        end = 6 if dimension == "3D" else 4
        if dimension == "3D":
            a.insert("block", x="10[mm]", w="10[mm]", h="10[mm]", d="10[mm]")
        else:
            a.insert("rectangle", x="10[mm]", w="10[mm]", h="10[mm]")
        a.prepare()
        a.interface("mp.jh")
        a.interface("stationary")
        a.size("1.5[mm]" if dimension == "3D" else "0.5[mm]")
        a.edit("define", kind="func.interp", name="metalSigma", argument="temperature", argument_unit="K",
               output_unit="S/m", table=[dict(x="280[K]", y="112[S/m]"), dict(x="330[K]", y="32[S/m]")])
        a.assign("material", [1], k="1[W/(m*K)]", Cp="1000[J/(kg*K)]", rho="1000[kg/m^3]", sigma="metalSigma(T)")
        a.assign("ec.ground", [1])
        a.assign("ec.pot", [end], V0="1[V]")
        a.assign("ht.temperature", [1, end], T0="300[K]")
        a.assign("ht.init", T0="300[K]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        job = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
        result = job["result"]
        assert result["convergence"] == "converged"
        law, = result["thermal_laws"]
        assert law["property"] == "sigma" and law["valid_interval_K"] == [280., 330.]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            # With equal end temperatures and insulated sides, integral(k/sigma dT)
            # from the ends equals V(1-V)/2. Here sigma = 80(1−0.02(T−300)).
            v = sol.arrays(0)["potential"]
            rise = -np.expm1(-.8*v*(1-v))/.02
            err = np.max(abs(sol.evaluate("T", 0)-300-rise))
            assert err < .03
            from studio.engineering import electric
            recovered = electric.recover(sol)
            j = recovered["conduction_current"]
            # The current is constant in the slab and varies as 1/r in the annulus.
            # Integrate σ(T(V)) dV over the 1 V potential drop.
            u = np.linspace(0, 1, 10001)
            integral = 80*np.mean(np.exp(-.8*u*(1-u)))
            expected = integral/.01
            if dimension == "2Daxi":
                expected = integral/(sol.topo.nodes[:, 0]*sol.scale*np.log(2))
            np.testing.assert_allclose(-j[:, 0], expected, rtol=.01)
            sigma = 80*(1-.02*(sol.evaluate("T", 0)-300))
            np.testing.assert_allclose(recovered["ohmic_loss"], (j*j).sum(axis=1)/sigma)
            sol.electric_coefficient[0][1] = 301
            assert set(electric.recover(sol)) == {"electric_field"}


def test_electrical_table_requires_two_way_heat(tmp_path):
    with Service.blank(tmp_path/"resistor") as service:
        a = Author(service)
        a.edit("component", dimension="2D")
        a.interface("ec")
        a.insert("rectangle", w="10[mm]", h="10[mm]")
        a.prepare()
        with pytest.raises(Error, match="electrical-conductivity-needs-heat"):
            a.assign("material", [1], sigma="metalSigma(T)")
