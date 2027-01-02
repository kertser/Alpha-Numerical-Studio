"""Start the installed review Manager under isolated CPython."""
from pathlib import Path
import json
import os
import re
import runpy
import sys
import tkinter as tk
from tkinter import messagebox

tools = Path(__file__).resolve().parent
root = tools.parent
sys.path[:0] = [str(root/"vendor"), str(root)]
sys.path.insert(0, str(tools))
from verify_manager_slot import redirected, slot_file


def paired_manager():
    """Use the Manager and workstation versions from one saved connection."""
    if root.parent.name != "slots":
        return root
    data = Path.home()/".alpha-numerical-studio"
    view = data/"manager-view.json"
    try:
        if redirected(data) or redirected(view):
            return root
        key = json.loads(view.read_text(encoding="utf-8"))["connection"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", key):
            return root
        file = data/"review-profiles"/(key+".json")
        if redirected(file.parent) or redirected(file):
            return root
        profile = json.loads(file.read_text(encoding="utf-8"))
        revision = profile["review_client"]
        if not revision or not re.fullmatch(r"[a-f0-9]{40}", revision):
            return root
        target = root.parent/(revision[:12] if sys.platform == "win32" else revision)
        marker = target/"manager.revision"
        required = ["manager.revision", "tools/start_manager.py", "tools/development.py", "tools/dev_manager.py"]
        if sys.platform == "win32":
            required.append("python/pythonw.exe")
        if (all(slot_file(target, name) for name in required)
                and marker.read_text(encoding="ascii").strip() == revision):
            return target
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return root


if sys.argv[1:] == ["--verify-update-slot"]:
    import subprocess
    from studio.core.update_repository import validate_verifier
    from node_runtime import supported

    validate_verifier()
    path = root/"runtime"/("node.exe" if sys.platform == "win32" else "bin/node")
    check = subprocess.check_output([str(path), "--version"], text=True, timeout=8).strip()
    if not supported(check):
        sys.exit("Candidate Node version is incompatible.")
    subprocess.run([str(path), "--check", "remote.mjs"], cwd=root/"web", check=True, timeout=15)
    import dev_manager

    print((root/"manager.revision").read_text(encoding="ascii").strip())
    sys.exit(0)

try:
    # Setup can open the newly verified Manager even when the saved
    # connection still pins an older pair. Keep ordinary launches paired.
    if sys.argv[1:] == ["--installed"]:
        sys.argv.pop()
    elif (target := paired_manager()) != root:
        executable = target/"python/pythonw.exe" if sys.platform == "win32" else Path(sys.executable)
        os.execv(str(executable), [str(executable), "-I", "-B", str(target/"tools/start_manager.py")])
    runpy.run_path(str(tools/"development.py"), run_name="__main__")
except Exception as exc:
    from window_icon import set_window_icon

    parent = tk.Tk()
    parent.withdraw()
    try:
        set_window_icon(parent)
    except tk.TclError:
        pass
    try:
        messagebox.showerror("Studio Manager", str(exc), parent=parent)
    finally:
        parent.destroy()
