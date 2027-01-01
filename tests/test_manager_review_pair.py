import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
from unittest.mock import Mock

import pytest

from tools import development as manager
from tools.install_review_service import checked_archive, unpack
from studio.core.solver_storage import FileLock, SolverError


def test_remote_project_can_reopen_with_software_graphics(tmp_path, monkeypatch):
    launch = Mock(return_value=Mock(stdout=""))
    monkeypatch.setattr(manager, "client_root", lambda profile: tmp_path)
    monkeypatch.setattr(manager, "node_for", lambda root: (str(tmp_path/"node"), "test"))
    monkeypatch.setattr(manager.subprocess, "run", launch)
    profile = {"server": "lab", "checkout": "/work/Studio"}
    project = {"path": "/work/projects/Heat study", "title": "Heat study"}

    manager.launch(profile, project, managed=True, software=True)
    assert launch.call_args.args[0][-4:] == ["lab", "/work/Studio", project["path"], "--software"]

    manager.launch(profile, project, managed=True)
    assert launch.call_args.args[0][-3:] == ["lab", "/work/Studio", project["path"]]


def test_review_service_archive_rejects_truncated_and_changed_bytes(tmp_path):
    original = b"approved review artifact"
    digest = hashlib.sha256(original).hexdigest()
    checked_archive(io.BytesIO(original), tmp_path/"valid", len(original), digest)
    with pytest.raises(ValueError, match="interrupted"):
        checked_archive(io.BytesIO(original[:-1]), tmp_path/"truncated", len(original), digest)
    with pytest.raises(ValueError, match="checksum"):
        checked_archive(io.BytesIO(b"?" + original[1:]), tmp_path/"other", len(original), digest)


def test_service_payload_rejects_links(tmp_path):
    package = tmp_path/"service.tar.gz"
    with tarfile.open(package, "w:gz") as archive:
        entry = tarfile.TarInfo("web")
        entry.type, entry.linkname = tarfile.SYMTYPE, "../projects"
        archive.addfile(entry)
    with pytest.raises(ValueError, match="Unsafe or duplicate"):
        unpack(package, tmp_path/"slot")
    assert not (tmp_path/"slot").exists()


def test_manager_bootstrap_does_not_send_unverified_packages(tmp_path, monkeypatch):
    revision = "a"*40
    name = f"Studio-Server-{revision[:12]}-linux.tar.gz"
    body = b"service package"
    checksum = hashlib.sha256(body).hexdigest()
    root = tmp_path/"manager"
    root.mkdir()
    (root/"manager.revision").write_text(revision + "\n")
    (root/"manager.bootstrap.json").write_text(json.dumps({
        "schema": 1, "revision": revision, "service": {"name": name, "bytes": len(body), "sha256": checksum},
    }))
    monkeypatch.setattr(manager, "ROOT", root)
    (root/"tools").mkdir()
    (root/"tools/install_review_service.py").write_text("# Installer fixture")
    offline = tmp_path/name
    offline.write_bytes(b"?" + body[1:])
    transport = Mock(return_value=f"/isolated/.alpha-numerical-studio/review-service/slots/{revision}\n")
    monkeypatch.setattr(manager, "transport", transport)
    monkeypatch.setattr(manager, "invoke", Mock())
    with pytest.raises(ValueError, match="failed verification"):
        manager.stage_review_pair({"server": "test"}, offline)
    transport.assert_not_called()
    monkeypatch.setattr(manager.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(body))
    folder = tmp_path/"download"
    folder.mkdir()
    package = manager.download_bootstrap_service(folder)
    assert manager.stage_review_pair({"server": "test"}, package)["pin"] == revision
    assert transport.call_args.args[1][-3:] == [revision, str(len(body)), checksum]


def test_failed_pair_preserves_profile_and_rollback_keeps_project_preferences(tmp_path, monkeypatch):
    monkeypatch.setattr(manager, "PROFILES", tmp_path)
    original = {"server": "linux", "pin": "a"*40, "checkout": "/legacy", "recent": ["project"]}
    updated = {"server": "linux", "pin": "b"*40, "checkout": "/managed", "review_service": True}
    manager.save(tmp_path/"Lab.json", original, create=True)
    protect = Mock()
    check = Mock(side_effect=RuntimeError("unhealthy candidate"))
    monkeypatch.setattr(manager, "invoke", protect)
    monkeypatch.setattr(manager, "check", check)
    with pytest.raises(RuntimeError, match="unhealthy"):
        manager.activate_review_pair("Lab", original, updated)
    protect.assert_called_once_with(original, "activate")
    assert manager.read_profile("Lab") == original

    check.side_effect = None
    manager.activate_review_pair("Lab", original, updated)
    active = manager.read_profile("Lab")
    assert active["previous"] == original
    active["recent"] = ["newer project"]
    manager.save(tmp_path/"Lab.json", active)
    manager.activate_review_pair("Lab", active, active["previous"])
    restored = manager.read_profile("Lab")
    assert restored["checkout"] == "/legacy"
    assert restored["recent"] == ["newer project"]


