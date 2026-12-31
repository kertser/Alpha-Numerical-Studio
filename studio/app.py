"""Application entry point:  python -m studio [model.esm] [--example KEY]."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import APP_ID, APP_NAME, APP_SLUG, __version__


def _fix_stdio():
    """Windowed (frozen) builds have no console: sys.stdout/stderr are None and any print would crash."""
    if sys.stdout is None or sys.stderr is None:
        import tempfile
        try:
            log = open(os.path.join(tempfile.gettempdir(), f"{APP_SLUG}.log"), "w", buffering=1, errors="replace")
        except OSError:
            log = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = log
        if sys.stderr is None:
            sys.stderr = log


def _get_commit():
    """The commit this build was made from.  A frozen build reads the ``.commit`` file that packaging/build.py writes
    next to the executable (or into PyInstaller's data folder); it never asks git, because a bundle in dist/ sits
    inside the source checkout and git would then report the checkout's HEAD whatever the bundle contains.  A
    development checkout asks git."""
    frozen = getattr(sys, "frozen", False)
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [here]
    if frozen:
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates += [exe_dir, getattr(sys, "_MEIPASS", None) or exe_dir,
                       os.path.dirname(os.path.dirname(exe_dir))]            # macOS: AlphaNumericalStudio.app/Contents/MacOS
    for d in candidates:
        try:
            with open(os.path.join(d, ".commit"), encoding="utf-8") as f:
                text = f.read().strip()
            if text:
                return text
        except OSError:
            pass
    if frozen:
        return "unknown"
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=here,
                                       stderr=subprocess.DEVNULL, text=True).strip() or "unknown"
    except Exception:
        return "unknown"


def _own_elmer_problem():
    """Why Studio's own Elmer could not be used (None when it could or was not needed)."""
    from .core import elmer
    return elmer.OWN_PROBLEM


def main(argv=None):
    _fix_stdio()
    # a one-file build: delete the unpacked copies that earlier runs ended by force left in the temporary folder
    from .core import extraction
    extraction.clean_up_in_background()
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["updates"]:
        from .update_cli import main as update_cli
        return update_cli(argv[1:])
    if argv[:1] == ["--update-health"] and len(argv) == 2:
        from . import PACKAGE_VERSION
        from .core import solvers
        from .core.update_repository import validate_verifier
        from PySide6.QtCore import qVersion
        optical = None
        if getattr(sys, "frozen", False):
            from .core import optical_native
            optical_native.prepare(allow_build=False)
            optical = True
        Path(argv[1]).write_text(json.dumps({"ok": bool(solvers.DISTRIBUTIONS and qVersion() and validate_verifier()), "name": APP_NAME,
                                           "version": PACKAGE_VERSION, "native_optical": optical}), encoding="utf-8")
        return 0
    if argv == ["--trusted-updates"]:
        # The baseline updater must remain available even if an activated slot cannot launch.
        from PySide6.QtWidgets import QApplication
        from .ui.update_manager import UpdateDialog

        app = QApplication.instance() or QApplication(sys.argv[:1])
        UpdateDialog().exec()
        return 0
    original = argv[:1] == ["--original"]
    if original:
        argv = argv[1:]
    update_failure = None
    if not original and not os.environ.get("ALPHA_NUMERICAL_UPDATE_CHILD"):
        from .core.update_manager import ActiveUpdateError, UpdateManager, UpdateError
        try:
            launched = UpdateManager().launch(argv)
            if launched is not None:
                return launched
        except (UpdateError, OSError) as exc:
            print(f"Cannot start the activated application: {exc}", file=sys.stderr)
            desktop = not argv or (len(argv) == 1 and not argv[0].startswith("-") and argv[0].lower().endswith(".esm"))
            display = sys.platform != "linux" or any(os.environ.get(key) for key in ("DISPLAY", "WAYLAND_DISPLAY"))
            if not isinstance(exc, ActiveUpdateError) or not desktop or not display:
                return 1
            update_failure = str(exc)
    if len(argv) == 2 and argv[0] == "--selftest-optical":
        from .core.optical_smoke import write_report
        return write_report(argv[1])
    if getattr(sys, "frozen", False) and argv[:1] == ["--package-check"]:
        from .packaged_verify import package_check
        return package_check(argv[1:])
    if argv and argv[0] == "run":
        from .core.headless import run_headless
        return run_headless(argv[1:])
    if argv and argv[0] == "solvers":
        from .solver_cli import main as solver_cli
        return solver_cli(argv[1:])
    ap = argparse.ArgumentParser(prog=APP_SLUG, description=APP_NAME)
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    ap.add_argument("file", nargs="?", help="model file (.esm) to open")
    ap.add_argument("--example", help="open an example model (busbar, heat_sink, cantilever, flow_cylinder, ...)")
    ap.add_argument("--elmer-home", help="Elmer installation folder (overrides the saved preference)")
    ap.add_argument("--no-new", action="store_true", help="do not show the New window at startup")
    ap.add_argument("--quit-after", type=float, default=0, help=argparse.SUPPRESS)   # smoke-testing the entry point
    ap.add_argument("--selftest-out", help=argparse.SUPPRESS)                       # write the smoke result to a file
    ap.add_argument("--selftest-compute", action="store_true", help=argparse.SUPPRESS)  # also solve + plot
    ap.add_argument("--selftest-ui", action="store_true", help=argparse.SUPPRESS)   # desktop acceptance checks
    ap.add_argument("--selftest-mesh", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--selftest-settings", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--selftest-artifacts", type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if (args.selftest_settings or args.selftest_artifacts) and not args.quit_after:
        ap.error("self-test settings and artifacts require --quit-after")
    # asked now: the window setup puts Elmer's folders on PATH and git is no longer found afterwards
    commit = _get_commit() if args.quit_after else None
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    import warnings
    warnings.filterwarnings("ignore", message=".*extract_surface.*")
    warnings.filterwarnings("ignore", message=".*Tight layout not applied.*")
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ID)
    app.setDesktopFileName(APP_SLUG)
    icon = "studio.ico" if sys.platform == "win32" else "studio.png"
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("identity") / icon)))
    if update_failure:
        from PySide6.QtWidgets import QMessageBox
        dialog = QMessageBox(QMessageBox.Warning, APP_NAME, "The activated application failed verification.")
        dialog.setInformativeText("You can open the original application for this session.")
        dialog.setDetailedText(update_failure)
        original_button = dialog.addButton("Start original application", QMessageBox.AcceptRole)
        dialog.addButton(QMessageBox.Cancel)
        dialog.exec()
        if dialog.clickedButton() != original_button:
            return 1
    from .ui import theme
    theme.apply(app)
    from .ui.main_window import MainWindow
    settings = QSettings(str(args.selftest_settings), QSettings.IniFormat) if args.selftest_settings else None
    w = MainWindow(args.file, elmer_home=args.elmer_home, show_new=not (args.no_new or args.example or args.file),
                   settings=settings)
    w.show()
    if args.example:
        w.open_example(args.example)
    if args.quit_after:
        from PySide6.QtCore import QTimer
        w.no_modal = True
        state = {"computed": None, "ui": None, "validity": None, "artifacts": None}

        def _after_idle(fn):
            if w.busy():
                QTimer.singleShot(250, lambda: _after_idle(fn))
            else:
                fn()

        def _compute():
            if args.selftest_ui:
                from .ui.acceptance import run_ui_selftest
                problems = run_ui_selftest(w)
                state["ui"] = "ok" if not problems else f"{len(problems)}-problems"
                for p in problems[:40]:
                    print("UI:", p, flush=True)
            if args.selftest_compute and w.inst and w.model.studies():
                state["computed"] = "running"
                w.compute(w.model.studies()[0])
                _after_idle(_report_compute)
            elif args.selftest_mesh and w.geo is not None:
                w.build_mesh()
                _after_idle(_quit)
            else:
                QTimer.singleShot(int(args.quit_after * 1000), _quit)

        def _report_compute():
            pgs = w.plot_groups()
            sol = w.solution_of(w._dataset_for(pgs[0])) if pgs else None
            state["computed"] = f"plots={len(pgs)} frames={len(sol.frames) if sol else 0}"
            state["validity"] = sol.validity_label if sol else None     # "converged", "not converged: ...", "STALE ..."
            if pgs:
                w.plot(pgs[0])
            if args.selftest_artifacts:
                from .packaged_verify import save_result_evidence
                state["artifacts"] = save_result_evidence(w, sol, args.selftest_artifacts, render=args.selftest_ui)
            QTimer.singleShot(1500, _quit)

        def _quit():
            # Parse computed state
            frames = 0
            plots = 0
            compute_stage = "not-run"
            if state["computed"]:
                if state["computed"] == "running":
                    compute_stage = "running"
                else:
                    # state["computed"] is like "plots=1 frames=1"
                    for part in state["computed"].split():
                        if part.startswith("plots="):
                            plots = int(part.split("=")[1])
                        elif part.startswith("frames="):
                            frames = int(part.split("=")[1])
                    if frames == 0:
                        compute_stage = "not-run"
                    elif state["validity"] == "converged":
                        compute_stage = "converged"
                    else:                      # a kept-unconverged, failed or stale solution is not a converged one
                        compute_stage = "not-converged"

            # Parse UI state
            ui_stage = "not-run"
            if state["ui"]:
                ui_stage = "ok" if state["ui"] == "ok" else "failed"

            # Determine overall pass/fail for required stages
            # Required stages: geometry, mesh, compute, plot, ui
            required_ok = True
            if w.geo is None and (args.example or args.file):
                required_ok = False         # a requested model must build; a bare launch has no model and is not a failure
            if args.selftest_compute and w.inst and w.model.studies():
                # compute was requested: it must have run and produced frames (a compute that never started
                # leaves state["computed"] empty and used to pass)
                if compute_stage != "converged":
                    required_ok = False
            if args.selftest_ui:
                if ui_stage != "ok":
                    required_ok = False
            if args.selftest_artifacts and not (state["artifacts"] or {}).get("ok"):
                required_ok = False
            if args.selftest_mesh and w.mesh is None:
                required_ok = False

            report = {
                "schema": 1,
                "commit": commit,
                "elmer": w.inst is not None,
                # which Elmer ran: "own" is Studio's pinned copy (core/solvers.py), not one on the system
                "elmer_source": w.inst.source if w.inst is not None else None,
                "elmer_home": w.inst.home if w.inst is not None else None,
                "elmer_problem": _own_elmer_problem(),
                "stages": {
                    "geometry": "built" if w.geo is not None else "not-run",
                    "mesh": "built" if w.mesh is not None else "not-run",
                    "compute": compute_stage,
                    "plot": "rendered" if plots > 0 else "not-run",
                    "ui": ui_stage
                },
                "counts": {
                    "nodes": sum(1 for _ in w.model.root.walk()),
                    "frames": frames,
                    "plots": plots
                }
            }
            if args.selftest_artifacts:
                report["artifacts"] = state["artifacts"]
            if args.selftest_compute and compute_stage != "converged":
                # a failed solve says why only in the Messages and Log panes: put their ends on stdout for the build log
                try:
                    w.logpane.flush()
                    print("MESSAGES:\n" + w.messages.view.toPlainText()[-3000:], flush=True)
                    print("LOG:\n" + w.logpane.view.toPlainText()[-6000:], flush=True)
                except Exception as exc:                 # diagnostics must not hide the report
                    print(f"(no pane text: {exc})", flush=True)
            report_json = json.dumps(report)
            print(report_json, flush=True)
            if args.selftest_out:
                with open(args.selftest_out, "w") as f:
                    f.write(report_json + "\n")
            w.dirty = False
            exit_code = 0 if required_ok else 1
            app.exit(exit_code)
            return exit_code
        QTimer.singleShot(3000, lambda: _after_idle(_compute))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main() or 0)
