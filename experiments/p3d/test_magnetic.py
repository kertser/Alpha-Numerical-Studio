"""Planar MagnetoDynamics2D with the legacy free-space wire and stranded coil."""
import math

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.fields import interpolate, solution_archive
from studio.engineering.service import Service
from web.scene import Scene, render_data


def solve(a):
    view = a.science()
    assert not view["diagnostics"], view["diagnostics"]
    mesh = run_job(a, "generate-mesh", component=view["component"])
    return run_job(a, "compute", study=view["study"], mesh=mesh["run"])


def modified_bessel(order, z):
    return sum((z/2)**(2*m+order)/(math.factorial(m)*math.factorial(m+order)) for m in range(15))


def test_wire(tmp_path):
    project = tmp_path/"wire"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("mf")
        air = a.insert("circle", r="50[mm]")
        wire = a.insert("circle", r="5[mm]")
        a.insert("union", input=[air, wire])
        a.prepare()
        a.interface("stationary")
        inner, outer = sorted(a.shape["entities"]["domain"], key=lambda d: d["measure"])
        a.assign("material", [inner["number"]], library="Copper")
        a.assign("material", [outer["number"]], library="Air")
        a.assign("mf.ecd", [inner["number"]], Jz="1e6[A/m^2]")
        a.size("1.25[mm]")
        job = solve(a)
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        assert source["field_hash"].encode() in render_data(service, Scene(**addr, op="scene", revision=job["revision"]))
        with solution_archive(service.artifact(addr), source) as sol:
            r = np.array([2.5,10,20,30])*1e-3
            b = sol.point_eval("mf.normB", 0, np.column_stack([r, np.zeros(len(r))]))
            mu, J, radius = 4e-7*math.pi, 1e6, .005
            exact = mu*J/2*np.where(r <= radius, r, radius**2/r)
            # W per unit length = integral B²/(2 mu) over the whole disc.
            energy = mu*math.pi*J**2*radius**4/4*(.25+math.log(10))
            print(b, exact, result["energy_J_per_m"], energy, flush=True)
            np.testing.assert_allclose(b, exact, rtol=.01)
            assert result["energy_J_per_m"] == pytest.approx(energy, rel=.01)


def test_coil(tmp_path):
    with Service.blank(tmp_path/"coil") as service:
        a = Author(service)
        a.interface("mf")
        a.insert("rectangle", w=".1[m]", h=".05[m]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Copper")
        with pytest.raises(Error, match="invalid-turn-count"):
            a.assign("mf.coil", [1], I="5[A]", N=".5", cross_section="1[cm^2]")
        a.assign("mf.coil", [1], I="5[A]", N="100", cross_section="1[cm^2]")
        a.size("5[mm]")
        job = solve(a)
        result = job["result"]
        stats = result["statistics"]
        print(stats, result["energy_J_per_m"], flush=True)
        assert stats["current_density"]["current_density"]["maximum"] == pytest.approx(5e6, rel=.001)
        assert stats["flux_density"]["flux_density"]["maximum"] > 0
        assert result["energy_J_per_m"] > 0


