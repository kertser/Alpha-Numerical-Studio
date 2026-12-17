"""The installed package carries what the application opens from its own folders."""
from __future__ import annotations

import os
import runpy
import shutil
import subprocess
import sys
import zipfile
from email.parser import BytesParser

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = "elmerstudio/core/cad/capacitance_two_balls.step"


def test_wheel_contains_the_step_file_of_the_capacitance_example(tmp_path):
    """The capacitance example and its tutorial import elmerstudio/core/cad/capacitance_two_balls.step; a wheel that
    leaves it out (no package-data) installs an example that cannot be built."""
    pytest.importorskip("setuptools")
    src = tmp_path / "src"
    src.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE", "NOTICE.md"):
        shutil.copy(os.path.join(ROOT, name), src / name)
    shutil.copytree(os.path.join(ROOT, "elmerstudio"), src / "elmerstudio", ignore=shutil.ignore_patterns("__pycache__"))
    out = tmp_path / "wheel"
    run = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-q",
                          "-w", str(out), str(src)], capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stderr[-2000:]
    (wheel,) = [f for f in os.listdir(out) if f.endswith(".whl")]
    with zipfile.ZipFile(out / wheel) as z:
        from elmerstudio import PACKAGE_VERSION

        assert STEP in z.namelist(), [n for n in z.namelist() if "/cad/" in n]
        assert z.read(STEP) == open(os.path.join(ROOT, STEP), "rb").read()
        (metadata,) = (name for name in z.namelist() if name.endswith(".dist-info/METADATA"))
        assert BytesParser().parsebytes(z.read(metadata))["Version"] == PACKAGE_VERSION


def test_pyinstaller_spec_collects_the_cad_folder():
    """The portable build is made from the spec, which must list the folder (the spec itself runs only under
    PyInstaller; this reads it)."""
    with open(os.path.join(ROOT, "packaging", "elmerstudio.spec"), encoding="utf-8") as f:
        text = f.read()
    assert '"elmerstudio", "core", "cad"' in text and 'os.path.join("elmerstudio", "core", "cad")' in text


def test_frozen_optics_requires_its_packaged_binary(tmp_path, monkeypatch):
    """A frozen build must not use a development binary, even with a warm cache."""
    from elmerstudio.core import optical_native as native
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(native, "__file__", str(tmp_path / "optical_native.py"))
    assert native.library_path().parent == tmp_path
    with pytest.raises(RuntimeError, match="package integrity check failed"):
        native.prepare()
    with pytest.raises(RuntimeError, match="bundled Ray Optics backend"):
        native.build()
    native.library_path().write_bytes(b"not a shared library")
    with pytest.raises(RuntimeError, match="package integrity check failed"):
        native.prepare()


def test_application_only_package_ignores_download_and_bundle_overrides(tmp_path, monkeypatch):
    from elmerstudio.core import solvers

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("ALPHA_NUMERICAL_APP_ONLY", "1")
    monkeypatch.setenv("ELMERSTUDIO_OFFLINE", "0")
    monkeypatch.setenv("ALPHA_NUMERICAL_DATA", str(tmp_path))
    pin = solvers.pin("elmer")
    assert solvers.offline()
    assert solvers.bundled_archive(pin) is None
    with pytest.raises(solvers.SolverError, match="does not download solvers"):
        solvers.download(pin, str(tmp_path / pin.file))


@pytest.mark.parametrize("name", ["ElmerSolver", "ElmerSolver_mpi.exe", "foamRun", "private.esm"])
def test_payload_inventory_rejects_external_solvers_and_project_files(tmp_path, name):
    inventory = runpy.run_path(os.path.join(ROOT, "packaging", "inventory.py"))
    nested = tmp_path / "_internal"
    nested.mkdir()
    (nested / name).touch()
    with pytest.raises(RuntimeError, match="Forbidden content in application payload"):
        inventory["files_and_abi"](tmp_path)


@pytest.mark.parametrize(("version", "expected"), [("0.1.0.dev0", "0.1.0.0"),
                                                     ("2.6.13rc2", "2.6.13.0"),
                                                     ("12.4.7.3", "12.4.7.3")])
def test_windows_product_version_uses_release_components(version, expected):
    installer = runpy.run_path(os.path.join(ROOT, "packaging", "windows_installer.py"))
    assert installer["windows_version"](version) == expected
