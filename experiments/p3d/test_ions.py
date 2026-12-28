"""3D counterpart of tests/test_migration.py, Elmer ModelPDE with a computed potential gradient."""
import base64

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service


@pytest.mark.parametrize("charge,tolerance", [(1,1e-4),(-2,1e-3)])
def test_ions(tmp_path, charge, tolerance):
    project = tmp_path/"ions"
    with Service.blank(project) as service:
        a = Author(service)
        a.interface("cd")
        a.interface("tds")
        a.insert("block", w="1[mm]", d="40[um]", h="40[um]")
        a.prepare()
        a.interface("stationary")
        a.assign("material", [1], sigma="1[S/m]")
        for face, v, c in ((1,"0","1"), (6,"0.05","2")):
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
            exact = 1+np.expm1(exponent*rows[:,0]/.001)/np.expm1(exponent)
            errors.append(np.max(abs(rows[:,3]-exact)))
        print(charge, total, max(errors))
        assert max(errors) < tolerance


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
