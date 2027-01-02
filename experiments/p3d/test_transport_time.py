"""Analytical decay and transient CFD to a passive particle through persisted frames."""
import math

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from web.scene import Scene, render_data


@pytest.mark.parametrize("kind", ["tds", "spf"])
def test_transport(tmp_path, kind):
    run_transport(tmp_path, kind, "3D")


@pytest.mark.parametrize("dimension", ["2D", "2Daxi"])
def test_section_decay(tmp_path, dimension):
    run_transport(tmp_path, "tds", dimension)


def run_transport(tmp_path, kind, dimension):
    project = tmp_path/kind
    with Service.blank(project) as service:
        a = Author(service)
        if dimension != "3D":
            a.edit("component", dimension=dimension)
        a.interface(kind)
        if dimension == "3D":
            a.insert("block", w="40[mm]", d="10[mm]", h="10[mm]")
        else:
            a.insert("rectangle", w="40[mm]", h="10[mm]")
        a.prepare()
        a.interface("time")
        a.size("5[mm]")
        if kind == "tds":
            a.edit("assign", build=a.shape["build"], kind="tds.tp", variant="galerkin",
                   fields=dict(D="1e-6", ux="0", uy="0", **({"uz": "0"} if dimension == "3D" else {})))
            a.assign("tds.init", c0="1[mol/m^3]")
            a.assign("tds.reac", [1], k="1[1/s]", R0="0")
        else:
            a.assign("material", [1], rho="1000", mu="0.01")
            a.assign("spf.init", ux="0.001", uy="0", uz="0", p0="1")
            a.assign("spf.inlet", [1], U0="0.001[m/s]")
            a.assign("spf.outlet", [6], p0="1[Pa]")
            a.edit("assign", kind="spf.wall", build=a.shape["build"], numbers=[2, 3, 4, 5], variant="slip")
            a.edit("configure-trace", release=dict(x=.01, y=.005, z=.005, duration=1., step=.01))
        a.edit("configure-time", study=a.science()["study"], interval="0.1[s]", outputs=5,
               substeps=5 if kind=="tds" else 1, bdf="2")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=view["study"], mesh=mesh["run"])
    with Service(project) as service:
        a = Author(service)
        result = a.call("run", run=job["run"])["result"]
        assert len(result["series"]) == 5
        for i, row in enumerate(result["series"]):
            t = row["source"]["quantity"]["time_s"]
            assert t == pytest.approx(.1*(i+1))
            if kind == "tds":
                actual = row["statistics"]["concentration"]["concentration"]
                expected = math.exp(-t)
            else:
                actual = row["statistics"]["velocity"]["x"]
                expected = .001
            print(kind, t, actual["minimum"], actual["maximum"])
            for key in ("minimum", "maximum"):
                assert actual[key] == pytest.approx(expected, rel=.003 if kind=="tds" else 1e-5)
            packet = render_data(service, Scene(version=1, project=service.project, op="scene", frame=i,
                                 revision=job["revision"], run=job["run"], artifact=result["source"]["artifact"]))
            assert row["source"]["field_hash"].encode() in packet
        if kind == "tds":
            first = next(f for f in result["series"][0]["fields"] if f["name"] == "concentration")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          mesh=first["mesh"], checksum=first["hash"], frame=0, field=first["name"],
                          name=first["name"], derived=False)
            address = {key: value for key, value in source.items() if key not in ("name", "derived")}
            scope = a.call("nodal-statistics", **address)["integration"]
            assert scope["history_axis"] == "time"
            revolved = dimension == "2Daxi"
            last_x = [int(entity) for entity, bounds in scope["bounds_m"]["boundary"].items()
                      if all(abs(point[0] - .04) < 1e-10 for point in bounds)]
            assert len(last_x) == 1
            domain_measure, boundary_measure = {
                "3D": (4e-6, 1e-4), "2D": (4e-4, .01), "2Daxi": (math.pi*.04**2*.01, 2*math.pi*.04*.01),
            }[dimension]
            for level, entities, measure, reduction in (
                ("domain", [], domain_measure, "integral"), ("boundary", last_x, boundary_measure, "mean"),
            ):
                spec = dict(kind="integral", level=level, entities=entities, revolved=revolved, source=source)
                direct = a.call("evaluate-analysis", spec=spec)
                history = a.call("evaluate-analysis", spec=dict(spec, history_axis="time", reduction=reduction))
                assert history["integration"]["measure"] == pytest.approx(measure)
                assert history["samples"][0]["value"] == pytest.approx(direct[reduction], rel=1e-11)
                for j, row in enumerate(history["samples"], 1):
                    scale = measure if reduction == "integral" else 1.
                    assert row["value"] == pytest.approx(scale*math.exp(-j/10), rel=.003)
                    record = result["series"][j-1]["fields"][0]
                    assert row["source"]["evaluation"]["checksum"] == record["hash"]
        if kind == "tds" and dimension == "3D":
            first = result["series"][0]["fields"][0]
            formula = dict(kind="integral", level="domain", entities=[], revolved=False, history_axis="time",
                           reduction="mean", expression="2*concentration + value*x/40[mm]", source=source)
            expression_run = a.call("evaluate-analysis", spec=formula)
            assert expression_run["expression"]["unit"] == "mol/m^3"
            for j, row in enumerate(expression_run["samples"], 1):
                assert row["value"] == pytest.approx(2.5*math.exp(-j/10), rel=.003)
                field_hash = result["series"][j-1]["fields"][0]["hash"]
                assert row["expression"]["inputs"] == {"concentration": field_hash, "value": field_hash}
            with pytest.raises(Error, match="integration-expression"):
                a.call("evaluate-analysis", spec=dict(formula, expression="value + 1[Pa]"))
            group = dict(kind="integral", level="domain", entities=[], revolved=False, source=source,
                         expressions=["2*concentration", "x", "value*x"])
            integrated = a.call("evaluate-analysis", spec=group)
            assert integrated["measure"] == pytest.approx(4e-6)
            assert integrated["source"]["artifact"] == source["artifact"]
            rows = integrated["expression_results"]
            assert [row["expression"]["unit"] for row in rows] == ["mol/m^3", "m", "mol/(m^2)"]
            assert [row["expression"]["inputs"] for row in rows] == [
                {"concentration": first["hash"]}, {}, {"value": first["hash"]},
            ]
            assert [row["mean"] for row in rows] == pytest.approx(
                [2*math.exp(-.1), .02, .02*math.exp(-.1)], rel=.003)
            assert [row["integral"] for row in rows] == pytest.approx([row["mean"]*4e-6 for row in rows], rel=1e-12)
            last = result["series"][-1]["fields"][0]
            reused = a.call("evaluate-analysis", spec=dict(group, source=dict(source, frame=4, checksum=last["hash"])))
            assert reused["expression_results"][0]["expression"]["inputs"] == {"concentration": last["hash"]}
            assert reused["expression_results"][0]["mean"] == pytest.approx(2*math.exp(-.5), rel=.003)
            assert reused["expression_results"][1]["integral"] == pytest.approx(rows[1]["integral"], rel=1e-12)
            history = a.call("evaluate-analysis", spec=dict(group, history_axis="time", reduction="mean"))
            assert history["expression_group"] == [{"text": text, "unit": row["expression"]["unit"]}
                                                   for text, row in zip(group["expressions"], rows, strict=True)]
            assert history["samples"][0]["expression_results"] == rows
            for j, sample in enumerate(history["samples"], 1):
                checksums = result["series"][j-1]["fields"][0]["hash"]
                readings = sample["expression_results"]
                assert sample["source"]["evaluation"]["checksum"] == checksums
                assert sample["source"]["artifact"] == source["artifact"]
                assert [row["expression"]["inputs"] for row in readings] == [
                    {"concentration": checksums}, {}, {"value": checksums}]
                assert [row["mean"] for row in readings] == pytest.approx(
                    [2*math.exp(-j/10), .02, .02*math.exp(-j/10)], rel=.003)
                assert all(row["integral"] == pytest.approx(row["mean"]*4e-6) for row in readings)
                assert sample["value"] == readings[0]["mean"]
            with pytest.raises(Error, match="integration-expression"):
                a.call("evaluate-analysis", spec=dict(group, expressions=["x", "value + 1[Pa]"]))
            reading = a.call("evaluate-analysis", spec=dict(kind="profile", history_axis="time", start_m=[.02, .005, .005],
                source=dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                            mesh=first["mesh"], checksum=first["hash"], frame=0, field="concentration",
                            name="concentration", derived=False)))
            assert [row["coordinate"] for row in reading["samples"]] == pytest.approx([.1, .2, .3, .4, .5])
            assert [row["value"] for row in reading["samples"]] == pytest.approx(
                [math.exp(-i / 10) for i in range(1, 6)], rel=.003)
            assert reading["time_statistics"]["integral"] == pytest.approx(math.exp(-.1) - math.exp(-.5), rel=.003)
        if kind == "spf":
            first = next(f for f in result["series"][0]["fields"] if f["name"] == "pressure")
            source = dict(run=job["run"], revision=job["revision"], artifact=result["source"]["artifact"],
                          mesh=first["mesh"], checksum=first["hash"], frame=0, field="pressure",
                          name="pressure", derived=False)
            expression = a.call("evaluate-analysis", spec=dict(kind="integral", level="domain", entities=[],
                revolved=False, expression="pressure+0.5*1000[kg/m^3]*velocity_x^2", source=source))
            assert expression["mean"] == pytest.approx(1.0005, rel=1e-6)
            assert expression["expression"]["unit"] == "Pa"
            assert len(set(expression["expression"]["inputs"].values())) == 2
            trajectory = result["trajectory"]
            assert trajectory["time_s"][0] == pytest.approx(.1)
            assert trajectory["time_s"][-1] == pytest.approx(.5)
            assert trajectory["position_m"][-1][0] == pytest.approx(.0104, abs=1e-8)
            assert trajectory["summary"]["termination_status"] == "end_of_data"


