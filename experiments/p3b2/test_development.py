import argparse
from contextlib import ExitStack
import json
import os

import pytest

from studio.core.solver_storage import SolverError
from studio.engineering.contracts import Error
from studio.engineering.service import Service
from studio.engineering.storage import WINDOW, event
from experiments.p3b1.test_model import Editor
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
    # Checkpoint and lock bookkeeping must not make the project appear edited.
    stamp = created["modified"] + 60
    os.utime(path/"project.sqlite", (stamp, stamp))
    assert request("open", "Example") == created
    with Service(path), ExitStack() as stack, pytest.raises(SolverError):
        host.clear(path, stack)
    with ExitStack() as stack:
        host.clear(path, stack)
    with Service(path) as service:
        editor = Editor(service)
        editor.edit("component", dimension="3D")
        edited = request("open", "Example")
        assert edited["revision"] == created["revision"] + 1
        assert edited["modified"] > created["modified"]
        with service.tx() as db:
            for _ in range(WINDOW):
                event(db, "progress")
    assert request("open", "Example") == edited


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


def test_automatic_blanks_labels_fork_and_reversible_trash(repository, monkeypatch):
    def op(action, row=None, **fields):
        if row:
            fields.update(project=row["name"], expected=row["project"], base=row["revision"])
        return host.execute(dict(repository, action=action, **fields))

    first = op("new")
    second = op("new")
    assert first["name"] != second["name"] and first["draft"] and second["draft"]
    saved = op("save", first, title="Heat spreader – Cu")
    renamed = op("rename", saved, title="Thermal block")
    assert saved["project"] == renamed["project"] == first["project"]
    assert saved["path"] == first["path"] and not saved["draft"]
    assert first["modified"] < saved["modified"] < renamed["modified"]
    with pytest.raises(Error, match="project-title-exists"):
        op("save", second, title="THERMAL BLOCK")
    child = op("copy", renamed, title="Independent study")
    assert child["project"] != renamed["project"]
    with Service(child["path"]) as service:
        assert service.lineage["project"] == renamed["project"]
    with pytest.raises(Error, match="confirmation-required"):
        op("trash", child)
    with pytest.raises(Error, match="stale"):
        op("trash", dict(child, revision=12), confirm=child["project"])
    with pytest.raises(Error, match="project-changed"):
        op("trash", dict(child, project=first["project"]), confirm=first["project"])
    with Service(child["path"]), pytest.raises(SolverError):
        op("trash", child, confirm=child["project"])
    with Service(child["path"]) as service:
        with service.tx() as db:
            db.execute("INSERT INTO jobs(run,status) VALUES('uncertain','unknown')")
    with pytest.raises(Error, match="active-job"):
        op("trash", child, confirm=child["project"])
    monkeypatch.setattr(host, "TRASH_LIMIT", 1)
    trashed = op("trash", saved, confirm=saved["project"])
    assert trashed["modified"] == renamed["modified"]
    with pytest.raises(Error, match="trash-full"):
        op("trash", second, confirm=second["project"])
    with pytest.raises(Error, match="project-in-trash"):
        op("open", saved)
    assert op("restore", trashed) == renamed


def test_interchange_uses_bounded_service(repository):
    tutorial = host.execute(dict(repository, action="example"))
    archive = host.execute(dict(repository, action="export", project=tutorial["name"]))
    imported = host.execute(dict(repository, action="import", **archive))
    assert imported["project"] != tutorial["project"]
    original = Service.inspect(tutorial["path"])["snapshot"]
    restored = Service.inspect(imported["path"])["snapshot"]
    # Interchange deliberately regenerates opaque node identities.
    assert original["model"] == restored["model"] and original["ids"] != restored["ids"]
    with pytest.raises(Error, match="archive-limit"):
        host.execute(dict(repository, action="import", archive="A"*360000))
    blank = host.execute(dict(repository, action="new"))
    with pytest.raises(Error, match="tutorial-only"):
        host.execute(dict(repository, action="export", project=blank["name"]))


def test_discovery_runs_only_git_before_approval(monkeypatch):
    import subprocess
    profile = dict(server="lab", checkout="/srv/Studio review")

    def reply(command, **kwargs):
        assert command[0] == "ssh" and "StrictHostKeyChecking=yes" in command
        assert "BatchMode=yes" in command and "ClearAllForwardings=yes" in command
        assert "exec /usr/bin/git" in command[-1] and "python" not in command[-1]
        return subprocess.CompletedProcess(command, 0, stdout="b"*40+"\n")

    monkeypatch.setattr(subprocess, "run", reply)
    assert dev.discover(profile) == "b"*40
    with pytest.raises(ValueError):
        dev.discover(dict(profile, checkout="/srv/Studio;exit"))


def test_runtime_selection(monkeypatch, tmp_path):
    from tools import node_runtime
    assert all(map(node_runtime.supported, ("v22.18.0", "v22.23.5", "v26.10.0", "v26.9.0", "v26.11.0", "v26.15.1")))
    for version in ("v22.17.9", "v23.0.0", "v25.9.0", "v26", "v27.0.0", "v26.10.0-beta"):
        assert not node_runtime.supported(version)
    old, current = tmp_path/"old", tmp_path/"current"
    for path, version in [(old, "v20.0.0"), (current, "v26.10.0")]:
        path.write_text(f"#!/bin/sh\necho {version}\n")
        path.chmod(0o700)
    monkeypatch.setattr(node_runtime, "candidates", lambda: [old, current])
    assert node_runtime.find_node() == (str(current), "v26.10.0")


