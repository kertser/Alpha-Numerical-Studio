"""Two spectral lines through 100 mm of absorbing medium."""
import io
import zipfile

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.core.optics import OpticalResult
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_volume_errors_preserve_spatial_covariance():
    from studio.engineering.optical import volume_errors

    # Opposite deviations in the two X slabs cancel in every full-volume batch.
    batches = np.array([[1., 1., 2., 2.], [2., 2., 1., 1.]])
    errors = volume_errors(batches, [2, 2, 1])
    assert errors["total"] == 0
    np.testing.assert_allclose(errors["slices"][0], [1., 1.])
    assert errors["slices"][1:] == [[0., 0.], [0.]]


def test_domain_absorption_preserves_covariance_and_native_balance():
    from studio.engineering.optical import domain_absorption

    samples = np.array([[[1., 1., 2.], [2., 3., 0.]],
                        [[2., 2., 0.], [1., 0., 4.]],
                        [[3., 3., 0.], [0., 1., 2.]]])
    labels = np.array([1, 7, 7])
    volumes = np.array([.1, .2, .3])
    balance = samples.sum(axis=-1)
    result = domain_absorption(samples, balance, labels, volumes)
    assert result[1]["mean_W"] == 3. and result[1]["se_W"] == 0.
    assert result[1]["band_W"] == [2., 1.]
    np.testing.assert_allclose(result[1]["band_se_W"], [1/np.sqrt(3), 1/np.sqrt(3)])
    assert result[7]["mean_W"] == 6. and result[7]["se_W"] == 0.
    assert result[7]["volume_m3"] == .5
    assert domain_absorption(samples[:1], balance[:1], labels, volumes)[7]["se_W"] is None
    with pytest.raises(Error, match="invalid-optical-archive"):
        domain_absorption(samples, balance + 1, labels, volumes)


def test_spectral_scattering_in_conforming_media(tmp_path):
    from studio.engineering.optical import archived_trace

    wavelengths = [450., 550., 650.]
    background = dict(citation="Synthetic background scattering", samples_nm=[[450, 0], [650, 2]])
    insert = dict(citation="Synthetic slab scattering", samples_nm=[[450, 0], [650, 20]])
    path = tmp_path / "scattering-spectra"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.interface("raytrace")
        blocks = [a.insert("block", x=f"{x}[mm]", w="50[mm]", d="20[mm]", h="20[mm]")
                  for x in (0, 50)]
        a.insert("union", input=blocks, interior=True)
        a.prepare()
        domain, = [d["number"] for d in a.shape["entities"]["domain"] if d["bounds"][3] > .09]
        inlet, = [f["number"] for f in a.shape["entities"]["boundary"] if f["bounds"][3] < 1e-9]
        outlet, = [f["number"] for f in a.shape["entities"]["boundary"] if f["bounds"][0] > .099]
        medium = dict(kind="optics.medium", build=a.shape["build"])
        a.edit("assign", **medium, fields=dict(n="1", g="0"), medium_scattering=background)
        body = dict(medium, variant="domain_override", numbers=[domain], fields=dict(n="1", g="0", absorption=".5[1/m]"))
        with pytest.raises(Error, match="invalid-optical-scattering"):
            a.edit("assign", **body, medium_scattering=dict(insert, samples_nm=insert["samples_nm"][::-1]))
        node = a.edit("assign", **body, medium_scattering=insert)
        a.assign("optics.surfsrc", [inlet], power="1[W]")
        a.assign("optics.detector", [outlet])
        settings = dict(study=a.science()["study"], packets=24000, batches=8, seed=53, threads=2,
                        mesh_size=5, grid=[10, 2, 2])
        lines = [dict(wavelength_nm=wl, weight=1, absorption_per_m=1) for wl in wavelengths]
        a.edit("configure-optics", **settings, lines=lines)
        assert not a.science()["diagnostics"]
        job = run_job(a, "trace-rays", study=settings["study"])
        artifact = job["result"]["artifact"]
        result = archived_trace(service.artifact(dict(version=1, project=service.project, run=job["run"],
                                                     artifact=artifact)), load_mesh=False)
        for i, expected in enumerate(np.exp(-.05*(np.array([0, 11, 22]) + 1.5))):
            direct, = [row for row in result.paths(band=i) if row["ends"] == "escaped" and
                       row["events"] == 1]
            assert direct["fraction_of_emitted"] == pytest.approx(expected, abs=.015)
        balance = result.energy_balance()
        assert abs(balance["closure_W"]) < 1e-9
        assert balance["event_limited_W"] == balance["numerically_lost_W"] == 0

        a.edit("configure-optics", **settings,
               lines=[dict(wavelength_nm=wl, weight=1, absorption_per_m=1) for wl in (420, 680)],
               interval=dict(minimum_nm=420, maximum_nm=680, width_nm=130, interpretation="density", reference="full"))
        assert any("Scattering coefficient" in diagnostic and "outside" in diagnostic
                   for diagnostic in a.science()["diagnostics"])
        a.edit("assign", **dict(body, fields=dict(n="1", g="0", absorption=".5[1/m]", scattering="0")),
               node=node, medium_scattering=None)
        assert next(row for row in a.science()["rows"] if row["node"] == node)["medium_scattering"] is None

    with Service(path) as service:
        a = Author(service)
        record = a.call("optical-media", run=job["run"], artifact=artifact)
        rows = {medium["scattering_source"]: np.array(medium["coefficients"]) for medium in record["media"]}
        np.testing.assert_allclose(rows[background["citation"]][:, 1:3], [[1, 0], [1, 1], [1, 2]])
        np.testing.assert_allclose(rows[insert["citation"]][:, 1:3], [[.5, 0], [.5, 10], [.5, 20]])


def test_personal_medium_keeps_spectral_coefficients_and_provenance(tmp_path, monkeypatch):
    from studio.engineering import personal
    from studio.engineering.optical import archived_trace

    monkeypatch.setattr(personal.Path, "home", staticmethod(lambda: tmp_path / "personal"))
    loss = dict(quantity="absorption_per_m", citation="Synthetic absorption measurement",
                samples_nm=[[450, 5], [650, 15]])
    scatter = dict(citation="Synthetic scattering measurement", samples_nm=[[450, 0], [550, 0], [650, 8]])
    card = dict(name="Calibrated insert", grade="Optical control", conditions="293.15 K", citation="Synthetic refractometry",
                properties={}, index_nm=[[450, 1], [650, 1]], medium_loss=loss, medium_scattering=scatter)
    path = tmp_path / "library-insert"
    with Service.blank(path) as service:
        a = Author(service)
        with pytest.raises(Error, match="optical-material-range"):
            a.call("save-materials", previous=0,
                   cards=[dict(card, medium_loss=dict(loss, samples_nm=[[660, 1], [670, 2]]))])
        with pytest.raises(Error, match="invalid-optical-scattering"):
            a.call("save-materials", previous=0, cards=[dict(card, medium_scattering=dict(scatter, samples_nm=[[0, 1], [650, 2]]))])
        a.call("save-materials", previous=0, cards=[card])
        snapshot, = a.call("personal-materials")["cards"]
        assert snapshot == card
        a.interface("optics")
        a.interface("raytrace")
        blocks = [a.insert("block", x=f"{x}[mm]", w="50[mm]", d="20[mm]", h="20[mm]") for x in (0, 50)]
        a.insert("union", input=blocks, interior=True)
        a.prepare()
        shape = a.shape
        domain, = [d["number"] for d in shape["entities"]["domain"] if d["bounds"][3] > .09]
        inlet, = [f["number"] for f in shape["entities"]["boundary"] if f["bounds"][3] < 1e-9]
        outlet, = [f["number"] for f in shape["entities"]["boundary"] if f["bounds"][0] > .099]
        medium = dict(kind="optics.medium", build=shape["build"], fields={"g": "0"})
        with pytest.raises(Error, match="unsupported-medium-loss"):
            a.edit("assign", **medium, index_card=snapshot)
        a.assign("optics.medium", n="1", g="0", scattering="0[1/m]")
        body = dict(medium, variant="domain_override", numbers=[domain], index_card=snapshot)
        node = a.edit("assign", **body)
        a.assign("optics.surfsrc", [inlet], power="1[W]")
        a.assign("optics.detector", [outlet])
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=24000, batches=12, seed=5, threads=2, mesh_size=5, grid=[10, 2, 2],
               lines=[dict(wavelength_nm=w, weight=1, absorption_per_m=0) for w in (550, 650)])
        a.call("save-materials", previous=1, cards=[])

    with Service(path) as service:
        a = Author(service)
        a.shape = shape
        row = next(row for row in a.science()["rows"] if row["node"] == node)
        assert row["dispersion"]["index_card"] == card
        assert row["medium_loss"] == loss and row["medium_scattering"] == scatter
        assert not a.science()["diagnostics"]
        job = run_job(a, "trace-rays", study=study)
        result = job["result"]
        artifact = result["artifact"]
        trace = archived_trace(service.artifact(dict(version=1, project=service.project, run=job["run"],
                                                       artifact=artifact)), load_mesh=False)
        for band, coefficient in enumerate((10, 23)):
            direct, = [entry for entry in trace.paths(band=band) if entry["ends"] == "escaped" and entry["events"] == 1]
            expected = np.exp(-.05 * coefficient)
            assert direct["fraction_of_emitted"] == pytest.approx(expected, abs=.012)
        assert result["optical"]["balance"]["closure_W"] == pytest.approx(0., abs=1e-9)
        bands = a.call("optical-spectrum", run=job["run"], artifact=artifact, detector=0)["band_W"]
        assert bands[0] == pytest.approx(.5*np.exp(-.5), rel=5e-9)
        constants = dict(body, fields=dict(g="0", absorption="0[1/m]", scattering="0[1/m]"))
        a.edit("assign", **constants, node=node, medium_loss=None, medium_scattering=None)
        row = next(row for row in a.science()["rows"] if row["node"] == node)
        assert row["medium_loss"] is None and row["medium_scattering"] is None
        report = a.call("optical-media", run=job["run"], artifact=artifact)
        insert, = [record for record in report["media"] if record.get("scattering_source") == scatter["citation"]]
        assert insert["loss"] == {key: loss[key] for key in ("quantity", "citation")}
        np.testing.assert_allclose(insert["coefficients"], [[1, 10, 0, 0], [1, 15, 8, 0]])


