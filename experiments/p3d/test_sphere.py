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

if __name__ == "__main__":
    from pathlib import Path
    import sys
    with Service.blank(Path(sys.argv[1])) as service:
        a = Author(service)
        small, large = setup(a)
        a.size("0.12[m]")
        print(a.base, *small, *large)
