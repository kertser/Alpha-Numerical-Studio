"""File > Recent uses isolated settings and never modifies a project on clear."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from elmerstudio.core import builder, project
from elmerstudio.ui import main_window


@pytest.fixture
def windows(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    settings_file = str(tmp_path / "settings.ini")
    monkeypatch.setattr(main_window, "QSettings", lambda *_: QSettings(settings_file, QSettings.IniFormat))
    instances = []

    def make():
        window = main_window.MainWindow(show_new=False)
        window.no_modal = True
        instances.append(window)
        return window

    with TemporaryDirectory(prefix=".alpha-recent-test-", dir=Path.home()) as directory:
        monkeypatch.setattr(main_window.recovery, "root", lambda: str(Path(directory) / "recovery"))
        yield make, Path(directory)
        for window in instances:
            window.dirty = False
            window.close()
        app.processEvents()


def recent_actions(window):
    window.recent_menu.aboutToShow.emit()
    return window.recent_menu.actions()


def test_old_settings_and_compact_menu(windows, tmp_path):
    make, root = windows
    window = make()
    empty, clear = recent_actions(window)
    assert empty.text() == "No recent projects" and not empty.isEnabled()
    assert clear.text() == "Clear Recent" and not clear.isEnabled()

    first = root / "first" / "Heat & Flow.esm"
    second = root / "second" / first.name
    window.qs.setValue("recent", str(first))
    assert recent_actions(window)[0].toolTip() == str(first)
    window.qs.setValue("recent", [False, 1, {}, "relative.esm", str(first.parent / "." / first.name),
                                  str(first), str(second), str(tmp_path / "synthetic.esm"),
                                  str(Path(main_window.recovery.root()) / "checkpoint.esm"),
                                  str(root / "notes.txt")])
    actions = recent_actions(window)
    assert [a.text() for a in actions[:2]] == ["Heat && Flow (first)", "Heat && Flow (second)"]
    assert [a.toolTip() for a in actions[:2]] == [str(first), str(second)]
    assert len(actions) == 4


@pytest.mark.parametrize("configured", [False, True])
def test_temporary_environment_preserves_regular_history(windows, monkeypatch, configured):
    make, root = windows
    for key in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.delenv(key, raising=False)
    temp_root = root / "temporary"
    ordinary = root / "ordinary.esm"
    if configured:
        monkeypatch.setenv("TEMP", str(temp_root))
    saved = [str(ordinary), str(temp_root / "second.esm")]
    window = make()
    window.qs.setValue("recent", saved)
    expected = saved[:1] if configured else saved
    assert [action.toolTip() for action in recent_actions(window)[:-2]] == expected


def test_open_save_restart_and_clear(windows, tmp_path):
    make, root = windows
    a = root / "one.esm"
    b = root / "two.esm"
    window = make()
    window.qs.setValue("save_solutions", False)
    assert window.file_save_as(str(a))
    assert window.file_save_as(str(b))
    window.open_file(str(a))
    synthetic = tmp_path / "generated.esm"
    project.save(builder.new_model(None), str(synthetic), None)
    window.open_file(str(synthetic))

    reopened = make()
    actions = recent_actions(reopened)
    assert [action.toolTip() for action in actions[:2]] == [str(a), str(b)]
    actions[1].trigger()
    assert reopened.file_path == str(b)
    actions = recent_actions(reopened)
    assert actions[0].toolTip() == str(b)
    actions[-1].trigger()

    check = make()
    assert recent_actions(check)[0].text() == "No recent projects"
    assert not check.qs.value("save_solutions", True, bool)
    assert a.is_file() and b.is_file() and synthetic.is_file()


def test_disconnected_project_can_be_opened_after_reconnect(windows, monkeypatch):
    make, root = windows
    window = make()
    missing = root / "external" / "work.esm"
    window.qs.setValue("recent", [str(missing)])
    monkeypatch.setattr(window, "_confirm_discard", lambda: pytest.fail("No prompt for unavailable files"))
    recent_actions(window)[0].trigger()
    assert "unavailable" in window.statusBar().currentMessage()
    assert recent_actions(make())[0].toolTip() == str(missing)

    missing.parent.mkdir()
    project.save(builder.new_model(None), str(missing), None)
    monkeypatch.setattr(window, "_confirm_discard", lambda: True)
    recent_actions(window)[0].trigger()
    assert window.file_path == str(missing)


def test_history_is_bounded_and_inaccessible_projects_do_not_prompt(windows, monkeypatch):
    make, root = windows
    window = make()
    for i in range(12):
        assert window.file_save_as(str(root / f"project-{i}.esm"))
    actions = recent_actions(make())
    assert [a.text() for a in actions[:10]] == [f"project-{i}" for i in range(11, 1, -1)]
    assert len(actions) == 12
    with monkeypatch.context() as patch:
        patch.setattr(main_window.os, "access", lambda *_: False)
        patch.setattr(window, "_confirm_discard", lambda: pytest.fail("No prompt for unreadable files"))
        recent_actions(window)[0].trigger()
    assert "unavailable" in window.statusBar().currentMessage()
