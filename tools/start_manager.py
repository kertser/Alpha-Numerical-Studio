"""Start the installed review Manager under isolated CPython."""
from pathlib import Path
import runpy
import sys
from tkinter import messagebox

tools = Path(__file__).resolve().parent
sys.path.insert(0, str(tools))
try:
    runpy.run_path(str(tools/"development.py"), run_name="__main__")
except Exception as exc:
    messagebox.showerror("Studio Manager", str(exc))