def test_independent_source_spectra(tmp_path):
    path = tmp_path / "spectral-emitters"
    lines = dict(interpretation="lines", reference="full", citation="Two-line reference emitter",
                 samples_nm=[[480., 1.], [520., 1.]])
    density = dict(interpretation="density", reference="interval", citation="Flat reference spectral density",
                   samples_nm=[[480., 1.], [620., 1.]])
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.insert("block", w="20[mm]", d="12[mm]", h="12[mm]")
        a.prepare()
        a.interface("optics")
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")

        def plane(x):
            return [face["number"] for face in a.shape["entities"]["boundary"]
                    if np.allclose([face["bounds"][0], face["bounds"][3]], x, atol=1e-9, rtol=0)]

        surface = dict(kind="optics.surfsrc", variant="normal", build=a.shape["build"],
                       numbers=plane(0.), fields=dict(power="2[W]"))
        region = dict(kind="optics.regsrc", variant="collimated", build=a.shape["build"], fields=dict(
            position_x="5[mm]", position_y="6[mm]", position_z="6[mm]", power="0.7[W]",
            direction_x="1", direction_y="0", direction_z="0",
            **{f"edge_{edge}_{axis}":"0[m]" for edge in "uvw" for axis in "xyz"}))
        with pytest.raises(Error, match="invalid-optical-spectrum"):
            a.edit("assign", **surface, source_spectrum=dict(lines, samples_nm=[[520., 0.]]))
        first = a.edit("assign", **surface, source_spectrum=lines)
        second = a.edit("assign", **region, source_spectrum=density)
        a.assign("optics.detector", plane(.02))
        study = a.science()["study"]
        base = dict(study=study, packets=1600, batches=4, seed=302, threads=2, mesh_size=5, grid=[6,4,4])
        automatic = dict(minimum_nm=500, maximum_nm=600, width_nm=50, interpretation="density", reference="full")
        a.edit("configure-optics", **base, lines=[dict(wavelength_nm=w, weight=1, absorption_per_m=0)
                                                  for w in (480, 620)], interval=automatic)
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        banded = run_job(a, "trace-rays", study=study)
        report = banded["result"]["optical"]
        np.testing.assert_allclose(report["emitted_W"], [1.35, .35], rtol=1e-12)
        surface_report, region_report = report["sources"]
        assert surface_report["source"] == first and surface_report["citation"] == lines["citation"]
        assert surface_report["retained_fraction"] == .5 and surface_report["excluded_power_W"] == 1
        assert surface_report["power_W"] == pytest.approx([1., 0.])
        assert region_report["source"] == second and region_report["citation"] == density["citation"]
        assert region_report["power_W"] == pytest.approx([.35, .35])
        assert region_report["excluded_power_W"] == pytest.approx(.28)
        spectrum = a.call("optical-spectrum", run=banded["run"], artifact=banded["result"]["artifact"], detector=0)
        assert spectrum["band_W"] == pytest.approx([1.35, .35], rel=1e-12)

        a.edit("configure-optics", **base, lines=[dict(wavelength_nm=w, weight=1, absorption_per_m=0)
                                                  for w in (520,570,650)])
        diagnostics = str(a.science()["diagnostics"])
        assert "missing from the study" in diagnostics and "Full source spectrum" in diagnostics
        a.edit("assign", **surface, node=first, source_spectrum=dict(lines, samples_nm=[[520., 1.]]))
        a.edit("assign", **region, node=second,
               source_spectrum=dict(lines, citation="570 nm reference emitter", samples_nm=[[570., 1.]]))
        assert not a.science()["diagnostics"], a.science()["diagnostics"]
        discrete = run_job(a, "trace-rays", study=study)
        assert discrete["result"]["optical"]["emitted_W"] == pytest.approx([2., .7, 0.], abs=1e-12)
        a.edit("assign", **dict(surface, fields=dict(power="2.1[W]")), node=first)
        assert next(row for row in a.science()["rows"] if row["node"] == first)["source_spectrum"] is not None
        a.edit("assign", **surface, node=first, source_spectrum=None)
        assert next(row for row in a.science()["rows"] if row["node"] == first)["source_spectrum"] is None
    with Service(path) as service:
        a = Author(service)
        assert a.call("run", run=banded["run"])["result"]["optical"]["sources"] == report["sources"]


