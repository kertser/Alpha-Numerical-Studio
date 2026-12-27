"""After closing the disposable SSH project, verify the original and the independent copy."""
import json
import sys
from pathlib import Path

from experiments.p3b1.test_model import Editor
from studio.engineering.contracts import digest
from studio.engineering.service import Service


def check(service, record):
    editor = Editor(service)
    feature = record["import"]["node"]
    data = service.original_cad(service.project, editor.base, feature)
    assert len(data) == record["receipt"]["size"]
    assert digest(data) + ".step" == record["receipt"]["name"]
    rebuilt = editor.build()
    assert rebuilt["topology"] == record["topology"]
    assert rebuilt["imports"] == [record["import"]]
    return dict(revision=editor.base, bytes=len(data), sha256=digest(data), topology=rebuilt["topology"])


if __name__ == "__main__":
    project, copy, report = sys.argv[1:]
    record = json.loads(Path(report).read_text())
    with Service(project) as service:
        original = check(service, record)
        assert original["revision"] == record["revision"]
        with service.fork(copy, record["revision"]) as fork:
            assert service.project != fork.project and fork.lineage["project"] == service.project
            print(json.dumps(dict(reopened=original, independent_copy=check(fork, record)), indent=2))
