import sqlite3

import pytest

from studio.core import optical_library, recovery, solvers
from studio.migrate_library import copy_library


def test_separate_application_paths(tmp_path, monkeypatch):
    for name in ("ALPHA_NUMERICAL_LIBRARY_DIR", "ALPHA_NUMERICAL_RECOVERY_DIR",
                 "ELMERSTUDIO_RECOVERY_DIR", "ALPHA_NUMERICAL_DATA", "ELMERSTUDIO_DATA"):
        monkeypatch.delenv(name, raising=False)
    for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(tmp_path))
    assert optical_library.user_library_path().parent.name == "alpha-numerical-studio"
    assert "AlphaNumericalStudio" in recovery.root()
    assert "AlphaNumericalStudio" in solvers.data_dir()
    monkeypatch.setenv("ELMERSTUDIO_DATA", str(tmp_path / "legacy"))
    assert solvers.data_dir() == str(tmp_path / "legacy")
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(tmp_path / "new"))
    assert solvers.data_dir() == str(tmp_path / "new")


def test_copy_library_captures_sqlite_wal_and_leaves_original(tmp_path):
    source, destination = tmp_path / "legacy", tmp_path / "new"
    source.mkdir()
    (source / "tracepro.db").write_bytes(b"exclude")
    (source / "optical_profiles.json").write_text("{}", encoding="utf-8")
    with sqlite3.connect(source / "optical_catalog.sqlite3") as original:
        original.execute("PRAGMA journal_mode=WAL")
        original.execute("CREATE TABLE profile (name TEXT)")
        original.execute("INSERT INTO profile VALUES ('record')")
        original.commit()
        assert copy_library(source, destination) == ["optical_profiles.json", "optical_catalog.sqlite3"]
        assert not (destination / "tracepro.db").exists()
        with sqlite3.connect(destination / "optical_catalog.sqlite3") as snapshot:
            assert snapshot.execute("SELECT name FROM profile").fetchone() == ("record",)
        assert original.execute("SELECT name FROM profile").fetchone() == ("record",)
    with pytest.raises(FileExistsError):
        copy_library(source, destination)


def test_migration_failure_leaves_no_partial_library(tmp_path):
    source, destination = tmp_path / "legacy", tmp_path / "new"
    source.mkdir()
    (source / "optical_profiles.json").write_text("{}", encoding="utf-8")
    (source / "optical_catalog.sqlite3").write_bytes(b"bad database")
    with pytest.raises(sqlite3.DatabaseError):
        copy_library(source, destination)
    assert not destination.exists()


def test_context_help_links_to_new_source_and_preserves_rendered_site_paths():
    from studio import DOCS_URL
    from studio.core.helpmap import help_url

    assert help_url("root", DOCS_URL).endswith("/docs/modules/user-guide/pages/models-and-files.adoc")
    assert help_url("mesh", DOCS_URL).endswith("/docs/modules/reference/pages/mesh.adoc#mesh")
    assert help_url("mesh", "https://example.org/docs") == "https://example.org/docs/reference/mesh.html#mesh"


def test_offline_help_selects_matching_version_and_exact_field(tmp_path):
    import json

    import pytest

    from studio import APP_NAME, PACKAGE_VERSION
    from studio.core.helpmap import offline_help_url, reference_schema_id

    root = tmp_path / "Offline documentation"
    reference = root / "reference"
    reference.mkdir(parents=True)
    (root / "index.html").write_text("<h1>Manual</h1>", encoding="utf-8")
    (reference / "geometry.html").write_text(
        '<h2 id="geom-block">Block</h2><a id="geom-block-field-w"></a>', encoding="utf-8"
    )
    manifest = root / "studio-docs.json"
    contents = {"schema": 2, "product": APP_NAME, "package_version": PACKAGE_VERSION,
                "source_revision": "1" * 40, "source_dirty": False, "reference_schema": reference_schema_id(), "entry": "index.html"}
    manifest.write_text(json.dumps(contents), encoding="utf-8")
    assert offline_help_url(str(root), "geom.block", "w").endswith("/geometry.html#geom-block-field-w")
    assert offline_help_url(str(root), "geom.block", "missing").endswith("/geometry.html#geom-block")
    assert offline_help_url(str(root), "mesh") == (root / "index.html").as_uri()
    manifest.write_text(json.dumps(dict(contents, package_version="9.0")), encoding="utf-8")
    with pytest.raises(ValueError, match="9.0"):
        offline_help_url(str(root), "geom.block", "w")
    manifest.write_text(json.dumps(dict(contents, source_revision="2" * 40)), encoding="utf-8")
    assert offline_help_url(str(root), "geom.block", "w").endswith("#geom-block-field-w")
    manifest.write_text(json.dumps(dict(contents, reference_schema="0" * 64)), encoding="utf-8")
    with pytest.raises(ValueError, match="different reference schema"):
        offline_help_url(str(root), "geom.block", "w")
    manifest.write_text(json.dumps(dict(contents, reference_schema=None)), encoding="utf-8")
    with pytest.raises(ValueError, match="missing valid"):
        offline_help_url(str(root), "geom.block", "w")
    manifest.write_text(json.dumps(dict(contents, schema=1)), encoding="utf-8")
    with pytest.raises(ValueError, match="Rebuild the offline manual"):
        offline_help_url(str(root), "geom.block", "w")