@pytest.mark.parametrize("spectral_loss", [False, True], ids=["constant", "spectral"])
def test_conforming_optical_media(tmp_path, spectral_loss):
    wavelengths = np.array([450., 550., 650.]) if spectral_loss else np.array([550.])
    weights = np.array([.2, .3, .5]) if spectral_loss else np.array([1.])
    kappa = 24. * 650e-9 / (4. * np.pi)
    absorption = (4. * np.pi * kappa * ((wavelengths - 450.) / 200.) / (wavelengths * 1e-9)
                  if spectral_loss else np.array([12.]))
    loss = dict(quantity="kappa", citation="Synthetic extinction law for the analytical slab",
                samples_nm=[[450., 0.], [650., kappa]])
    path = tmp_path/"dielectric-slab"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        boxes = [a.insert("block", x=f"{x}[mm]", w=f"{width}[mm]", d="12[mm]", h="12[mm]")
                 for x, width in ((0, 10), (10, 10), (20, 20))]
        a.insert("union", input=boxes, interior=True)
        a.prepare()
        glass = [entity["number"] for entity in a.shape["entities"]["domain"]
                 if np.isclose(entity["bounds"][0], .01)]
        assert len(glass) == 1 and len(a.shape["entities"]["domain"]) == 3

        def end(x):
            return [entity["number"] for entity in a.shape["entities"]["boundary"]
                    if np.allclose([entity["bounds"][0], entity["bounds"][3]], x, rtol=0, atol=1e-9)]

        a.interface("optics")
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        medium = dict(kind="optics.medium", variant="domain_override", build=a.shape["build"], numbers=glass,
                      fields=dict(n="1.5", scattering="0[1/m]", absorption="12[1/m]", g="0"))
        if spectral_loss:
            invalid = dict(loss, samples_nm=loss["samples_nm"][::-1])
            with pytest.raises(Error, match="invalid-optical-loss"):
                a.edit("assign", **medium, medium_loss=invalid)
            medium["medium_loss"] = loss
        assigned = a.edit("assign", **medium)
        with pytest.raises(Error, match="optical-medium-overlap"):
            a.edit("assign", **medium)
        with pytest.raises(Error, match="optical-medium-scope"):
            a.edit("assign", kind="optics.medium", variant="background", node=assigned,
                   build=a.shape["build"], fields=dict(n="1.5", scattering="0[1/m]", g="0"))
        a.assign("optics.surfsrc", end(0), power="1[W]")
        a.assign("optics.detector", end(.04))
        a.assign("optics.detector", end(0))
        if spectral_loss:
            interface = end(.01)
            assert len(interface) == 1
            detector = dict(kind="optics.detector", build=a.shape["build"])
            axis = dict(axis_x="1", axis_y="0", axis_z="0")
            with pytest.raises(Error, match="optical-detector-boundary"):
                a.edit("assign", **detector, variant="escaped", numbers=interface)
            with pytest.raises(Error, match="optical-detector-boundary"):
                a.edit("assign", **detector, variant="forward", numbers=end(.04), fields=axis)
            with pytest.raises(Error, match="zero-detector-axis"):
                a.edit("assign", **detector, variant="net", numbers=interface, fields=dict(axis, axis_x="0"))
            a.edit("assign", **detector, variant="forward", numbers=interface, fields=axis)
            a.edit("assign", **detector, variant="backward", numbers=interface, fields=axis)
            a.edit("assign", **detector, variant="net", numbers=interface, fields=dict(axis, axis_x="-1"))
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        settings = dict(study=view["study"], packets=48000, batches=12, seed=4, threads=2,
                        mesh_size=3, grid=[20, 6, 6])
        if spectral_loss:
            a.edit("configure-optics", **settings, lines=[dict(wavelength_nm=700., weight=1., absorption_per_m=0.)])
            assert any("outside tabulated range" in problem for problem in a.science()["diagnostics"])
            settings["exposure"] = dict(duration_s=1., scoring="detectors", quantity="incident")
        lines = [dict(wavelength_nm=w, weight=p, absorption_per_m=0.) for w, p in zip(wavelengths, weights)]
        a.edit("configure-optics", **settings, lines=lines)
        assert not a.science()["diagnostics"]
        run = run_job(a, "trace-rays", study=view["study"])
    with Service(path) as service:
        a = Author(service)
        row = next(row for row in a.science()["rows"] if row["node"] == assigned)
        assert row["selection"]["entities"] == glass and row["evaluated"]["absorption"]["si"] == 12
        assert row["medium_loss"] == (loss if spectral_loss else None)
        result = a.call("run", run=run["run"])["result"]["optical"]
        coefficient = ((1.5 - 1)/(1.5 + 1))**2
        attenuation = np.exp(-absorption * .01)
        factor = (1-coefficient)**2 / (1-(coefficient*attenuation)**2)
        transmitted = factor*attenuation
        reflected = coefficient + factor*coefficient*attenuation**2
        print("Dielectric slab:", [d["power"] for d in result["detectors"]], result["balance"], flush=True)
        assert result["detectors"][0]["power"] == pytest.approx(weights @ transmitted, abs=.006)
        assert result["detectors"][1]["power"] == pytest.approx(weights @ reflected, abs=.006)
        assert result["balance"]["volume_absorbed_W"] == pytest.approx(weights @ (1-transmitted-reflected), abs=.0015)
        assert abs(result["balance"]["closure_W"]) < 1e-12
        media = a.call("optical-media", run=run["run"], artifact=run["result"]["artifact"])["media"]
        assert len(media) == 3
        selected = next(row for row in media if row["domain"] == glass[0])
        np.testing.assert_allclose(selected["coefficients"], np.column_stack(
            (np.full(len(weights), 1.5), absorption, np.zeros((len(weights), 2)))))
        assert all(np.count_nonzero(np.array(row["coefficients"])[:, 1]) == 0 for row in media if row != selected)
        assert selected["absorbed"]["volume_m3"] == pytest.approx(.01*.012*.012)
        assert selected["absorbed"]["mean_W"] == pytest.approx(result["balance"]["volume_absorbed_W"], rel=1e-10)
        assert all(row["absorbed"]["mean_W"] == 0. for row in media if row != selected)
        if spectral_loss:
            assert selected["loss"] == {k: loss[k] for k in ("quantity", "citation")}
            for detector, expected in enumerate((transmitted, reflected)):
                spectrum = a.call("optical-spectrum", run=run["run"], artifact=run["result"]["artifact"], detector=detector)
                np.testing.assert_allclose(spectrum["band_W"], weights * expected, atol=.003)
            forward, backward, reverse_net = (d["power"] for d in result["detectors"][2:])
            expected_forward = (1 - coefficient) / (1 - (coefficient * attenuation)**2)
            assert forward == pytest.approx(weights @ expected_forward, abs=.004)
            assert backward == pytest.approx(weights @ (reflected - coefficient), abs=.004)
            assert reverse_net == pytest.approx(backward - forward, abs=1e-12)
            assert reverse_net == pytest.approx(result["detectors"][1]["power"] - 1., abs=1e-12)
            directional = a.call("optical-spectrum", run=run["run"], artifact=run["result"]["artifact"], detector=4)
            assert directional["measurement"] == "net" and directional["axis"] == [-1., 0., 0.]
            assert directional["exterior"] is False and directional["boundaries"] == interface
            assert all(value < 0 for value in directional["band_W"])
            verify_detector_map(service, run, interface, directional, result["detectors"][4])
            assert len(result["exposure"]) == 2
            from studio.engineering.optical import archived_trace
            blob = service.artifact(dict(version=1, project=service.project, run=run["run"],
                                         artifact=run["result"]["artifact"]))
            trace = archived_trace(blob)
            mask = np.isin(trace.mesh.face_labels, interface)
            with pytest.raises(ValueError, match="must cross every selected detector face"):
                trace.mesh.crossing_sign([0., 1., 0.], mask)
        a.edit("remove-input", node=assigned)
        assert not any(row["node"] == assigned for row in a.science()["rows"])
        a.call("undo", base=a.base, key=uid())
        a.refresh()
        assert next(row for row in a.science()["rows"] if row["node"] == assigned)["selection"]["entities"] == glass


def verify_detector_map(service, job, interface, spectrum, detector):
    import json
    from web.scene import Scene, render_data

    address = dict(version=1, op="scene", project=service.project, revision=job["revision"],
                   run=job["run"], artifact=job["result"]["artifact"])
    for band in (None, 1):
        packet = render_data(service, Scene(**address, optical=dict(quantity="detector", detector=4, band=band)))
        header = 4 + int.from_bytes(packet[:4], "little")
        info = json.loads(packet[4:header])
        total = info["opticalTotal"]
        assert total["detector"]["axis"] == [-1., 0., 0.]
        assert total["detector"]["measurement"] == "net" and total["samples"] == 0
        assert info["representation"] == "Detector triangles"
        expected = detector["power"] if band is None else spectrum["band_W"][band]
        error = detector["standard_error"] if band is None else spectrum["band_se_W"][band]
        assert total["power"] == pytest.approx(expected, abs=1e-12)
        assert total["error"] == pytest.approx(error, abs=1e-12)
        assert total["area"] == pytest.approx(.012**2)
        count = info["points"]
        xyz = np.frombuffer(packet, "<f8", count=3*count, offset=header).reshape(-1, 3)
        np.testing.assert_allclose(xyz[:, 0], .01, atol=1e-12)
        field = np.frombuffer(packet, "<f8", count=count, offset=header+24*count)
        assert np.all(field <= 0) and np.any(field < 0)
        ids = np.frombuffer(packet, "<i4", count=info["triangles"], offset=header+32*count+12*info["triangles"])
        assert np.unique(ids).tolist() == interface


