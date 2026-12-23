"""Diagnostics for exercising the final frozen application with synthetic data."""
from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path

from . import APP_NAME, __version__


def save_result_evidence(window, solution, directory, *, render):
    """Export proof of actual rendering and a numerical sample from the heat sink."""
    directory.mkdir(parents=True, exist_ok=True)
    try:
        if solution is None or solution.validity_label != "converged":
            raise ValueError("Expected a converged solution")
        result = {"elements": int(window.mesh.stats["elements"]),
                  "computational_environment": solution.meta.get("computational_environment")}
        field = solution.evaluate("T")
        result["temperature_K"] = {"minimum": float(field.min()), "maximum": float(field.max())}
        if render:
            snapshot = directory / "heat-sink.png"
            window.graphics.snapshot(str(snapshot))
            # Validate pixels rather than an allocated plot group.
            from PIL import Image
            with Image.open(snapshot) as image:
                if len(set(image.convert("RGB").resize((24, 24)).getdata())) < 2:
                    raise ValueError("The rendered image is blank")
                result["image_pixels"] = list(image.size)
        from .core import project
        project.save(window.model, str(directory / "heat-sink.esm"), window.workdir)
        result["ok"] = True
        return result
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _project_check(directory, mode):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from .core import builder, project
    from .ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(directory / "settings.ini"), QSettings.IniFormat)
    window = MainWindow(show_new=False, settings=settings)
    window.no_modal = True
    legacy = directory / "Legacy model.esm"
    saved = directory / "Round trip.esm"
    try:
        if mode == "save":
            # The original archive format held a model without an integrity manifest.
            with zipfile.ZipFile(legacy, "w") as archive:
                archive.writestr("model.json", json.dumps(builder.new_model(None).to_dict()))
            window.open_file(str(legacy))
            if Path(window.file_path or "") != legacy or not window.file_save_as(str(saved)):
                raise ValueError("Legacy open or Save As failed")
        else:
            window._refresh_recent()
            actions = [action for action in window.recent_menu.actions() if action.toolTip() == str(saved)]
            if len(actions) != 1:
                raise ValueError("The saved project did not survive a process restart in Recent")
            actions[0].trigger()
            model, workdir = project.load(str(saved))
            try:
                if Path(window.file_path or "") != saved or model.to_dict() != window.model.to_dict():
                    raise ValueError("Recent Projects opened a different model")
                if model.load_problems or not model.solutions_current:
                    raise ValueError("The saved project has archive errors")
            finally:
                project.discard_workdir(workdir)
        return {"mode": mode, "ok": True}
    finally:
        window.close()
        app.processEvents()


def package_check(argv):
    from .app import _get_commit
    from .core import solvers

    parser = argparse.ArgumentParser(prog="--package-check")
    parser.add_argument("mode", choices=("info", "save", "reopen"))
    parser.add_argument("report", type=Path)
    args = parser.parse_args(argv)
    report = {"name": APP_NAME, "version": __version__, "commit": _get_commit(),
              "frozen": bool(getattr(sys, "frozen", False)), "solvers_offline": solvers.offline(),
              "update_child": os.environ.get("ALPHA_NUMERICAL_UPDATE_CHILD") == "1"}
    try:
        if args.mode == "info":
            report["ok"] = True
        else:
            report.update(_project_check(args.report.parent, args.mode))
    except Exception as exc:
        report.update(ok=False, error=str(exc))
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["ok"] else 1
