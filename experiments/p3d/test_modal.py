"""Clamped steel beam from tests/test_pipeline.py through the supervised API."""
import base64
import math

import numpy as np

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_cantilever(tmp_path):
    project = tmp_path/"beam"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("solid")
        a.insert("block", w="1[m]", d="50[mm]", h="50[mm]")
        a.prepare()
        a.assign("material", [1], E="200[GPa]", nu="0.3", rho="7850")
        a.assign("solid.fixed", [1])
        a.size("24[mm]")
        a.interface("eigen")
        study = a.science()["study"]
        with pytest.raises(Error, match="dimension"):
            a.edit("configure-eigen", study=study, modes=4, shift="1[s]")
        a.edit("configure-eigen", study=study, modes=4, shift="0[Hz]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        series = result["series"]
        expected = 1.8751**2/(2*math.pi)*math.sqrt(200e9*.05**2/(12*7850))
        frequencies = [entry["source"]["quantity"]["frequency_Hz"] for entry in series]
        print(expected, frequencies)
        assert len(series) == a.science()["eigen"]["modes"] == 4
        assert frequencies[0] == pytest.approx(expected, rel=.03)
        addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
        for i, row in enumerate(series):
            field, = row["fields"]
            assert field["axes"] == dict(mode=i+1, frequency_Hz=frequencies[i])
            query = dict(**addr, mesh=field["mesh"], field="mode_shape", checksum=field["hash"])
            with pytest.raises(Error, match="field-mismatch"):
                a.call("nodal-statistics", **query, frame=(i+1)%4)
            stats = a.call("nodal-statistics", **query, frame=i)
            assert stats["statistics"]["Magnitude"]["maximum"]["value"] > 0
            fixed = 0
            for start in range(0, stats["total"], 1024):
                samples = a.call("native-samples", **query, frame=i, start=start,
                                 count=min(1024, stats["total"]-start))
                rows = np.frombuffer(base64.b64decode(samples["binary"]), dtype="<f8").reshape(-1, 6)
                clamp = rows[abs(rows[:, 0]) < 1e-12]
                fixed += len(clamp)
                assert np.allclose(clamp[:, 3:], 0, atol=1e-12)
            assert fixed >= 4
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i, **addr))
            assert row["source"]["field_hash"].encode() in packet