def test_interface_surface_source_chooses_adjacent_medium(tmp_path):
    path = tmp_path / "emitting-interface"
    with Service.blank(path) as service:
        a = Author(service)
        a.edit("component", dimension="3D")
        a.edit("parameters", rows=[dict(name="emitterHeight", expr="12[mm]")])
        blocks = [a.insert("block", x=f"{x}[mm]", w=f"{w}[mm]", d="12[mm]", h="emitterHeight")
                  for x, w in ((0, 20), (20, 30))]
        a.insert("union", input=blocks, interior=True)
        a.prepare()
        a.interface("optics")
        a.interface("raytrace")
        domains = sorted(a.shape["entities"]["domain"], key=lambda domain: domain["bounds"][0])
        left, right = [domain["number"] for domain in domains]
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.edit("assign", kind="optics.medium", variant="domain_override", numbers=[right], build=a.shape["build"],
               fields=dict(n="1", absorption="10[1/m]", scattering="0[1/m]", g="0"))

        def plane(x):
            return [face["number"] for face in a.shape["entities"]["boundary"]
                    if np.allclose([face["bounds"][0], face["bounds"][3]], x, atol=1e-9, rtol=0)]

        interface = plane(.02)
        assert len(interface) == 1
        request = dict(kind="optics.surfsrc", variant="exitance", build=a.shape["build"],
                       numbers=interface, fields=dict(exitance="1000[W/m^2]"))
        with pytest.raises(Error, match="exterior-required"):
            a.edit("assign", **request)
        with pytest.raises(Error, match="emitting-domain-not-adjacent"):
            a.edit("assign", **request, emitting_domain=max(left, right) + 1)
        source_id = a.edit("assign", **request, emitting_domain=right)
        a.assign("optics.detector", plane(0.))
        a.assign("optics.detector", plane(.05))
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=4000, batches=8, seed=1, threads=2,
               mesh_size=4, grid=[10, 4, 4], lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=0)])
        assert not a.science()["diagnostics"]
        into_fluid = run_job(a, "trace-rays", study=study)
        a.edit("assign", **request, node=source_id, emitting_domain=left)
        reverse = run_job(a, "trace-rays", study=study)
    with Service(path) as service:
        a = Author(service)
        for run, domain, expected in ((into_fluid, right, [0., .144*np.exp(-.3)]),
                                      (reverse, left, [.144, 0.])):
            optical = a.call("run", run=run["run"])["result"]["optical"]
            assert optical["emitters"] == [dict(label="Surface Source 1", domain=domain, boundaries=interface)]
            assert optical["balance"]["emitted_W"] == pytest.approx(.144, rel=1e-10)
            assert [d["power"] for d in optical["detectors"]] == pytest.approx(expected, rel=1e-8, abs=1e-14)
            assert optical["balance"]["volume_absorbed_W"] == pytest.approx(.144 - sum(expected), abs=1e-9)
        source = next(row for row in a.science()["rows"] if row["node"] == source_id)
        assert source["emitting_domain"] == left and source["selection"]["entities"] == interface
        a.edit("parameters", rows=[dict(name="emitterHeight", expr="14[mm]")])
        a.prepare()
        repaired = next(row for row in a.science()["rows"] if row["node"] == source_id)
        assert repaired["emitting_domain"] is None and repaired["review"]["emitting_domain"] == left
        assert any("Reassign" in issue for issue in a.science()["diagnostics"])


def test_two_lines(tmp_path):
    project = tmp_path/"light"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1000[mW]")
        a.assign("optics.detector", [6])
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        lines = [dict(wavelength_nm=450, weight=.6, absorption_per_m=10),
                 dict(wavelength_nm=650, weight=.4, absorption_per_m=0)]
        settings = dict(study=view["study"], packets=8000, batches=8, seed=1,
                        threads=2, mesh_size=5, grid=[10, 1, 1])
        with pytest.raises(Error, match="increasing-wavelengths"):
            a.edit("configure-optics", lines=lines[::-1], **settings)
        a.edit("configure-optics", lines=lines, **settings)
        job = run_job(a, "trace-rays", study=view["study"])
    with Service(project) as service:
        a = Author(service)
        assert a.science()["optical"]["lines"] == lines
        result = a.call("run", run=job["run"])["result"]
        report = result["optical"]
        print(report, flush=True)
        expected = .6*np.exp(-1) + .4
        source = dict(run=job["run"], artifact=result["artifact"])
        bands = a.call("optical-spectrum", **source, detector=0)
        assert bands["wavelengths_nm"] == [450, 650]
        np.testing.assert_allclose(bands["band_W"], [.6*np.exp(-1), .4], atol=1e-9, rtol=0)
        assert sum(bands["band_W"]) == pytest.approx(report["detectors"][0]["power"], abs=1e-14)
        with pytest.raises(Error, match="missing-detector"):
            a.call("optical-spectrum", **source, detector=1)
        with pytest.raises(Error, match="artifact-mismatch"):
            a.call("optical-spectrum", run=job["run"], artifact="0"*64, detector=0)
        np.testing.assert_allclose(report["emitted_W"], [.6,.4], rtol=1e-9)
        assert report["detectors"][0]["power"] == pytest.approx(expected, rel=1e-9)
        assert report["balance"]["volume_absorbed_W"] == pytest.approx(1-expected, rel=1e-9)
        assert abs(report["balance"]["closure_W"]) < 1e-12
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=result["artifact"]))
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            name, = [p for p in archive.namelist() if p.endswith("/result.npz")]
            path = tmp_path/"result.npz"
            path.write_bytes(archive.read(name))
        mean, _ = OpticalResult.load(path).grid_values("fluence_rate")
        x = (np.arange(10)+.5)*.01
        exact = 2500*(.6*(np.exp(-10*(x-.005))-np.exp(-10*(x+.005)))/.1 + .4)
        np.testing.assert_allclose(mean.ravel(), exact, rtol=1e-6)
        volume = a.call("optical-volume", **source, quantity="fluence_rate")
        assert volume["shape"] == [10, 1, 1]
        np.testing.assert_allclose(volume["mean"], exact, rtol=1e-6)
        first = a.call("optical-volume", **source, quantity="absorbed_power_density", band=0)
        second = a.call("optical-volume", **source, quantity="absorbed_power_density", band=1)
        assert np.sum(first["mean"]) * np.prod(first["spacing_m"]) == pytest.approx(1 - expected)
        np.testing.assert_allclose(second["mean"], 0.)
        fluence = a.call("optical-volume", **source, quantity="fluence_rate", duration_s=15)
        np.testing.assert_allclose(fluence["mean"], 15*exact, rtol=1e-6)
        assert fluence["distribution"]["mean"] == pytest.approx(15*exact.mean())
        assert sum(fluence["distribution"]["frequency"]) == pytest.approx(1)
        assert fluence["integral_se"] is None
        energy = a.call("optical-volume", **source, quantity="absorbed_power_density", band=0, duration_s=15)
        assert energy["duration_s"] == 15
        assert sum(energy["mean"]) * np.prod(energy["spacing_m"]) == pytest.approx(15*(1-expected))
        assert energy["integral_se"]["total"] == pytest.approx(15*first["integral_se"]["total"], abs=1e-12)
        assert energy["distribution"]["histogram_cdf"][-1] == pytest.approx(1.)
        np.testing.assert_allclose(energy["standard_error"], 15*np.array(first["standard_error"]), atol=1e-9)
        with pytest.raises(Error, match="missing-optical-band"):
            a.call("optical-volume", **source, quantity="fluence_rate", band=2)

        calibration = dict(kind="detector", source=dict(source, revision=job["revision"]), detector=0,
                           response="responsivity", profile_source="Synthetic calibration",
                           spectrum="400 0.1\n700 0.7", use_band_centres=False)
        signal = a.call("evaluate-analysis", spec=calibration)
        assert signal["unit"] == "A"
        readings = np.array([.6*np.exp(-1)*.2, .4*.6])
        np.testing.assert_allclose(signal["contributions"], readings, atol=2e-10, rtol=0)
        assert signal["total"] == pytest.approx(readings.sum(), rel=1e-9)
        assert signal["standard_error"] < 1e-10
        filtered = a.call("evaluate-analysis", spec=dict(calibration, response="transmission"))
        assert filtered["unit"] == "W" and filtered["total"] == signal["total"]
        photo = a.call("evaluate-analysis", spec=dict(calibration, response="quantum_efficiency"))
        qe = readings @ np.array([450, 650]) * 1e-9 * 1.602176634e-19 / (6.62607015e-34 * 299792458)
        assert photo["total"] == pytest.approx(qe, rel=1e-9)
        for invalid in (dict(spectrum="451 .2\n650 .7"), dict(spectrum="450 .2\n440 .2"),
                        dict(spectrum="450 -.1\n650 .7"), dict(profile_source=" "),
                        dict(spectrum="450 .2\n650 1.01", response="quantum_efficiency")):
            with pytest.raises(Error, match="detector-input"):
                a.call("evaluate-analysis", spec=dict(calibration, **invalid))
        a.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Photocurrent", spec=calibration)

        chemical = dict(kind="photochemistry", source=dict(source, revision=job["revision"]),
                        species="Synthetic absorber", reaction="A to B", duration_s=10,
                        spectrum="450 .2 .5\n650 .3 .4", profile_source="Synthetic calibration",
                        conditions="Uniform attribution, fixed medium",
                        physical_spectrum=True, use_band_centres=False)
        reading = a.call("evaluate-analysis", spec=chemical)
        # 10 seconds, 50% of the absorption attributed to A, yield 0.2.
        moles = (1 - expected) * 10 * .5 * .2 * 450e-9 / (6.62607015e-34 * 299792458 * 6.02214076e23)
        assert reading["total_mol"] == pytest.approx(moles, rel=1e-7, abs=0)
        assert reading["mean_mol_m3"] == pytest.approx(moles / (.1*.02*.02))
        assert reading["band_mol"][1] == 0
        amount = reading["volume"]
        assert volume["integral_se"] is None
        assert amount["integral_se"]["total"] == pytest.approx(reading["se_mol"], abs=1e-18)
        for grid in (first, amount):
            np.testing.assert_allclose(grid["integral_se"]["slices"][0],
                                       np.asarray(grid["standard_error"]) * np.prod(grid["spacing_m"]), atol=1e-15)
        assert amount["shape"] == [10, 1, 1] and amount["duration_s"] == 10
        assert amount["yield_hash"] == reading["yield_hash"] and amount["share_hash"] == reading["share_hash"]
        # Exact voxel averages from the attenuation between the two faces.
        absorbed_W = -.6 * np.diff(np.exp(-10 * np.arange(11) * .01))
        density = absorbed_W * (moles / (1 - expected)) / (.01 * .02**2)
        np.testing.assert_allclose(amount["mean"], density, rtol=1e-6)
        np.testing.assert_allclose(amount["standard_error"], 0, atol=1e-9)
        assert np.sum(amount["mean"]) * np.prod(amount["spacing_m"]) == pytest.approx(reading["total_mol"])
        for invalid in (dict(physical_spectrum=False), dict(spectrum="450 .2 1.1\n650 .3 .4"),
                        dict(spectrum="451 .2 .5\n650 .3 .4"), dict(profile_source=" ")):
            with pytest.raises(Error, match="photochemical-input"):
                a.call("evaluate-analysis", spec=dict(chemical, **invalid))
        with pytest.raises(Error, match="analysis-source-changed"):
            a.call("evaluate-analysis", spec=dict(chemical, source=dict(chemical["source"], artifact="0"*64)))
        a.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Predicted amount", spec=chemical)
    with Service(project) as service:
        a = Author(service)
        saved = {x["title"]: x["spec"] for x in a.call("analyses")["analyses"]}
        assert a.call("evaluate-analysis", spec=saved["Predicted amount"]) == reading
        assert a.call("evaluate-analysis", spec=saved["Photocurrent"]) == signal


