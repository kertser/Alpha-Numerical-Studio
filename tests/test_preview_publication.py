"""Exercise the transport with a local GitHub stub and inert package bytes."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "packaging" / "publish-preview.sh"
MOCK_GH = r"""
import hashlib, json, os, pathlib, sys
args = sys.argv[1:]
path = pathlib.Path(os.environ["MOCK_STATE"])
state = json.loads(path.read_text())
releases = state["releases"]
events = state["events"]
revision = os.environ["REVISION"]
repo = os.environ["GITHUB_REPOSITORY"]
reply = None
if args[:3] == ["api", "--method", "POST"]:
    payload = json.load(sys.stdin)
    tag = payload["tag_name"]
    assert tag not in releases
    release = dict(payload, id=len(releases)+1, assets={}, hidden_reads=2)
    releases[tag] = release
    events.append(["create", tag])
    reply = release
elif args[:2] == ["api", "--paginate"] and "/releases?" in args[2]:
    reply = [release for release in releases.values() if not release["hidden_reads"]]
    for release in releases.values():
        release["hidden_reads"] = max(0, release["hidden_reads"]-1)
elif args[:2] == ["api", "--paginate"] and args[2].endswith("/assets?per_page=100"):
    release_id = int(args[2].split("/")[-2])
    reply = list(next(r["assets"] for r in releases.values() if r["id"] == release_id).values())
elif args[:3] == ["api", "--method", "PATCH"]:
    release_id = int(args[3].split("/")[-1])
    tag, release = next((tag, r) for tag, r in releases.items() if r["id"] == release_id)
    release["draft"] = False
    events.append(["publish", tag])
elif args[:2] == ["release", "upload"]:
    tag, file = args[2:4]
    name = pathlib.Path(file).name
    assets = releases[tag]["assets"]
    if state.get("interrupt") == name:
        del state["interrupt"]
        path.write_text(json.dumps(state))
        sys.exit(1)
    assert name not in assets or "--clobber" in args
    raw = pathlib.Path(file).read_bytes()
    assets[name] = dict(name=name, size=len(raw), digest="sha256:"+hashlib.sha256(raw).hexdigest())
    events.append(["upload", name])
elif args[0] == "api" and args[1].endswith("/pulls/23"):
    reply = dict(state="open", draft=True, head=dict(sha=revision, repo=dict(full_name=repo),
                 ref="phase3/p3d-full-workbench-parity"))
elif args[0] == "api" and "/matching-refs/tags/" in args[1]:
    tag = args[1].split("/")[-1]
    reply = [] if releases[tag]["draft"] else [{"ref": "refs/tags/"+tag}]
elif args[0] == "api" and "/commits/" in args[1]:
    reply = releases[args[1].split("/")[-1]]["target_commitish"]
else:
    raise AssertionError(args)
path.write_text(json.dumps(state))
if reply is not None:
    print(reply if isinstance(reply, str) else json.dumps(reply))
"""


@pytest.mark.skipif(os.name != "posix" or not shutil.which("jq"), reason="Publisher requires POSIX and jq")
def test_preview_recovers_drafts_and_skips_identical_assets(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text(f"#!{sys.executable}\n" + MOCK_GH)
    gh.chmod(0o700)
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/sh\nexit 0\n")
    sleep.chmod(0o700)
    work = tmp_path / "preview"
    bootstrap = work / "signed" / "bootstrap"
    channel = work / "signed" / "channel"
    bootstrap.mkdir(parents=True)
    channel.mkdir()
    pointer = "tuf-metadata_stimestamp.json"
    for name in ("release-notes.txt", "manager.tar.gz"):
        (bootstrap / name).write_text(name)
    for name in ("tuf-metadata_s1.snapshot.json", "tuf-metadata_s1.timestamp.json", pointer):
        (channel / name).write_text(name)
    state = tmp_path / "state.json"
    state.write_text(json.dumps(dict(releases={}, events=[], interrupt="tuf-metadata_s1.timestamp.json")))
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", MOCK_STATE=str(state),
               GITHUB_REPOSITORY="kertser/Alpha-Numerical-Studio", GITHUB_REF="refs/heads/main",
               OPERATION="publish", REVISION="a"*40, GITHUB_SHA="b"*40)

    def publish():
        return subprocess.run(["bash", str(SCRIPT), "write", str(work)], env=env, capture_output=True, text=True)

    interruption = publish()
    assert interruption.returncode != 0
    assert interruption.stderr == "", interruption.stderr
    interrupted = json.loads(state.read_text())
    assert interrupted["releases"]["studio-updates-preview"]["draft"]
    assert ["upload", pointer] not in interrupted["events"]

    resumed = publish()
    assert resumed.returncode == 0, resumed.stderr
    published = json.loads(state.read_text())
    assert sum(event[0] == "create" for event in published["events"]) == 2
    assert published["events"][-2:] == [["upload", pointer], ["publish", "studio-updates-preview"]]
    repeat = publish()
    assert repeat.returncode == 0, repeat.stderr
    assert json.loads(state.read_text()) == published

    (bootstrap / "manager.tar.gz").write_text("mismatching payload")
    refused = publish()
    assert refused.returncode != 0 and "Existing Preview asset differs" in refused.stderr
    assert json.loads(state.read_text()) == published
