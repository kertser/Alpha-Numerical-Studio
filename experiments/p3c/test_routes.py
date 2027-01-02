"""Manual commands through native Gmsh, Elmer, particle tracing and durable replay."""
import pytest
from experiments.p3b2.test_science import Author, run_job
from studio.engineering.service import Service
from studio.engineering.contracts import Error


@pytest.mark.parametrize("kind", ["solid", "spf"])
def test_stationary(tmp_path, kind):
    folder = tmp_path/kind
    with Service.blank(folder) as service:
        a = Author(service)
        a.interface(kind)
        # Heat now couples to both routes. A direct fluid–structure pair is still unsupported.
        with pytest.raises(Error, match="unsupported-combination"):
            a.interface("spf" if kind == "solid" else "solid")
        a.insert("block", w="0.04[m]", d="0.01[m]", h="0.01[m]")
        a.prepare()
        def end(x):
            return [b["number"] for b in a.shape["entities"]["boundary"]
                    if max(abs(b["bounds"][i]-x) for i in (0, 3)) < 1e-9]
        a.interface("stationary")
        if kind == "solid":
            a.assign("material", [1], E="100[GPa]", nu="0", rho="7800")
            a.assign("solid.fixed", end(0))
            a.assign("solid.bload", end(.04), Fx="1[MPa]", Fy="0", Fz="0")
        else:
            a.assign("material", [1], rho="1000", mu="0.01")
            a.assign("spf.inlet", end(0), U0="0.001")
            a.assign("spf.outlet", end(.04), p0="0")
            a.edit("configure-trace", release=dict(x=.01, y=.005, z=.005, duration=40., step=.25))
        a.size("1.35[mm]" if kind == "spf" else "2[mm]")
        info = a.science()
        assert not info["diagnostics"], info["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=info["component"])
        row = run_job(a, "compute", study=info["study"], mesh=mesh["run"])
    verify_reopened(folder, kind, mesh, row)


def verify_reopened(folder, kind, mesh, row):
    with Service(folder) as service:
        a = Author(service)
        result = a.call("run", run=row["run"])["result"]
        assert result == row["result"]
        assert result["source"]["mesh_hash"] == mesh["result"]["artifact"]
        assert result["convergence"] == "converged"
        from web.scene import Scene, render_data
        packet = render_data(service, Scene(version=1, op="scene", project=service.project, revision=row["revision"],
                                            run=row["run"], artifact=result["source"]["artifact"]))
        assert result["source"]["field_hash"].encode() in packet
        for field in result["fields"]:
            query = dict(run=row["run"], revision=row["revision"], artifact=result["source"]["artifact"],
                         mesh=field["mesh"], field=field["name"], checksum=field["hash"], start=0, count=1)
            read = a.call("native-samples", **query)
            assert read["shape"] == [1, 3 + (len(field["components"]) or 1)]
            with pytest.raises(Error, match="field-mismatch"):
                a.call("native-samples", **dict(query, checksum="0"*64))
        stats = result["statistics"]
        if kind == "solid":
            assert stats["displacement"]["x"]["maximum"] == pytest.approx(.04*1e6/1e11, rel=1e-5)
            assert stats["stress"]["xx"]["minimum"] == pytest.approx(1e6, rel=1e-4)
        else:
            assert a.science()["particle"]["x"] == .01
            assert stats["velocity"]["x"]["maximum"] == pytest.approx(.002096, rel=.08)
            path = result["trajectory"]
            assert path["summary"]["termination_status"] == "outlet"
            assert path["summary"]["final_x"] == pytest.approx(.04, abs=1e-7)
            assert path["summary"]["residence_time"] == pytest.approx(.03/.002096, rel=.08)
