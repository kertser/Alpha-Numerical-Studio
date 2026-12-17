"""Copy private ElmerStudio library data into a fresh Alpha-Numerical library."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .core.optical_library import library_config_root, user_library_path

_LIBRARY_FILES = (
    "optical_materials.json", "optical_profiles.json", "optical_catalog.sqlite3",
    "spectral_response.sqlite3", "survival_models.sqlite3",
)


def copy_library(source: Path, destination: Path) -> list[str]:
    """Snapshot supported files, validate them and publish without overwriting a library."""
    source = source.expanduser().resolve()
    destination = destination.expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Library destination already exists: {destination}")
    files = [name for name in _LIBRARY_FILES if (source / name).is_file()]
    if not files:
        raise FileNotFoundError(f"No supported library files in {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".alpha-library-", dir=destination.parent) as workspace:
        staged = Path(workspace) / "library"
        staged.mkdir(mode=0o700)
        for name in files:
            incoming, output = source / name, staged / name
            if incoming.suffix == ".json":
                shutil.copyfile(incoming, output)
                with output.open(encoding="utf-8") as stream:
                    json.load(stream)
            else:
                with closing(sqlite3.connect(incoming.as_uri() + "?mode=ro", uri=True)) as original:
                    with closing(sqlite3.connect(output)) as snapshot:
                        original.backup(snapshot)
                        if snapshot.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                            raise ValueError(f"SQLite integrity check failed for {name}")
        # Reserve the destination. A competing migration or library creation wins if it got here first.
        destination.mkdir(mode=0o700)
        try:
            if os.name == "nt":
                _publish_windows(staged, destination, files)
            else:
                staged.replace(destination)
        except OSError:
            if not any(destination.iterdir()):
                destination.rmdir()
            raise
    return files


def _publish_windows(staged: Path, destination: Path, files: list[str]) -> None:
    # Windows cannot replace a directory with another directory. Track our files for rollback.
    moved = []
    try:
        for name in files:
            (staged / name).rename(destination / name)
            moved.append(name)
    except OSError:
        for name in moved:
            (destination / name).unlink()
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=library_config_root() / "elmerstudio")
    parser.add_argument("--destination", type=Path, default=user_library_path().parent)
    args = parser.parse_args(argv)
    try:
        files = copy_library(args.source, args.destination)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Library migration failed: {exc}\n")
    print(f"Copied {len(files)} library files to {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
