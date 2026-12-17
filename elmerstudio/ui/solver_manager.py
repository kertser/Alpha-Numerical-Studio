"""Desktop front end for the shared solver inventory and profile store."""
from __future__ import annotations

import json
from threading import Event

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog,
                               QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from ..core import solvers
from ..core.solver_storage import SolverError


class _Task(QThread):
    result = Signal(object)
    error = Signal(str)
    progress = Signal(object, object)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.cancel = Event()

    def run(self):
        try:
            self.result.emit(self.operation(self.cancel.is_set, self.progress.emit))
        except Exception as exc:
            self.error.emit(str(exc))


class SolverManagerDialog(QDialog):
    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.task = None
        self.rows = []
        self.setWindowTitle("Solver Manager")
        self.resize(900, 550)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Solver", "Source", "Version", "Installation"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)
        inventory = QHBoxLayout()
        self.buttons = []

        def button(row, title, callback, busy_sensitive=True):
            control = QPushButton(title)
            row.addWidget(control)
            control.clicked.connect(callback)
            if busy_sensitive:
                self.buttons.append(control)
            return control

        button(inventory, "Refresh", self.refresh)
        button(inventory, "Check", self.check)
        button(inventory, "Use selected installation", self.use_selected)
        button(inventory, "Add external profile…", self.add_profile)
        inventory.addStretch(1)
        layout.addLayout(inventory)
        profiles = QHBoxLayout()
        profiles.addWidget(QLabel("Saved profiles"))
        self.profiles = QComboBox()
        profiles.addWidget(self.profiles, 1)
        button(profiles, "Activate", self.activate)
        self.kind = QComboBox()
        self.kind.addItems(["elmer", "openfoam", "mpi"])
        profiles.addWidget(self.kind)
        button(profiles, "Use automatic", lambda: self.change_selection(self.kind.currentText()))
        button(profiles, "Rollback", self.rollback)
        layout.addLayout(profiles)
        installation = QHBoxLayout()
        installation.addWidget(QLabel("Elmer distributions"))
        button(installation, "Install verified archive…", self.offline)
        button(installation, "Install from manifest…", self.custom_archive)
        button(installation, "Download approved build…", self.online)
        installation.addStretch(1)
        layout.addLayout(installation)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(135)
        self.output.setPlaceholderText("Select an installation and choose Check to inspect its runtime.")
        layout.addWidget(self.output)
        bottom = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.hide()
        bottom.addWidget(self.progress, 1)
        self.cancel = button(bottom, "Cancel operation", self.stop, busy_sensitive=False)
        self.cancel.setEnabled(False)
        self.close_button = button(bottom, "Close", self.reject, busy_sensitive=False)
        layout.addLayout(bottom)
        self.refresh()

    def _start(self, operation, callback, *, cancellable=False):
        if self.task is not None:
            return
        self.task = _Task(operation, self)
        for button in self.buttons:
            button.setEnabled(False)
        self.cancel.setEnabled(cancellable)
        self.close_button.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.task.progress.connect(self._progress)
        self.task.result.connect(callback)
        self.task.error.connect(self.output.setPlainText)
        self.task.finished.connect(self._finished)
        self.task.start()

    def _progress(self, done, total):
        self.progress.setRange(0, 100)
        self.progress.setValue(min(100, round(100 * done / max(1, total))))

    def _finished(self):
        self.task.deleteLater()
        self.task = None
        for button in self.buttons:
            button.setEnabled(True)
        self.cancel.setEnabled(False)
        self.close_button.setEnabled(True)
        self.progress.hide()

    def stop(self):
        if self.task is not None:
            self.task.cancel.set()
            self.cancel.setEnabled(False)
            self.output.setPlainText("Cancelling the installation…")

    def reject(self):
        if self.task is None:
            super().reject()

    def closeEvent(self, event):
        if self.task is not None:
            event.ignore()
        else:
            super().closeEvent(event)

    def refresh(self):
        self._start(lambda cancel, progress: (self.manager.inventory(), self.manager.configuration()), self._populate)

    def _populate(self, snapshot):
        self.rows, config = snapshot
        self.table.setRowCount(len(self.rows))
        for index, item in enumerate(self.rows):
            for col, value in enumerate((item.solver, item.ownership, item.version, item.path or item.diagnostic)):
                cell = QTableWidgetItem(value or "—")
                cell.setToolTip(value or "")
                self.table.setItem(index, col, cell)
        if self.rows and self.table.currentRow() < 0:
            self.table.selectRow(0)
        self._populate_profiles(config)

    def _populate_profiles(self, config):
        self.profiles.clear()
        for name, profile in sorted(config["profiles"].items()):
            solver = profile["solver"]
            current = " (active)" if config["active"].get(solver) == name else ""
            self.profiles.addItem(f"{name} · {solver}{current}", (solver, name))

    def check(self):
        row = self.table.currentRow()
        if row >= 0:
            item = self.rows[row]
            self._start(lambda cancel, progress: self.manager.health(item.solver, path=(
                item.path if item.solver != "optical" else None)),
                lambda result: self.output.setPlainText(json.dumps(result, indent=2)))

    def use_selected(self):
        row = self.table.currentRow()
        if row >= 0:
            item = self.rows[row]
            if item.path and item.solver != "optical":
                self._register(item.solver, item.path)

    def add_profile(self):
        kind, ok = QInputDialog.getItem(self, "External solver", "Solver", ["elmer", "openfoam", "mpi"], 0, False)
        if not ok:
            return
        path, ok = QInputDialog.getText(self, "External solver", "Installation folder, executable or WSL path")
        if ok and path.strip():
            self._register(kind, path.strip())

    def _register(self, kind, path):
        name, ok = QInputDialog.getText(self, "Save solver profile", "Profile name")
        if ok and name.strip():
            name = name.strip()
            def save(cancel, progress):
                self.manager.register(name, kind, path)
                self.manager.activate(kind, name)
                return name, self.manager.configuration()
            self._start(save, lambda value: self._selection_result(kind, value))

    def activate(self):
        entry = self.profiles.currentData()
        if entry:
            self.change_selection(*entry)

    def change_selection(self, kind, name=None):
        self._start(lambda cancel, progress: (self.manager.activate(kind, name), self.manager.configuration()),
                    lambda value: self._selection_result(kind, value))

    def rollback(self):
        kind = self.kind.currentText()
        self._start(lambda cancel, progress: (self.manager.rollback(kind), self.manager.configuration()),
                    lambda value: self._selection_result(kind, value))

    def _selection_result(self, kind, value):
        name, config = value
        self._populate_profiles(config)
        self.output.setPlainText(f"{kind}: {name or 'automatic discovery'} is active.")

    def offline(self):
        archive, _ = QFileDialog.getOpenFileName(self, "Verified Elmer archive", "", "Solver archives (*.tar.gz *.zip *.tar.xz *.tar.bz2 *.tar)")
        if archive:
            self._install(archive=archive)

    def custom_archive(self):
        manifest, _ = QFileDialog.getOpenFileName(self, "Operator-approved Elmer manifest", "", "JSON (*.json)")
        if not manifest:
            return
        try:
            entries = [entry for entry in solvers.load_manifest(manifest)
                       if entry["name"] == "elmer" and solvers.platform_key() in entry["platforms"]]
        except SolverError as exc:
            self.output.setPlainText(str(exc))
            return
        if not entries:
            self.output.setPlainText("This manifest does not describe an Elmer build for this host.")
            return
        versions = {f"{entry['version']} ({entry['build']})": entry for entry in entries}
        selection = next(iter(versions))
        if len(versions) > 1:
            selection, ok = QInputDialog.getItem(self, "Manifest builds", "Version and build", list(versions), 0, False)
            if not ok:
                return
        entry = versions[selection]
        archive, _ = QFileDialog.getOpenFileName(self, "Verified Elmer archive", "", "Solver archives (*.tar* *.zip)")
        if archive:
            self._install(archive=archive, manifest=manifest, version=entry["version"], build=entry["build"])

    def online(self):
        try:
            package = self.manager.distribution()
        except Exception as exc:
            self.output.setPlainText(str(exc))
            return
        if QMessageBox.question(self, "Download Elmer",
                                f"Install {package.label} ({package.size / 2**20:.0f} MiB) from its approved source?\n"
                                f"{package.url}\n\nThe archive is checked against SHA-256 and installed for this user.") == QMessageBox.StandardButton.Yes:
            self._install(online=True)

    def _install(self, **origin):
        def work(cancel, progress):
            path = self.manager.install(cancel=cancel, progress=progress, **origin)
            return path, (self.manager.inventory(), self.manager.configuration())

        def installed(value):
            path, snapshot = value
            self._populate(snapshot)
            self.output.setPlainText(f"Installed at {path}. Use the installation row to activate it.")

        self.output.setPlainText("Verifying and installing Elmer…")
        self._start(work, installed, cancellable=True)
