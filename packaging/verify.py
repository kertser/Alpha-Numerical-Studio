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
        for key in ("PYTHONPATH", "PYTHONHOME", "CXX", "ELMER_HOME", "ELMER_LIB", "ELMERSTUDIO_DATA",
                    "ELMERSTUDIO_SOLVER_CACHE", "OPENFOAM_ROOT", "ALPHA_NUMERICAL_APP_ONLY", "ALPHA_PACKAGED_ROOT"):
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
        self.env.update(APPIMAGE_EXTRACT_AND_RUN="1", ELMERSTUDIO_OFFLINE="0", OMP_NUM_THREADS="2",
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

    def run(self, label, command, env=None, timeout=240):
        log = self.directory / (label + ".log")
        with log.open("wb") as stream:
            p = subprocess.run(list(map(str, command)), cwd=self.profile, env=env or self.env,
                               stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        application_log = Path(self.env["TEMP"]) / "alpha-numerical-studio.log"
        if application_log.is_file():
            shutil.copy2(application_log, self.directory / (label + "-application.log"))
        require(p.returncode == 0, f"{label} exited {p.returncode}; see {log}")

    def package(self, executable, label, mode):
        path = self.profile / f"{label}-{mode}.json"
        self.run(f"{label}-{mode}", [executable, "--package-check", mode, path])
        report = document(path)
        require(report["ok"] and report["frozen"] and report["solvers_offline"], f"Package check: {report}")
        require(report["commit"] == self.commit and report["version"] == "0.1.0-dev" and
                report["name"] == "Alpha-Numerical Studio", f"Build identity mismatch: {report}")
        shutil.copy2(path, self.directory)
        return report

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

    def installers(self, executable, installer):
        self.package(executable, "portable", "save")
        project_data = self.project.read_bytes()
        if installer.suffix.lower() == ".exe":
            import winreg

            local = Path(os.environ["LOCALAPPDATA"])
            root = local / "Programs/Alpha-Numerical Studio"
            installed = root / "app/AlphaNumericalStudio.exe"
            require(not root.exists(),
                    "Installer verification requires a runner without an existing Windows installation.")
            key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AlphaNumericalStudio"
            menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Alpha-Numerical Studio"

            def install(label):
                self.run(label, [installer, "/S"], timeout=420)
                require(installed.is_file(), "Windows installer target mismatch")
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                    require(Path(winreg.QueryValueEx(handle, "InstallLocation")[0]) == root, "Missing per-user entry")
                require((menu / "Alpha-Numerical Studio.lnk").is_file(), "Missing Start menu shortcut")
                self.package(installed, label, "reopen")
                self.preserve(project_data)

            install("first-install")
            install("reinstall")
            sentinel = root / "user-project.txt"
            sentinel.write_text("synthetic user file")
            self.run("uninstall", [root / "Uninstall.exe", "/S"])

            def registered():
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key):
                        return True
                except FileNotFoundError:
                    return False

            # NSIS relaunches its uninstaller from a temporary directory. Its first
            # process can exit while the worker is still walking the file manifest.
            cleanup = (installed, root / "alpha-package.marker", root / "Uninstall.exe",
                       menu / "Alpha-Numerical Studio.lnk")
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and (any(path.exists() for path in cleanup) or registered()):
                time.sleep(.5)
            remaining = [str(path) for path in cleanup if path.exists()]
            require(not remaining and not registered(), f"Windows uninstall did not finish: {remaining}")
            require(sentinel.read_text() == "synthetic user file", "Windows uninstall modified a user file")
            self.preserve(project_data)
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
        v.optical(executable, "portable")
        v.geometry(executable, "portable", args.elmer_home, args.render, args.expect_no_solver)
        if args.installer:
            v.installers(executable, args.installer.resolve())
        else:
            v.package(executable, "portable", "save")
            v.package(executable, "portable", "reopen")
    print(f"Packaged verification passed: {out}")


if __name__ == "__main__":
    main()
