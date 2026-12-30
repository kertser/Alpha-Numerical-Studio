"""Guard the hosted workflow boundaries and the verification suite inputs."""
import json
import re
from pathlib import Path

import yaml

from conftest import SOLVERS

ROOT = Path(__file__).resolve().parents[1]


def workflow(name):
    return yaml.load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_workflows_keep_untrusted_code_on_hosted_read_only_runners():
    fast = workflow("source-checks.yml")
    extended = workflow("extended-verification.yml")
    assert set(fast["on"]) == {"pull_request", "push", "workflow_dispatch"}
    assert set(extended["on"]) == {"schedule", "workflow_dispatch", "push"}
    assert extended["on"]["push"]["branches"] == ["verification/**"]
    assert set(fast["jobs"]["quality-gate"]["needs"]) == {"source", "documentation", "secrets", "engineering"}
    assert fast["jobs"]["quality-gate"]["if"] == "always()"
    for config in (fast, extended):
        assert config["permissions"] == {"contents": "read"}
        for job in config["jobs"].values():
            assert "self-hosted" not in job["runs-on"]
            assert "permissions" not in job
            for step in job["steps"]:
                if uses := step.get("uses"):
                    assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", uses), uses
                    if uses.startswith("actions/checkout@"):
                        assert step["with"]["persist-credentials"] == "false"


def test_verification_matrix_uses_known_solvers_and_existing_tests():
    suites = json.loads((ROOT / "tools/verification/suites.json").read_text(encoding="utf-8"))
    extended = workflow("extended-verification.yml")
    assert set(extended["jobs"]["verify"]["strategy"]["matrix"]["suite"]) == set(suites) - {"core"}
    assert suites["fem"]["solvers"] == ["elmer"]
    assert suites["cfd"]["solvers"] == ["openfoam"]
    for suite in suites.values():
        assert set(suite["solvers"]) <= set(SOLVERS)
        assert suite["tests"]
        for node in suite["tests"]:
            assert (ROOT / node.split("::", 1)[0]).is_file(), node


def test_packaging_runs_only_on_trusted_refs_and_uploads_review_evidence():
    config = workflow("packaging.yml")
    assert set(config["on"]) == {"push", "workflow_dispatch"}
    assert config["on"]["push"]["branches"] == ["packaging/**"]
    assert config["permissions"] == {"contents": "read"}
    for job in config["jobs"].values():
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/upload-artifact@"):
                paths = step["with"]["path"].splitlines()
                assert all("artifacts/" not in path and Path(path).suffix in {".json", ".md", ".log", ".txt"}
                           for path in paths)


def test_manager_maintenance_uses_only_current_workflow_artifacts():
    review = workflow("manager-review.yml")
    job = review["jobs"]["windows-maintenance"]
    assert job["needs"] == "packages" and job["runs-on"] == "windows-2025"
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    assert "environment" not in job
    fetch, check = job["steps"][-2:]
    assert "GITHUB_RUN_ID" in fetch["run"] and "Manager-Windows-x64-$env:GITHUB_SHA" in fetch["run"]
    assert "GH_TOKEN" in fetch["env"] and "env" not in check
    assert "tools/verification/windows_manager.py" in check["run"]
