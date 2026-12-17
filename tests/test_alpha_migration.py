import sqlite3

import pytest

from elmerstudio.core import optical_library, recovery, solvers
from elmerstudio.migrate_library import copy_library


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
    from elmerstudio import DOCS_URL
    from elmerstudio.core.helpmap import help_url

    assert help_url("root", DOCS_URL).endswith("/docs/modules/user-guide/pages/models-and-files.adoc")
    assert help_url("mesh", DOCS_URL).endswith("/docs/modules/reference/pages/mesh.adoc#mesh")
    assert help_url("mesh", "https://example.org/docs") == "https://example.org/docs/reference/mesh.html#mesh"
