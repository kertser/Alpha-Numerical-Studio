"""3D counterpart of tests/test_migration.py, Elmer ModelPDE with a computed potential gradient."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


@pytest.mark.parametrize("charge,tolerance", [(1,1e-4),(-2,1e-3)])
@pytest.mark.parametrize("dimension", ["3D", "2D", "2Daxi"])
def test_ions(tmp_path, charge, tolerance, dimension):
    project = tmp_path/"ions"
    with Service.blank(project) as service:
        a = Author(service)
        if dimension == "3D":
            a.interface("cd")
            a.interface("tds")
            a.insert("block", w="1[mm]", d="40[um]", h="40[um]")
            ends, axis = (1,6), 0
        else:
            a.edit("component", dimension=dimension)
            for kind in (["cd", "tds"] if charge == 1 else ["tds", "cd"]):
                assert any(p["kind"] == kind and p["admitted"] for p in a.science()["physics"])
                a.interface(kind)
            a.insert("rectangle", w="40[um]", h="1[mm]")
            ends, axis = (2,3), 1
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="1[S/m]")
        for face, v, c in ((ends[0],"0","1"), (ends[1],"0.05","2")):
            a.assign("cd.pot", [face], phil0=v)
            a.assign("tds.conc", [face], c0=c)
        a.edit("assign", kind="tds.tp", build=a.shape["build"], variant="migration",
               fields=dict(D="1e-9[m^2/s]", Tm="298.15[K]", z=str(charge)))
        a.size("16[um]")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        field = next(r for r in result["fields"] if r["unit"] == "mol/m^3")
        query = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                     mesh=field["mesh"], field="concentration", checksum=field["hash"])
        total = a.call("nodal-statistics", **query)["total"]
        exponent = -charge*96485.33212*.05/(8.314462618*298.15)
        errors = []
        for start in range(0, total, 1024):
            data = a.call("native-samples", **query, start=start, count=min(1024, total-start))
            rows = np.frombuffer(base64.b64decode(data["binary"]), dtype="<f8").reshape(-1, 4)
            exact = 1+np.expm1(exponent*rows[:,axis]/.001)/np.expm1(exponent)
            errors.append(np.max(abs(rows[:,3]-exact)))
        print(charge, total, max(errors))
        assert max(errors) < tolerance
        verify_ion_flux(a, a.call("run", run=job["run"]), charge, axis)


def test_migration_contract(tmp_path):
    with Service.blank(tmp_path/"invalid") as service:
        a = Author(service)
        a.interface("tds")
        a.insert("block", w="1[mm]", d="40[um]", h="40[um]")
        a.prepare()

        def migration(z="1", temperature="298.15[K]"):
            return a.edit("assign", kind="tds.tp", build=a.shape["build"], variant="migration",
                          fields=dict(D="1e-9[m^2/s]", Tm=temperature, z=z))

        with pytest.raises(Error, match="electrolyte-interface-required"):
            migration()
        a.interface("cd")
        with pytest.raises(Error, match="stationary-required"):
            a.interface("time")
        for z in ("0", "-0.5"):
            with pytest.raises(Error, match="invalid-charge-number"):
                migration(z)
        with pytest.raises(Error, match="dimension"):
            migration(temperature="1[m]")
        with pytest.raises(Error, match="nonpositive"):
            migration(temperature="0[K]")
        a.assign("cd.pot", [1], phil0="0")
        a.assign("tds.conc", [6], c0="1")
        migration()
        assert "same faces" in str(a.science()["diagnostics"])
        a.assign("tds.reac", [1], k="0", R0="0")
        assert "prescribed electrolyte" in str(a.science()["diagnostics"])


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_section_admission(tmp_path, dimension):
    with Service.blank(tmp_path/"cell") as service:
        a = Author(service)
        a.edit("component", dimension=dimension)
        a.interface("tds")
        a.interface("cd")
        a.insert("rectangle", w="40[um]", h="1[mm]")
        a.prepare()
        view = a.science()
        specs = {item["kind"]: item for item in view["assignments"]}
        assert not {"cd.es", "cd.source", "tds.flux", "tds.esc", "tds.reac"} & specs.keys()
        law = specs["tds.tp"]
        assert law["variant"] == "migration"
        assert [f["key"] for f in law["fields"]] == ["D", "z", "Tm"]
        with pytest.raises(Error, match="migration-boundaries-required"):
            a.assign("tds.flux", [2], N0="0")
        with pytest.raises(Error, match="unsupported-"):
            a.interface("time")


def verify_ion_flux(a, job, charge, axis):
    result = job["result"]
    pe = -charge*96485.33212*.05/(8.314462618*298.15)
    expected = 1.e-6*pe*(1-1/np.expm1(pe))
    profiles = {}
    for name in ("ion_flux", "diffusive_flux", "migration_flux"):
        field = next(f for f in result["fields"] if f["name"] == name)
        assert field["unit"] == "mol/(m^2*s)"
        source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                      mesh=field["mesh"], field=name, checksum=field["hash"], name="xy"[axis], derived=True)
        start = [.00002]*3
        if axis == 1:
            start[2] = 0
        start[axis] = 0
        end = start.copy()
        end[axis] = .001
        report = a.call("evaluate-analysis", spec=dict(kind="profile", source=source,
                        start_m=start, end_m=end, count=65))["primary"]
        profiles[name] = np.array([r["value"] for r in report["samples"]])
    net = profiles["ion_flux"]
    print(charge, expected, net.min(), net.max(), np.max(abs(net/expected-1)))
    np.testing.assert_allclose(net, profiles["diffusive_flux"]+profiles["migration_flux"], atol=1.e-14)
    np.testing.assert_allclose(net, expected, rtol=.01)