def test_cancel_trace_and_reopen(tmp_path):
    import time
    from studio.engineering import jobs
    from studio.engineering.contracts import uid
    project = tmp_path/"stop"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        study = a.science()["study"]
        with pytest.raises(Error, match="incomplete-model"):
            a.call("trace-rays", study=study, base=a.base, key=uid())
        with pytest.raises(Error, match="independent-optical-mesh"):
            a.call("generate-mesh", component=a.science()["component"], base=a.base, key=uid())
        with pytest.raises(Error, match="range"):
            a.assign("optics.medium", n="1", scattering="-1[1/m]", g="0")
        a.assign("optics.medium", n="1", scattering="100[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1[W]")
        a.edit("configure-optics", study=study, packets=1000000, batches=64, seed=123,
               grid=[5,5,5], mesh_size=5, threads=1,
               lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=10)])
        receipt = a.call("trace-rays", study=study, base=a.base, key=uid())
        run = receipt["run"]
        for _ in range(300):
            row = a.call("run", run=run)
            if (row["progress"] or {}).get("phase") == "solving":
                break
            time.sleep(.1)
        assert row["status"] == "running" and row["intent"]["profile"]["solver"] == "optical"
        a.call("stop", run=run, key=uid())
    with Service(project) as service:
        a = Author(service)
        for _ in range(300):
            row = a.call("run", run=run)
            if row["status"] not in jobs.ACTIVE:
                break
            time.sleep(.1)
        assert row["status"] == "cancelled" and row["stop_requested"] and "result" not in row


@pytest.mark.parametrize("finish,parameters,absorbed", [
    ("mirror", {"R":"0.75"}, .25),
    ("absorber", {}, 1.),
    ("absolute", {"specular":".25", "diffuse":"0", "absorption":".25", "transmission":".5"}, .25),
])
def test_finish(tmp_path, finish, parameters, absorbed):
    with Service.blank(tmp_path/"finished") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")

        def assign(kind, face, variant, **fields):
            return a.edit("assign", kind="optics."+kind, build=a.shape["build"],
                          numbers=[face], variant=variant, fields=fields)

        assign("surfsrc", 1, "exitance", exitance="2500[W/m^2]")
        assign("detector", 6, "incident")
        with pytest.raises(Error, match="invalid-surface-partition"):
            assign("finish", 6, "coating", specular=".8", diffuse=".3", absorption="0")
        assign("finish", 6, finish, **parameters)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        report = run_job(a, "trace-rays", study=view["study"])["result"]["optical"]
        balance = report["balance"]
        print(finish, balance["surface_absorbed_W"], report["detectors"][0], flush=True)
        assert balance["emitted_W"] == pytest.approx(1, rel=1e-9)
        assert balance["surface_absorbed_W"] == pytest.approx(absorbed, rel=1e-9)
        assert abs(balance["closure_W"]) < 1e-12
        assert report["detectors"][0]["power"] == pytest.approx(1, rel=1e-9)


@pytest.mark.parametrize("angular", ["Lambertian", "isotropic"])
def test_cone_and_diffuse_return(tmp_path, angular):
    # A 70% diffuse back face. Every packet either leaves the other
    # five faces or hits that reflector once and returns to those faces.
    with Service.blank(tmp_path/"cone") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="10[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")

        def assign(kind, variant, face, fields):
            a.edit("assign", kind="optics."+kind, variant=variant, numbers=[face],
                   build=a.shape["build"], fields=fields)

        with pytest.raises(Error, match="range"):
            assign("surfsrc", angular, 1, dict(power="1[W]", cone_deg="120"))
        assign("surfsrc", angular, 1, dict(power="1[W]", cone_deg="45"))
        assign("finish", "diffuse", 6, dict(R=".7"))
        assign("detector", "incident", 6, {})
        result = run_job(a, "trace-rays", study=a.science()["study"])["result"]["optical"]
        balance, detector = result["balance"], result["detectors"][0]
        assert 0 < detector["power"] < 1
        assert balance["surface_absorbed_W"] == pytest.approx(.3*detector["power"], rel=1e-9)
        assert abs(balance["closure_W"]) < 1e-12


def region(a, origin, edges, angular, direction=None):
    vectors = dict(position=origin, edge_u=edges[0], edge_v=edges[1], edge_w=edges[2])
    if direction is not None:
        vectors["direction"] = direction
    fields = {key+"_"+axis: str(value)+("" if key=="direction" else "[m]")
              for key, vector in vectors.items() for axis,value in zip("xyz", vector, strict=True)}
    a.edit("assign", kind="optics.regsrc", variant=angular, build=a.shape["build"],
           fields=dict(fields, power="1[W]"))


def test_point_inverse_square(tmp_path):
    """Reapply test_optics.py inverse-square voxel quadrature and both original thresholds."""
    with Service.blank(tmp_path/"point") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="1[m]", d="1[m]", h="1[m]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        region(a, [.5]*3, np.zeros((3,3)), "isotropic")
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=256000, batches=8, seed=1, threads=2,
               mesh_size=5, grid=[8]*3, lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=0)])
        job = run_job(a,"trace-rays",study=study)
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=job["result"]["artifact"]))
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            name, = [p for p in archive.namelist() if p.endswith("/result.npz")]
            path = tmp_path/"point.npz"
            path.write_bytes(archive.read(name))
        mean, se = OpticalResult.load(path).grid_values()
        volume = a.call("optical-volume", run=job["run"], artifact=job["result"]["artifact"],
                        quantity="fluence_rate", band=0)
        assert volume["shape"] == [8, 8, 8]
        np.testing.assert_allclose(volume["mean"], mean.ravel())
        np.testing.assert_allclose(volume["standard_error"], se.ravel())
    centers = np.stack(np.meshgrid(*([np.arange(8)*.125+.0625]*3), indexing="ij"), axis=-1).reshape(-1,3)
    selected = np.linalg.norm(centers-.5, axis=1) > .2
    nodes, weights = np.polynomial.legendre.leggauss(6)
    offsets = np.stack(np.meshgrid(nodes,nodes,nodes,indexing="ij"),axis=-1).reshape(-1,3)*.0625
    quadrature = np.einsum("i,j,k->ijk", weights, weights, weights).ravel()/8
    exact = (1/(4*np.pi*((centers[:,None,:]+offsets[None,:,:]-.5)**2).sum(axis=2))) @ quadrature
    z = ((mean-exact)/se)[selected]
    relative = np.sqrt(np.mean(((mean/exact-1)[selected])**2))
    print("inverse square",relative,np.mean(z*z),flush=True)
    assert np.mean(z*z) < 2 and relative < .04


