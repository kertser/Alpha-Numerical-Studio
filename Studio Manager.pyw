"""Windows graphical entry point for a reviewed Studio checkout."""
import runpy
from pathlib import Path
from tkinter import messagebox

try:
    import sys
    tools = Path(__file__).resolve().parent / "tools"
    sys.path.insert(0, str(tools))
    runpy.run_path(str(tools / "development.py"), run_name="__main__")
except Exception as exc:
    messagebox.showerror("Alpha-Numerical Studio Manager", str(exc))
