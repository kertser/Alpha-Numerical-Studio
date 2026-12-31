"""Use the approved application image in Tk windows and dialogs."""
from pathlib import Path
import sys
import tkinter as tk

ASSETS = Path(__file__).resolve().parents[1] / "studio/identity"


def set_window_icon(window):
    image = tk.PhotoImage(master=window, file=ASSETS / "studio.png")
    if sys.platform == "win32":
        try:
            window.iconbitmap(default=str(ASSETS / "studio.ico"))
        except tk.TclError:
            window.iconphoto(True, image.subsample(16, 16), image.subsample(8, 8))
    else:
        window.iconphoto(True, image.subsample(32, 32), image.subsample(16, 16),
                         image.subsample(8, 8), image.subsample(4, 4))
    size = 32 * max(1., window.winfo_fpixels("1i") / 96)
    ratio = max(1, round(image.width() / size))
    return image.subsample(ratio, ratio)
