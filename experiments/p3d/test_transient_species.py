"""Advection and diffusion of one solute in an initially clean 40 mm duct."""
import pytest

from experiments.p3b2.test_science import Author, run_job
from experiments.p3d.test_transient_convection import heating_reference
from studio.engineering import science
from studio.engineering.service import Service


@pytest.mark.parametrize("variant", ["flow_galerkin", "flow_supg"])
def test_transient_species(tmp_path, variant):
    with Service.blank(tmp_path/"channel") as service:
        a = Author(service)
        a.interface("spf")
        a.interface("time")
        a.interface("tds")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.assign("material", [1], rho="1000", mu=".01")
        a.assign("spf.init", ux=".001", uy="0", uz="0", p0="1")
        a.assign("spf.inlet", [1], U0=".001")
        a.assign("spf.outlet", [6], p0="1[Pa]")
        a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2, 3, 4, 5], variant="slip")
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant=variant, fields=dict(D="1e-5[m^2/s]"))
        a.assign("tds.init", c0="0")
        a.assign("tds.conc", [1], c0="0")
        a.assign("tds.outflow", [6])
        a.assign("tds.reac", [1], k="0", R0="0.1[mol/(m^3*s)]")
        a.size("5[mm]")
        a.edit("configure-time", study=a.science()["study"], interval="5[s]", outputs=6, substeps=5, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
        verify_species(a, job)


def verify_species(a, job):
    for dim in ("2D", "2Daxi", "3D"):
        assert ("time" in science.study_options(["spf", "tds"], dim)) == (dim == "3D")
    frames = job["result"]["series"]
    assert len(frames) == 6
    for index, row in enumerate(frames):
        # Identical scalar PDE to the heated plug, with zero inlet and initial value.
        mean, outlet, derivative = heating_reference(5*(index+1))
        fields = {f["name"]: f for f in row["fields"]}

        def integrate(name, port=None):
            f = fields[name]
            src = dict(run=job["run"], revision=job["revision"], artifact=row["source"]["artifact"],
                       checksum=f["hash"], mesh=f["mesh"], frame=index, field=name,
                       name="x" if port else name, derived=bool(port))
            return a.call("evaluate-analysis", spec=dict(kind="integral", source=src, revolved=False,
                          level="boundary" if port else "domain", entities=[port] if port else []))

        assert integrate("concentration")["mean"] == pytest.approx(mean-300, abs=.003)
        if index not in (0, 5):
            continue
        totals = []
        for face in (1, 6):
            adv, diff, total = [integrate(key, face)["outward"]["value"]
                                for key in ("convective_flux", "diffusive_flux", "species_flux")]
            assert adv == pytest.approx(0 if face == 1 else outlet*1e-7, abs=5e-10)
            assert total == pytest.approx(adv + diff, abs=1e-15)
            totals.append(total)
        # FluxSolver is a projected nodal flux. Compare against source minus accumulation.
        assert sum(totals) == pytest.approx((.1-derivative)*4.e-6, rel=.04)


@pytest.mark.parametrize("removed", ["spf", "tds"])
def test_uncouple_flow(tmp_path, removed):
    with Service.blank(tmp_path/"uncoupled") as service:
        a = Author(service)
        a.interface("tds")
        a.interface("time")
        a.interface("spf")
        a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        a.prepare()
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant="flow_supg", fields=dict(D="1e-5[m^2/s]"))
        initial = a.science()
        node = next(n["node"] for n in a.snap["nodes"] if n["kind"] == "physics."+removed)
        a.edit("remove-input", node=node)
        view = a.science()
        assert view["time"] == initial["time"]
        assert view["study"] == initial["study"]
        assert removed in [entry["kind"] for entry in view["interfaces"]]
        if removed == "spf":
            assert "Set the diffusion coefficient and velocity" in str(view["diagnostics"])
            law = next(r for r in view["rows"] if r["kind"] == "tds.tp")
            assert law["fields"]["D"] == "1e-5[m^2/s]"
            a.assign("tds.tp", node=law["node"], D=law["fields"]["D"], ux="0", uy="0", uz="0")
            assert "Set the diffusion coefficient and velocity" not in str(a.science()["diagnostics"])