@pytest.mark.parametrize("conducting", [True, False])
def test_skin_depth(tmp_path, conducting):
    """Same slab, sampling window and tolerances as the legacy mapped-mesh test."""
    sigma = 5.998e7
    project = tmp_path/"slab"
    frequencies = [50, 500] if conducting else [50]
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("mf")
        a.insert("rectangle", w="100[mm]", h="100[mm]")
        a.prepare()
        a.interface("freq")
        a.edit("configure-frequency", study=a.science()["study"],
               frequencies=[f"{f}[Hz]" for f in frequencies])
        left = min(a.shape["entities"]["boundary"], key=lambda item:item["bounds"][3])
        a.assign("material", [1], library="Copper", **({} if conducting else {"sigma":"0[S/m]"}))
        a.assign("mf.pot", [left["number"]], A0="1[Wb/m]")
        a.size("2[mm]")
        job = solve(a)
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert "energy_J_per_m" not in result
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        depths = []
        with solution_archive(service.artifact(addr), source) as sol:
            for i, f in enumerate(frequencies):
                image = render_data(service, Scene(**addr, op="scene", revision=job["revision"], frame=i))
                assert result["series"][i]["source"]["field_hash"].encode() in image
                delta = math.sqrt(1/(math.pi*f*4e-7*math.pi*sigma))
                x = np.linspace(.001, min(.095, 5*delta), 16)
                pts = np.column_stack([x, np.full_like(x, .05)])
                az = np.hypot(sol.point_eval("az_re", i, pts), sol.point_eval("az_im", i, pts))
                mask = x > .002
                slope = np.polyfit(x[mask], np.log(np.maximum(az[mask], 1e-15)), 1)[0]
                depth = -1/slope if slope < 0 else math.inf
                print(f, depth, delta, flush=True)
                if not conducting:
                    assert depth > 2*delta
                    continue
                depths.append(depth)
                k = (1+1j)/delta
                exact = abs(np.sinh(k*(.1-x[mask]))/np.sinh(k*.1))
                np.testing.assert_allclose(az[mask]/az[mask][0], exact/exact[0], rtol=.15)
                assert depth == pytest.approx(delta, rel=.2)
                if f == 50:
                    raw = sol.arrays(i)
                    a2 = raw["az re"]**2 + raw["az im"]**2
                    sel = a2 > .05*a2.max()
                    assert sel.sum() > 20
                    ratio = sol.evaluate("mf.Q_loss", i)[sel]/(.5*sigma*(2*np.pi*f)**2*a2[sel])
                    print("loss ratio", np.median(ratio), flush=True)
                    assert abs(np.median(ratio)-1) < .02
                    assert np.mean(abs(ratio-1) < .05) > .9
        if conducting:
            assert depths[1] < depths[0]