@pytest.mark.skipif(sys.platform != "linux", reason="Workstation service is Linux")
def test_pair_switch_uses_a_live_workstation_activation_lock(tmp_path, monkeypatch):
    root = tmp_path/"service"
    (root/"web/dist").mkdir(parents=True)
    (root/"web/dist/index.html").touch()
    projects = tmp_path/"projects"
    projects.mkdir()
    activity = tmp_path/"activity"
    profile = {"pin": "a"*40}
    child = """
import sys
from pathlib import Path
from tools import dev_host
dev_host.ROOT = Path(sys.argv[1])
dev_host.identity = lambda *_: None
dev_host.slot_identity = lambda *_: True
dev_host.runtime.assets = lambda: None
dev_host.inventory = lambda: []
dev_host.folder = lambda _name: Path(sys.argv[2])
dev_host.update_activity.default_update_root = lambda: Path(sys.argv[3])
dev_host.hold_activation()
"""
    def local_transport(_profile, _command):
        return [sys.executable, "-c", child, str(root), str(projects), str(tmp_path)], {
            "text": True, "cwd": str(Path(__file__).resolve().parents[1]),
        }
    monkeypatch.setattr(manager, "transport_command", local_transport)
    with manager.hold_activation(profile):
        with pytest.raises(SolverError):
            with FileLock(activity/".gate", wait=0):
                pytest.fail("The workstation released its simulation gate before the pair switch.")
    with FileLock(activity/".gate", wait=0):
        pass


@pytest.mark.parametrize("report", [True, False])
def test_archive_binary_pipe_preserves_every_byte(tmp_path, report):
    payload = bytes(range(256)) * 16385 + b"\r\n\x00\x1a"
    source = tmp_path/"payload"
    source.write_bytes(payload)
    events = []
    child = ("import hashlib,sys; sys.stderr.write('x'*100000); "
             "print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())")
    with source.open("rb") as stream:
        result = manager.send_archive([sys.executable, "-I", "-c", child], {}, stream, 15,
                                      (lambda *event: events.append(event)) if report else None)
    assert result.returncode == 0
    assert result.stdout.strip() == hashlib.sha256(payload).hexdigest()
    if report:
        assert events == sorted(events)
        assert events[-1] == (len(payload), len(payload))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux path verification")
def test_repair_proves_absence_and_requires_activation_lock(tmp_path, monkeypatch):
    from contextlib import nullcontext

    monkeypatch.setattr(manager, "PROFILES", tmp_path/"profiles")
    old = dict(server="", checkout=str(tmp_path/"gone"), pin="a"*40, favorites=["beam"])
    new = dict(server="", checkout="/managed", pin="b"*40, review_service=True)
    manager.save(manager.profile_path("Lab"), old)
    invoke = Mock(side_effect=RuntimeError("active-job"))
    monkeypatch.setattr(manager, "invoke", invoke)
    check = Mock(return_value={"features": []})
    monkeypatch.setattr(manager, "check", check)
    lock = Mock(side_effect=RuntimeError("active-job"))
    monkeypatch.setattr(manager, "hold_activation", lock)
    (tmp_path/"gone").symlink_to(tmp_path/"unknown")
    with pytest.raises(RuntimeError, match="redirected"):
        manager.activate_review_pair("Lab", old, new, repair=True)
    (tmp_path/"gone").unlink()
    (tmp_path/"gone").mkdir()
    with pytest.raises(RuntimeError, match="active-job"):
        manager.activate_review_pair("Lab", old, new, repair=True)
    (tmp_path/"gone").rmdir()
    with pytest.raises(RuntimeError, match="activation lock"):
        manager.activate_review_pair("Lab", old, new, repair=True)
    check.return_value["features"].append("update-lease-1")
    with pytest.raises(RuntimeError, match="active-job"):
        manager.activate_review_pair("Lab", old, new, repair=True)
    assert manager.read_profile("Lab") == old
    lock.side_effect = None
    lock.return_value = nullcontext()
    manager.activate_review_pair("Lab", old, new, repair=True)
    assert manager.read_profile("Lab") == dict(new, favorites=["beam"])
    invoke.assert_called_once_with(old, "activate")


def test_edit_host_checks_identity_and_keeps_pin(tmp_path, monkeypatch):
    from contextlib import nullcontext

    monkeypatch.setattr(manager, "PROFILES", tmp_path)
    old = dict(server="lab", checkout="/managed", pin="a"*40, review_service=True)
    manager.save(manager.profile_path("Lab"), old)
    monkeypatch.setattr(manager, "invoke", Mock())
    monkeypatch.setattr(manager, "hold_activation", lambda *_: nullcontext())
    check = Mock(side_effect=RuntimeError("Host key verification failed"))
    monkeypatch.setattr(manager, "check", check)
    with pytest.raises(RuntimeError, match="Host key"):
        manager.edit_review_host("Lab", old, "lab2")
    assert manager.read_profile("Lab") == old
    check.side_effect = None
    check.return_value = {"features": ["update-lease-1"]}
    manager.edit_review_host("Lab", old, "lab2")
    assert manager.read_profile("Lab") == dict(old, server="lab2")