def test_collimated_box(tmp_path):
    with Service.blank(tmp_path/"box") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="1[m]", d="1[m]", h="1[m]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        with pytest.raises(Error, match="zero-optical-direction"):
            region(a,[.75]*3,-.5*np.eye(3),"collimated",[0,0,0])
        region(a,[.75]*3,-.5*np.eye(3),"collimated",[-1,0,0])
        a.assign("optics.detector", [1])
        job = run_job(a,"trace-rays",study=a.science()["study"])
        assert job["result"]["optical"]["detectors"][0]["power"] == pytest.approx(1, rel=1e-9)


def test_ray_file(tmp_path):
    from studio.core import project, ray_optics
    rng = np.random.default_rng(1)
    power = rng.random(50)
    rays = np.column_stack((np.full(50, -5.), rng.uniform(3, 17, 50), rng.uniform(3, 17, 50),
                            np.tile([1.,0,0], (50,1)), power))
    stream = io.StringIO()
    np.savetxt(stream, rays, delimiter=",", header="x,y,z,dx,dy,dz,power")
    text = stream.getvalue()
    with Service.blank(tmp_path/"measured") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.detector", [6])

        def upload(table):
            a.edit("assign", kind="optics.raysrc", build=a.shape["build"], fields={"scale":"2"},
                   rays=dict(length_unit="mm", exterior="ambient", text=table))

        for bad in ("/tmp/input.csv", text+"bad,row", "0 0 0 0 0 0 2", "1 2 3 1 0 0 -1"):
            with pytest.raises(Error,match="invalid-ray-table"):
                upload(bad)
        upload(text)
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=8000, batches=8, seed=1,
               threads=2, mesh_size=5, grid=[10,1,1], lines=[dict(wavelength_nm=550,weight=1,absorption_per_m=10)])
        job = run_job(a,"trace-rays",study=study)
        report = job["result"]["optical"]
        print("rays", report["balance"]["emitted_W"], report["detectors"][0]["power"], flush=True)
        assert report["balance"]["emitted_W"] == pytest.approx(2*power.sum(), rel=1e-12)
        assert report["detectors"][0]["power"] == pytest.approx(2*power.sum()*np.exp(-1),rel=1e-9)
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=job["result"]["artifact"]))
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        name, = [p for p in archive.namelist() if p.startswith("assets/") and p.endswith(".csv")]
        assert archive.read(name) == text.encode()
    # Simulate transferring only the exported archive to a different machine.
    for asset in (tmp_path/"measured").glob("*/rays-*.csv"):
        asset.unlink()
    path = tmp_path/"rays.esm"
    path.write_bytes(blob)
    model, work = project.load(str(path))
    try:
        stored = ray_optics.load_result(model, work, model.studies()[0])
        assert stored.energy_balance()["emitted_W"] == pytest.approx(2*power.sum(), rel=1e-12)
    finally:
        project.discard_workdir(work)


def test_coated_entry(tmp_path):
    with Service.blank(tmp_path/"glass") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1.5", scattering="0[1/m]", g="0")
        a.assign("optics.detector", [6])
        a.edit("assign", kind="optics.detector", build=a.shape["build"], numbers=[1],
               variant="entered", fields={})
        a.edit("assign", kind="optics.raysrc", build=a.shape["build"], fields={"scale":"1"},
               rays=dict(length_unit="mm", exterior="ambient", text="-10,10,10,1,0,0,1"))
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=20000, batches=4, seed=1,
               threads=2, mesh_size=5, grid=[10,1,1], lines=[dict(wavelength_nm=500,weight=1,absorption_per_m=0)])

        def power():
            report = run_job(a, "trace-rays", study=study)["result"]["optical"]
            rear, front = [d["power"] for d in report["detectors"]]
            print("glass", rear, front, flush=True)
            return rear, front

        def finish(**settings):
            a.edit("assign", kind="optics.finish", build=a.shape["build"], numbers=[1],
                   variant="coating", fields=dict(specular="0", diffuse="0", absorption="0"),
                   coating={"layers": [], **settings})

        with pytest.raises(Error, match="invalid-optical-scatter"):
            finish(brdf=dict(A=1, B=0, g=0))
        with pytest.raises(Error, match="invalid-optical-scatter"):
            finish(btdf=dict(A=.1, B=0, g=2))
        rear, front = power()
        assert rear == pytest.approx(.96/1.04, abs=.003)
        assert front == pytest.approx(.96, abs=.003)
        n = 1.5**.5
        finish(layers=[dict(n=n, k=0, thickness_nm=500/(4*n))])
        rear, front = power()
        assert rear == pytest.approx(.96, abs=.003)
        assert front == pytest.approx(1, abs=.002)

        def current():
            return next(r for r in a.science()["rows"] if r["kind"] == "optics.finish")

        assert current()["coating"]["layers"][0]["n"] == n
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.edit("assign", kind="optics.finish", build=a.shape["build"], numbers=[1],
               node=current()["node"], variant="coating", fields=dict(specular="0", diffuse="0", absorption="0"),
               coating=dict(layers=[], brdf=dict(A=.3/np.pi*1.5, B=.5, g=0),
                            btdf=dict(A=.2/np.pi*1.5, B=.5, g=0)))
        # Index matched. 30% reflected, 20% transmitted diffusely, 50% directly.
        rear, front = power()
        assert front == pytest.approx(.7, abs=.003)
        assert .49 < rear < .53
        a.edit("assign", kind="optics.finish", build=a.shape["build"], numbers=[1],
               node=current()["node"], variant="mirror", fields=dict(R="1"))
        assert current()["coating"] is None


def test_automatic_bands(tmp_path):
    with Service.blank(tmp_path/"spectrum") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1[W]")
        a.assign("optics.detector", [6])
        study = a.science()["study"]

        def configure(interval):
            a.edit("configure-optics", study=study, packets=8000, batches=8, seed=1, threads=2,
                   mesh_size=5, grid=[10,1,1], interval=interval,
                   lines=[dict(wavelength_nm=w, weight=w-190, absorption_per_m=10) for w in [200,320]])

        interval = dict(minimum_nm=210, maximum_nm=307, width_nm=34, interpretation="density", reference="full")
        for overrides, error in [({"width_nm":1},"optical-band-limit"),
                                 ({"maximum_nm":330},"optical-window-coverage"),
                                 ({"interpretation":"lines"},"empty-optical-window")]:
            with pytest.raises(Error, match=error):
                configure(interval | overrides)
        edges = [210,244,278,307]
        weights = np.diff((np.array(edges)-190)**2/2)
        for reference, denominator in [("full",8400),("interval",weights.sum())]:
            configure(interval | {"reference": reference})
            report = run_job(a,"trace-rays",study=study)["result"]["optical"]
            print(reference, report["edges_nm"], report["emitted_W"], flush=True)
            assert report["edges_nm"] == edges
            assert report["wavelengths_nm"] == [227,261,292.5]
            np.testing.assert_allclose(report["emitted_W"], weights/denominator, rtol=1e-12)
            assert report["detectors"][0]["power"] == pytest.approx(weights.sum()/denominator*np.exp(-1),rel=5e-9)
        configure(None)
        assert a.science()["optical"]["interval"] is None


def test_glass_dispersion(tmp_path):
    path = tmp_path/"catalogue"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        with pytest.raises(Error, match="unsupported-optical-input"):
            a.assign("material", [1], k="10[W/(m*K)]")
        a.assign("optics.medium", library="N-BK7", scattering="0[1/m]", g="0")
        a.edit("assign", kind="optics.raysrc", build=a.shape["build"], fields={"scale":"1"},
               rays=dict(length_unit="mm", exterior="ambient", text="-10,10,10,1,0,0,1"))
        a.edit("assign", kind="optics.detector", build=a.shape["build"], numbers=[1],
               variant="entered", fields={})
        study = a.science()["study"]

        def wavelength(w):
            a.edit("configure-optics", study=study, packets=40000, batches=8, seed=1,
                   threads=2, mesh_size=5, grid=[10,1,1], lines=[dict(wavelength_nm=w,weight=1,absorption_per_m=0)])

        wavelength(250)
        assert "exceed formula validity" in str(a.science()["diagnostics"])
        wavelength(587.6)
        saved_shape = a.shape
    with Service(path) as service:
        a = Author(service)
        a.shape = saved_shape
        medium = next(r for r in a.science()["rows"] if r["kind"] == "optics.medium")
        assert medium["dispersion"]["name"] == "N-BK7" and "SCHOTT" in medium["dispersion"]["provenance"]
        report = run_job(a, "trace-rays", study=study)["result"]["optical"]
        expected = 1-((1.5168-1)/(1.5168+1))**2
        print("N-BK7",report["detectors"][0]["power"],expected,flush=True)
        assert report["detectors"][0]["power"] == pytest.approx(expected, abs=.003)
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        assert next(r for r in a.science()["rows"] if r["kind"] == "optics.medium")["dispersion"] is None


