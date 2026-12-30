"""3D monopole, evaluated at the four original exterior-field points."""
import numpy as np

from experiments.p3b2.test_science import Author, run_job
from studio.core.examples import AIR_C, AIR_RHO
from studio.engineering.service import Service


def setup(a):
    a.interface("acpr")
    outer = a.insert("sphere", r=".5[m]")
    inner = a.insert("sphere", r=".1[m]")
    a.insert("difference", input=[outer], tools=[inner])
    a.prepare()
    faces = a.shape["entities"]["boundary"]
    small = [b["number"] for b in faces if b["bounds"][3]-b["bounds"][0] < .3]
    large = [b["number"] for b in faces if b["number"] not in small]
    assert small and large
    a.interface("freq")
    a.assign("material", [1], rho=str(AIR_RHO), c=str(AIR_C))
    return small, large


def test_monopole(tmp_path):
    project = tmp_path/"sphere"
    points = np.array([[2.,0,0],[0,0,2.],[0,1.5,-1.],[-1.2,-1.2,1.2]])
    with Service.blank(project) as service:
        a = Author(service)
        small, large = setup(a)
        a.assign("acpr.nacc", small, an="1[m/s^2]")
        a.assign("acpr.swr", large, x0="0", y0="0", z0="0")
        invalid = a.assign("acpr.efc", small, px="2", py="0", pz="0")
        assert "full Spherical" in str(a.science()["diagnostics"])
        a.assign("acpr.efc", large, node=invalid, px="0", py="0", pz="0")
        assert "outside" in str(a.science()["diagnostics"])
        a.edit("remove-input", node=invalid)
        for x,y,z in points:
            a.assign("acpr.efc", large, px=str(x), py=str(y), pz=str(z))
        a.edit("configure-frequency", study=a.science()["study"], frequencies=["500[Hz]", "550[Hz]", "600[Hz]"])
        a.size("0.12[m]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        result = Author(service).call("run", run=job["run"])["result"]
        records = result["series"][0]["exterior"]
        assert np.allclose([r["point_m"] for r in records],points)
        w = 2*np.pi*500
        k = w/AIR_C
        r = np.linalg.norm(points,axis=1)
        exact = AIR_RHO*AIR_C/(1j*w)*(1j*k*.1/(1+1j*k*.1))*(.1/r)*np.exp(-1j*k*(r-.1))
        pressure = np.array([complex(*row["pressure_Pa"]) for row in records])
        error = np.max(np.abs(pressure-exact))/np.max(np.abs(exact))
        print(pressure, exact, error)
        assert error < .02
        check_exterior_pattern(Author(service), job)


def check_exterior_pattern(a, job):
    import pytest
    from studio.engineering.contracts import Error

    frame = job["result"]["series"][0]
    field = next(f for f in frame["fields"] if f["name"] == "acoustic_phasor")
    source = dict(run=job["run"], revision=job["revision"], artifact=frame["source"]["artifact"],
                  frame=0, field=field["name"], checksum=field["hash"], mesh=field["mesh"],
                  derived=True, name="Magnitude")
    receiver = frame["exterior"][0]
    spec = dict(kind="profile", source=source, exterior_tag=receiver["tag"], start_m=[0, 0, 0], count=73)
    w = 2 * np.pi * 500
    ka = w * .1 / AIR_C
    for plane, radius in (("xy", 2.), ("yz", 4.)):
        arc = dict(radius_m=radius, plane=plane, start_deg=0, stop_deg=360, plot="polar")
        profile = a.call("evaluate-analysis", spec=dict(spec, arc=arc))["primary"]
        samples = profile["samples"]
        magnitude = np.array([s["value"] for s in samples])
        exact = AIR_RHO * AIR_C / w * ka / np.hypot(1, ka) * .1 / radius
        np.testing.assert_allclose(magnitude, exact, rtol=.02)
        assert samples[0]["xyz_m"] == samples[-1]["xyz_m"]
        assert profile["source"]["quantity"]["field"] == "exterior_pressure_amplitude"
        if plane == "xy":
            assert magnitude[0] == pytest.approx(abs(complex(*receiver["pressure_Pa"])))
    for normalization in ("peak", "axis", "pressure"):
        query = dict(spec, arc=arc, directivity=dict(normalization=normalization, axis_deg=37))
        report = a.call("evaluate-analysis", spec=query)
        assert report["angles_deg"] == list(range(0,361,5))
        assert [s["frequency_Hz"] for s in report["spectra"]] == [500,550,600]
        for spectrum in report["spectra"]:
            w = 2 * np.pi * spectrum["frequency_Hz"]
            ka = w * .1 / AIR_C
            exact = AIR_RHO * AIR_C / w * ka / np.hypot(1, ka) * .1 / arc["radius_m"]
            p = np.asarray(spectrum["pressure_Pa"])
            print(normalization, w/(2*np.pi), np.max(np.abs(p/exact-1)))
            np.testing.assert_allclose(p, exact, rtol=.02)
            if normalization == "pressure":
                assert spectrum["reference_Pa"] is None and not any(spectrum["relative_dB"])
                continue
            ref = spectrum["reference_Pa"]
            if normalization == "peak":
                assert ref == p.max()
            np.testing.assert_allclose(spectrum["relative_dB"], 20*np.log10(p/ref), atol=1e-12)
            assert max(map(abs, spectrum["relative_dB"])) < .05
    with pytest.raises(Error, match="exterior-source-required"):
        a.call("evaluate-analysis", spec=dict(query, exterior_tag=None))
    with pytest.raises(Error, match="exterior-point-required"):
        a.call("evaluate-analysis", spec=dict(spec, arc=dict(arc, radius_m=.25)))
    with pytest.raises(Error, match="exterior-source-required"):
        a.call("evaluate-analysis", spec=dict(spec, exterior_tag="unknown", arc=arc))
    with pytest.raises(Error, match="analysis-field-unavailable"):
        a.call("evaluate-analysis", spec=dict(spec, source=dict(source, checksum="0"*64), arc=arc))


if __name__ == "__main__":
    from pathlib import Path
    import sys
    with Service.blank(Path(sys.argv[1])) as service:
        a = Author(service)
        small, large = setup(a)
        a.size("0.12[m]")
        print(a.base, *small, *large)


def check_plane_wave(a, job):
    from studio.core.acoustics import rigid_sphere_scattered
    from studio.engineering import fields
    frame = job["result"]["series"][0]
    source = frame["source"]
    receivers = frame["exterior"]
    assert all(r["scattered"] for r in receivers)
    k = 2*np.pi*500/AIR_C
    points = np.asarray([r["point_m"] for r in receivers])
    exact = rigid_sphere_scattered(k, .1, 2., np.arccos(-points[:, 0]/2.), p0=2)
    pressure = np.asarray([complex(*r["pressure_Pa"]) for r in receivers])
    error = np.linalg.norm(pressure-exact)/np.linalg.norm(exact)
    print("complex scattering error", error)
    assert error < .08
    blob = a.s.artifact(dict(version=1, project=source["project"], run=job["run"], artifact=source["artifact"]))
    with fields.solution_archive(blob, source) as sol:
        arrays = {}
        for record in frame["fields"]:
            name = record["name"]
            if name in (*fields.SCATTERING, "acoustic_phasor"):
                actual, arrays[name] = fields.field_record(sol, name, record["component"], with_array=True)
                assert actual == record
        x = sol.topo.nodes[:, 0]*sol.scale
        incident = 2*np.exp(1j*k*x)
        np.testing.assert_allclose(arrays["incident_phasor"], np.column_stack((incident.real, incident.imag)), atol=1e-12)
        scattered = arrays["scattered_phasor"]
        np.testing.assert_allclose(scattered+arrays["incident_phasor"], arrays["acoustic_phasor"], atol=1e-12)
        np.testing.assert_allclose(arrays["scattered_level"], 20*np.log10(np.hypot(*scattered.T)/(np.sqrt(2)*20e-6)))
    field = next(f for f in frame["fields"] if f["name"] == "scattered_phasor")
    ref = dict(run=job["run"], revision=job["revision"], artifact=source["artifact"], frame=0,
               field=field["name"], checksum=field["hash"], mesh=field["mesh"], derived=True, name="Magnitude")
    spec = dict(kind="profile", source=ref, exterior_tag=receivers[0]["tag"], start_m=[0,0,0], count=73,
                arc=dict(radius_m=2., plane="xy", start_deg=0, stop_deg=360, plot="polar"))
    profile = a.call("evaluate-analysis", spec=spec)["primary"]
    assert "Scattered pressure" in profile["method"]
    assert profile["source"]["quantity"]["field"] == "scattered_pressure_amplitude"
    amplitude = np.asarray([sample["value"] for sample in profile["samples"]])
    reference = np.abs(rigid_sphere_scattered(k, .1, 2., np.pi-np.linspace(0,2*np.pi,73), p0=2))
    angular_error = np.linalg.norm(amplitude-reference)/np.linalg.norm(reference)
    print("amplitude profile error", angular_error)
    assert angular_error < .08


def test_rigid_sphere_scattering(tmp_path):
    from studio.engineering.contracts import Error
    import pytest
    project = tmp_path/"scatter"
    with Service.blank(project) as service:
        a = Author(service)
        _, large = setup(a)
        def wave(variant, node=None, **fields):
            return a.edit("assign", kind="acpr.swr", variant=variant, node=node,
                          numbers=large, build=a.shape["build"], fields=dict(x0="0", y0="0", z0="0", **fields))
        with pytest.raises(Error, match="nonpositive"):
            wave("plane_nx", p0="0[Pa]")
        radiation = wave("plane_nx", p0="2[Pa]")
        assert not a.science()["diagnostics"]
        wave("radiating", radiation)
        assert "incident plane wave" in str(a.science()["diagnostics"])
        wave("plane_nx", radiation, p0="2[Pa]")
        for x, y, z in [(-2,0,0), (2,0,0), (0,0,2), (0,2,0)]:
            a.assign("acpr.efc", large, px=str(x), py=str(y), pz=str(z))
        a.size(".12[m]")
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        check_plane_wave(a, a.call("run", run=job["run"]))