def test_perfect_magnetic_conductor(tmp_path):
    # Az varies linearly between the vertical sides. Natural horizontal
    # edges enforce zero tangential H, giving a uniform transverse field.
    with Service.blank(tmp_path/"strip") as service:
        a = Author(service)
        a.interface("mf")
        a.insert("rectangle", w="100[mm]", h="50[mm]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], library="Air")
        sides = sorted(a.shape["entities"]["boundary"], key=lambda v:v["bounds"][0]+v["bounds"][3])
        left, bottom, top, right = [s["number"] for s in sides]
        a.assign("mf.pmc", [bottom, top])
        a.assign("mf.pot", [left], A0="0.001[Wb/m]")
        a.size("5[mm]")
        result = solve(a)["result"]
        flux = result["statistics"]["flux_density"]["flux_density"]
        for key in ("minimum", "maximum"):
            assert flux[key] == pytest.approx(.01, rel=1e-4)
        assert result["energy_J_per_m"] == pytest.approx(.01**2*.005/(8e-7*math.pi), rel=1e-4)


def test_axisymmetric_coil(tmp_path):
    """Rebuild core.examples.coil_axi and retain the legacy 3% work tolerance."""
    project = tmp_path/"iron"
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("mf")
        air = a.insert("rectangle", w="100[mm]", h="200[mm]", y="-100[mm]")
        core = a.insert("rectangle", w="10[mm]", h="60[mm]", y="-30[mm]")
        coil = a.insert("rectangle", w="10[mm]", h="40[mm]", x="15[mm]", y="-20[mm]")
        a.insert("union", input=[air, core, coil])
        a.prepare()
        a.interface("stationary")
        winding, iron, outside = sorted(a.shape["entities"]["domain"], key=lambda d: d["measure"])
        target = [winding["number"]]
        for d, material in ((outside, "Air"), (iron, "Iron (soft magnetic)"), (winding, "Copper")):
            a.assign("material", [d["number"]], library=material)
        a.assign("mf.ecd", target, Jz="2[A/mm^2]")
        a.size("2[mm]")
        job = solve(a)
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        assert "energy_J_per_m" not in result
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            assert sol.sides(0) and result["energy_J"] == sol.scalar("mf.W_mag", 0)
            work = 1e6*sol._integrate_values(sol.evaluate("Az", 0), "domain", target, revolved=True)
            side = sol.integrate("mf_wm", 0, level="domain", revolved=True)
            print("work, B.H, Elmer", work, side, result["energy_J"])
            assert work == pytest.approx(result["energy_J"], rel=.03)
            assert side == pytest.approx(result["energy_J"], rel=.03)


def test_axisymmetric_eddy_loss(tmp_path):
    # Diffusion in an axially uniform cylinder with a prescribed real A_phi
    # on its outer wall. The regular complex potential is proportional to I_1.
    project = tmp_path/"revolved-eddy-current"
    radius, height, amplitude, conductivity = .01, .02, .0001, 1e6
    frequencies = [1000, 4000]
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("mf")
        a.insert("rectangle", w="10[mm]", h="20[mm]")
        a.prepare()
        a.interface("freq")
        a.edit("configure-frequency", study=a.science()["study"],
               frequencies=[f"{f}[Hz]" for f in frequencies])
        sides = a.shape["entities"]["boundary"]
        outer, = [edge["number"] for edge in sides if edge["bounds"][0] > .009]
        axis, = [edge["number"] for edge in sides if edge["bounds"][3] < 1e-10]
        ends = [edge["number"] for edge in sides if edge["number"] not in (outer, axis)]
        a.assign("material", [1], library="Copper", sigma="1e6[S/m]")
        with pytest.raises(Error, match="magnetic-axis-regularity"):
            a.assign("mf.pot", ends, A0="0.0001[Wb/m]")
        with pytest.raises(Error, match="magnetic-axis-regularity"):
            a.assign("mf.pmc", [axis])
        a.assign("mf.pot", [outer], A0="0.0001[Wb/m]")
        a.assign("mf.pmc", ends)
        a.size("0.6[mm]")
        job = solve(a)
        result = a.call("run", run=job["run"])["result"]
        source = result["source"]
        addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        with solution_archive(service.artifact(addr), source) as sol:
            r = np.linspace(.001, .009, 9)
            points = np.column_stack((r, np.full(len(r), height/2), np.zeros(len(r))))
            reference_powers = []
            for index, f in enumerate(frequencies):
                omega = 2*np.pi*f
                k = np.sqrt(1j*omega*4e-7*np.pi*conductivity)

                coefficient = amplitude/modified_bessel(1, k*radius)
                exact = coefficient*modified_bessel(1, k*r)
                axial_flux = coefficient*k*modified_bessel(0, k*r)
                azimuthal_current = -1j*omega*conductivity*exact

                actual = sol.point_eval("az_re", index, points[:, :2]) + 1j*sol.point_eval("az_im", index, points[:, :2])
                np.testing.assert_allclose(actual, exact, rtol=.004)
                loss = sol.point_eval("mf.Q_loss", index, points[:, :2])
                np.testing.assert_allclose(loss, .5*conductivity*omega**2*abs(exact)**2, rtol=.015)
                frame = result["series"][index]
                records = {field["name"]: field for field in frame["fields"]}
                for name, stem, axis_index, expected in (
                    ("flux_density_phasor", "magnetic flux density", 1, axial_flux),
                    ("magnetic_field_phasor", "magnetic field strength", 1, axial_flux/(4e-7*np.pi)),
                    ("current_density_phasor", "current density", 2, azimuthal_current),
                ):
                    raw = sol.arrays(index)
                    record = records[name]
                    assert "Z azimuthal" in record["layout"]
                    for suffix, part in (("re", expected.real), ("im", expected.imag)):
                        samples, valid = interpolate(sol, record, raw[stem+" "+suffix][:, axis_index], points)
                        assert valid.all()
                        np.testing.assert_allclose(samples, part, atol=.006*max(abs(expected)), rtol=.005)
                x, weights = np.polynomial.legendre.leggauss(20)
                radial = (1+x)*radius/2
                exact_power = np.dot(weights, .5*conductivity*omega**2*abs(coefficient*modified_bessel(1, k*radial))**2
                                     * 2*np.pi*radial*height)*radius/2
                reference_powers.append(exact_power)
        loss = records["eddy_loss"]
        address = dict(run=job["run"], artifact=source["artifact"], revision=job["revision"],
                       mesh=loss["mesh"], checksum=loss["hash"], field="eddy_loss",
                       name="eddy_loss", derived=False, frame=1)
        series = a.call("evaluate-analysis", spec=dict(kind="integral", level="domain", entities=[1],
                        revolved=True, source=address, history_axis="frequency", reduction="integral"))
        assert series["integration"]["unit"] == "W"
        assert [sample["coordinate"] for sample in series["samples"]] == frequencies
        np.testing.assert_allclose([sample["value"] for sample in series["samples"]], reference_powers, rtol=1e-5)


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_induction_heat_balance(tmp_path, dimension):
    revolved = dimension == "2Daxi"
    project = tmp_path/("revolved-induction-heat" if revolved else "planar-induction-heat")
    with Service.blank(project) as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        # Author thermal physics first to exercise solver dependency ordering.
        if revolved:
            a.interface("ht")
            a.interface("mf")
            a.interface("freq")
        else:
            a.interface("mf")
            a.interface("freq")
            a.interface("ht")
        a.interface("mp.ih")
        a.insert("rectangle", w="10[mm]", h="20[mm]")
        a.prepare()
        a.edit("configure-frequency", study=a.science()["study"], frequencies=["1[kHz]", "4[kHz]"])
        edges = a.shape["entities"]["boundary"]
        outer, = [edge["number"] for edge in edges if edge["bounds"][0] > .009]
        ends = [edge["number"] for edge in edges if edge["bounds"][0] < 1e-10 < edge["bounds"][3]]
        a.assign("material", [1], library="Copper", sigma="1e6[S/m]", k="10[W/(m*K)]")
        a.assign("mf.pot", [outer], A0="0.0001[Wb/m]")
        a.assign("mf.pmc", ends)
        a.assign("ht.temperature", [outer], T0="300[K]")
        a.size("0.6[mm]")
        job = solve(a)
        check_induction_archive(service, job, dimension, outer)


def check_induction_archive(service, job, dimension, outer):
    revolved = dimension == "2Daxi"
    result = job["result"]
    assert result["convergence"] == "converged"
    source = result["source"]
    addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
    second = result["series"][1]
    temperature = next(field for field in second["fields"] if field["name"] == "temperature")
    scene = Scene(**addr, op="scene", revision=job["revision"], frame=1,
                  evaluation=dict(field="temperature", name="temperature", derived=False, checksum=temperature["hash"]))
    assert temperature["hash"].encode() in render_data(service, scene)
    radius, height, sigma, conductivity = .01, .02, 1e6, 10.
    gauss, weights = np.polynomial.legendre.leggauss(40)
    x = radius*(1+gauss)/2
    with solution_archive(service.artifact(addr), source) as sol:
        for index, f in enumerate((1000, 4000)):
            omega = 2*np.pi*f
            k = np.sqrt(1j*omega*4e-7*np.pi*sigma)
            profile = modified_bessel(1, k*x)/modified_bessel(1, k*radius) if revolved else np.sinh(k*x)/np.sinh(k*radius)
            loss = .5*sigma*omega**2*abs(.0001*profile)**2
            moment = x*np.log(radius/x) if revolved else radius-x
            exact_peak = 300 + radius/2*np.dot(weights, loss*moment)/conductivity
            exact_power = radius/2*np.dot(weights, loss*(2*np.pi*x if revolved else 1))*height
            frame = result["series"][index]
            report = frame["bulk_joule_heat"]
            field = next(record for record in frame["fields"] if record["name"] == "eddy_loss")
            peak = sol.evaluate("T", index).max()
            print(dimension, f, peak, exact_peak, report["generated"], exact_power, report["residual"], flush=True)
            assert peak == pytest.approx(exact_peak, abs=4e-5)
            assert report["generated"] == pytest.approx(exact_power, rel=1e-5)
            assert abs(report["residual"]) < 1e-8
            assert report["unit"] == ("W" if revolved else "W/m")
            assert report["checksum"] == field["hash"] and report["reaction_boundaries"] == [outer]


def axisymmetric_feedback_reference(frequency):
    """Independent conservative radial differences for A_phi/r and temperature."""
    radius, height = .01, .02
    r = np.linspace(0, radius, 1601)
    delta = r[1]
    faces = (r[:-1] + r[1:])/2

    def solve(power, coefficient, forcing, boundary):
        right = faces**power/delta
        left = np.r_[0, right[:-1]]
        volume = np.diff(np.r_[0, faces**(power+1)])/(power+1)
        diagonal = left + right + coefficient*volume
        rhs = np.array(forcing*volume, dtype=diagonal.dtype)
        for i in range(1, len(rhs)):
            multiplier = -left[i]/diagonal[i-1]
            diagonal[i] += multiplier*right[i-1]
            rhs[i] -= multiplier*rhs[i-1]
        values = np.r_[rhs, boundary]
        for i in range(len(rhs)-1, -1, -1):
            values[i] = (values[i] + right[i]*values[i+1])/diagonal[i]
        return values

    omega = 2*np.pi*frequency
    temperature = np.full_like(r, 300.)
    for _ in range(16):
        sigma = 1e6 - 30_000*(temperature-300)
        vector_potential = r*solve(3, 1j*omega*4e-7*np.pi*sigma[:-1], 0., .0001/radius)
        loss = .5*sigma*omega**2*abs(vector_potential)**2
        updated = solve(1, 0., loss[:-1]/10, 300)
        if np.max(abs(updated-temperature)) < 1e-10:
            return r, vector_potential, updated, np.trapezoid(loss*r, r)*2*np.pi*height
        temperature = updated
    raise AssertionError("radial reference did not converge")


def test_temperature_dependent_induction(tmp_path):
    with Service.blank(tmp_path/"induction-feedback") as service:
        a = Author(service)
        a.edit("component", dimension="2Daxi")
        a.interface("mf")
        a.interface("ht")
        a.interface("mp.ih")
        a.insert("rectangle", w="10[mm]", h="20[mm]")
        a.prepare()
        a.interface("freq")
        study = a.science()["study"]
        a.edit("define", kind="func.interp", name="sigmaFeedback", argument="temperature", argument_unit="K",
               output_unit="S/m", table=[dict(x="270[K]", y="1900000[S/m]"), dict(x="330[K]", y="100000[S/m]")])
        a.assign("material", [1], library="Copper", k="10[W/(m*K)]", sigma="sigmaFeedback(T)")
        a.assign("ht.init", T0="300[K]")
        edges = a.shape["entities"]["boundary"]
        outer, = [edge["number"] for edge in edges if edge["bounds"][0] > .009]
        ends = [edge["number"] for edge in edges if edge["bounds"][0] < 1e-10 < edge["bounds"][3]]
        a.assign("mf.pot", [outer], A0="0.0001[Wb/m]")
        a.assign("mf.pmc", ends)
        a.assign("ht.temperature", [outer], T0="300[K]")
        a.size(".6[mm]")
        a.edit("configure-frequency", study=study, frequencies=["1[kHz]", "4[kHz]"])
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        references = {f: axisymmetric_feedback_reference(f) for f in (1000, 4000)}
        for frequencies in ((1000, 4000), (4000,)):
            if len(frequencies) == 1:
                a.edit("configure-frequency", study=study, frequencies=["4[kHz]"])
            job = run_job(a, "compute", study=study, mesh=mesh["run"])
            result = job["result"]
            assert result["convergence"] == "converged" and result["criteria"]["iteration_kind"] == "SS"
            assert [frame["source"]["quantity"]["frequency_Hz"] for frame in result["series"]] == list(frequencies)
            source = result["source"]
            addr = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(addr), source) as sol:
                points = np.column_stack((np.linspace(.001, .009, 9), np.full(9, .01)))
                for index, frequency in enumerate(frequencies):
                    r, amplitude, temperature, power = references[frequency]
                    real = sol.point_eval("az_re", index, points)
                    imag = sol.point_eval("az_im", index, points)
                    np.testing.assert_allclose(real + 1j*imag, np.interp(points[:, 0], r, amplitude), rtol=1e-4)
                    np.testing.assert_allclose(sol.point_eval("T", index, points),
                                               np.interp(points[:, 0], r, temperature), atol=3e-5, rtol=0)
                    report = result["series"][index]["bulk_joule_heat"]
                    print(frequency, report["generated"], power, sol.evaluate("T", index).max(), temperature.max(), flush=True)
                    assert report["feedback"] is True
                    assert report["generated"] == pytest.approx(power, rel=2e-5)
                    assert result["thermal_laws"][0]["valid_interval_K"] == [270., 330.]
