import argparse
from contextlib import ExitStack
import json

import pytest

from studio.core.solver_storage import SolverError
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from tools import dev_host as host, development as dev


@pytest.fixture
def repository(monkeypatch, tmp_path):
    # These tests exercise a real short-lived Git repository without network or dependency installation.
    repo = tmp_path/"source"
    repo.mkdir()
    host.git(repo, "init")
    (repo/"tracked").write_text("candidate")
    host.git(repo, "add", "tracked")
    host.git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
    monkeypatch.setattr(host, "ROOT", repo)
    monkeypatch.setattr(host, "HOME", tmp_path/"studio"/"development")
    return dict(pin=host.git(repo, "rev-parse", "HEAD"), protocol=host.PROTOCOL)


def test_stage_isolated_and_dirty_refusal(repository):
    sha = repository["pin"]
    host.stage(sha, False, install=False)
    host.identity(host.folder("candidates")/sha, sha)
    with pytest.raises(FileExistsError):
        host.stage(sha, False, install=False)
    with pytest.raises(Error, match="candidate-mismatch"):
        host.identity(host.ROOT, "a"*40)
    with pytest.raises(Error, match="protocol-mismatch"):
        host.execute(dict(repository, protocol="other"))
    (host.ROOT/"tracked").write_text("work in progress")
    with pytest.raises(Error, match="dirty-checkout"):
        host.execute(dict(repository, action="stage"))
    assert (host.ROOT/"tracked").read_text() == "work in progress"


def test_projects_and_locked_writer(repository):
    def request(action, name, **extra):
        return host.execute(dict(repository, action=action, project=name, **extra))
    with pytest.raises(Error):
        request("new", "../outside")
    created = request("new", "Example")
    assert request("open", "Example") == created
    fork = request("copy", "Example", copy="Second")
    assert fork["project"] != created["project"]
    assert len(request("projects", "")) == 2
    path = host.folder("projects")/"Example"
    alias = path.parent/"Alias"
    alias.symlink_to(path, target_is_directory=True)
    for command, source, target in (("copy", "Alias", "Third"), ("copy", "Example", "Alias"),
                                     ("open", "Alias", ""), ("new", "Alias", ""), ("new", "Example", "")):
        with pytest.raises(Error):
            request(command, source, copy=target)
    assert not (path.parent/"Third").exists()
    assert request("open", "Example") == created
    with Service(path), ExitStack() as stack, pytest.raises(SolverError):
        host.clear(path, stack)
    with ExitStack() as stack:
        host.clear(path, stack)


def test_profile_validation_and_rollback(monkeypatch, tmp_path):
    active = dict(server="lab", checkout="/home/lab/old", pin="a"*40)
    with pytest.raises(ValueError):
        dev.invoke(dict(active, server="-oBad"), "check")
    with pytest.raises(ValueError):
        dev.invoke(dict(active, checkout="/x;exit"), "check")
    calls = []
    def check(profile, action="check"):
        calls.append(action)
        return dict(installed=["b"*40], candidate_root="/home/lab/installs")
    monkeypatch.setattr(dev, "check", check)
    monkeypatch.setattr(dev, "PROFILES", tmp_path)
    file = tmp_path/"lab.json"
    dev.save(file, active, True)
    with pytest.raises(FileExistsError):
        dev.save(file, active, True)
    args = argparse.Namespace(profile="lab", pin="b"*40, action="activate")
    dev.perform(args)
    assert json.loads(file.read_text())["pin"] == args.pin
    args.action = "rollback"
    dev.perform(args)
    assert json.loads(file.read_text())["pin"] == active["pin"]
    assert calls.count("activate") == 4


def test_rejected_ssh_identity_is_not_saved(monkeypatch, tmp_path):
    import subprocess

    def failed(command, **kwargs):
        assert command[0] == "ssh" and "StrictHostKeyChecking=yes" in command and "BatchMode=yes" in command
        assert "-a" in command and "ClearAllForwardings=yes" in command
        return subprocess.CompletedProcess(command, 255, stderr="Host key verification failed")

    monkeypatch.setattr(dev, "PROFILES", tmp_path)
    monkeypatch.setattr(subprocess, "run", failed)
    args = argparse.Namespace(profile="lab", pin="a"*40, action="profile", server="lab", checkout="/work")
    with pytest.raises(RuntimeError, match="Host key verification failed"):
        dev.perform(args)
    assert not (tmp_path/"lab.json").exists()
