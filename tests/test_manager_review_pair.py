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
