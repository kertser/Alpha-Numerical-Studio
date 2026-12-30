"""An isolated signed Preview handoff through the product updater."""
import hashlib
import json
import sys
import tarfile

import pytest
from tuf.api import exceptions

from tools import development as dev, review_updates as updates
from tools.verification.update_fixture import SignedMirror


def build_candidate(folder, revision):
    folder.mkdir()
    files = {}
    for key, name in updates.package_names(revision).items():
        path = folder/name
        if key == "linux-manager-x64":
            source = folder/"payload"
            (source/"tools").mkdir(parents=True)
            (source/"manager.revision").write_text(revision)
            (source/"tools/start_manager.py").write_text(f"print({revision!r})\n")
            with tarfile.open(path, "w:gz") as archive:
                archive.add(source, arcname="Manager-"+revision[:12])
        else:
            path.write_bytes((key + revision).encode())
        files[key] = dict(name=name, bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (folder/"review-set.json").write_text(json.dumps({
        "schema": 1, "channel": "preview", "revision": revision, "service_protocol": dev.PROTOCOL,
        "release_notes": "Isolated Preview handoff", "packages": files,
    }), encoding="utf-8")
    return files


@pytest.mark.skipif(sys.platform != "linux", reason="uses an isolated Linux Manager slot")
def test_signed_preview_staging_deferred_activation_recovery_and_rollback(tmp_path, monkeypatch):
    before, after = "a"*40, "b"*40
    product = tmp_path/"product"
    slot = product/"slots"/before
    slot.mkdir(parents=True)
    (slot/"manager.revision").write_text(before)
    monkeypatch.setattr(dev, "ROOT", slot)
    monkeypatch.setattr(dev, "PROFILES", tmp_path/"profiles")
    old = dict(server="lab", checkout="/old", pin=before, review_client=before, recent=["beam"])
    dev.save(dev.profile_path("Lab"), old, create=True)

    folder = tmp_path/"ci"
    files = build_candidate(folder, after)
    trust = SignedMirror(tmp_path/"trust", channel="preview")
    updates.enroll(dev, trust.bootstrap, hashlib.sha256(trust.bootstrap.read_bytes()).hexdigest())
    targets = {updates.PREFIX + "release.json": folder/"review-set.json"}
    for entry in files.values():
        targets[updates.PREFIX + after + "/" + entry["name"]] = folder/entry["name"]
    trust.publish_targets(targets)

    monkeypatch.setattr(updates.tuf.GitHubAssets, "open", lambda self, path: (trust.path/path).open("rb"))
    plan = updates.check(dev)
    assert plan["revision"] == after
    path = trust.path/"targets"/(updates.PREFIX+after+"/"+files["linux-service-x64"]["name"])
    payload = path.read_bytes()
    path.write_bytes(b"X"+payload[1:])
    with pytest.raises(exceptions.RepositoryError):
        updates.stage(dev, "Lab", old, plan["token"])
    assert dev.read_profile("Lab") == old
    path.write_bytes(payload)

    candidate = dict(server="lab", checkout="/new", pin=after, review_client=after, review_service=True)

    def transfer(profile, archive, revision, descriptor, *, progress=None):
        assert profile == old and revision == after
        assert descriptor == files["linux-service-x64"] and archive.read_bytes() == payload
        if progress:
            progress("Sending Linux service over SSH", len(payload), len(payload))
        return candidate

    monkeypatch.setattr(dev, "stage_review_service", transfer)
    monkeypatch.setattr(dev, "probe", lambda root: None)
    events = []
    updates.stage(dev, "Lab", old, plan["token"], progress=lambda *event: events.append(event))
    assert any(label == "Downloading Linux service" and total == len(payload) for label, _, total in events)
    assert ("Sending Linux service over SSH", len(payload), len(payload)) in events
    assert events[-1][0] == "Checking the matching Workbench"
    assert dev.read_profile("Lab") == old
    assert updates.pending(dev, "Lab")["candidate"] == candidate

    staged = updates.pending(dev, "Lab")
    script = product/"slots"/after/"tools/start_manager.py"
    original = script.read_bytes()
    script.write_bytes(original + b"# modified")
    with pytest.raises(updates.tuf.UpdateError, match="staged Manager files"):
        updates.activate(dev, "Lab", repair=True)
    assert dev.read_profile("Lab") == old and updates.pending(dev, "Lab") == staged
    with pytest.raises(updates.tuf.UpdateError, match="changed"):
        updates.discard(dev, "Lab", dict(staged, manager_files="outdated"))
    updates.discard(dev, "Lab", staged)
    assert updates.pending(dev, "Lab") is None and script.read_bytes() == original + b"# modified"
    assert dev.read_profile("Lab") == old
    script.write_bytes(original)
    updates.stage(dev, "Lab", old, plan["token"])

    def busy(*args):
        raise RuntimeError("active-job")

    monkeypatch.setattr(dev, "invoke", busy)
    with pytest.raises(RuntimeError, match="active-job"):
        updates.activate(dev, "Lab")
    assert dev.read_profile("Lab") == old and updates.pending(dev, "Lab")
    monkeypatch.setattr(dev, "invoke", lambda *args: None)
    monkeypatch.setattr(dev, "check", lambda *args: None)
    # Lose the UI response after the atomic profile commit. A new activation
    # request recognizes the already selected pair and completes bookkeeping.
    dev.activate_review_pair("Lab", old, candidate)
    assert updates.activate(dev, "Lab") == product/"slots"/after
    active = dev.read_profile("Lab")
    assert updates.pending(dev, "Lab") is None and active["recent"] == ["beam"]
    dev.activate_review_pair("Lab", active, active["previous"])
    restored = dev.read_profile("Lab")
    assert restored["pin"] == restored["review_client"] == before


@pytest.mark.skipif(sys.platform != "linux", reason="uses an isolated Linux Manager slot")
def test_reuse_manual_install_requires_all_signed_files(tmp_path, monkeypatch):
    before, revision = "c"*40, "d"*40
    old = tmp_path/"product/slots"/before
    old.mkdir(parents=True)
    (old/"manager.revision").write_text(before)
    monkeypatch.setattr(dev, "ROOT", old)
    folder = tmp_path/"ci"
    entry = build_candidate(folder, revision)["linux-manager-x64"]
    existing = old.parent/revision
    (folder/"payload").rename(existing)

    def stage(name):
        scratch = tmp_path/name
        scratch.mkdir()
        updates.stage_client(dev, folder/entry["name"], entry, revision, scratch)

    stage("matching-manual-install")
    marker = existing/".review-ready.json"
    assert not marker.exists()
    marker.write_text(json.dumps(dict(revision=revision, sha256=entry["sha256"])))
    stage("matching-staged-install")
    entrypoint = existing/"tools/start_manager.py"
    entrypoint.write_text("raise RuntimeError('modified')")
    with pytest.raises(updates.tuf.UpdateError, match="differs"):
        stage("changed-after-staging")
    assert "modified" in entrypoint.read_text()
    entrypoint.unlink()
    entrypoint.symlink_to(old/"manager.revision")
    with pytest.raises(updates.tuf.UpdateError, match="preserved"):
        stage("redirected")
    assert entrypoint.is_symlink()


@pytest.mark.skipif(sys.platform != "linux", reason="XDG installation")
def test_manual_install_checks_runtime_and_keeps_previous_slot(tmp_path, monkeypatch):
    from tools import install_review_manager as installer

    payload = tmp_path/"distribution"
    data = tmp_path/"data"
    monkeypatch.setattr(installer, "PAYLOAD", payload)
    (payload/"runtime/bin").mkdir(parents=True)
    node = payload/"runtime/bin/node"
    node.write_bytes(b"runtime")
    node.chmod(0o755)
    for name in ("LICENSE", "NOTICE.md", "install-manager.sh"):
        (payload/name).touch()
    revision = "f"*40
    (payload/"manager.revision").write_text(revision)
    installer.install(data)
    installer.install(data)
    active = data/"alpha-numerical-studio-review/current"
    installed = active/"runtime/bin/node"
    installed.chmod(0o644)
    with pytest.raises(ValueError, match="preserved"):
        installer.install(data)
    installed.chmod(0o755)
    installed.write_bytes(b"changed")
    with pytest.raises(ValueError, match="preserved"):
        installer.install(data)
    assert active.resolve().name == revision and installed.read_bytes() == b"changed"
