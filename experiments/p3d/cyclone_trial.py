"""Unqualified cyclone trial outside the gallery.

Reproduce the first mesh and attempt the flow solve with
python -m experiments.p3d.cyclone_trial .25 2.4
"""
import tempfile,sys
from pathlib import Path
from experiments.p3b2.test_science import Author,run_job
from studio.engineering.service import Service


if __name__ == "__main__":
    path=Path(tempfile.mkdtemp(prefix="p3d-cyclone-"))/"cyclone"
    print(path)
    with Service.blank(path) as s:
        a=Author(s)
        a.interface("spf")
        a.edit("parameters", rows=[dict(name="barrelR",expr="10[mm]"),dict(name="dip",expr="8[mm]"),dict(name="inflow",expr=sys.argv[1]+"[m/s]")])
        barrel=a.insert("cylinder",r="barrelR",h="18[mm]")
        cone=a.insert("cone",r="2.5[mm]",rtop="barrelR",z="-22[mm]",h="22[mm]")
        bin_=a.insert("cylinder",r="2.5[mm]",z="-26[mm]",h="4[mm]")
        side=a.insert("block",x="-22[mm]",y="barrelR-5[mm]",z="10[mm]",w="22[mm]",d="4[mm]",h="6[mm]")
        body=a.insert("union",input=[barrel,cone,bin_,side],interior=False)
        bore=a.insert("cylinder",r="4[mm]",z="18[mm]-dip",h="dip+1[mm]")
        jacket=a.insert("difference",input=[body],tools=[bore])
        stem=a.insert("cylinder",r="3[mm]",z="18[mm]-dip",h="dip+8[mm]")
        a.insert("union",input=[jacket,stem],interior=False)
        a.prepare()
        print(len(a.shape["entities"]["domain"]))
        faces=a.shape["entities"]["boundary"]
        inlet=[f["number"] for f in faces if abs(f["bounds"][3]+.022)<1e-8]
        outlet=[f["number"] for f in faces if abs(f["bounds"][2]-.026)<1e-8]
        print("ports",inlet,outlet)
        a.interface("stationary")
        a.assign("material",[1],rho="1.2",mu="1.8e-5[Pa*s]")
        a.assign("spf.inlet",inlet,U0="inflow")
        a.assign("spf.outlet",outlet,p0="0[Pa]")
        a.assign("mesh.size", hmax=sys.argv[2]+"[mm]", hmin=".8[mm]",hcurve=".4")
        v=a.science()
        print(v["diagnostics"])
        m=run_job(a,"generate-mesh",component=v["component"])
        print(m["result"]["stats"])
        j=run_job(a,"compute",study=v["study"],mesh=m["run"])
        print(j['result']['statistics']['pressure'])