@pytest.mark.parametrize("scoring,quantity,expected", [
    ("cells", "absorbed_volume", 2*(1-np.exp(-1))/4e-5),
    ("voxels", "fluence", 2*(1-np.exp(-1))/4e-4),
    ("detectors", "incident", 2*np.exp(-1)/4e-4),
    ("detectors", "absorbed_surface", 2*np.exp(-1)/4e-4),
])
def test_static_exposure(tmp_path, scoring, quantity, expected):
    from studio.core.dose import DoseResult
    path = tmp_path/"exposure"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1[W]")
        study = a.science()["study"]
        settings = dict(study=study, packets=8000, batches=8, seed=1, threads=2,
                        mesh_size=5, grid=[10,1,1], lines=[dict(wavelength_nm=500,weight=1,absorption_per_m=10)])
        with pytest.raises(Error, match="invalid-exposure-quantity"):
            a.edit("configure-optics", exposure=dict(scoring="cells", quantity="incident", duration_s=2), **settings)
        a.edit("configure-optics", exposure=dict(scoring=scoring, quantity=quantity, duration_s=2), **settings)
        if scoring == "detectors":
            assert "detectors" in str(a.science()["diagnostics"])
            a.assign("optics.detector", [6])
            a.edit("assign", kind="optics.finish", build=a.shape["build"], numbers=[6],
                   variant="absorber", fields={})
        job = run_job(a, "trace-rays", study=study)
    with Service(path) as service:
        a = Author(service)
        assert a.science()["optical"]["exposure"]["quantity"] == quantity
        result = a.call("run", run=job["run"])["result"]
        report, = result["optical"]["exposure"]
        if quantity == "absorbed_surface":
            source = dict(run=job["run"], revision=job["revision"], artifact=result["artifact"])
            chemical = dict(kind="photochemistry", source=source, species="Test film", reaction="A to B",
                            profile_source="Synthetic calibration", spectrum="450 .2 .5\n550 .2 .5",
                            physical_spectrum=True, use_band_centres=False, duration_s=2,
                            conditions="Uniform film on exit and upper face", boundaries=[6, 5])
            amount = a.call("evaluate-analysis", spec=chemical)
            surface = amount["surface"]
            exact = 2*np.exp(-1)*.2*.5*500e-9 / (6.62607015e-34 * 299792458 * 6.02214076e23)
            assert amount["total_mol"] == pytest.approx(exact, rel=5e-9)
            assert amount["mean_mol_m2"] == pytest.approx(exact/.0024, rel=5e-9)
            exit_face, side = surface["rows"]
            assert exit_face["mean_mol_m2"] == pytest.approx(exact/.0004, rel=5e-9)
            assert side["total_mol"] == 0
            preview = surface["preview"]
            assert len(preview["mesh"]["faces"]) == surface["count"]
            assert np.dot(preview["mean"], preview["area_m2"]) == pytest.approx(exact, rel=5e-9)
            assert amount["se_mol"] == pytest.approx(exit_face["se_mol"], abs=1e-18)
            for ids in ([6,6], [7]):
                with pytest.raises(Error, match="photochemical-input"):
                    a.call("evaluate-analysis", spec=dict(chemical, boundaries=ids))
            saved = a.call("save-analysis", key=uid(), analysis=uid(), previous=0, title="Film", spec=chemical)
            assert a.call("evaluate-analysis", spec=saved["spec"]) == amount
        print(quantity, report["mean"], expected, flush=True)
        assert report["mean"] == pytest.approx(expected, rel=5e-9)
        assert sum(report["frequency"]) == pytest.approx(1)
        assert report["unit"] == ("J/m^3" if quantity == "absorbed_volume" else "J/m^2")
        blob = service.artifact(dict(version=1, project=service.project, run=job["run"], artifact=result["artifact"]))
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            name, = [p for p in archive.namelist() if p.endswith("/"+report["file"])]
            field = DoseResult.load(io.BytesIO(archive.read(name)))
            assert field.identity() == report["identity"]
            assert field.statistics()["mean_optical_se"] == report["mean_optical_se"]


def test_personal_dispersion(tmp_path, monkeypatch):
    """A normal incident beam measures Fresnel transmission at an interpolated index."""
    monkeypatch.setenv("HOME", str(tmp_path))
    path = tmp_path/"measured"
    # Deliberate collision with a catalogue entry to test switching origins.
    card = dict(name="N-BK7", grade="test fixture", citation="Synthetic calibration",
                conditions="293 K", properties={}, index_nm=[[500, 1.8], [600, 1.6]])
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        shape = a.shape
        medium = dict(kind="optics.medium", build=shape["build"], fields=dict(scattering="0[1/m]", g="0"))
        for rows in ([[600, 1], [500, 2]], [[500, 1], [500, 2]]):
            invalid = dict(card, index_nm=rows)
            with pytest.raises(Error, match="increasing-wavelengths"):
                a.call("save-materials", previous=0, cards=[invalid])
            with pytest.raises(Error, match="increasing-wavelengths"):
                a.edit("assign", index_card=invalid, **medium)
        a.call("save-materials", previous=0, cards=[card])
        a.edit("assign", index_card=a.call("personal-materials")["cards"][0], **medium)
        a.edit("assign", kind="optics.raysrc", build=shape["build"], fields={"scale": "1"},
               rays=dict(length_unit="mm", exterior="ambient", text="-10,10,10,1,0,0,1"))
        a.edit("assign", kind="optics.detector", build=shape["build"], numbers=[1],
               variant="entered", fields={})
        study = a.science()["study"]
        for w in [499, 601, 550]:
            a.edit("configure-optics", study=study, packets=40000, batches=8, seed=1, threads=2,
                   mesh_size=5, grid=[10, 1, 1], lines=[dict(wavelength_nm=w, weight=1, absorption_per_m=0)])
            assert ("outside tabulated range" in str(a.science()["diagnostics"])) == (w != 550)
        a.call("save-materials", previous=1, cards=[])
    with Service(path) as service:
        a = Author(service)
        a.shape = shape

        def dispersion():
            return next(r for r in a.science()["rows"] if r["kind"] == "optics.medium")["dispersion"]

        assert dispersion()["index_card"] == card
        report = run_job(a, "trace-rays", study=study)["result"]["optical"]
        transmission = report["detectors"][0]["power"]
        print("Personal table, 550 nm", transmission)
        assert transmission == pytest.approx(1-(.7/2.7)**2, abs=.004)
        a.assign("optics.medium", library="N-BK7", scattering="0[1/m]", g="0")
        assert "SCHOTT" in dispersion()["provenance"] and "index_card" not in dispersion()


def test_volume_phase(tmp_path):
    path = tmp_path/"scattering"
    table = [[-1, 0], [.9999, 0], [1, 1/(np.pi*.0001)]]
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        shape = a.shape

        def assign(law, rows=None, g="0"):
            a.edit("assign", kind="optics.medium", build=shape["build"],
                   fields=dict(n="1", scattering="10[1/m]", g=g), volume_phase=dict(law=law, table=rows))

        for rows in [None, [[-1, 1], [1, 1]], [[0, 0], [1, 1]], [[-1, 0], [-1, 1], [1, 0]]]:
            with pytest.raises(Error, match="invalid-phase-table"):
                assign("tabulated", rows)
        with pytest.raises(Error, match="phase-requires-zero-g"):
            assign("Rayleigh", g=".2")
        with pytest.raises(Error, match="invalid-phase-table"):
            assign("Rayleigh", table)
        assign("Rayleigh")
        a.edit("assign", kind="optics.raysrc", build=shape["build"], fields={"scale": "1"},
               rays=dict(length_unit="mm", exterior="ambient", text="-5,10,10,1,0,0,1"))
        a.assign("optics.detector", [6])
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=12000, batches=8, seed=1, threads=2, mesh_size=5,
               grid=[10, 1, 1], lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=0)])
        assign("tabulated", table)
    with Service(path) as service:
        a = Author(service)
        a.shape = shape

        def phase():
            return next(r for r in a.science()["rows"] if r["kind"] == "optics.medium")["volume_phase"]

        assert phase() == dict(law="tabulated", table=table)
        report = run_job(a, "trace-rays", study=study)["result"]["optical"]
        # One mean free path. Even six deflections of acos(.9999) leave a centred
        # axial ray on the 20 mm end face. The Poisson tail beyond six is < 0.0001.
        print("Forward lobe", report["detectors"][0]["power"])
        assert report["detectors"][0]["power"] > .998
        assert abs(report["balance"]["closure_W"]) < 1e-10
        a.assign("optics.medium", n="1", scattering="10[1/m]", g=".35")
        assert phase() is None