@pytest.mark.skipif(sys.version_info < (3, 12), reason="Windows Manager ships CPython 3.12")
def test_windows_repair_compares_complete_slot(tmp_path):
    import runpy

    matches = runpy.run_path(str(Path(__file__).parents[1]/"tools/verify_manager_slot.py"))["matches"]
    staged, installed = tmp_path/"new", tmp_path/"installed"
    for path in (staged, installed):
        (path/"tools").mkdir(parents=True)
        (path/"tools/start.py").write_bytes(b"original")
    (installed/"Uninstall.exe").touch()
    assert matches(staged, installed)
    (installed/"tools/start.py").write_bytes(b"tampered")
    assert not matches(staged, installed)
    (installed/"tools/start.py").unlink()
    assert not matches(staged, installed)


def test_launch_uses_local_tutorial_text_only_for_a_known_lesson(tmp_path, monkeypatch):
    from tools.tutorial_models import TUTORIALS

    monkeypatch.setattr(manager, "client_root", lambda profile: tmp_path)
    monkeypatch.setattr(manager, "node_for", lambda root: ("node", "v22"))
    monkeypatch.setenv("STUDIO_LESSON", "inherited")
    monkeypatch.setenv("STUDIO_TUTORIAL", "inherited")
    runner = Mock(return_value=Mock(stdout=""))
    monkeypatch.setattr(manager.subprocess, "run", runner)
    for key in ("heat-sink", "unrecognized"):
        manager.launch(dict(server="lab", checkout="/service"),
                       dict(title="Demo", tutorial=key, path="/project"), managed=True)
        env = runner.call_args.kwargs["env"]
        if key in TUTORIALS:
            assert env["STUDIO_TUTORIAL"] == key
            assert json.loads(env["STUDIO_LESSON"])["steps"] == list(TUTORIALS[key].steps)
        else:
            assert "STUDIO_LESSON" not in env and "STUDIO_TUTORIAL" not in env


@pytest.mark.skipif(sys.platform != "linux", reason="isolated HOME and symlinked Manager slot")
def test_paired_manager_recovers_from_incomplete_or_redirected_launcher(tmp_path):
    import os
    import shutil
    import subprocess

    slots = tmp_path/"slots"
    current, previous = slots/("a"*40), slots/("b"*40)
    source = Path(manager.__file__).parent
    for slot in (current, previous):
        (slot/"tools").mkdir(parents=True)
        (slot/"manager.revision").write_text(slot.name)
        for name in ("start_manager.py", "verify_manager_slot.py"):
            shutil.copyfile(source/name, slot/"tools"/name)
        (slot/"tools/dev_manager.py").touch()
        (slot/"tools/development.py").write_text(f"print({slot.name!r})")
    data = tmp_path/".alpha-numerical-studio"
    (data/"review-profiles").mkdir(parents=True)
    (data/"manager-view.json").write_text(json.dumps({"connection": "Lab"}))
    profile = data/"review-profiles/Lab.json"
    profile.write_text(json.dumps({"review_client": previous.name}))

    def start(*args):
        return subprocess.check_output([sys.executable, "-I", "-B", str(current/"tools/start_manager.py"), *args],
                                       text=True, timeout=10, env=dict(os.environ, HOME=str(tmp_path))).strip()

    assert start() == previous.name
    assert start("--installed") == current.name
    target = previous/"tools"
    target.rename(tmp_path/"detached")
    assert start() == current.name
    target.symlink_to(tmp_path/"detached", target_is_directory=True)
    assert start() == current.name
    assert json.loads(profile.read_text()) == {"review_client": previous.name}


def test_lesson_filters_and_benchmark_links():
    from tools.tutorial_models import BENCHMARK, TOPICS, TUTORIALS, lesson_list

    engineering = "Engineering tutorials"
    checks = "Verification benchmarks"
    assert set(lesson_list(engineering)) == set(BENCHMARK)
    assert set(BENCHMARK.values()) <= set(lesson_list(checks))
    assert set(TUTORIALS) == set().union(*TOPICS.values())
    assert lesson_list(engineering, topic="Fluid flow", level="Advanced", duration="≤ 20 min") == ["offset-bend"]
    assert lesson_list(engineering, query="Prandtl") == ["drive-shaft"]
    assert lesson_list(checks, query="species decay") == ["species-decay"]
    assert set(lesson_list(engineering, topic="Optics")) == {
        "light-guide", "led-condenser", "solar-trough", "flow-cell", "turbidity-monitor"
    }
    assert lesson_list(engineering, topic="Mechanics", query="instrument mount") == ["instrument-fork"]
    assert not lesson_list(checks, topic="Particles")
    for key, link in BENCHMARK.items():
        assert any(key in keys and link in keys for keys in TOPICS.values())
