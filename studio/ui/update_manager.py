"""Desktop controls for explicitly approved updates."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLineEdit,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout)

from ..core.update_manager import UpdateManager
from ..core.update_repository import CHANNELS, COMPONENTS, GITHUB_SOURCE
from .solver_manager import _Task


class UpdateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Updates")
        self.resize(700, 460)
        self.manager = UpdateManager()
        self.task = None
        self.approved_plan = None
        self.staged = False
        layout = QVBoxLayout(self)
        fields = QFormLayout()
        self.channel = QComboBox()
        self.channel.addItems(CHANNELS)
        self.component = QComboBox()
        self.component.addItems(COMPONENTS)
        self.source = QLineEdit()
        self.source.setPlaceholderText("Update source")
        source = QHBoxLayout()
        source.addWidget(self.source)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse)
        source.addWidget(browse)
        github = QPushButton("GitHub")
        github.clicked.connect(lambda: self.source.setText(GITHUB_SOURCE))
        source.addWidget(github)
        fields.addRow("Channel", self.channel)
        fields.addRow("Component", self.component)
        fields.addRow("Mirror", source)
        layout.addLayout(fields)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlaceholderText("Enroll a trusted channel root, then check an approved mirror.")
        layout.addWidget(self.details)
        self.progress = QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        actions = QHBoxLayout()

        def button(label, handler):
            control = QPushButton(label)
            control.clicked.connect(handler)
            actions.addWidget(control)
            return control

        self.enroll = button("Enroll trust root…", self.enroll_root)
        self.check = button("Check", self.check_release)
        self.stage = button("Stage", self.stage_release)
        self.activate = button("Activate", self.activate_release)
        self.rollback = button("Rollback", self.restore)
        self.cancel = button("Cancel operation", self.stop)
        self.close_button = button("Close", self.reject)
        layout.addLayout(actions)
        self.inputs = (self.channel, self.component, self.source, browse, github, self.enroll)
        self.channel.currentTextChanged.connect(self.reset)
        self.component.currentTextChanged.connect(self.reset)
        self.source.textChanged.connect(self.reset)
        self._controls()

    def browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Verified offline update mirror")
        if folder:
            self.source.setText(folder)

    def enroll_root(self):
        channel = self.channel.currentText()
        path, _ = QFileDialog.getOpenFileName(self, "Choose the independently obtained TUF root", "",
                                              "TUF root metadata (*.json)")
        if not path:
            return
        fingerprint, accepted = QInputDialog.getText(self, f"Enroll {channel} trust",
                                                      "Independently verified root SHA-256")
        if accepted:
            self._start(lambda cancel, progress: self.manager.trust(channel, path, fingerprint.strip().lower()),
                        lambda result: self.details.setPlainText(f"Enrolled the {result['channel']} trust root."))

    def selection(self):
        return self.channel.currentText(), self.component.currentText(), self.source.text().strip()

    def reset(self):
        self.approved_plan = None
        self.staged = False
        self.details.clear()
        self._controls()

    def _controls(self):
        idle = self.task is None
        for control in (*self.inputs, self.check, self.rollback, self.close_button):
            control.setEnabled(idle)
        self.check.setEnabled(idle and bool(self.source.text().strip()))
        self.stage.setEnabled(idle and self.approved_plan is not None)
        self.activate.setEnabled(idle and self.staged)
        self.cancel.setEnabled(not idle)
        self.progress.setVisible(not idle)

    def _start(self, work, done):
        self.progress.setRange(0, 0)
        self.task = _Task(work, self)
        self.task.result.connect(done)
        self.task.error.connect(self.details.setPlainText)
        self.task.progress.connect(self._progress)
        self.task.finished.connect(self._finish)
        self._controls()
        self.task.start()

    def _progress(self, done, total):
        self.progress.setRange(0, 100)
        self.progress.setValue(min(100, round(done * 100 / total)))

    def _finish(self):
        self.task.deleteLater()
        self.task = None
        self._controls()

    def stop(self):
        if self.task is not None:
            self.task.cancel.set()
        self.cancel.setEnabled(False)

    def reject(self):
        if self.task is None:
            super().reject()

    def closeEvent(self, event):
        if self.task is not None:
            event.ignore()
        else:
            super().closeEvent(event)

    def check_release(self):
        selection = self.selection()
        self.approved_plan = None
        self.staged = False

        def display(plan):
            self.approved_plan = plan
            self.details.setPlainText(
                f"{plan.component} {plan.version} · {plan.channel}\n"
                f"{plan.model} · {plan.bytes:,} bytes\n{plan.provenance['source']}\n{plan.provenance['commit']}\n"
                f"Compatibility: {plan.compatibility}\nSHA-256: {plan.sha256}\n\n{plan.release_notes}")

        self._start(lambda cancel, progress: self.manager.plan(*selection, cancel=cancel), display)

    def stage_release(self):
        selection = self.selection()
        approval = self.approved_plan.approval
        if QMessageBox.question(self, "Stage verified update", "Download, verify and stage this release?") != QMessageBox.Yes:
            return

        def staged(plan):
            self.staged = True
            self.details.appendPlainText(f"\nVerified {plan.version} and staged it for activation.")

        self._start(lambda cancel, progress: self.manager.stage(*selection, approval, cancel=cancel, progress=progress),
                    staged)

    def activate_release(self):
        selection = self.selection()
        approval = self.approved_plan.approval
        if QMessageBox.question(self, "Activate update", "Activate this verified release for future launches?") != QMessageBox.Yes:
            return

        def activated(plan):
            self.approved_plan = None
            self.staged = False
            self.details.appendPlainText(f"\nActivated {plan.component} {plan.version}.")

        self._start(lambda cancel, progress: self.manager.activate(*selection, approval, cancel=cancel), activated)

    def restore(self):
        component = self.component.currentText()
        if QMessageBox.question(self, "Restore previous update", "Restore the previous verified deployment?") != QMessageBox.Yes:
            return
        self._start(lambda cancel, progress: self.manager.rollback(component),
                    lambda result: self.details.setPlainText(
                        f"Restored {result['version'] or 'the original deployment'}."))
