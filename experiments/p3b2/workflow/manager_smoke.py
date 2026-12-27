"""Run with a real display or Xvfb. A disposable HOME keeps all writes out of owner projects."""
from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import tempfile
import time
from tkinter import Toplevel, ttk
from unittest.mock import patch

from PIL import ImageGrab
from tools import development as dev, dev_manager as gui


def descendants(widget):
    yield widget
    for child in widget.winfo_children():
        yield from descendants(child)


def exercise(output):
    errors = []
    steps = iter(("close", "edit", "save"))

    def automated_launcher(profile, row, managed):
        assert not profile["server"] and managed
        step = next(steps)
        node, _ = dev.find_node()
        script = Path(__file__).with_name("manager-bridge.mjs")
        result = subprocess.run([node, str(script), row["path"], step], timeout=160, check=True,
                                env=dict(os.environ, STUDIO_MANAGER_TITLE=row["title"]), text=True,
                                stdout=subprocess.PIPE)
        if step == "save":
            assert "studio-manager save" in result.stdout.splitlines()
            return "save"

    with ExitStack() as stack:
        # The test supplies only dialog responses and the desktop automation callback.
        stack.enter_context(patch.object(dev, "launch", automated_launcher))
        stack.enter_context(patch.object(gui.messagebox, "showerror", lambda _, text, **kw: errors.append(text)))
        stack.enter_context(patch.object(gui.messagebox, "askyesno", return_value=True))
        stack.enter_context(patch.object(gui.messagebox, "askyesnocancel", return_value=True))
        names = ["Conduction plate", "Plate · steady state", "Plate · higher conductivity", "Plate · baseline"]
        stack.enter_context(patch.object(gui.simpledialog, "askstring", side_effect=names))
        app = gui.Manager(dev)
        win = app.win
        stack.callback(win.destroy)
        win.report_callback_exception = lambda kind, exc, tb: errors.append(str(exc))

        def wait():
            start = time.monotonic()
            while True:
                win.update()
                assert not errors, errors
                if not app.busy:
                    return
                assert time.monotonic()-start < 220, app.status["text"]
                time.sleep(.05)

        def click(text):
            button = app.controls[text][0]
            assert button.instate(["!disabled"]), text
            button.invoke()
            wait()
            print("Passed", text, flush=True)

        click("Add profile")
        editor = next(w for w in win.winfo_children() if isinstance(w, Toplevel))
        next(w for w in descendants(editor) if isinstance(w, ttk.Entry)).insert(0, "Local-Linux")
        next(w for w in descendants(editor) if isinstance(w, ttk.Button) and w["text"] == "Discover revision").invoke()
        wait()
        assert app.info["pin"] == dev.client_version()
        click("Connect")
        assert not app.rows
        click("New blank")
        first = app.last
        assert first["draft"] and not app.tree.get_children()
        click("New blank")
        second = app.current
        assert second["title"] == names[0] and second["revision"] == 2
        assert first["project"] != second["project"] and first["name"] != second["name"]
        click("Rename")
        assert app.current["title"] == names[1] and app.current["project"] == second["project"]
        click("Save as…")
        assert app.current["title"] == names[2] and app.current["project"] != second["project"]
        click("Reconnect")
        assert app.current["title"] == names[3]
        app.search.set("plate")
        assert len(app.tree.get_children()) == 2
        app.tree.selection_set(second["project"])
        wait()
        x, y = win.winfo_rootx(), win.winfo_rooty()
        ImageGrab.grab((x, y, x+win.winfo_width(), y+win.winfo_height())).save(output/"projects.png")
        click("Move to Trash")
        assert app.current["trash"]
        click("Restore")
        assert app.current["project"] == second["project"] and not app.current["trash"]
        click("Connections")
        click("Remove")
        assert not app.key
        app.pool.shutdown()


if __name__ == "__main__":
    output = Path(".cache/manager-replay")
    output.mkdir(parents=True, exist_ok=True)
    os.umask(0o077)
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(Path.home()/".cache/ms-playwright"))
    os.environ["PATH"] = str(dev.ROOT/".venv/bin")+os.pathsep+os.environ["PATH"]
    with tempfile.TemporaryDirectory(prefix="studio-manager-") as home:
        os.environ["HOME"] = home
        dev.PROFILES = Path(home)/".alpha-numerical-studio"/"review-profiles"
        exercise(output)