def test_frozen_help_requires_matching_build_revision(tmp_path, monkeypatch):
    import json

    from studio import APP_NAME, PACKAGE_VERSION, app
    from studio.core import helpmap

    root = tmp_path / "manual"
    root.mkdir()
    (root / "index.html").write_text("<h1>Manual</h1>", encoding="utf-8")
    manifest = root / "studio-docs.json"
    payload = {"schema": 2, "product": APP_NAME, "package_version": PACKAGE_VERSION,
               "source_revision": "b" * 40, "source_dirty": False, "reference_schema": "1" * 64, "entry": "index.html"}
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    with monkeypatch.context() as state:
        state.setattr(helpmap.sys, "frozen", True, raising=False)
        state.setattr(app, "_get_commit", lambda: "a" * 40)
        with pytest.raises(ValueError, match="source revision"):
            helpmap.offline_help_url(str(root))
        payload["source_revision"] = "a" * 40
        payload["source_dirty"] = True
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        with pytest.raises(ValueError, match="clean checkout"):
            helpmap.offline_help_url(str(root))
        payload["source_dirty"] = False
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        assert helpmap.offline_help_url(str(root)) == (root / "index.html").as_uri()


def test_desktop_help_uses_focused_parameter_with_offline_manual(tmp_path, monkeypatch):
    import json

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QWidget

    from studio import APP_NAME, PACKAGE_VERSION
    from studio.core import builder, project
    from studio.core.helpmap import reference_schema_id
    from studio.ui.main_window import MainWindow

    manual = tmp_path / "Offline manual"
    reference = manual / "reference"
    reference.mkdir(parents=True)
    (manual / "index.html").write_text("<h1>Manual</h1>", encoding="utf-8")
    (manual / "studio-docs.json").write_text(json.dumps(
        {"schema": 2, "product": APP_NAME, "package_version": PACKAGE_VERSION,
         "source_revision": "1" * 40, "source_dirty": False, "reference_schema": reference_schema_id(), "entry": "index.html"}
    ), encoding="utf-8")
    (reference / "geometry.html").write_text('<a id="geom-block-field-w"></a>', encoding="utf-8")
    monkeypatch.setenv("ALPHA_NUMERICAL_DOCS", str(manual))
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    window = MainWindow(show_new=False, settings=settings)
    window.no_modal = True
    model = builder.new_model("3D", ["ht"], "stationary")
    block = model.create("geom.block", model.component.child("geometry"), index=0)
    try:
        window._set_model(model, None, project.new_workdir())
        window.tree.select(block)
        field = next(widget for widget in window.settings.findChildren(QWidget) if widget.property("prop_key") == "w")
        monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: field))
        window.context_help()
        assert window.last_url.endswith("/reference/geometry.html#geom-block-field-w")
        window.open_docs()
        assert window.last_url == (manual / "index.html").as_uri()
    finally:
        window.dirty = False
        window.stop_job()
        window.close()
        app.processEvents()


def test_legacy_environment(monkeypatch, tmp_path):
    monkeypatch.delenv("ALPHA_NUMERICAL_RECOVERY_DIR", raising=False)
    monkeypatch.setenv("ELMERSTUDIO_RECOVERY_DIR", str(tmp_path))
    assert recovery.root() == str(tmp_path)
    monkeypatch.delenv("ALPHA_NUMERICAL_OFFLINE", raising=False)
    monkeypatch.setenv("ELMERSTUDIO_OFFLINE", "1")
    assert solvers.offline()
