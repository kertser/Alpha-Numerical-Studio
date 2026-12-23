"""Golden Phase 2 inputs, including a synthetic saved result and the tutorial STEP asset."""
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from studio.core import project
from studio.core.model import Model

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "tests/fixtures/phase2-cad.esm"
PUBLIC = ROOT / "docs/modules/ROOT/attachments"


@pytest.mark.parametrize("source", [CAD, PUBLIC / "busbar.esm", PUBLIC / "heat-sink.esm",
                                    PUBLIC / "particle-cylinder.esm"])
def test_phase2_save_as(source, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    original = source.read_bytes()
    model, work = project.load(str(source))
    try:
        assert not model.load_problems
        assert model.solutions_current
        dest = str(tmp_path / "converted.esm")
        project.save(model, dest, work)
        with ZipFile(source) as before, ZipFile(dest) as after:
            data = json.loads(after.read("model.json"))
            assert data["format"] == "studio-model" and data["schema"] == 1
            assert json.loads(after.read("manifest.json"))["format"] == 2
            expected = json.loads(before.read("model.json"))
            assert expected["format"] == "elmerstudio-model"
            if source == CAD:
                expected_model = Model.from_dict(expected)
                linked = model.by_tag("imp1").props["file"]
                assert Path(linked).read_bytes() == (ROOT / "studio/core/cad/capacitance_two_balls.step").read_bytes()
                expected_model.by_tag("imp1").props["file"] = linked
                expected["root"] = expected_model.root.to_dict()
                for name in before.namelist():
                    if name.startswith("work/"):
                        assert before.read(name) == after.read(name)
            assert data["root"] == expected["root"]
    finally:
        project.discard_workdir(work)
    reopened, work = project.load(dest)
    try:
        assert not reopened.load_problems and reopened.solutions_current
        if source == CAD:
            assert Path(reopened.by_tag("imp1").props["file"]).is_file()
        else:
            assert reopened.snapshot() == model.snapshot()
    finally:
        project.discard_workdir(work)
    assert source.read_bytes() == original


def test_manifest_free_and_unknown_versions(tmp_path):
    path = str(tmp_path / "early.esm")
    with ZipFile(CAD) as source, ZipFile(path, "w") as archive:
        data = json.loads(source.read("model.json"))
        archive.writestr("model.json", json.dumps(data))
    model, work = project.load(path)
    project.discard_workdir(work)
    assert model.root.to_dict() == data["root"]
    with ZipFile(path, "a") as archive:
        archive.writestr("manifest.json", '{"format": 3}')
    with pytest.raises(project.ProjectError, match="manifest format"):
        project.load(path)
    for change in ({"schema": 2}, {"format": "other"}):
        with pytest.raises(ValueError, match="Unsupported model"):
            Model.from_dict(dict(data, **change))