def test_archived_time_statistics_nonuniform_and_offset():
    from studio.engineering.fields import time_statistics

    def ramp(offset):
        return time_statistics([dict(coordinate=t, value=t - 2 + offset) for t in (1., 1.25, 3.)])

    stats = ramp(0.)
    assert stats["mean"] == pytest.approx(0)
    assert stats["integral"] == pytest.approx(0)
    assert stats["rms"] == pytest.approx(1 / math.sqrt(3))
    assert ramp(1e6)["standard_deviation"] == pytest.approx(1 / math.sqrt(3))
    assert ramp(2.)["integral"] == pytest.approx(4.)


def test_sampled_line_statistics_do_not_bridge_missing_values():
    from studio.engineering.fields import line_statistics

    rows = [dict(distance_m=x, value=3*x-1, difference=2.) for x in (0., .2, .4, 2.)]
    stats = line_statistics(rows, "temperature")
    assert stats["length_m"] == 2.
    assert stats["integral"] == pytest.approx(4.)
    assert stats["mean"] == pytest.approx(2.)
    assert stats["rms"] == pytest.approx(math.sqrt(7))
    assert stats["standard_deviation"] == pytest.approx(math.sqrt(3))
    assert line_statistics(rows, "temperature", "difference")["rms"] == pytest.approx(2)
    assert line_statistics(rows, "sound_level") is None
    assert line_statistics(rows[:1], "temperature") is None
    rows[1]["value"] = None
    assert line_statistics(rows, "temperature") is None


def test_absolute_profile_statistics_resolve_zero_crossings():
    from studio.engineering.fields import line_statistics

    for scale in (1., 1e200, 1e-200):
        rows = [dict(distance_m=x, difference=scale*(3*x-1)) for x in (0., .2, .4, 2.)]
        stats = line_statistics(rows, "temperature", "difference")
        # Exact absolute area of two triangles divided by the length, 2.
        assert stats["mean_absolute"]/scale == pytest.approx(13/6)
        assert stats["max_absolute"]/scale == pytest.approx(5.)
        assert stats["max_absolute_index"] == 3
        assert stats["max_absolute_m"] == 2.
    zero = [dict(distance_m=i, value=y) for i, y in enumerate((-0., 0., -0.))]
    assert line_statistics(zero, "temperature")["mean_absolute"] == 0.
    zero[1]["value"] = None
    assert line_statistics(zero, "temperature") is None
