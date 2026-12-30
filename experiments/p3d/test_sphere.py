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
