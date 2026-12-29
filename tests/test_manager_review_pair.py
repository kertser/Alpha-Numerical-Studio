import hashlib
import io
import tarfile
from unittest.mock import Mock

import pytest

from tools import development as manager
from tools.install_review_service import checked_archive, unpack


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
