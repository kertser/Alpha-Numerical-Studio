"""Exercise final application bytes and retain review evidence only."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import APP_NAME, PACKAGE_VERSION, __version__ as VERSION  # noqa: E402


def document(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class Verification:
    def __init__(self, directory, profile, commit, reference):
        self.directory = directory
        self.profile = profile
        self.commit = commit
        self.reference = reference
        self.env = dict(os.environ)
        for key in ("PYTHONPATH", "PYTHONHOME", "CXX", "ELMER_HOME", "ELMER_LIB", "ALPHA_NUMERICAL_DATA",
                    "ALPHA_NUMERICAL_UPDATES", "ALPHA_NUMERICAL_UPDATE_CHILD", "ALPHA_NUMERICAL_UPDATE_ACTIVITY",
                    "ALPHA_NUMERICAL_UPDATE_MODEL",
                    "ALPHA_NUMERICAL_SOLVER_CACHE", "OPENFOAM_ROOT", "ALPHA_NUMERICAL_APP_ONLY", "ALPHA_PACKAGED_ROOT"):
            self.env.pop(key, None)
        if os.name == "nt":
            system = Path(os.environ["SystemRoot"])
            self.env["PATH"] = os.pathsep.join(map(str, (system / "System32", system)))
        else:
            self.env["PATH"] = "/usr/bin:/bin"
            authority = Path.home() / ".Xauthority"
            if authority.is_file():
                self.env.setdefault("XAUTHORITY", str(authority))
            self.env["HOME"] = str(profile)
        self.user_data = profile / "data"
        tmp = profile / "temp"
        tmp.mkdir()
        self.env.update(APPIMAGE_EXTRACT_AND_RUN="1", ALPHA_NUMERICAL_OFFLINE="0", OMP_NUM_THREADS="2",
                        TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp),
                        ALPHA_NUMERICAL_DATA=str(self.user_data),
                        ALPHA_NUMERICAL_LIBRARY_DIR=str(profile / "library"),
                        ALPHA_NUMERICAL_RECOVERY_DIR=str(profile / "recovery"),
                        XDG_CONFIG_HOME=str(profile / "config"), XDG_STATE_HOME=str(profile / "state"),
                        XDG_DATA_HOME=str(profile / "desktop-data"), XDG_CACHE_HOME=str(profile / "cache"))
        self.sentinel = self.user_data / "preserve-user-data.txt"
        self.user_data.mkdir()
        self.sentinel.write_text("Synthetic preservation check\n", encoding="utf-8")
        self.project = profile / "Round trip.esm"
        self.library = profile / "library" / "synthetic-library.txt"
        self.library.parent.mkdir()
        self.library.write_text("Synthetic scientific library", encoding="utf-8")

    def run(self, label, command, env=None, timeout=240, *, reject=False):
        log = self.directory / (label + ".log")
        with log.open("wb") as stream:
            p = subprocess.run(list(map(str, command)), cwd=self.profile, env=env or self.env,
                               stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        application_log = Path(self.env["TEMP"]) / "alpha-numerical-studio.log"
        if application_log.is_file():
            shutil.copy2(application_log, self.directory / (label + "-application.log"))
        require((p.returncode != 0) if reject else (p.returncode == 0),
                f"{label} exited {p.returncode}; see {log}")

    def package(self, executable, label, mode):
        path = self.profile / f"{label}-{mode}.json"
        self.run(f"{label}-{mode}", [executable, "--package-check", mode, path])
        report = document(path)
        require(report["ok"] and report["frozen"] and report["solvers_offline"], f"Package check: {report}")
        require(report["commit"] == self.commit and report["version"] == VERSION and
                report["name"] == APP_NAME, f"Build identity mismatch: {report}")
        shutil.copy2(path, self.directory)
        return report

    def update_health(self, executable, label):
        proof = self.directory / f"{label}-update-health.json"
        self.run(f"{label}-update-health", [executable, "--update-health", proof])
        report = document(proof)
        require(report == {"ok": True, "name": APP_NAME, "version": PACKAGE_VERSION,
                           "native_optical": True}, f"Update health: {report}")

    def update_roundtrip(self, executable, artifact, model):
        from tools.verification.update_fixture import SignedMirror
        from studio.core.update_manager import UpdateManager

        root = self.profile / ("update-qualification-" + model)
        manager = UpdateManager(root / "store", model=model, installed_version="0.0.0")
        mirror = SignedMirror(root / "mirror", "development")
        mirror.enroll(manager)
        if not self.project.is_file():
            self.package(executable, "update-preservation", "save")
        project = self.project.read_bytes()
        mirror.release("application", PACKAGE_VERSION, artifact, model=model)
        selection = ("development", "application", mirror.path)
        plan = manager.plan(*selection)
        manager.stage(*selection, plan.approval)
        manager.activate(*selection, plan.approval)
        path = self.profile / (model + "-activated-identity.json")
        env = dict(self.env, ALPHA_NUMERICAL_UPDATES=str(manager.root))
        launch_start = time.perf_counter()
        self.run(f"{model}-updated-launch", [executable, "--package-check", "info", path], env=env)
        launch_seconds = time.perf_counter() - launch_start
        activated = document(path)
        require(activated["commit"] == self.commit and activated["update_child"],
                "The launcher did not dispatch into the activated package")
        selected = manager.active_path("application")
        require(selected is not None and selected.is_file(), "An isolated application slot was not activated")
        if model == "linux-appimage":
            with selected.open("r+b") as stream:
                original = stream.read(1)
                stream.seek(0)
                stream.write(bytes([original[0] ^ 1]))
        else:
            (selected.parent / "_internal" / "unexpected-file.dat").write_bytes(b"synthetic slot corruption")
        rejected = self.profile / (model + "-rejected-identity.json")
        self.run(f"{model}-corrupt-launch", [executable, "--package-check", "info", rejected], env=env, reject=True)
        require(not rejected.exists(), "A corrupted activated payload was allowed to run")
        original = self.profile / (model + "-original-identity.json")
        self.run(f"{model}-original-launch", [executable, "--original", "--package-check", "info", original], env=env)
        require(document(original)["commit"] == self.commit and not document(original)["update_child"],
                "The original application did not start for recovery")
        require(manager.active_path("application") == selected, "One-time recovery changed the active update")
        require(manager.rollback("application")["baseline"], "Rollback did not restore the original launcher")
        require(manager.active_path("application") is None, "Rollback left an active update")
        self.preserve(project)
        (self.directory / (model + "-packaged-update.json")).write_text(json.dumps({
            "model": model, "version": plan.version, "artifact_sha256": plan.sha256, "revision": self.commit,
            "activated": True, "rolled_back": True, "user_data_preserved": True,
            "corrupt_slot_rejected": True, "original_launch_verified": True,
            "verified_launch_seconds": round(launch_seconds, 3),
        }, indent=2) + "\n", encoding="utf-8")

    def optical(self, executable, label):
        proof = self.directory / f"{label}-optical.json"
        self.run(f"{label}-optical", [executable, "--selftest-optical", proof])
        report = document(proof)
        require(report["ok"], f"Native optical failure: {report}")
        optical = self.reference["optical"]
        for key in ("absorbed_W", "mean_absorbed_energy_J_m3"):
            require(math.isclose(report[key], optical[key], rel_tol=optical["relative_tolerance"]),
                    f"{key} outside baseline tolerance: {report[key]} vs {optical[key]}")

    def geometry(self, executable, label, elmer_home=None, render=False, no_solver=False):
        proof = self.directory / f"{label}-gui.json"
        settings = self.profile / "geometry.ini"
        args = [executable, "--example", "heat_sink", "--no-new", "--quit-after", "0.1", "--selftest-out",
                proof, "--selftest-settings", settings, "--selftest-mesh"]
        if elmer_home:
            args += ["--elmer-home", elmer_home, "--selftest-compute",
                     "--selftest-artifacts", self.directory / f"{label}-results"]
        if render:
            require(elmer_home is not None, "Rendering verification requires an external solver.")
            args += ["--selftest-ui"]
        self.run(f"{label}-gui", args)
        report = document(proof)
        require(report["stages"]["geometry"] == report["stages"]["mesh"] == "built", str(report))
        require(no_solver is False or report["elmer"] is False, "A solver was detected in the clean-machine run.")
        if elmer_home:
            require(report["elmer_source"] == "setting" and report["stages"]["compute"] == "converged", str(report))
            require(report["artifacts"]["ok"], str(report))
            environment = report["artifacts"]["computational_environment"]
            require(environment and environment["solver"] == "elmer" and environment["version"],
                    f"The packaged solution did not record its Elmer environment: {environment}")
            thermal = self.reference["heat_sink"]
            for name in ("minimum", "maximum"):
                observed = report["artifacts"]["temperature_K"][name]
                require(math.isclose(observed, thermal["temperature_K"][name], rel_tol=0,
                                     abs_tol=thermal["absolute_tolerance_K"]), f"Heat-sink {name}: {observed} K")
            if render:
                require("image_pixels" in report["artifacts"], "VTK did not export an image")

    def preserve(self, project_data):
        require(self.sentinel.read_text() == "Synthetic preservation check\n", "User data was modified")
        require(self.project.read_bytes() == project_data, "An existing project was modified")
        require(self.library.read_text() == "Synthetic scientific library", "User library was modified")
        require((self.profile / "settings.ini").is_file(), "Project history settings disappeared")

    def installers(self, executable, installer, artifact):
        if not self.project.is_file():
            self.package(executable, "portable", "save")
        project_data = self.project.read_bytes()
        if installer.suffix.lower() == ".exe":
            self.windows_installers(installer, project_data, artifact)
        else:
            desktop = self.profile / "Desktop"
            desktop.mkdir()
            env = dict(self.env)
            for label in ("first-install", "reinstall"):
                self.run(label, ["/bin/sh", installer, "install", executable, "--desktop"], env)
                root = Path(env["XDG_DATA_HOME"]) / "alpha-numerical-studio-appimage"
                installed = root / "AlphaNumericalStudio.AppImage"
                require((desktop / "Alpha-Numerical Studio (AppImage).desktop").is_file(), "Missing desktop shortcut")
                require((Path(env["XDG_DATA_HOME"]) / "applications/alpha-numerical-studio-appimage.desktop").is_file(),
                        "Missing menu entry")
                self.package(installed, label, "reopen")
                self.preserve(project_data)
            self.run("uninstall", ["/bin/sh", installer, "uninstall"], env)
            require(not root.exists() and not list(desktop.iterdir()), "Linux uninstall left integration files")
            self.preserve(project_data)


    def windows_installers(self, installer, project_data, artifact):
        import winreg

        from windows_installer import windows_version

        local = Path(self.env["LOCALAPPDATA"])
        root = local / "Programs/Alpha-Numerical Studio"
        installed = root / "app/AlphaNumericalStudio.exe"
        uninstaller = root / "Uninstall.exe"
        key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AlphaNumericalStudio"

        def registration():
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                    values = (winreg.EnumValue(handle, i) for i in range(winreg.QueryInfoKey(handle)[1]))
                    return {name: value for name, value, kind in values}
            except FileNotFoundError:
                return None

        require(not root.exists() and registration() is None,
                "Installer verification requires a runner without an existing Windows installation")
        foreign = self.profile / "Other installation" / "Other application.exe"
        foreign.parent.mkdir()
        foreign.write_text("synthetic unrelated installation", encoding="utf-8")
        fixture_path = self.profile / "unrelated.lnk"
        ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        script = """
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($env:ALPHA_TEST_LINK)
$link.TargetPath = $env:ALPHA_TEST_TARGET
$link.Save()
$version = (Get-Item -LiteralPath $env:ALPHA_TEST_SETUP).VersionInfo
@{
  menu = [Environment]::GetFolderPath('Programs')
  desktop = [Environment]::GetFolderPath('DesktopDirectory')
  display = $version.ProductVersion
  file = $version.FileVersion
  numeric = "$($version.ProductMajorPart).$($version.ProductMinorPart).$($version.ProductBuildPart).$($version.ProductPrivatePart)"
} | ConvertTo-Json -Compress
"""
        env = dict(self.env, ALPHA_TEST_SETUP=str(installer), ALPHA_TEST_LINK=str(fixture_path),
                   ALPHA_TEST_TARGET=str(foreign))
        identity = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                                  check=True, capture_output=True, encoding="utf-8")
        metadata = json.loads(identity.stdout)
        require(metadata["display"] == metadata["file"] == VERSION and
                metadata["numeric"] == windows_version(PACKAGE_VERSION), f"Wrong setup metadata: {metadata}")
        menu = Path(metadata["menu"]) / f"{APP_NAME}.lnk"
        desktop = Path(metadata["desktop"]) / f"{APP_NAME}.lnk"
        require(not menu.exists() and not desktop.exists(), "Installer verification requires unused shortcut paths")
        unrelated = fixture_path.read_bytes()

        # An unmanaged program directory or an occupied registration must block setup.
        unmanaged = installed.parent / "foreign-program.txt"
        unmanaged.parent.mkdir(parents=True)
        unmanaged.write_text("unowned file", encoding="utf-8")
        self.run("occupied-installation", [installer, "/S"], reject=True)
        require(unmanaged.read_text(encoding="utf-8") == "unowned file" and not installed.exists(),
                "Setup modified an unmanaged installation directory")
        unmanaged.unlink()
        unmanaged.parent.rmdir()
        root.rmdir()
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
            winreg.SetValueEx(handle, "InstallLocation", 0, winreg.REG_SZ, str(foreign.parent))
        try:
            self.run("occupied-registration", [installer, "/S"], reject=True)
            require(registration() == {"InstallLocation": str(foreign.parent)} and not root.exists(),
                    "Setup modified a registration for another installation")
        finally:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)

        def install(label, *options):
            self.run(label, [installer, "/S", *options], timeout=420)
            details = registration()
            require(installed.is_file() and details is not None, "Windows installer target mismatch")
            require(Path(details["InstallLocation"]) == root and details["DisplayVersion"] == VERSION,
                    f"Incorrect per-user registration: {details}")
            self.package(installed, label, "reopen")
            self.preserve(project_data)

        install("first-install")
        self.update_roundtrip(installed, artifact, "windows-installed")
        require(menu.is_file() and not desktop.exists(), "Default shortcuts differ from the selected features")
        require(menu.read_bytes() == (root / "alpha-start-menu-shortcut.lnk").read_bytes(),
                "Start menu shortcut has no ownership record")

        # Replace the menu item and occupy the optional desktop path with a real unrelated shortcut.
        menu.write_bytes(unrelated)
        desktop.write_bytes(unrelated)
        install("shortcut-collision", "/DESKTOPSHORTCUT")
        require(menu.read_bytes() == desktop.read_bytes() == unrelated, "Setup overwrote an unrelated shortcut")
        require(not (root / "alpha-desktop-shortcut.lnk").exists(), "Setup claimed an unrelated shortcut")
        desktop.unlink()
        install("optional-desktop", "/DESKTOPSHORTCUT")
        require(desktop.is_file() and desktop.read_bytes() == (root / "alpha-desktop-shortcut.lnk").read_bytes(),
                "The selected desktop shortcut was not created and recorded")
        sentinel = root / "user-project.txt"
        sentinel.write_text("synthetic user file", encoding="utf-8")
        self.run("uninstall", [uninstaller, "/S"])
        # NSIS relaunches from a temporary directory. Wait for the worker and its registered entry.
        cleanup = (installed, root / "alpha-package.marker", uninstaller, desktop)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and (any(path.exists() for path in cleanup) or registration() is not None):
            time.sleep(.5)
        remaining = [str(path) for path in cleanup if path.exists()]
        require(not remaining and registration() is None, f"Windows uninstall did not finish: {remaining}")
        require(menu.read_bytes() == unrelated, "Uninstall removed or modified the replaced Start menu shortcut")
        require(sentinel.read_text(encoding="utf-8") == "synthetic user file" and
                foreign.read_text(encoding="utf-8") == "synthetic unrelated installation",
                "Windows uninstall modified unowned files")
        self.preserve(project_data)
        menu.unlink()  # Remove the synthetic fixture after proving it survived.
        (self.directory / "windows-installer.json").write_text(json.dumps({
            "display_version": metadata["display"],
            "numeric_version": metadata["numeric"],
            "default_desktop_shortcut_absent": True,
            "opt_in_desktop_shortcut_created_and_removed": True,
            "colliding_shortcuts_preserved": True,
            "replacement_shortcut_preserved_on_uninstall": True,
            "unmanaged_installation_and_registry_preserved": True,
        }, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--elmer-home", type=Path)
    parser.add_argument("--installer", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--expect-no-solver", action="store_true")
    args = parser.parse_args()
    reference = document(Path(__file__).with_name("reference.json"))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix=".alpha-package-test-", dir=Path.home()) as temp:
        profile = Path(temp)
        v = Verification(out, profile, args.revision, reference)
        executable = args.artifact.resolve()
        if executable.suffix == ".zip":
            with zipfile.ZipFile(executable) as archive:
                archive.extractall(profile / "portable")
            executable = profile / "portable/AlphaNumericalStudio/AlphaNumericalStudio.exe"
        v.package(executable, "portable", "info")
        v.update_health(executable, "portable")
        model = "windows-portable" if args.artifact.suffix == ".zip" else "linux-appimage"
        v.update_roundtrip(executable, args.artifact.resolve(), model)
        v.optical(executable, "portable")
        v.geometry(executable, "portable", args.elmer_home, args.render, args.expect_no_solver)
        if args.installer:
            v.installers(executable, args.installer.resolve(), args.artifact.resolve())
        else:
            v.package(executable, "portable", "save")
            v.package(executable, "portable", "reopen")
    print(f"Packaged verification passed: {out}")


if __name__ == "__main__":
    main()