def test_unapproved_revision_stops_before_checkout_interpreter(repository):
    profile = dict(server="", checkout=str(host.ROOT), pin=repository["pin"])
    assert dev.discover(profile) == profile["pin"]
    assert dev.revisions(profile)[profile["pin"]] == "fixture"
    with pytest.raises(RuntimeError, match="Checkout changed"):
        dev.invoke(dict(profile, pin="a"*40), "projects")
    (host.ROOT/"tracked").write_text("owner edits")
    with pytest.raises(RuntimeError, match="Dirty checkout"):
        dev.invoke(profile, "check")


def test_shortcut_is_additive(monkeypatch, tmp_path):
    pytest.importorskip("tkinter")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    dev.install_shortcut()
    link, = (tmp_path/"applications").glob("*.desktop")
    original = link.read_text()
    assert "tools/development.py" in original and "Terminal=false" in original
    with pytest.raises(FileExistsError):
        dev.install_shortcut()
    assert link.read_text() == original


@pytest.mark.parametrize("decision,action", [(True, "save"), (False, "trash"), (None, "open")])
def test_edited_draft_resolution(monkeypatch, decision, action):
    pytest.importorskip("tkinter")
    from tools import dev_manager as gui
    app = gui.Manager.__new__(gui.Manager)
    calls = []
    app.open = lambda operation, row: calls.append((operation, row))
    app.change = lambda operation, row, **kw: calls.append((operation, row))
    app.label_project = lambda operation, row, intent: calls.append((operation, row))
    monkeypatch.setattr(gui.messagebox, "askyesnocancel", lambda *a, **kw: decision)
    row = dict(draft=True, active=False, revision=2, title="Edited", project="selected")
    app.closed(row, "new")
    assert calls == [(action, row)]
    # Neither running jobs nor untouched blanks should receive a save/discard prompt.
    app.resume = lambda result, intent: calls.append(("resume", result))
    for variant in (dict(row, active=True), dict(row, revision=1)):
        app.closed(variant, None)
        assert calls[-1] == ("resume", variant)


def test_protected_purge(repository, monkeypatch, tmp_path):
    def discarded():
        row = host.execute(dict(repository, action="new"))
        req = dict(repository, project=row["name"], expected=row["project"],
                   base=row["revision"], confirm=row["project"])
        host.execute(dict(req, action="trash"))
        return host.folder("projects")/row["name"], dict(req, action="purge")

    path, req = discarded()
    other, second = discarded()
    with Service(path), pytest.raises(SolverError):
        host.execute(req)
    (path/"escape").symlink_to(other)
    with pytest.raises(ValueError):
        host.execute(req)
    (path/"escape").unlink()
    with pytest.raises(Error):
        host.execute(dict(req, base=42))
    host.execute(req)
    assert not path.exists() and other.exists()
    def interrupt(*args, **kwargs):
        raise OSError("interrupted")
    interrupt.avoids_symlink_attacks = True
    monkeypatch.setattr(host.shutil, "rmtree", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        host.execute(second)
    assert not other.exists() and not host.inventory()
    assert list(other.parent.glob(".purging-*/project.sqlite"))


def test_editable_tutorial_copy(tmp_path):
    from experiments.p3b2.test_science import Author
    with Service.create(tmp_path/"accepted") as source:
        before = source.inspect(source.root)
        with source.editable_copy(tmp_path/"copy", 1) as child:
            assert child.lineage["project"] == source.project != child.project
            a = Author(child)
            a.prepare()
            info = a.science()
            assert info["ready"] and not info["runs"]
            assert len([r for r in info["rows"] if r["review"]]) == 5
            assert any("Reassign" in issue for issue in info["diagnostics"])
        assert before == source.inspect(source.root)


@pytest.mark.parametrize("state", ["queued", "running", "stopping", "unknown", "quarantined", "interrupted"])
def test_purge_protects_uncertain_attempts(repository, state):
    row = host.manage(dict(action="new"))
    path = host.folder("projects")/row["name"]
    host.set_label(path, row, trash=True)
    with host.transaction(path) as db:
        db.execute("INSERT INTO jobs(run,status) VALUES('protected',?)", (state,))
    with pytest.raises(Error, match="active-job|inspect-recovery"):
        host.manage(dict(action="purge", project=row["name"], expected=row["project"],
                         base=row["revision"], confirm=row["project"]))
    assert path in host.inventory()


def test_empty_path_bootstrap(repository, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(dev, "SOURCE", str(host.ROOT))
    setup = host.ROOT/"setup-workbench.sh"
    setup.write_text("set -e\nmkdir -p tools .venv/bin web/dist\ntouch tools/dev_host.py web/dist/index.html\nln -s /usr/bin/python3 .venv/bin/python\n")
    host.git(host.ROOT, "add", setup.name)
    host.git(host.ROOT, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "setup")
    profile = dict(server="", checkout="")
    assert dev.locate(profile) == []
    revision = host.git(host.ROOT, "rev-parse", "HEAD")
    folder = dev.prepare(profile, revision)
    assert dev.locate(profile) == [folder]
    assert dev.discover(dict(profile, checkout=folder)) == revision
    for path in ("", "/", "//", "/../tmp", "/x;exit", "relative"):
        with pytest.raises(ValueError):
            dev.discover(dict(profile, checkout=path))
