"""Project reports preserve exact saved analysis queries and their order."""

import time

from .contracts import ProjectPlotReference, RemoveProjectReport, decode, encode, require
from .plots import plot_summary, saved_definition
from .storage import event


def prepare(db):
    db.execute("""CREATE TABLE IF NOT EXISTS project_reports (
        id TEXT PRIMARY KEY, version INTEGER NOT NULL, active INTEGER NOT NULL,
        title TEXT NOT NULL, sections TEXT NOT NULL, modified REAL NOT NULL)""")


def record(row, include_sections=False):
    entry = dict(report=row["id"], version=row["version"], title=row["title"], modified=row["modified"])
    sections = decode(row["sections"])
    return dict(entry, sections=sections) if include_sections else dict(entry, count=len(sections))


def read(db, report):
    if report:
        row = db.execute("SELECT * FROM project_reports WHERE id=? AND active=1", (report,)).fetchone()
        require(row is not None, "report-unavailable")
        return record(row, include_sections=True)
    return dict(reports=[record(row) for row in db.execute(
        "SELECT * FROM project_reports WHERE active=1 ORDER BY modified DESC, id")])


def save(db, cmd):
    row = db.execute("SELECT * FROM project_reports WHERE id=?", (cmd.report,)).fetchone()
    version = row["version"] if row else 0
    require(cmd.previous == version and (row is None or row["active"]), "stale-report", current=version)
    now = time.time()
    if isinstance(cmd, RemoveProjectReport):
        require(row is not None, "report-unavailable")
        db.execute("UPDATE project_reports SET active=0,version=?,modified=? WHERE id=?",
                   (version+1, now, cmd.report))
        event(db, "report-removed", "owner", report=cmd.report, version=version+1)
        return dict(report=cmd.report, version=version+1)

    title = cmd.title.strip()
    require(title, "report-title-required")
    if row is None:
        require(db.execute("SELECT COUNT(*) FROM project_reports WHERE active=1").fetchone()[0] < 48,
                "report-limit")
    previous = {("plot" if "plot" in item else "analysis", item.get("plot") or item.get("analysis"), item["version"]): item
                for item in decode(row["sections"])} if row else {}
    keys = [("plot", item.plot, item.version) if isinstance(item, ProjectPlotReference)
            else ("analysis", item.analysis, item.version) for item in cmd.sections]
    require(len(set(keys)) == len(keys), "duplicate-report-section")
    sections = []
    for key in keys:
        item = previous.get(key)
        kind, identifier, section_version = key
        if item is None and kind == "plot":
            address, display = saved_definition(db, cmd.project, identifier, section_version)
            item = plot_summary(identifier, section_version, address, display)
        elif item is None:
            analysis = db.execute("SELECT title,spec FROM analyses WHERE id=? AND version=? AND active=1",
                                  (identifier, section_version)).fetchone()
            require(analysis is not None, "report-section-changed", analysis=identifier, version=section_version)
            item = dict(analysis=identifier, version=section_version, title=analysis["title"], spec=decode(analysis["spec"]))
        sections.append(item)
    db.execute("""INSERT INTO project_reports VALUES (?,?,1,?,?,?) ON CONFLICT(id) DO UPDATE SET
                  version=excluded.version,title=excluded.title,sections=excluded.sections,modified=excluded.modified""",
               (cmd.report, version+1, title, encode(sections), now))
    event(db, "report-saved", "owner", report=cmd.report, version=version+1)
    return dict(report=cmd.report, version=version+1, title=title, sections=sections, modified=now)