def test_independent_spectral_loss(tmp_path):
    path = tmp_path/"attenuation"
    with Service.blank(path) as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.assign("optics.surfsrc", [1], power="1[W]")
        a.assign("optics.detector", [6])
        study = a.science()["study"]
        interval = dict(minimum_nm=400, maximum_nm=600, width_nm=100, interpretation="density", reference="full")
        loss = dict(quantity="kappa", samples_nm=[[400,1e-7],[500,3e-7],[600,5e-7]], citation="Synthetic test")

        def configure(table, absorption=0):
            a.edit("configure-optics", study=study, loss=table, interval=interval, packets=8000,
                   batches=8, seed=1, threads=2, mesh_size=5, grid=[10,1,1],
                   lines=[dict(wavelength_nm=w, weight=1, absorption_per_m=absorption) for w in [390,610]])

        for samples in ([[400,0],[400,1]], [[420,0],[600,1]], [[0,0],[600,1]]):
            with pytest.raises(Error, match="invalid-optical-loss"):
                configure(loss | dict(samples_nm=samples))
        with pytest.raises(Error, match="conflicting-optical-loss"):
            configure(loss, 1)
        for table, expected in [
            (loss | dict(quantity="absorption_per_m", samples_nm=[[400,0],[500,4],[600,12]]), np.array([2.,8.])),
            (loss, 4*np.pi*np.array([2e-7,4e-7])/np.array([450e-9,550e-9])),
        ]:
            configure(table)
            report = run_job(a, "trace-rays", study=study)["result"]["optical"]
            assert report["loss"]["citation"] == loss["citation"]
            np.testing.assert_allclose(report["loss"]["absorption_per_m"], expected, rtol=1e-12)
            transmission = np.mean(np.exp(-.1*expected))*200/220
            assert report["detectors"][0]["power"] == pytest.approx(transmission, rel=5e-9)
    with Service(path) as service:
        assert Author(service).science()["optical"]["loss"] == loss


@pytest.mark.parametrize("second", [False, True], ids=["line", "plane"])
def test_oblique_region(tmp_path, second):
    """Average Beer–Lambert transmission over one or two uniform edge coordinates."""
    with Service.blank(tmp_path/"source") as service:
        a = Author(service)
        a.interface("optics")
        a.insert("block", w="100[mm]", d="100[mm]", h="100[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        origin = [.02, .025, .025]
        axis = [1, .25, .05]
        edges = [[.04, .015, 0], [-.01, .01, .02] if second else [0]*3, [0]*3]
        region(a, origin, edges, "collimated", axis)
        a.assign("optics.detector", [6])
        study = a.science()["study"]
        a.edit("configure-optics", study=study, packets=64000, batches=8, seed=17, threads=2,
               mesh_size=5, grid=[8]*3, lines=[dict(wavelength_nm=550, weight=1, absorption_per_m=15)])
        result = run_job(a, "trace-rays", study=study)["result"]["optical"]
        # All rays hit +X. The x-dependent path length is divided by the direction cosine.
        coefficient = 15*np.linalg.norm(axis)
        expected = np.exp(-coefficient*(.1-origin[0]))
        for x, _, _ in edges:
            if x:
                expected *= np.expm1(coefficient*x)/(coefficient*x)
        power = result["detectors"][0]["power"]
        print("oblique", second, power, expected)
        assert power == pytest.approx(expected, rel=.004)
        assert abs(result["balance"]["closure_W"]) < 1e-10


def test_detector_band_covariance(monkeypatch):
    from types import SimpleNamespace
    from studio.engineering import optical
    from studio.engineering.contracts import DetectorAnalysis

    data = dict(detectors=[{}], wavelengths_nm=[450., 550.], edges_nm=[400., 500., 600.])
    spec = DetectorAnalysis(kind="detector", detector=0, response="transmission", spectrum="450 .5\n550 1",
                            source=dict(run=uid(), artifact="a"*64, revision=2),
                            profile_source="Synthetic", use_band_centres=False)
    with pytest.raises(Error, match="detector-input"):
        optical.detector_profile(spec, data)
    signed = dict(data, detectors=[dict(measurement="net transmitted along axis")])
    with pytest.raises(Error, match="detector-input") as problem:
        optical.detector_profile(spec.model_copy(update={"use_band_centres": True}), signed)
    assert "one-way" in problem.value.details["reason"]
    spec = spec.model_copy(update=dict(use_band_centres=True))
    with pytest.raises(Error, match="detector-input"):
        optical.detector_profile(spec, data)
    spec = spec.model_copy(update=dict(spectrum="400 .5\n450 .5\n550 1\n600 1"))
    item = dict(label="Crossings", measurement="escaped", axis=None, boundaries=[1], response=[.5, 0])
    meta = dict(detectors=[item], spectral_edges_nm=data["edges_nm"])
    trace = SimpleNamespace(mesh=SimpleNamespace(face_labels=np.array([1]), face_areas=np.ones(1)),
                            surfaces=np.zeros((4, 2, 1, 6)), wavelengths_nm=np.array(data["wavelengths_nm"]),
                            metadata=dict(case=dict(metadata=meta)), require_resolved=lambda: None, scores=np.ones(4))
    trace.surfaces[:, :, 0, 2] = [[0, 1], [2, 0]] * 2
    trace.detector = OpticalResult.detector.__get__(trace)
    trace.detector_faces = OpticalResult.detector_faces.__get__(trace)
    monkeypatch.setattr(optical, "archived_trace", lambda blob: trace)
    answer = optical.detector_signal(spec, dict(optical=data), b"")
    assert answer["contributions"] == [.5, .5]
    assert answer["total"] == 1 and answer["standard_error"] == 0


def test_detector_simplex_limit(tmp_path):
    with Service.blank(tmp_path/"source") as service:
        a = Author(service)
        a.interface("optics")
        a.edit("parameters", rows=[dict(name="lamp", expr="1[W]"), dict(name="spread", expr="10")])
        a.insert("block", w="10[mm]", d="20[mm]", h="20[mm]")
        a.prepare()
        a.interface("raytrace")
        a.assign("optics.medium", n="1", scattering="0[1/m]", g="0")
        a.edit("assign", build=a.shape["build"], kind="optics.surfsrc", variant="Lambertian",
               numbers=[1], fields=dict(power="lamp", cone_deg="spread"))
        a.assign("optics.detector", [6])
        info = a.science()
        design = info["optical_design"]
        assert {p["name"] for p in design["parameters"]} == {"lamp", "spread"}
        search = dict(bounds=[dict(name="lamp", lower=.5, upper=2.), dict(name="spread", lower=5., upper=45.)],
                      detector=design["detectors"][0]["id"], goal="maximize", target_W=0.,
                      evaluations=3, packets=2000, tolerance=.01)
        a.edit("configure-optics", study=info["study"], search=search, packets=8000, batches=8, seed=1,
               threads=2, mesh_size=5, grid=[4, 4, 4], lines=[dict(wavelength_nm=550, weight=1., absorption_per_m=0)])
        report = run_job(a, "trace-rays", study=info["study"])["result"]["optical"]
        result = report["search"]
        assert result["units"] == {"lamp": "W", "spread": "°"}
        assert not result["converged"] and result["evaluations"] == 3
        original, bright, wide = result["history"]
        assert bright["power_W"] == pytest.approx(1.375 * original["power_W"])
        assert wide["power_W"] < original["power_W"]
        assert result["optimum"]["parameters"] == bright["parameters"]
        assert report["balance"]["emitted_W"] == pytest.approx(1.375)
