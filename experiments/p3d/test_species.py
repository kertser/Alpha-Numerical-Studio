"""Independent 3D diffusion, prescribed convection and reaction controls."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


def test_diffusion(tmp_path):
    project = tmp_path/"channel"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="1[m]", d="0.1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.size("0.05[m]")
        a.assign("tds.init", c0="0")
        a.assign("tds.conc", [1], c0="1[mol/m^3]")
        end = a.assign("tds.conc", [6], c0="0")
        with pytest.raises(Error, match="dimension"):
            a.assign("tds.tp", D="1[m/s]", ux="0", uy="0", uz="0")
        tp = a.assign("tds.tp", D="1e-6[m^2/s]", ux="0", uy="0", uz="0")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        assert not view["required"]
        mesh = run_job(a, "generate-mesh", component=view["component"])

        def solve():
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            return run_job(a, "compute", study=view["study"], mesh=mesh["run"])

        first = solve()
        # c = 1-x, velocity u in +x, R = u dc/dx
        a.assign("tds.tp", node=tp, D="1e-6", ux="1e-6", uy="0", uz="0")
        reaction = a.assign("tds.reac", [1], k="0", R0="-1e-6")
        forced = solve()
        a.assign("tds.reac", [1], node=reaction, k="1e-6[1/s]", R0="1e-6")
        assert any("Galerkin" in d for d in a.science()["diagnostics"])
        a.edit("assign", node=tp, kind="tds.tp", build=a.shape["build"], variant="galerkin",
               fields=dict(D="1e-6", ux="0", uy="0", uz="0"))
        a.assign("tds.conc", [6], node=end, c0="1")
        reacted = solve()
    with Service(project) as service:
        a = Author(service)
        for job in (first, forced, reacted):
            result = a.call("run", run=job["run"])["result"]
            field, = result["fields"]
            assert field["unit"] == "mol/m^3"
            addr = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"])
            query = dict(**addr, mesh=field["mesh"], field="concentration", checksum=field["hash"])
            total = a.call("nodal-statistics", **query)["total"]
            errors = []
            for start in range(0, total, 1024):
                data = a.call("native-samples", **query, start=start, count=min(1024, total-start))
                rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
                expected = 1 if job is reacted else 1-rows[:, 0]
                errors.append(np.max(abs(rows[:, 3]-expected)))
            print(max(errors), flush=True)
            assert max(errors) < 1e-6
            assert field["hash"].encode() in render_data(service, Scene(version=1, project=service.project, op="scene", **addr))


def test_fluxes(tmp_path):
    with Service.blank(tmp_path/"transfer") as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="1[m]", d="0.1[m]", h="0.1[m]")
        a.prepare()
        a.interface("stationary")
        a.size("0.08[m]")
        tp = a.assign("tds.tp", D="1e-6", ux="0", uy="0", uz="0")
        a.assign("tds.conc", [1], c0="1")
        a.assign("tds.sym", [2])
        view = a.science()
        mesh = run_job(a, "generate-mesh", component=view["component"])
        def profile(slope):
            assert not a.science()["diagnostics"], a.science()["diagnostics"]
            job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
            result = job["result"]
            field, = result["fields"]
            query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                         mesh=field["mesh"], field="concentration", checksum=field["hash"])
            total = a.call("nodal-statistics", **query)["total"]
            for start in range(0, total, 1024):
                packet = a.call("native-samples", **query, start=start, count=min(1024, total-start))
                rows = np.frombuffer(base64.b64decode(packet["binary"]), dtype="<f8").reshape(-1, 4)
                error = np.max(np.abs(rows[:, 3]-(1+slope*rows[:, 0])))
                print(slope, error, flush=True)
                assert error < 1e-6
        flux = a.assign("tds.flux", [6], N0="1e-6[mol/(m^2*s)]")
        profile(1)
        # D dc/dx = kc (cb - c(L)), kc = D/L and cb = 2.
        a.edit("assign", node=flux, build=a.shape["build"], kind="tds.flux", numbers=[6],
               variant="mt", fields=dict(kc="1e-6[m/s]", cb="2"))
        profile(.5)
        a.edit("remove-input", node=flux)
        a.assign("tds.tp", node=tp, D="1e-6", ux="1e-5", uy="0", uz="0")
        a.assign("tds.outflow", [6])
        profile(0)


@pytest.mark.parametrize("scheme,first", [("flow_supg", "spf"), ("flow_galerkin", "tds")])
def test_flow_transport(tmp_path, scheme, first):
    """A uniform inlet and slip walls give u=.001. R=u dc/dx balances c=1-25x."""
    project = tmp_path/"transport"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface(first)
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        build = a.shape["build"]
        if first == "tds":
            with pytest.raises(Error, match="flow-interface-required"):
                a.edit("assign", kind="tds.tp", build=build, variant=scheme, fields={"D":"1e-5"})
        a.interface("tds" if first == "spf" else "spf")
        a.edit("configure-flow", formulation="stokes")
        a.assign("material", [1], rho="1000", mu="0.01")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=build, numbers=[2,3,4,5], variant="slip")
        a.assign("tds.conc", [1], c0="1")
        a.assign("tds.conc", [6], c0="0")
        a.assign("tds.reac", [1], k="0", R0="-0.025[mol/(m^3*s)]")
        a.size("5[mm]")
        a.interface("stationary")
        assert "computed velocity" in str(a.science()["diagnostics"])
        a.edit("assign", kind="tds.tp", build=build, variant=scheme, fields={"D":"1e-5[m^2/s]"})
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        for end in ("minimum", "maximum"):
            assert result["statistics"]["velocity"]["x"][end] == pytest.approx(.001, rel=1e-6)
        field = result["fields"][0]
        assert field["unit"] == "mol/m^3"
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="concentration", checksum=field["hash"])
        total = a.call("nodal-statistics", **query)["total"]
        for start in range(0, total, 1024):
            data = a.call("native-samples", **query, start=start, count=min(1024, total-start))
            rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
            error = np.max(abs(rows[:, 3]-(1-25*rows[:, 0])))
            print(scheme, error)
            assert error < 1e-6
