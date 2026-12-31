"""Project reports keep precise plot and analysis versions over archived results."""

import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering.contracts import Error, uid
from studio.engineering.service import Service


def test_project_report_retains_saved_queries(tmp_path):
    root = tmp_path / "report"
    report_id, line_id, mean_id = uid(), uid(), uid()
    with Service.blank(root) as service:
        author = Author(service)
        author.heat()
        view = author.science()
        mesh = run_job(author, "generate-mesh", component=view["component"])
        job = run_job(author, "compute", study=view["study"], mesh=mesh["run"])
        result = job["result"]
        field = next(item for item in result["fields"] if item["name"] == "temperature")
        source = dict(run=job["run"], artifact=result["source"]["artifact"], revision=job["revision"],
                      mesh=field["mesh"], field="temperature", name="temperature",
                      checksum=field["hash"], derived=False)
        line = dict(kind="profile", source=source, start_m=[0,.005,.005], end_m=[.04,.005,.005], count=11)
        mean = dict(kind="integral", source=source, level="domain", entities=[], revolved=False)
        author.call("save-analysis", key=uid(), analysis=line_id, previous=0, title="Along the wall", spec=line)
        author.call("save-analysis", key=uid(), analysis=mean_id, previous=0, title="Wall mean", spec=mean)
        plotted = author.call("save-plot", **source, key=uid(), previous=0,
                              display=dict(title="Thermal surface", palette="Cividis"))
        figure = dict(plot=plotted["plot"], version=1)
        sections = [dict(analysis=line_id, version=1), figure, dict(analysis=mean_id, version=1)]
        request = dict(key=uid(), report=report_id, previous=0, title="Temperature review", sections=sections)
        saved = author.call("save-project-report", **request)
        assert saved["version"] == 1
        assert author.call("save-project-report", **request) == saved
        with pytest.raises(Error, match="duplicate-report-section"):
            author.call("save-project-report", **dict(request, key=uid(), report=uid(), sections=sections[:1]*2))
        with pytest.raises(Error, match="plot-unavailable"):
            author.call("save-project-report", **dict(request, key=uid(), report=uid(), sections=[dict(figure, version=3)]))
        author.call("save-plot", **source, key=uid(), previous=1, display=dict(title="Changed scale"))
        author.call("save-analysis", key=uid(), analysis=line_id, previous=1, title="Revised path", spec=dict(line, count=17))
        author.call("remove-analysis", key=uid(), analysis=mean_id, previous=1)
        with pytest.raises(Error, match="report-section-changed"):
            author.call("save-project-report", **dict(request, key=uid(), report=uid()))
        with pytest.raises(Error, match="stale-report"):
            author.call("save-project-report", **dict(request, key=uid()))
        saved = author.call("save-project-report", **dict(request, key=uid(), previous=1, sections=sections[::-1]))
        assert saved["version"] == 2
    with Service(root) as service:
        author = Author(service)
        reopened = author.call("project-reports", report=report_id)
        assert reopened == saved
        assert [s["title"] for s in reopened["sections"]] == ["Wall mean", "Thermal surface", "Along the wall"]
        section = reopened["sections"][1]
        assert section["plot"] == plotted["plot"] and section["version"] == 1
        archived = author.call("project-plots", entry=figure)
        assert archived["display"] == plotted["display"]
        assert archived["source"]["artifact"] == source["artifact"]
        assert reopened["sections"][2]["spec"]["count"] == 11
        reports = author.call("project-reports")["reports"]
        assert len(reports) == 1 and reports[0]["count"] == 3
        a, b = [author.call("evaluate-analysis", spec=s["spec"]) for s in reopened["sections"] if "analysis" in s]
        assert a["mean"] > 290
        assert len(b["primary"]["samples"]) == 11
        author.call("remove-project-report", key=uid(), report=report_id, previous=2)
        assert not author.call("project-reports")["reports"]
