"""Tk client for an owner-managed development checkout. All host calls run off the UI thread."""
import argparse
from collections import Counter
import base64
from datetime import datetime
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Empty, SimpleQueue
from time import monotonic
import os
import math
import re
import struct
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from uuid import uuid4

if __package__:
    from .tutorial_models import BENCHMARK, TOPICS, TUTORIALS, lesson_list
    from .window_icon import set_window_icon
else:
    from tutorial_models import BENCHMARK, TOPICS, TUTORIALS, lesson_list
    from window_icon import set_window_icon

INK, MUTED, ACCENT = "#233447", "#5d6c7d", "#00746d"
PAPER, PANEL, LINE, SELECTED = "#ffffff", "#f6f8fa", "#d7dfe6", "#e1f1ed"
HEADER = "#162b40"
CANVAS = "#edf2f6"
SPACE = 8
PROJECT_ACTION_ISSUES = {
    "active-job": "The project has an active or unresolved job. Inspect it in Jobs before retrying.",
    "attempt-lock-held": "An archived attempt is still locked. Check it in Jobs on the original workstation.",
    "inspect-recovery": "Studio could not verify an archived job. The project is still in Trash. Review its job history on the original workstation.",
    "inspect-evidence": "A completed job failed its results integrity check. Preserve the project in Trash for inspection.",
    "lease-lost": "The archived job lock is missing or has changed. The project is still in Trash.",
    "inspect-unrecognized-files": "The project folder contains unrecognized files. Studio kept the entire project in Trash.",
}

PROJECT_CACHE_FIELDS = ("project", "title", "model", "modified", "status", "active", "draft", "trash", "thumbnail")


def project_cache_identity(station, profile):
    """A catalogue belongs to exactly one saved workstation configuration."""
    scope = dict(station=station, server=profile.get("server"), checkout=profile.get("checkout"))
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()


def read_project_catalogue(path):
    if path.parent.is_symlink() or path.is_symlink():
        return None
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
        if payload["version"] != 1 or not math.isfinite(payload["observed"]):
            return None
        datetime.fromtimestamp(payload["observed"])
        rows = payload["rows"]
        if not isinstance(rows, list):
            return None
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or not all(isinstance(row.get(key), str)
                                                   for key in ("project", "title", "model", "status")):
                return None
            if not re.fullmatch("[a-f0-9]{32}", row["project"]) or row["project"] in seen:
                return None
            if any(type(row.get(key)) is not bool for key in ("active", "draft", "trash")):
                return None
            if row.get("modified") is not None:
                datetime.fromtimestamp(row["modified"])
            seen.add(row["project"])
        return payload
    except (OSError, TypeError, ValueError, KeyError, OverflowError):
        return None


def project_thumbnail(row, master):
    thumbnail = row.get("thumbnail")
    encoded = thumbnail.get("png") if isinstance(thumbnail, dict) else None
    if not isinstance(encoded, str) or len(encoded) > 60000 or type(thumbnail.get("revision")) is not int:
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
        if raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or len(raw) < 24:
            return None
        width, height = struct.unpack(">II", raw[16:24])
        if not (0 < width <= 256 and 0 < height <= 160):
            return None
        image = tk.PhotoImage(master=master, data=encoded, format="png")
        step = max(1, math.ceil(width/44), math.ceil(height/24))
        return image, image.subsample(step)
    except (ValueError, tk.TclError):
        return None


def text_editing(win):
    actions = {"a": "SelectAll", "c": "Copy", "v": "Paste", "x": "Cut"}

    def shortcut(event):
        # Windows reports Latin virtual keys even under Cyrillic and Hebrew layouts.
        if event.state & 8:  # AltGr
            return
        key = (chr(event.keycode).lower() if sys.platform == "win32"
               and 65 <= event.keycode <= 90 else event.keysym.lower())
        if key in actions:
            event.widget.event_generate("<<" + actions[key] + ">>")
            return "break"

    def context(event):
        field = event.widget
        field.focus_set()
        menu = tk.Menu(field, tearoff=False)
        for key, action in actions.items():
            menu.add_command(label="Select all" if key == "a" else action,
                             accelerator="Ctrl+" + key.upper(),
                             command=lambda a=action: field.event_generate("<<" + a + ">>"))
        menu.bind("<Unmap>", lambda _: field.after_idle(menu.destroy))
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    # A private tag precedes Tk's native class bindings. Preserve navigation,
    # selection replacement, readonly state and IME handling in the class.
    def mapped(event):
        field = event.widget
        if isinstance(field, tk.Misc) and field.winfo_class() in ("Entry", "TEntry", "TCombobox", "Text"):
            tags = field.bindtags()
            if "ManagerEdit" not in tags:
                field.bindtags((tags[0], "ManagerEdit", *tags[1:]))

    win.bind_all("<Map>", mapped, add="+")
    win.bind_class("ManagerEdit", "<Control-KeyPress>", shortcut)
    for sequence in ("<Button-3>", "<Shift-F10>", "<Menu>"):
        win.bind_class("ManagerEdit", sequence, context)


def style(win):
    text_editing(win)
    theme = ttk.Style(win)
    theme.theme_use("clam")
    theme.configure(".", background=PANEL, foreground=INK, font="TkDefaultFont")
    theme.configure("TButton", padding=(SPACE, 5), background=PAPER, bordercolor=LINE, relief="flat")
    theme.map("TButton", background=[("focus", SELECTED), ("active", "#e3edf6")], foreground=[("disabled", "#8292a1")])
    theme.configure("Primary.TButton", background=ACCENT, foreground=PAPER, bordercolor=ACCENT)
    theme.map("Primary.TButton", background=[("disabled", LINE), ("active", "#005e58")])
    theme.configure("Danger.TButton", foreground="#ae3c40", background="#fff4f4", bordercolor=LINE)
    theme.map("Danger.TButton", foreground=[("disabled", MUTED)], background=[("active", "#fce6e7")])
    theme.configure("Nav.TButton", anchor="w", padding=(13, 10), background=PAPER, bordercolor=PAPER)
    theme.configure("Active.Nav.TButton", foreground=ACCENT, background=SELECTED, bordercolor=SELECTED)
    theme.map("Active.Nav.TButton", background=[("active", "#cbe8e3")])
    theme.configure("Card.TFrame", background=PAPER, bordercolor=LINE, relief="solid", borderwidth=1)
    theme.configure("Card.TLabel", background=PAPER)
    theme.configure("CardName.TLabel", background=PAPER, font=("TkDefaultFont", 11, "bold"))
    theme.configure("Muted.TLabel", foreground=MUTED)
    theme.configure("Title.TLabel", font=("Segoe UI" if sys.platform == "win32" else "DejaVu Sans", 16, "bold"))
    theme.configure("Strong.TLabel", font=("TkDefaultFont", 10, "bold"))
    theme.configure("TCombobox", padding=6, arrowsize=14)
    theme.map("TCombobox", fieldbackground=[("readonly", PAPER)], foreground=[("readonly", INK)])
    theme.configure("TEntry", padding=7)
    theme.configure("Treeview", rowheight=max(28, round(win.winfo_fpixels("21p"))), background=PAPER, fieldbackground=PAPER, bordercolor=LINE)
    theme.configure("Treeview.Heading", padding=7, relief="flat", background="#e6edf3")
    theme.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", INK)])
    theme.configure("TNotebook", background=PANEL, borderwidth=0)
    theme.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(12, 6))
    theme.map("TNotebook.Tab", background=[("selected", PAPER), ("active", SELECTED)],
              foreground=[("selected", INK)])


def label(parent, text, look="TLabel", **kw):
    return ttk.Label(parent, text=text, style=look, **kw)


def table(parent, columns, height, *, expand=True):
    frame = ttk.Frame(parent)
    frame.pack(fill="both" if expand else "x", expand=expand, pady=(8, 12))
    tree = ttk.Treeview(frame, columns=list(columns), show="headings", selectmode="browse", height=height)
    for key, size in columns.items():
        tree.column(key, width=size, minwidth=60, anchor="w")
        tree.heading(key, text=key, anchor="w")
    tree.tag_configure("alternate", background="#f7fafd")
    vertical = ttk.Scrollbar(frame, command=tree.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew")

    def vertical_extent(first, last):
        vertical.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            vertical.grid_remove()
        else:
            vertical.grid(row=0, column=1, sticky="ns")

    def horizontal_extent(first, last):
        horizontal.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            horizontal.grid_remove()
        else:
            horizontal.grid(row=1, column=0, sticky="ew")

    tree.configure(xscrollcommand=horizontal_extent, yscrollcommand=vertical_extent)
    return tree


def bar(parent, **kw):
    frame = ttk.Frame(parent)
    frame.pack(fill="x", **kw)
    return frame


def reflow_label(widget, parent, reserve=0):
    """Keep prose readable as the Manager window and font scale change."""
    def resize(event):
        if event.widget is parent:
            widget.configure(wraplength=max(140, event.width - reserve))
    if parent.winfo_width() > 1:
        widget.configure(wraplength=max(140, parent.winfo_width() - reserve))
    binding = parent.bind("<Configure>", resize, add="+")

    def release(event):
        if event.widget is widget and parent.winfo_exists():
            parent.unbind("<Configure>", binding)

    widget.bind("<Destroy>", release, add="+")


class ProjectGallery(ttk.Frame):
    """A second view of the filtered project catalogue and its current selection."""

    def __init__(self, parent, choose, activate, context):
        super().__init__(parent)
        self.choose, self.activate, self.context = choose, activate, context
        self.cards = {}
        self.selected_card = None
        self.content_size = None
        self.canvas = tk.Canvas(self, width=1, height=1, background=PANEL, borderwidth=0, highlightthickness=0)
        self.scroll = ttk.Scrollbar(self, command=self.canvas.yview)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.update_scroll)
        self.content = ttk.Frame(self.canvas)
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.content)
        self.canvas.bind("<Configure>", self.reflow)
        self.content.bind("<Configure>", self.resize_content)
        for widget in (self.canvas, self.content):
            self.bind_scroll(widget)

    def resize_content(self, event):
        # A canvas scroll also sends Configure for the embedded window.
        size = event.width, event.height
        if size == self.content_size:
            return
        self.content_size = size
        self.canvas.configure(scrollregion=self.canvas.bbox(self.window))
        self.after_idle(self.reveal_selection)

    def update_scroll(self, first, last):
        self.scroll.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.scroll.grid_remove()
        else:
            self.scroll.grid()

    def bind_scroll(self, widget):
        def scroll(event):
            direction = (-1 if event.num == 4 else 1) if event.num in (4, 5) else (-1 if event.delta > 0 else 1)
            self.canvas.yview_scroll(direction * 3, "units")
            return "break"

        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(event, scroll)

    def render(self, entries):
        position = self.canvas.yview()[0]
        for card, _, _ in self.cards.values():
            card.destroy()
        self.cards.clear()
        for project, title, metadata, image in entries:
            card = ttk.Frame(self.content, style="Card.TFrame", padding=SPACE)
            # Tk raster images retain pixel dimensions when the text scale changes.
            preview = tk.Frame(card, height=max(104, min(image.height(), 120) if image else 0), background=CANVAS)
            preview.pack(fill="x")
            preview.pack_propagate(False)
            view = tk.Label(preview, image=image or "", text="" if image else "No saved view", bg=CANVAS, fg=MUTED)
            view.pack(fill="both", expand=True)
            button = tk.Button(card, text=title, font=("TkDefaultFont", 10, "bold"), anchor="w",
                               bg=PAPER, fg=INK, activebackground=SELECTED, relief="flat", borderwidth=0,
                               highlightbackground=LINE, highlightcolor=ACCENT, highlightthickness=2,
                               padx=SPACE, pady=SPACE, command=lambda item=project: self.choose(item))
            button.pack(fill="x", pady=(SPACE, 0))
            caption = label(card, metadata, "Card.TLabel", justify="left")
            caption.pack(fill="x", pady=(SPACE, 0))
            self.cards[project] = card, button, caption
            card.bind("<Configure>", lambda _, item=project: self.card_resized(item), add="+")
            for widget in (card, button, caption, view):
                self.bind_scroll(widget)
                if widget is not button:
                    widget.configure(cursor="hand2")
                    widget.bind("<Button-1>", lambda _, item=project: self.choose(item))
                    widget.bind("<Double-1>", lambda _, item=project: self.activate(item))
                widget.bind("<Button-3>", lambda e, item=project: self.context(e, item))
            button.bind("<Shift-F10>", lambda e, item=project: self.context(e, item))
            button.bind("<Double-1>", lambda _, item=project: self.activate(item))
            button.bind("<Return>", lambda _, item=project: self.activate(item))
            button.bind("<FocusIn>", lambda _, panel=card: self.reveal(panel))
            for key in ("Left", "Right", "Up", "Down", "Home", "End"):
                button.bind("<"+key+">", lambda event, item=project: self.move_card(item, event.keysym))
        self.reflow()
        self.canvas.yview_moveto(position)

    def move_card(self, item, key):
        keys = list(self.cards)
        index = keys.index(item)
        end = len(keys)-1
        dest = {"Left": index-1, "Right": index+1, "Up": index-self.columns,
                "Down": index+self.columns, "Home": 0, "End": end}[key]
        if 0 <= dest <= end:
            target = keys[dest]
            self.choose(target)
            self.cards[target][1].focus_set()
        return "break"

    def reflow(self, _=None):
        width = max(self.canvas.winfo_width(), 1)
        columns = max(1, min(len(self.cards), 4, width // 224))
        self.columns = columns
        column_width = width // columns
        self.canvas.itemconfigure(self.window, width=columns * column_width)
        for col in range(4):
            self.content.columnconfigure(col, weight=int(col < columns), uniform="project" if col < columns else "")
        for index, (card, button, caption) in enumerate(self.cards.values()):
            card.grid(row=index // columns, column=index % columns, padx=4, pady=4, sticky="nsew")
            wrap = max(column_width - 42, 150)
            button.configure(wraplength=wrap)
            caption.configure(wraplength=wrap)
        if self.selected_card in self.cards:
            self.after_idle(self.reveal_selection)

    def reveal_selection(self):
        if self.selected_card in self.cards:
            self.reveal(self.cards[self.selected_card][0])

    def card_resized(self, project):
        # The card's new grid position can arrive after the canvas and its content resize.
        if project == self.selected_card:
            self.after_idle(self.reveal_selection)

    def reveal(self, card):
        y, height = card.winfo_y(), self.canvas.winfo_height()
        top = self.canvas.canvasy(0)
        bottom = y + card.winfo_height()
        if y < top or bottom > top + height:
            target = y - 4 if y < top or card.winfo_height() >= height else bottom + 4 - height
            self.canvas.yview_moveto(max(0, target) / max(self.content.winfo_height(), 1))

    def select(self, selection):
        self.selected_card = next((key for key in selection if key in self.cards), None)
        for project, (_, button, _) in self.cards.items():
            chosen = project in selection
            button.configure(bg=SELECTED if chosen else PAPER, highlightbackground=ACCENT if chosen else LINE)


def entry(parent, caption, initial):
    label(parent, caption, "Strong.TLabel").pack(anchor="w", pady=(12, 4))
    field = ttk.Entry(parent, width=60)
    field.insert(0, initial)
    field.pack(fill="x")
    return field


class Manager:
    def __init__(self, dev):
        self.dev = dev
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.win = win = tk.Tk()
        win.title("Alpha-Numerical Studio Manager")
        style(win)
        win.minsize(860, 540)
        win.geometry("1220x740")
        win.protocol("WM_DELETE_WINDOW", self.close)
        top = tk.Frame(win, bg=HEADER, padx=2*SPACE, pady=SPACE)
        top.pack(fill="x")
        self.logo = set_window_icon(win)
        tk.Label(top, image=self.logo, bg=HEADER, borderwidth=0).pack(side="left", padx=(0, 10))
        tk.Label(top, text="Alpha-Numerical Studio", bg=HEADER, fg=PAPER,
                 font=("TkDefaultFont", 12, "bold")).pack(side="left")
        tk.Label(top, text="Studio Manager", bg=HEADER, fg="#cbdce9").pack(side="left", padx=2*SPACE)
        self.status = label(win, "", "Muted.TLabel", padding=(20, 8), wraplength=880)
        self.status.pack(side="bottom", fill="x")
        reflow_label(self.status, win, 46)
        self.progress = ttk.Progressbar(win, mode="indeterminate")
        self.main = ttk.Frame(win)
        self.main.pack(fill="both", expand=True)
        sidebar = tk.Frame(self.main, bg=PAPER, padx=12, pady=16, width=176)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.nav = {}
        for title, action in (("Projects", self.projects), ("Jobs", self.job_page), ("Tutorials", self.tutorials), ("Connections", self.connections),
                              ("Solvers", self.solvers), ("Updates", self.update_page),
                              ("Settings", self.settings)):
            widget = ttk.Button(sidebar, text=title, command=action, style="Nav.TButton")
            widget.pack(fill="x", pady=2)
            self.nav[title] = widget
        self.body = ttk.Frame(self.main, padding=(2*SPACE, 2*SPACE, 2*SPACE, SPACE))
        self.body.pack(fill="both", expand=True)
        self.busy = False
        self.info = self.profile = self.current = None
        self.connected = False
        self.preview_plan = None
        self.cached_jobs = {}
        self.job_retry_keys = {}
        self.project_fetch = None
        self.inventory_observed = None
        self.preview_failure = ""
        self.preferences_file = dev.PROFILES.parent/"manager-view.json"
        self.project_display = self.view_preferences().get("project_display", "Table")
        self.key = self.last_connection()
        self.load_connection()
        self.projects()
        if (self.dev.ROOT/"manager.revision").is_file():
            self.win.after(1500, self.background_preview_check)

    def view_preferences(self):
        try:
            if not self.preferences_file.is_symlink():
                data = json.loads(self.preferences_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return {}

    def last_connection(self):
        key = self.view_preferences().get("connection")
        if key in self.connection_keys():
            return key
        return next(iter(self.connection_keys()), "")

    def connection_keys(self):
        return sorted(p.stem for p in self.dev.PROFILES.glob("*.json") if not p.is_symlink())

    def load_connection(self):
        self.profile = self.info = None
        self.history = {}
        self.connected = False
        if self.key:
            try:
                self.profile = self.dev.read_profile(self.key)
            except (OSError, ValueError) as exc:
                self.error(exc)

    def remember_connection(self):
        self.save_view_preferences(connection=self.key)

    def save_view_preferences(self, **changes):
        if not self.preferences_file.is_symlink():
            try:
                preferences = dict(self.view_preferences(), **changes)
                self.dev.save(self.preferences_file, preferences)
            except OSError:
                pass  # Launch remains available when preferences cannot be saved.

    def run(self):
        self.win.mainloop()

    def close(self):
        if self.busy:
            messagebox.showinfo("Operation in progress", "Close the workbench or wait for the operation to finish.")
            return
        self.pool.shutdown(wait=False)
        self.win.destroy()

    def reset(self, heading):
        self.page_name = heading
        for child in self.body.winfo_children():
            child.destroy()
        self.controls = {name: (widget, lambda: True) for name, widget in self.nav.items()}
        for name, widget in self.nav.items():
            widget.configure(style="Active.Nav.TButton" if name == heading else "Nav.TButton")
        self.readonly = []
        self.header = bar(self.body, pady=(0, SPACE))
        label(self.header, heading, "Title.TLabel").pack(side="left")
        self.status.configure(text="", foreground=MUTED)

    def button(self, parent, text, action, enabled=lambda: True, primary=False, right=False):
        widget = ttk.Button(parent, text=text, command=action, style="Primary.TButton" if primary else "TButton")
        widget.pack(side="right" if right else "left", padx=(6, 0) if right else (0, 6))
        self.controls[text] = (widget, enabled)
        return widget

    def states(self):
        for widget, enabled in self.controls.values():
            widget.configure(state="normal" if not self.busy and enabled() else "disabled")
        for widget in self.readonly:
            widget.configure(state="disabled" if self.busy else "readonly")

    def error(self, exc):
        message = str(exc)
        if isinstance(exc, subprocess.CalledProcessError):
            message = "Connection lost or workbench could not open. Check SSH and project ownership. Refresh before reconnecting."
        elif isinstance(exc, FileNotFoundError):
            message = f"Could not find {exc.filename}. Check the executable search path and selected checkout."
        elif "ModuleNotFoundError" in message:
            message = "The server Python environment is incomplete. Choose Repair server and check again."
        elif "active-job" in message:
            message = "This project has a running or unresolved job. Reconnect and inspect its status first."
        elif "project-title-exists" in message:
            message = "That title is already in use. Check Drafts and Trash or choose a different title."
        elif "Host key verification" in message:
            message = "SSH host identity failed verification. Check the host fingerprint independently and repair known_hosts."
        elif "Permission denied" in message:
            message = "SSH authentication failed. Check the alias, account and unlocked key or agent."
        elif "build-web-first" in message or "vtk.tar.gz" in message:
            message = "Server web assets missing. Choose Repair server to prepare a fresh copy."
        elif "trash-full" in message:
            message = "Trash holds 100 projects. Restore an item before moving another here."
        self.status.configure(text="Action stopped. "+message[:200], foreground="#9b342c")
        messagebox.showerror("Studio Manager", message[:900], parent=self.win)

    def work(self, message, task, done, cancellable=False, failed=None, updates=None):
        if self.busy:
            return
        self.busy = True
        self.states()
        self.status.configure(text=message, foreground=MUTED)
        self.progress.configure(mode="indeterminate", value=0)
        self.progress.pack(side="bottom", fill="x", before=self.main)
        self.progress.start(12)
        phase, began, initial = None, 0., 0
        cancelled = False
        def cancel():
            nonlocal cancelled
            cancelled = True
            self.status.configure(text="Finishing staging safely. The current installation will stay active.")
            stop.configure(state="disabled")
        if cancellable:
            stop = ttk.Button(self.header, text="Cancel", command=cancel)
            stop.pack(side="right")
        job = self.pool.submit(task)

        def poll():
            nonlocal phase, began, initial
            latest = None
            if updates is not None and not cancelled:
                try:
                    while True:
                        latest = updates.get_nowait()
                except Empty:
                    pass
            if latest is not None:
                label, done_bytes, total_bytes = latest
                now = monotonic()
                if phase != label:
                    phase, began, initial = label, now, done_bytes or 0
                if total_bytes:
                    self.progress.stop()
                    percent = min(100., 100 * done_bytes / total_bytes)
                    self.progress.configure(mode="determinate", maximum=100, value=percent)
                    size = f"{done_bytes/2**20:,.1f} of {total_bytes/2**20:,.1f} MiB"
                    eta = ""
                    if done_bytes > initial and now - began >= 1:
                        seconds = (total_bytes-done_bytes) * (now-began) / (done_bytes-initial)
                        eta = f" · about {max(1, round(seconds))} s remaining" if seconds < 120 else f" · about {round(seconds/60)} min remaining"
                    self.status.configure(text=f"{label} · {size} · {percent:.0f}%{eta}")
                else:
                    if str(self.progress.cget("mode")) != "indeterminate":
                        self.progress.configure(mode="indeterminate", value=0)
                        self.progress.start(12)
                    self.status.configure(text=label+"…")
            if not job.done():
                self.win.after(100, poll)
                return
            self.progress.stop()
            self.progress.pack_forget()
            self.busy = False
            self.status.configure(text="", foreground=MUTED)
            self.states()
            try:
                if cancellable:
                    stop.destroy()
                if cancelled:
                    self.status.configure(text="Cancelled before activation. Staging files retained.")
                    return
                done(job.result())
            except Exception as exc:
                (failed or self.error)(exc)

        self.win.after(100, poll)

    def shortcut(self):
        def install():
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                            str(self.dev.ROOT/"Install-StudioDevelopment.ps1")], check=True,
                           creationflags=self.dev.HIDDEN)
        self.work("Creating desktop shortcut…", install,
                  lambda _: self.status.configure(text="Studio Manager shortcut installed."))

    def production(self):
        def open_dialog():
            if sys.platform == "win32":
                root = Path(os.environ.get("LOCALAPPDATA", ""))/"Programs"/"Alpha-Numerical Studio"
                marker, program = "Alpha-Numerical Studio", root/"app"/"AlphaNumericalStudio.exe"
            else:
                data = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
                root = data/"alpha-numerical-studio-appimage"
                marker, program = "Alpha-Numerical Studio AppImage", root/"AlphaNumericalStudio.AppImage"
            ownership = root/"alpha-package.marker"
            if (ownership.is_file() and not ownership.is_symlink() and
                    ownership.read_text().strip() == marker and program.is_file() and not program.is_symlink()):
                command = [str(program)]
                if sys.platform != "win32":
                    command.append("--appimage-extract-and-run")
                result = subprocess.run([*command, "--trusted-updates"], capture_output=True,
                                        creationflags=self.dev.HIDDEN)
                if not result.returncode:
                    return
            command = [sys.executable, "-I", "-c",
                "from PySide6.QtWidgets import QApplication; from studio.ui.update_manager import UpdateDialog; "
                "app=QApplication([]); UpdateDialog().exec()"]
            result = subprocess.run(command, capture_output=True, creationflags=self.dev.HIDDEN)
            if result.returncode:
                raise RuntimeError("Open Updates from your installed Studio application's File menu. "
                                   "If the active version cannot launch, start the baseline with --original.")
        self.work("Opening trusted Studio update controls…", open_dialog, lambda _: None)

    def solvers(self):
        self.reset("Solvers")
        if not self.profile:
            label(self.body, "Add a workstation connection to manage its solvers.", "Muted.TLabel").pack(anchor="w")
            self.button(bar(self.body, pady=(SPACE, 0)), "Add connection", lambda: self.edit(False), primary=True)
            self.states()
            return
        self.button(self.header, "Refresh", self.solvers, right=True)
        label(self.body, self.workstation(), "Muted.TLabel").pack(anchor="w")
        profile, workstation = self.profile.copy(), self.key
        notebook = ttk.Notebook(self.body)
        notebook.pack(fill="both", expand=True, pady=(10, 0))
        tables = {}
        for group in ("Installed solvers", "Runtimes", "Available packages"):
            panel = ttk.Frame(notebook)
            notebook.add(panel, text=group)
            tables[group] = table(panel, {"Solver": 145, "Version": 90, "Source": 145,
                                          "Availability": 100, "Compatibility": 110, "Active": 70}, 5)
        details = label(self.body, "Select an installation or package.", padding=(0, SPACE))
        details.pack(fill="x")
        reflow_label(details, self.body, 4*SPACE)
        actions = bar(self.body)
        rows = {}
        names = {"elmer": "Elmer FEM", "openfoam": "OpenFOAM", "mpi": "MPI", "optical": "Ray Tracing"}
        sources = {"host-managed": "System", "application-managed": "Studio",
                   "bundled-native": "Built-in", "unavailable": "—"}

        def selected():
            tab = notebook.tab(notebook.select(), "text")
            ids = tables[tab].selection()
            return rows.get(ids[0]) if ids else None

        def permits(action):
            row = selected()
            return row and action in row["actions"]

        def selection_changed(_=None):
            row = selected()
            if row:
                check = row["check"] or {}
                status = check.get("error") or check.get("version") or check.get("status")
                details.configure(text="\n".join(str(value) for value in (
                    row["path"], row["diagnostic"], status) if value))
            else:
                details.configure(text="Select an installation or package.")
            self.states()

        def show(result):
            if self.key != workstation or not notebook.winfo_exists():
                return
            if result.get("workstation") != workstation:
                raise ValueError("Update the workstation service before managing solver installations.")
            current = selected()
            rows.clear()
            for tree in tables.values():
                tree.delete(*tree.get_children())
            for item in result["inventory"]:
                iid = item["id"]
                rows[iid] = item
                tree = tables["Available packages" if item["package"] else
                              "Runtimes" if item["solver"] == "mpi" else "Installed solvers"]
                tree.insert("", "end", iid=iid, values=(names[item["solver"]],
                    item["version"] or (item["check"] or {}).get("version") or "—",
                    sources[item["ownership"]], "Available" if item["available"] else "Missing",
                    "Supported" if item["compatible"] else "—" if not item["available"] else "Unsupported",
                    "Yes" if item["active"] else "Default" if item.get("default") else "—"))
                if current and current["id"] == iid:
                    tree.selection_set(iid)
            selection_changed()

        def apply(action):
            item = selected()
            if not item or action not in item["actions"]:
                return
            target = item["id"]
            if action == "Install" and not messagebox.askyesno(
                    "Install solver",
                    f'{names[item["solver"]]} {item["version"]}\n{self.workstation()}\n'
                    f'{item["path"]}\nDownload {item["size"] / 2**20:.1f} MiB\n'
                    f'Runtime requirements: {item["abi"] or "See distribution"} · {item["mpi"] or "Serial"}',
                    default="no", parent=self.win):
                return
            self.work(action+"…", lambda: self.dev.invoke(profile, "solvers",
                      workstation=workstation, operation=action, selection=target), show)

        for action in ("Check", "Use for new studies", "Roll back", "Install"):
            self.button(actions, action, lambda a=action: apply(a), lambda a=action: permits(a),
                        primary=action == "Use for new studies", right=True)
        notebook.bind("<<NotebookTabChanged>>", selection_changed)
        for tree in tables.values():
            tree.bind("<<TreeviewSelect>>", selection_changed)
        self.work("Reading solver installations…",
                  lambda: self.dev.invoke(profile, "solvers", workstation=workstation), show)

    def updates(self):
        def display(revision):
            if not self.versions.exists(revision):
                self.versions.insert("", 0, iid=revision, values=(revision[:12], "Main review channel",
                                                                 "Development", "Available"))
            self.versions.selection_set(revision)
            self.versions.see(revision)
            self.revision_selected()
        self.work("Checking development channel…", self.dev.latest, display)

    def install(self, choice):
        if choice == "Repair client":
            revision = self.profile.get("client_pin") or self.dev.client_version()
        elif choice == "Repair server":
            revision = self.profile["pin"]
        else:
            revision = self.versions.selection()[0]
        if not messagebox.askyesno(choice, "Stage this development version in a separate installation?\n"
                "Verify this revision against your trusted review before allowing setup.\n\n"+revision,
                default="no"):
            return
        profile = self.profile.copy()
        key = self.key
        def stage():
            candidate = dict(profile)
            if choice == "Repair server":
                candidate["checkout"] = self.dev.prepare(profile, revision)
            elif choice != "Update server":
                candidate.update(self.dev.stage_client(revision))
            if choice in ("Update server", "Update both") and revision != profile["pin"]:
                if revision not in self.info["installed"]:
                    self.dev.invoke(profile, "stage", candidate=revision)
                candidate.update(checkout=self.info["candidate_root"]+"/"+revision, pin=revision)
            self.dev.check(candidate)
            return candidate

        def ready(candidate):
            if not messagebox.askyesno("Activate verified version", "Checks passed. Activate this version? "
                    "Cancel keeps the current installation active.", default="no"):
                return

            def activate():
                if choice != "Repair server":
                    self.dev.invoke(profile, "activate")
                self.dev.check(candidate, "activate")
                if self.dev.read_profile(key) != profile:
                    raise ValueError("Profile changed. Refresh first.")
                candidate["previous"] = {k:v for k,v in profile.items() if k != "previous"}
                self.dev.save(self.dev.profile_path(key), candidate)
            self.work("Checking for active jobs and switching versions…", activate,
                      lambda _: (self.load_connection(), self.update_page()))
        self.work("Preparing dependencies and verifying installation…", stage, ready, cancellable=True)

    def workstation(self):
        if not self.profile:
            return "No workstation selected"
        server = self.profile["server"]
        return f"{self.key}  ·  {server or 'Local Linux'}"

    def connections(self):
        self.reset("Connections")
        self.button(self.header, "Add connection", lambda: self.edit(False), primary=True, right=True)
        row = bar(self.body)
        self.profiles = ttk.Combobox(row, width=30, state="readonly", values=self.connection_keys())
        self.profiles.pack(side="left", padx=(0, 12))
        self.readonly.append(self.profiles)
        self.profiles.set(self.key)
        self.profiles.bind("<<ComboboxSelected>>", lambda _: self.select())
        self.button(row, "Edit", lambda: self.edit(True), lambda: self.profile)
        self.button(row, "Remove", self.remove, lambda: self.key)
        actions = bar(self.body, pady=(SPACE, 0))
        if (self.dev.ROOT/"manager.revision").is_file():
            self.button(actions, "Repair connection…", self.repair_connection, lambda: self.profile)
        self.button(actions, "Connect", lambda: self.check(True), lambda: self.profile, True, True)
        self.button(actions, "Test connection", self.check, lambda: self.profile, right=True)
        card = ttk.Frame(self.body, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=16)
        self.address = label(card, self.workstation(), "CardName.TLabel")
        self.address.pack(anchor="w")
        self.diagnostics = label(card, self.connection_text(), "Card.TLabel", wraplength=670, justify="left")
        self.diagnostics.pack(anchor="w", pady=(7, 0))
        reflow_label(self.address, card, 36)
        reflow_label(self.diagnostics, card, 36)
        self.states()

    def connection_text(self):
        if not self.profile:
            return "Add a local Linux workstation or a workstation reached through verified SSH."
        return "Available" if self.connected else "Select Connect to open this workstation’s projects."

    def select(self):
        self.key = self.profiles.get()
        self.load_connection()
        self.address.configure(text=self.workstation())
        self.diagnostics.configure(text=self.connection_text())
        self.states()

    def settings(self):
        self.reset("Settings")
        if sys.platform == "win32" and not (self.dev.ROOT/"manager.revision").exists():
            self.button(self.header, "Create shortcut", self.shortcut, right=True)
        label(self.body, self.workstation(), "Muted.TLabel").pack(anchor="w", pady=(0, SPACE))
        detail = label(self.body, "", justify="left")
        detail.pack(fill="x")
        reflow_label(detail, self.body, 4*SPACE)

        def show(result):
            self.info, self.history = result
            d = self.info
            detail.configure(text=f"Client revision  {d['client']}\nServer revision  {d['pin']}\n"
                                  f"Server folder  {self.profile['checkout']}\n\n"
                                  f"Client Node {d['node']} · {d['browser']}\n"
                                  f"Server Python {d['python']} · Node {d['node_server']} · Elmer {d['elmer']}\n"
                                  f"Interrupted deletions requiring inspection  {d.get('pending', 0)}")
        row = bar(self.body, pady=(14, 0))
        self.button(row, "Inspect installation", lambda: self.work("Checking installation…",
                    lambda: self.inspect(self.profile), show), lambda: self.profile)
        if (self.dev.ROOT/"manager.revision").is_file():
            self.button(row, "Review installation and recovery", self.review_updates, lambda: self.profile)
        else:
            self.button(row, "Repair client", lambda: self.install("Repair client"), lambda: self.profile)
            self.button(row, "Repair server", lambda: self.install("Repair server"), lambda: self.profile)
        self.states()

    def update_page(self, load=True, development=False):
        if (self.dev.ROOT/"manager.revision").is_file() and not development:
            self.review_updates()
            return
        self.reset("Updates")
        self.button(self.header, "Trusted updates", self.production, right=True)
        self.button(self.header, "Refresh", lambda: self.update_page(development=development), right=True)
        label(self.body, self.workstation(), "Muted.TLabel").pack(anchor="w")
        label(self.body, "Review development versions before staging or activation.", "Muted.TLabel").pack(anchor="w")
        self.versions = table(self.body, {"Revision": 110, "Commit": 330, "Source": 125, "State": 100}, 6)
        self.versions.bind("<<TreeviewSelect>>", lambda _: self.revision_selected())
        row = bar(self.body)
        self.button(row, "Stage", lambda: self.update("stage"), lambda: self.can_update("Available") and self.info.get("can_stage", False))
        self.button(row, "Activate", lambda: self.update("activate"), lambda: self.can_update("Staged"))
        self.button(row, "Roll back", lambda: self.update("rollback"),
                    lambda: self.info and self.profile.get("previous"))
        self.button(row, "Check for updates", self.updates, lambda: self.info, right=True)
        row = bar(self.body, pady=(6, 0))
        for choice in ("Update client", "Update server", "Update both"):
            self.button(row, choice, lambda c=choice: self.install(c), lambda: self.info and self.versions.selection())
        if self.info:
            self.render_versions()
        elif self.profile and load:
            self.work("Reading installed versions…", lambda: self.inspect(self.profile), self.checked,
                      failed=lambda exc: self.status.configure(text=str(exc)[:260], foreground="#9b342c"))
        self.states()

    def review_updates(self):
        from importlib import import_module
        updates = None
        try:
            updates = import_module((__package__ + "." if __package__ else "") + "review_updates")
            trusted = updates.enrolled(self.dev)
        except (ImportError, OSError, RuntimeError) as exc:
            trusted = False
            self.preview_failure = str(exc)
        self.reset("Updates")

        def notice(text):
            message = label(self.body, text, wraplength=600, justify="left")
            message.pack(anchor="w", pady=(0, 8))
            reflow_label(message, self.body, 4*SPACE + 4)

        profile = self.profile or {}
        label(self.body, f"Preview channel  ·  {self.workstation()}", "Muted.TLabel").pack(anchor="w")
        deployment = table(self.body, {"Component": 160, "Active connection": 234, "Proposed": 180},
                           2, expand=False)
        preview = self.preview_plan
        current = self.dev.client_version()
        service = profile.get("pin", "")
        proposed = preview["revision"][:12] if preview else "—"
        deployment.insert("", "end", values=("Manager", current[:12], proposed))
        deployment.insert("", "end", values=("Linux service", service[:12] or "No workstation selected", proposed))
        already_installed = preview and preview["revision"] == current == service
        try:
            staged = updates.pending(self.dev, self.key) if updates and self.key else None
        except (OSError, RuntimeError) as exc:
            staged = None
            notice(str(exc))
        if staged and profile not in (staged["before"], staged["candidate"]) and any(
                profile.get(k) != staged["candidate"].get(k) for k in ("pin", "review_client", "server", "checkout")):
            staged = None  # A repaired or edited profile needs a fresh plan.
        if staged:
            target = staged["candidate"]["pin"][:12]
            notice(f"Preview {target} is staged. Active jobs defer activation. "
                   "For a missing service folder, open Installation and recovery.")
        if preview:
            def notes():
                from tkinter.scrolledtext import ScrolledText
                dialog = tk.Toplevel(self.win)
                dialog.title(f"Preview {proposed} · Release notes")
                dialog.transient(self.win)
                dialog.grab_set()
                ttk.Button(dialog, text="Close", command=dialog.destroy).pack(side="bottom", pady=SPACE)
                text = ScrolledText(dialog, width=74, height=18, wrap="word", padx=16, pady=12,
                                    font="TkDefaultFont", foreground=INK, background=PAPER)
                text.insert("1.0", preview["notes"])
                text.configure(state="disabled")
                text.pack(fill="both", expand=True)
                text.focus_set()
                dialog.bind("<Escape>", lambda _: dialog.destroy())

            summary = bar(self.body)
            label(summary, "This connection is up to date." if already_installed else
                  f"Signed Preview {proposed} available").pack(side="left")
            if preview["notes"]:
                self.button(summary, "Release notes…", notes, right=True)
        if self.preview_failure:
            notice(self.preview_failure[:300])
        if updates:
            update_row = bar(self.body, pady=(4, 10))
            self.button(update_row, "Check for updates", lambda: self.check_preview(updates), lambda: trusted)
            if not trusted:
                self.button(update_row, "Enroll Preview trust…", lambda: self.enroll_preview(updates))
            if staged:
                self.button(update_row, "Activate staged update", lambda: self.activate_preview(updates), primary=True)
            elif preview and not already_installed:
                target = ("Update Linux service…" if preview["revision"] == current else
                          "Update Studio…" if preview["revision"] == service else "Update client and server…")
                self.button(update_row, target, lambda: self.install_preview(updates),
                            lambda: bool(profile and trusted), primary=True)
        maintenance = bar(self.body, pady=(SPACE, 0))
        recovery = tk.BooleanVar(value=getattr(self, "show_recovery", False))
        recovery_panel = ttk.Frame(self.body)

        def reveal():
            self.show_recovery = recovery.get()
            if recovery.get():
                recovery_panel.pack(fill="x", pady=(SPACE, 0))
            else:
                recovery_panel.pack_forget()

        ttk.Checkbutton(maintenance, text="Installation and recovery", variable=recovery,
                        command=reveal).pack(side="left")
        row = bar(recovery_panel)
        if staged:
            key = self.key
            def discard():
                self.work("Clearing the activation request…", lambda: updates.discard(self.dev, key, staged),
                          lambda _: self.review_updates())
            staged_row = bar(recovery_panel, pady=(SPACE, 0))
            if staged["before"] == profile:
                self.button(staged_row, "Repair connection with staged update",
                            lambda: self.activate_preview(updates, repair=True))
            self.button(staged_row, "Discard staged update", discard)
        self.button(row, "Install matching service…", lambda: self.review_pair(self.key, profile),
                    lambda: bool(profile))
        self.button(row, "Choose offline package…", lambda: self.review_pair(self.key, profile, offline=True),
                    lambda: bool(profile))
        self.button(row, "Roll back connection", self.rollback_review_pair,
                    lambda: bool(profile.get("previous")))
        self.button(maintenance, "Production channel…", self.production, right=True)
        reveal()
        self.states()

    def enroll_preview(self, updates):
        path = filedialog.askopenfilename(parent=self.win, title="Choose the approved Preview trust root",
                                           filetypes=[("Signed TUF root", "*.json")])
        if not path:
            return
        fingerprint = simpledialog.askstring("Preview trust", "Independently verified root SHA-256",
                                              parent=self.win)
        if fingerprint:
            self.work("Verifying the Preview trust root…",
                      lambda: updates.enroll(self.dev, Path(path), fingerprint.strip().lower()),
                      lambda _: self.check_preview(updates))

    def check_preview(self, updates):
        def ready(plan):
            self.preview_plan, self.preview_failure = plan, ""
            self.review_updates()
        self.work("Checking authenticated Preview metadata…", lambda: updates.check(self.dev), ready)

    def background_preview_check(self):
        self.win.after(20 * 60 * 1000, self.background_preview_check)
        if self.busy:
            return
        try:
            from importlib import import_module
            updates = import_module((__package__ + "." if __package__ else "") + "review_updates")
            if not updates.enrolled(self.dev):
                return
        except (ImportError, OSError, RuntimeError):
            return
        result = self.pool.submit(updates.check, self.dev)

        def poll():
            if not result.done():
                self.win.after(350, poll)
                return
            try:
                self.preview_plan = result.result()
                self.preview_failure = ""
            except Exception as exc:
                self.preview_failure = str(exc)
            if self.page_name == "Updates" and not self.busy:
                self.review_updates()
        self.win.after(350, poll)

    def install_preview(self, updates):
        key, profile, plan = self.key, self.profile.copy(), self.preview_plan
        if not messagebox.askokcancel("Apply Preview update",
                f"{self.workstation()}\nPreview {plan['revision'][:12]} · {plan['bytes']/2**20:.1f} MiB\n\n"
                "Manager verifies the required packages before switching the connection.",
                default="cancel", parent=self.win):
            return
        progress = SimpleQueue()
        self.work("Downloading and verifying Preview packages…",
                  lambda: updates.stage(self.dev, key, profile, plan["token"],
                                        progress=lambda *event: progress.put(event)),
                  lambda _: self.activate_preview(updates) if self.key == key else None,
                  updates=progress)

    def activate_preview(self, updates, *, repair=False):
        key = self.key
        self.remember_connection()

        def done(slot):
            try:
                updates.restart(self.dev, slot)
            except OSError as exc:
                self.load_connection()
                self.preview_failure = "The update was applied. Reopen Manager from its shortcut or roll back this connection."
                self.review_updates()
                self.error(exc)
            else:
                self.close()

        def deferred(exc):
            self.review_updates()
            self.error(exc)
        self.work("Checking Manager files, workstation health and active jobs…", lambda: updates.activate(self.dev, key, repair=repair),
                  done, failed=deferred)

    def repair_connection(self):
        key, profile = self.key, self.profile.copy()
        dialog = tk.Toplevel(self.win)
        dialog.title("Repair connection")
        dialog.transient(self.win)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=20)
        body.pack(fill="both", expand=True)
        label(body, self.workstation(), "Strong.TLabel", wraplength=440).pack(anchor="w")
        label(body, "Restore the service matching this Manager on the same workstation. "
              "Studio checks the existing path, package integrity and active jobs before switching. "
              "Projects and preferences stay in place.", wraplength=440,
              justify="left").pack(anchor="w", pady=(8, 16))

        def start(offline):
            dialog.destroy()
            self.review_pair(key, profile, offline=offline, repair=True)

        row = bar(body)
        ttk.Button(row, text="Offline package…", command=lambda: start(True)).pack(side="left")
        ttk.Button(row, text="Download and repair", style="Primary.TButton",
                   command=lambda: start(False)).pack(side="right")
        ttk.Button(row, text="Cancel", command=dialog.destroy).pack(side="right", padx=6)
        dialog.bind("<Escape>", lambda _: dialog.destroy())

    def review_pair(self, key, profile, create=False, offline=False, repair=False):
        try:
            service = self.dev.bootstrap_service()
        except ValueError as exc:
            self.error(exc)
            return
        path = None
        if offline:
            selected = filedialog.askopenfilename(parent=self.win, title="Select the Linux service package",
                                                  filetypes=[("Linux service package", service["name"])])
            if not selected:
                return
            path = Path(selected)
        size = service["bytes"] / 1024**2
        workstation = profile["server"] or "Local Linux"
        if not repair and not messagebox.askokcancel("Install matching service",
                f"{workstation}\n{service['name']} · {size:,.1f} MiB\n\n"
                "Manager will verify and install this build after checking the workstation.",
                default="cancel", parent=self.win):
            return

        def stage():
            if path:
                candidate = self.dev.stage_review_pair(profile, path)
            else:
                with tempfile.TemporaryDirectory(prefix="studio-service-") as folder:
                    candidate = self.dev.stage_review_pair(profile, self.dev.download_bootstrap_service(folder))
            try:
                self.dev.probe(self.dev.client_root(candidate))
            except RuntimeError:
                self.dev.prepare_browser(candidate)
            return candidate

        def ready(candidate):
            self.work("Checking for active jobs and switching the connection…",
                      lambda: self.dev.activate_review_pair(key, profile, candidate, create=create, repair=repair),
                      lambda _: self.review_pair_activated(key))

        self.work("Verifying and transferring the service package. Preparing offline dependencies…",
                  stage, ready, cancellable=True)

    def review_pair_activated(self, key):
        self.key = key
        self.remember_connection()
        self.load_connection()
        self.projects()

    def rollback_review_pair(self):
        key, current = self.key, self.profile.copy()
        previous = current["previous"]
        if not messagebox.askokcancel("Roll back connection",
                "Restore the previous Workbench client and Linux service for this workstation?",
                default="cancel", parent=self.win):
            return
        def restored(_):
            self.review_pair_activated(key)
            if previous.get("review_client") and previous["review_client"] != self.dev.client_version():
                from importlib import import_module
                updates = import_module((__package__ + "." if __package__ else "") + "review_updates")
                updates.restart(self.dev, self.dev.client_root(previous))
                self.close()
        self.work("Checking the previous pair and active jobs…",
                  lambda: self.dev.activate_review_pair(key, current, previous), restored)

    def edit_review_connection(self, editing=False):
        current = self.profile.copy() if editing else {}
        dialog = tk.Toplevel(self.win)
        dialog.title("Edit connection" if editing else "Connect a workstation")
        dialog.transient(self.win)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=20)
        body.pack(fill="both", expand=True)
        key = entry(body, "Connection name", self.key if editing else "")
        if editing:
            key.configure(state="readonly")
        host = entry(body, "SSH alias or user@host" + (" · blank for local Linux" if sys.platform == "linux" else ""), current.get("server", ""))
        label(body, "Verify the workstation’s SSH host key before the first connection.",
              "Muted.TLabel").pack(anchor="w", pady=(12, 0))

        def verify_host():
            try:
                name, fingerprint, line = self.dev.host_key(host.get().strip())
                if messagebox.askyesno("Verify host key",
                        f"{name}\nSHA256:{fingerprint}\n\nDoes this match the fingerprint from your administrator?",
                        default="no", parent=dialog):
                    self.dev.trust_new_host(name, line)
            except (ValueError, OSError, RuntimeError, IndexError, subprocess.SubprocessError) as exc:
                messagebox.showerror("Verify host", str(exc), parent=dialog)

        def select_package(offline=False):
            try:
                name = self.dev.name(key.get().strip())
                if not editing and self.dev.profile_path(name).exists():
                    raise ValueError("This connection name is already in use.")
                target = host.get().strip()
                if target or sys.platform != "linux":
                    self.dev.valid(r"(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*",
                                   target, "Enter a Linux workstation’s SSH alias.")
            except ValueError as exc:
                messagebox.showerror("Connection", str(exc), parent=dialog)
                return
            if editing:
                def saved(_):
                    dialog.destroy()
                    self.load_connection()
                    self.connections()
                    self.diagnostics.configure(text="Saved · Connection verified")

                def failed(exc):
                    feedback.configure(text=str(exc)[:280])
                    save.configure(state="normal")
                    host.configure(state="normal")
                    host.focus_set()

                host.configure(state="disabled")
                save.configure(state="disabled")
                feedback.configure(text="Checking workstation and active jobs…")
                self.work("Verifying connection…", lambda: self.dev.edit_review_host(name, current, target),
                          saved, failed=failed)
                return
            dialog.destroy()
            self.review_pair(name, {"server": target}, create=True, offline=offline)

        row = bar(body, pady=(20, 0))
        ttk.Button(row, text="Verify host…", command=verify_host).pack(side="left")
        if editing:
            feedback = label(body, "", "Muted.TLabel", wraplength=440, justify="left")
            feedback.pack(fill="x", pady=(8, 0))
            save = ttk.Button(row, text="Verify and save", style="Primary.TButton", command=select_package)
            save.pack(side="right")

            def dismiss(*_):
                if not self.busy:
                    dialog.destroy()

            ttk.Button(row, text="Cancel", command=dismiss).pack(side="right", padx=6)
            dialog.protocol("WM_DELETE_WINDOW", dismiss)
            dialog.bind("<Escape>", dismiss)
            host.bind("<Return>", lambda _: select_package() if not self.busy else None)
            host.focus_set()
            return
        ttk.Button(row, text="Existing development connection…",
                   command=lambda: (dialog.destroy(), self.edit(False, advanced=True))).pack(side="left", padx=6)
        ttk.Button(row, text="Install service…", command=select_package,
                   style="Primary.TButton").pack(side="right")
        ttk.Button(row, text="Offline package…", command=lambda: select_package(offline=True)).pack(side="right", padx=6)
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        key.focus_set()

    def edit(self, editing, advanced=False):
        if ((self.dev.ROOT/"manager.revision").is_file() and not advanced
                and (not editing or self.profile.get("review_service"))):
            self.edit_review_connection(editing)
            return
        previous = self.profile if editing else {}
        dialog = tk.Toplevel(self.win)
        dialog.title("Edit profile" if editing else "Add connection")
        dialog.transient(self.win)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        label(frame, "Connect to a workstation", "Title.TLabel").pack(anchor="w")
        key = entry(frame, "Profile name", self.key if editing else "")
        alias = entry(frame, "Server or user@host"+("  ·  leave empty for local Linux" if sys.platform == "linux" else ""),
                      previous.get("server", ""))
        path = entry(frame, "Advanced · installed server folder (optional)", previous.get("checkout", ""))
        label(frame, "New host? Verify its identity first. Ask the administrator to authorize your public key.\nUnlock the matching key in your SSH agent. Existing OpenSSH aliases use stored host keys.", "Muted.TLabel").pack(anchor="w", pady=14)

        def discover():
            try:
                new = self.dev.name(key.get().strip())
                target = self.dev.profile_path(new)
                create = not editing or new != self.key
                if create and target.exists():
                    raise ValueError("This profile name is in use.")
            except ValueError as exc:
                messagebox.showerror("Profile", str(exc), parent=dialog)
                return
            profile = dict(server=alias.get().strip(), checkout=path.get().strip())
            if not profile["server"] and sys.platform != "linux":
                messagebox.showerror("Server required", "Choose a Linux server or SSH alias.", parent=dialog)
                return
            if not profile["server"] and not profile["checkout"] and (self.dev.ROOT/"web/dist/index.html").exists():
                profile["checkout"] = str(self.dev.ROOT)
            dialog.destroy()

            def approve(revision):
                if not messagebox.askyesno("Approve server revision",
                        f"{profile['server'] or 'Local Linux'}\n{profile['checkout']}\n\n{revision}\n\n"
                        "Verify the full revision against a trusted review. Run this checkout and save it?",
                        default="no", parent=self.win):
                    return
                profile["pin"] = revision
                if previous.get("server") == profile["server"]:
                    profile.update({k:previous[k] for k in ("client_dir", "client_pin") if k in previous})

                def save(result):
                    if editing and all(profile.get(k) == previous.get(k) for k in ("server", "checkout", "pin")):
                        profile.update(self.dev.preferences(previous))
                        if "previous" in previous:
                            profile["previous"] = previous["previous"]
                    self.dev.save(target, profile, create)
                    if editing and create:
                        self.dev.profile_path(self.key).unlink()
                    self.key = new
                    self.load_connection()
                    self.connections()
                    self.checked(result)

                def verify():
                    # An in-place target change must also pass the activation checks.
                    if editing and any(profile[k] != previous.get(k) for k in profile):
                        return self.dev.check(profile, "activate"), self.dev.revisions(profile)
                    return self.inspect(profile)

                def dependencies(ready):
                    if not ready:
                        revision = self.dev.client_version()
                        if not messagebox.askyesno("Prepare client", "Install a separate copy with locked dependencies "
                                "and Chromium? Verify the client revision before allowing setup.\n\n"+revision,
                                default="no"):
                            return
                        def prepare():
                            profile.update(self.dev.stage_client(revision))
                            return verify()
                        self.work("Installing and verifying the client…", prepare, save)
                    else:
                        self.work("Verifying assets, protocol and dependencies…", verify, save)

                def installed():
                    self.dev.find_node()
                    try:
                        self.dev.probe(self.dev.client_root(profile))
                        return True
                    except RuntimeError:
                        return False

                self.work("Checking browser and launcher…", installed, dependencies)

            def located(paths):
                if paths:
                    def choose(value):
                        profile["checkout"] = value
                        self.work("Checking installation…", lambda: self.dev.discover(profile), approve)
                    if len(paths) == 1 and not profile["server"]:
                        choose(paths[0])
                    else:
                        picker = tk.Toplevel(self.win)
                        picker.title("Choose an installed server")
                        picker.grab_set()
                        for value in paths:
                            ttk.Button(picker, text=value, command=lambda v=value: (picker.destroy(), choose(v))).pack(fill="x")
                        ttk.Button(picker, text="Prepare separate installation…",
                                   command=lambda: (picker.destroy(), located([]))).pack(fill="x")
                else:
                    revision = self.dev.client_version()
                    if messagebox.askyesno("Prepare Linux server", "No installation found. Download the reviewed "
                            "client revision and prepare a private server? Requires Git, Python 3.12, Node, npm, "
                            "curl and package network access. No administrator rights requested.\n\n"+revision,
                            default="no"):
                        self.work("Preparing server…", lambda: self.dev.prepare(profile, revision), lambda p: located([p]))

            if profile["checkout"]:
                self.work("Reading installation…", lambda: self.dev.discover(profile), approve)
            else:
                self.work("Looking for installed servers…", lambda: self.dev.locate(profile), located)

        def verify_host():
            try:
                host, fingerprint, line = self.dev.host_key(alias.get().strip())
                if messagebox.askyesno("Verify server identity", f"{host} · Ed25519\nSHA256:{fingerprint}\n\n"
                        "Compare with the fingerprint provided independently by your administrator. "
                        "Only if identical, add this key to OpenSSH known hosts?", default="no", parent=dialog):
                    self.dev.trust_new_host(host, line)
            except Exception as exc:
                messagebox.showerror("Host verification", str(exc), parent=dialog)



        buttons = bar(frame)
        ttk.Button(buttons, text="Verify new host", command=verify_host).pack(side="left")
        ttk.Button(buttons, text="Find server", style="Primary.TButton", command=discover).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=6)
        key.focus_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.bind("<Return>", lambda _: discover())
        key.focus_set()

    def remove(self):
        if messagebox.askyesno("Remove profile", f"Remove {self.key} from this computer? Server projects will stay in place.",
                               default="no"):
            self.dev.profile_path(self.key).unlink()
            self.key = next(iter(self.connection_keys()), "")
            self.load_connection()
            self.connections()

    def inspect(self, profile):
        return self.dev.check(profile), {} if profile.get("review_service") else self.dev.revisions(profile)

    def check(self, connect=False):
        if connect:
            self.projects()
            return
        self.diagnostics.configure(text="Testing connection…")

        def failed(exc):
            self.connected = False
            self.diagnostics.configure(text="Unavailable. Check SSH and the workstation. For a missing service, choose Repair connection.")
            self.status.configure(text=str(exc)[:250], foreground="#9b342c")

        self.work("Checking connection…", lambda: self.inspect(self.profile), self.checked, failed=failed)

    def checked(self, result):
        self.info, self.history = result
        self.connected = True
        if self.nav["Connections"]["style"] == "Active.Nav.TButton":
            self.diagnostics.configure(text="Available · Connection verified")
        elif self.nav["Updates"]["style"] == "Active.Nav.TButton":
            self.render_versions()
        self.states()

    def render_versions(self):
        d, history = self.info, self.history
        self.versions.delete(*self.versions.get_children())
        for i, rev in enumerate(dict.fromkeys([d["pin"], *d["installed"], d["client"], *history])):
            source = "Client checkout" if rev == d["client"] else "Server Git" if rev in history else "Candidate"
            state = "Active" if rev == d["pin"] else "Staged" if rev in d["installed"] else "Available"
            subject = history.get(rev, "Review the selected checkout")
            self.versions.insert("", "end", iid=rev, values=(rev[:12], subject, source, state),
                                 tags=("alternate",) if i % 2 else ())

    def revision_selected(self):
        if not self.busy and self.versions.selection():
            self.status.configure(text="Selected revision    "+self.versions.selection()[0], foreground=MUTED)
        self.states()

    def can_update(self, state):
        return self.info and self.versions.selection() and self.versions.set(self.versions.selection()[0], "State") == state

    def update(self, action):
        revision = self.profile["previous"]["pin"] if action == "rollback" else self.versions.selection()[0]
        what = {"activate": "Activate", "rollback": "Roll back to", "stage": "Download and run setup for"}[action]
        if not messagebox.askyesno("Development update", f"{what} this reviewed commit?\n\n{revision}", default="no"):
            return
        args = argparse.Namespace(action=action, profile=self.key, pin=revision)

        def apply():
            if self.dev.read_profile(self.key) != self.profile:
                raise ValueError("The profile changed. Refresh before updating.")
            self.dev.perform(args)

        def done(_):
            self.load_connection()
            self.update_page()

        self.work(what+" "+revision[:12]+"…", apply, done)

    def tutorials(self):
        self.reset("Tutorials")
        label(self.header, self.workstation(), "Muted.TLabel").pack(side="right")
        categories = list(dict.fromkeys(item.category for item in TUTORIALS.values()))
        category = tk.StringVar(value=getattr(self, "tutorial_category", categories[0]))
        query = tk.StringVar(value=getattr(self, "tutorial_query", ""))
        toolbar = bar(self.body, pady=(0, SPACE))
        choices = ttk.Frame(toolbar)
        choices.pack(side="left")
        for name in categories:
            ttk.Radiobutton(choices, text=name, variable=category, value=name,
                            command=lambda: render()).pack(side="left", padx=(0, SPACE))
        compact = ttk.Menubutton(toolbar, textvariable=category)
        collections = tk.Menu(compact, tearoff=False)
        compact.configure(menu=collections)
        for name in categories:
            collections.add_radiobutton(label=name, variable=category, value=name, command=lambda: render())
        caption = label(toolbar, "Search", "Strong.TLabel")
        caption.pack(side="left", padx=SPACE)
        search = ttk.Entry(toolbar, textvariable=query, width=12)
        search.pack(side="left", fill="x", expand=True)
        def fit_toolbar(event):
            short = event.width < choices.winfo_reqwidth() + caption.winfo_reqwidth() + search.winfo_reqwidth()
            if short and choices.winfo_manager():
                choices.pack_forget()
                compact.pack(side="left", before=caption)
            elif not short and compact.winfo_manager():
                compact.pack_forget()
                choices.pack(side="left", before=caption)

        toolbar.bind("<Configure>", fit_toolbar)
        defaults = ("All physics", "All levels", "Any duration")
        criteria = [tk.StringVar(value=v) for v in getattr(self, "tutorial_filters", defaults)]
        filters = bar(self.body, pady=(0, SPACE))
        count = label(filters, "", "Muted.TLabel")
        count.pack(side="right")
        ttk.Button(filters, text="Clear", width=6, command=lambda: reset_filters()).pack(side="right", padx=SPACE)
        options = (tuple(TOPICS), ("Introductory", "Intermediate", "Advanced"), ("≤ 10 min", "≤ 15 min", "≤ 20 min"))
        for current, default, names in zip(criteria, defaults, options):
            combo = ttk.Combobox(filters, values=(default, *names), textvariable=current, state="readonly", width=12)
            combo.pack(side="left", fill="x", expand=True, padx=(0, SPACE))
            combo.bind("<<ComboboxSelected>>", lambda _: render())
        controls = bar(self.body, side="bottom", pady=(SPACE, 0))
        split = ttk.Frame(self.body)
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=3, uniform="lessons")
        split.columnconfigure(1, weight=2, uniform="lessons")
        split.rowconfigure(0, weight=1)
        details = ttk.Frame(split, style="Card.TFrame", padding=SPACE)
        details.grid(row=0, column=1, sticky="nsew", padx=(SPACE, 0))
        jumps = ttk.Frame(details, style="Card.TFrame")
        jumps.pack(fill="x", pady=(0, SPACE))
        links = []
        for part, title in (("intro", "Overview"), ("procedure", "Steps"), ("expected", "Results")):
            link = ttk.Button(jumps, text=title, width=0, command=lambda mark=part: summary.yview(mark))
            link.pack(side="left", expand=True, fill="x")
            links.append(link)
        related = ttk.Button(details, command=lambda: follow_link())
        related.pack(side="bottom", fill="x", pady=(SPACE, 0))
        scroll = ttk.Scrollbar(details)
        scroll.pack(side="right", fill="y")
        summary = tk.Text(details, height=1, width=1, font="TkDefaultFont", fg=INK, bg=PAPER,
                          bd=0, padx=SPACE, pady=SPACE, wrap="word", yscrollcommand=scroll.set)
        summary.pack(side="left", fill="both", expand=True)
        scroll.configure(command=summary.yview)
        jump_menu = ttk.Menubutton(jumps, text="Lesson menu")
        sections = tk.Menu(jump_menu, tearoff=False)
        jump_menu.configure(menu=sections)
        for link in links:
            sections.add_command(label=link["text"], command=link.invoke)
        sections.add_separator()
        sections.add_command(label="Related benchmark", command=related.invoke)

        def fit_links(event):
            narrow = event.width < sum(link.winfo_reqwidth() for link in links)
            if narrow and not jump_menu.winfo_manager():
                for link in links:
                    link.pack_forget()
                related.pack_forget()
                jump_menu.pack(fill="x")
            elif not narrow and jump_menu.winfo_manager():
                jump_menu.pack_forget()
                for link in links:
                    link.pack(side="left", expand=True, fill="x")
                related.pack(side="bottom", fill="x", before=scroll, pady=(SPACE, 0))

        jumps.bind("<Configure>", fit_links)
        summary.tag_configure("title", font=("TkDefaultFont", 12, "bold"), spacing3=SPACE)
        summary.tag_configure("heading", font=("TkDefaultFont", 10, "bold"), spacing1=SPACE, spacing3=3)
        summary.tag_configure("metadata", foreground=MUTED, spacing3=SPACE)
        summary.tag_configure("step", spacing3=SPACE)
        rows, images = [], {}
        selected = getattr(self, "tutorial_key", "")
        origin = getattr(self, "tutorial_origin", None)

        def reset_filters():
            for variable, default in zip(criteria, defaults):
                variable.set(default)
            query.set("")

        def follow_link():
            nonlocal selected, origin
            if selected in BENCHMARK:
                origin = selected, query.get(), tuple(v.get() for v in criteria)
                self.tutorial_origin = origin
                selected = BENCHMARK[selected]
                category.set(TUTORIALS[selected].category)
                reset_filters()
            elif origin:
                selected, text, saved = origin
                self.tutorial_origin = origin = None
                category.set(TUTORIALS[selected].category)
                for variable, value in zip(criteria, saved):
                    variable.set(value)
                query.set(text)
            if selected in gallery.cards:
                gallery.cards[selected][1].focus_set()


        def previous():
            return next((row for row in rows if row.get("tutorial") == selected and not row["trash"]), None)

        def choose(key):
            nonlocal selected
            selected = key
            if key:
                self.tutorial_key = key
            back = origin and category.get() == "Verification benchmarks"
            related.configure(text="Back to tutorial" if back else "Related benchmark",
                              state="normal" if back or key in BENCHMARK else "disabled")
            sections.entryconfigure("end", label=related["text"], state=related["state"])
            for index in range(len(links)):
                sections.entryconfigure(index, state="normal" if key else "disabled")
            gallery.select([key])
            gallery.after_idle(gallery.reveal_selection)
            summary.configure(state="normal")
            summary.delete("1.0", "end")
            for link in links:
                link.configure(state="normal" if key else "disabled")
            if key:
                lesson = TUTORIALS[key]
                summary.mark_set("intro", "1.0")
                summary.mark_gravity("intro", "left")
                summary.insert("end", lesson.title+"\n", "title")
                summary.insert("end", f"{lesson.physics}\n{lesson.study} · {lesson.difficulty}\n", "metadata")
                summary.insert("end", lesson.objective+"\n")
                summary.mark_set("procedure", "end-1c")
                summary.mark_gravity("procedure", "left")
                summary.insert("end", "Procedure\n", "heading")
                if isinstance(lesson.steps, str):
                    summary.insert("end", lesson.steps+"\n")
                else:
                    for index, step in enumerate(lesson.steps, 1):
                        summary.insert("end", f"{index}. {step}\n", "step")
                summary.mark_set("expected", "end-1c")
                summary.mark_gravity("expected", "left")
                summary.insert("end", "Expected result\n", "heading")
                summary.insert("end", lesson.expected)
                if key in BENCHMARK:
                    summary.insert("end", "\nRelated benchmark\n", "heading")
                    summary.insert("end", TUTORIALS[BENCHMARK[key]].title)
            else:
                summary.insert("end", "No matches. Clear filters or switch collections.")
            summary.configure(state="disabled")
            summary.yview_moveto(0)
            self.states()

        def start(key):
            if key and self.connected and not self.busy:
                choose(key)
                self.open("tutorial", tutorial=key)

        gallery = ProjectGallery(split, choose, start, lambda _, key: choose(key))
        gallery.grid(row=0, column=0, sticky="nsew")

        def render(*_):
            self.tutorial_category, self.tutorial_query = category.get(), query.get()
            self.tutorial_filters = tuple(v.get() for v in criteria)
            entries = []
            for key in lesson_list(category.get(), query.get(), *self.tutorial_filters):
                lesson = TUTORIALS[key]
                if lesson.image not in images:
                    image = self.dev.ROOT/"web/public/tutorials"/(lesson.image+".png")
                    if image.is_file():
                        photo = tk.PhotoImage(file=image)
                        images[lesson.image] = photo.subsample(max(1, math.ceil(photo.width()/208)))
                entries.append((key, lesson.title, f"{lesson.physics} · {lesson.minutes}\u00a0min", images.get(lesson.image)))
            count.configure(text=f"{len(entries)} lessons" if len(entries) != 1 else "1 lesson")
            gallery.render(entries)
            gallery.canvas.yview_moveto(0)
            choose(selected if selected in gallery.cards else next(iter(gallery.cards), ""))
            if selected:
                gallery.update_idletasks()
                gallery.reveal(gallery.cards[selected][0])

        self.button(controls, "Create study", lambda: start(selected),
                    lambda: self.connected and selected, primary=True)
        self.button(controls, "Resume", lambda: self.open("open", previous()), lambda: previous())
        query.trace_add("write", render)
        search.bind("<Escape>", lambda _: query.set(""))
        search.bind("<Down>", lambda _: gallery.cards[selected][1].focus_set() if selected in gallery.cards else None)
        render()
        if not self.connected:
            label(controls, "Connect to open lessons.", "Muted.TLabel").pack(side="right")
        else:
            profile = self.profile.copy()

            def loaded(result):
                rows[:] = sorted(result, key=lambda row: row.get("modified") or 0, reverse=True)
                self.states()

            self.work("Finding existing tutorial projects…", lambda: self.dev.invoke(profile, "projects"), loaded)

    def job_page(self, project=None, stop_project=False):
        self.reset("Jobs")
        records, station_errors = self.cached_jobs, {}
        shown_job_actions = ()
        selected_station = tk.StringVar(value="All workstations")
        stations = self.connection_keys()
        stations_box = ttk.Combobox(self.header, textvariable=selected_station,
                                    values=("All workstations", *stations), state="readonly", width=20)
        stations_box.pack(side="right")
        status = label(self.body, "Loading jobs…", "Muted.TLabel")
        status.pack(anchor="w", pady=(0, SPACE))
        action_bar = ttk.Frame(self.body)
        action_bar.pack(side="bottom", fill="x", pady=(SPACE, 0))
        details = label(self.body, "Select a job to inspect its state.", justify="left")
        details.pack(side="bottom", fill="x")
        reflow_label(details, self.body, 4*SPACE)
        notebook = ttk.Notebook(self.body)
        notebook.pack(fill="both", expand=True)
        lists = {}
        for scope in ("Active jobs", "History"):
            pane = ttk.Frame(notebook)
            notebook.add(pane, text=scope)
            lists[scope] = table(pane, {"Project": 190, "Workstation": 128, "Stage": 105,
                                        "Status": 145, "Elapsed": 70, "Job ID": 100}, 5)
        refreshing = False
        submitting = False
        offline = set(stations)
        initial_stop = stop_project

        def active(row):
            return row["status"] in ("queued", "running", "stopping", "unknown")

        def current_list():
            return lists[notebook.tab(notebook.select(), "text")]

        def selected():
            return records.get(next(iter(current_list().selection()), ""))

        def elapsed(seconds):
            total = max(0, int(seconds))
            minutes, secs = divmod(total, 60)
            return f"{minutes}m {secs:02}s" if minutes else f"{secs}s"

        def stage(row):
            p = row["progress"]
            return p.get("message") or p.get("phase", row["op"]).replace("-", " ").capitalize()

        def same_project(row, other):
            return other["project"] == row["project"] and other["station"] == row["station"]

        def can_force(row):
            return bool(row and row["station"] not in offline and row["supervision"]["can_force"])

        def can_stop(row):
            return bool(row and row["station"] not in offline and active(row)
                        and row["supervision"]["stop_at"] is None)

        def can_retry(row):
            return bool(row and row["station"] not in offline and row["supervision"].get("can_retry")
                        and not any(active(other) and same_project(other, row) for other in records.values()))

        def show_details(_=None):
            nonlocal shown_job_actions
            r = selected()
            relevant = ((stop_button, force_button, project_button) if r and active(r) else
                        (retry_button,) if r and r["supervision"].get("can_retry") else ())
            if shown_job_actions != relevant:
                for button in shown_job_actions:
                    button.pack_forget()
                for button in relevant:
                    button.pack(side="left", padx=(0, 6))
                shown_job_actions = relevant
            if r:
                control = r["supervision"]
                since = " · Stop requested " + elapsed(time.time()-control["stop_at"]) + " ago" if control["stop_at"] else ""
                frac = r["progress"].get("fraction")
                percent = f" · {max(0, min(100, int(frac*100)))}%" if isinstance(frac, (int, float)) else ""
                issue = control["problem"] or (" · Reconnect to verify the job." if r["station"] in offline else
                        " · Stop timed out. Escalation is available." if control["state"] == "stop-timed-out" and can_force(r) else
                        " · Process ownership could not be verified." if active(r) and control["state"] in ("unknown", "stop-timed-out") else "")
                details.configure(text=f"{r['title']} · r{r['revision']} · {r['owner']}\n"
                                       f"{stage(r)}{percent} · Heartbeat {datetime.fromtimestamp(r['heartbeat']):%H:%M:%S}{since}\n"
                                       f"Job {r['run']}{issue}" +
                                       (f"\nRetry of {r['retry_of']}" if r.get("retry_of") else ""))
            else:
                details.configure(text="Select a job to inspect its state.")
            self.states()

        def render(_=None):
            selected_ids = {name: tree.selection() for name, tree in lists.items()}
            for tree in lists.values():
                tree.delete(*tree.get_children())
            for key, row in records.items():
                if row["station"] not in stations or selected_station.get() not in ("All workstations", row["station"]):
                    continue
                if project and not same_project(row, project):
                    continue
                scope = "Active jobs" if active(row) else "History"
                state = ("Disconnected" if row["station"] in offline and active(row) else
                         self.job_status(row["supervision"]["state"]))
                time_to = time.time() if active(row) else row["heartbeat"]
                lists[scope].insert("", "end", iid=key,
                                    values=(row["title"], row["station"], stage(row), state,
                                            elapsed(time_to-row["requested"]), row["run"][:10]))
            for scope, tree in lists.items():
                previous = next((key for key in selected_ids[scope] if tree.exists(key)), None)
                first = next(iter(tree.get_children()), None)
                if previous or first:
                    tree.selection_set(previous or first)
            count = len(lists["Active jobs"].get_children())
            caption = f"{count} active across connected workstations" if count else "No active jobs in this view"
            if station_errors:
                caption += " · Unavailable: " + ", ".join(sorted(station_errors))
            status.configure(text=caption)
            show_details()

        def fetch():
            nonlocal refreshing
            if refreshing or submitting or not notebook.winfo_exists():
                return
            refreshing = True

            def query():
                def workstation_jobs(name):
                    try:
                        return self.dev.invoke(self.dev.read_profile(name), "jobs")
                    except Exception as exc:
                        return exc
                with ThreadPoolExecutor(max_workers=4) as pool:
                    return dict(zip(stations, pool.map(workstation_jobs, stations), strict=True))

            future = self.pool.submit(query)

            def checked():
                nonlocal refreshing, initial_stop
                if not notebook.winfo_exists():
                    return
                if not future.done():
                    self.win.after(125, checked)
                    return
                refreshing = False
                for name, rows in future.result().items():
                    if isinstance(rows, Exception):
                        station_errors[name] = str(rows)
                        offline.add(name)
                    else:
                        station_errors.pop(name, None)
                        offline.discard(name)
                        for key in [k for k, row in records.items() if row["station"] == name]:
                            records.pop(key)
                        for row in rows:
                            records[name + "/" + row["run"]] = dict(row, station=name)
                render()
                if initial_stop and can_stop(selected()):
                    initial_stop = False
                    submit("stop-job")
            self.win.after(125, checked)

        def submit(action):
            nonlocal submitting
            r = selected()
            if submitting or not r:
                return
            params = dict(project=r["name"], expected=r["project"], run=r["run"], attempt=r["attempt"])
            if action == "stop-job":
                if not can_stop(r):
                    return
            elif action == "retry-job":
                if not can_retry(r):
                    return
                key = self.job_retry_keys.setdefault((r["station"], r["run"]), uuid4().hex)
                params.update(base=r["revision"], key=key)
            else:
                affected = ([row for row in records.values() if active(row) and same_project(row, r)]
                            if action == "force-project" else [r])
                if not affected or not all(can_force(row) for row in affected):
                    return
                summary = "\n".join(f"{row['run']} · {stage(row)}" for row in affected)
                if not messagebox.askyesno("Force terminate Studio jobs",
                        f"{r['title']} · {r['station']}\n\n{summary}\n\n"
                        "Incomplete output will stay out of Results. Saved data and other projects are preserved.",
                        default="no", parent=self.win):
                    return
                if action == "force-project":
                    params["jobs"] = sorted([row["run"], row["attempt"]] for row in affected)
            submitting = True
            self.states()
            status.configure(text="Sending request to " + r["station"] + "…")

            def request():
                return self.dev.invoke(self.dev.read_profile(r["station"]), action, **params)

            future = self.pool.submit(request)

            def done():
                nonlocal submitting
                if not notebook.winfo_exists():
                    return
                if not future.done():
                    self.win.after(125, done)
                    return
                submitting = False
                try:
                    future.result()
                except Exception as exc:
                    status.configure(text=f"Request failed on {r['station']} · {exc}")
                    self.states()
                    return
                if action == "retry-job":
                    self.job_retry_keys.pop((r["station"], r["run"]), None)
                    notebook.select(0)
                fetch()
            self.win.after(125, done)

        def show_log():
            r = selected()
            panel = tk.Toplevel(self.win)
            panel.title("Job log · " + r["title"])
            panel.geometry("660x390")
            text = tk.Text(panel, wrap="word", padx=SPACE, pady=SPACE)
            text.pack(fill="both", expand=True)
            lines = r["progress"].get("log", [])
            cause = r["supervision"].get("problem") or station_errors.get(r["station"])
            text.insert("end", r["run"] + "\n" + "\n".join(lines or ["No solver log was written."]))
            if cause:
                text.insert("end", "\n" + cause)
            text.configure(state="disabled")
            panel.bind("<Escape>", lambda _: panel.destroy())
            text.focus_set()

        def find_project():
            row = selected()
            self.key = row["station"]
            self.load_connection()
            self.projects()

            def focus():
                if self.page_name != "Projects" or not hasattr(self, "tree"):
                    return
                if self.busy or self.project_fetch:
                    self.win.after(125, focus)
                    return
                project_row = next((entry for entry in self.rows if entry["project"] == row["project"]), None)
                if project_row:
                    self.scope.set(self.category(project_row))
                    self.render(project_row)
            self.win.after(125, focus)

        self.button(self.header, "Refresh", fetch, right=True)
        self.button(self.header, "Find project", find_project,
                    lambda: bool(selected() and selected()["station"] not in offline), right=True)
        stop_button = self.button(action_bar, "Stop", lambda: submit("stop-job"),
                                  lambda: not submitting and can_stop(selected()), primary=True)
        retry_button = self.button(action_bar, "Retry", lambda: submit("retry-job"),
                                   lambda: not submitting and can_retry(selected()), primary=True)
        force_button = self.button(action_bar, "Force terminate…", lambda: submit("force-job"),
                                   lambda: not submitting and can_force(selected()))
        force_button.configure(style="Danger.TButton")
        project_button = self.button(action_bar, "Terminate project jobs…", lambda: submit("force-project"),
                                     lambda: not submitting and can_force(selected()))
        for button in (stop_button, retry_button, force_button, project_button):
            button.pack_forget()
        self.button(action_bar, "Job log", show_log, lambda: bool(selected()), right=True)
        for tree in lists.values():
            tree.bind("<<TreeviewSelect>>", show_details)
        notebook.bind("<<NotebookTabChanged>>", show_details)
        stations_box.bind("<<ComboboxSelected>>", render)

        def watch():
            if notebook.winfo_exists():
                fetch()
                self.win.after(3000, watch)
        render()
        watch()

    def projects(self):
        self.reset("Projects")
        self.current = None
        self.rows = []
        self.last = None
        self.project_fetch = None
        self.connected = False
        self.inventory_observed = None
        if not self.profile:
            card = ttk.Frame(self.body, style="Card.TFrame", padding=20)
            card.pack(fill="x")
            label(card, "Connect a workstation", "CardName.TLabel").pack(anchor="w")
            label(card, "Set up local Linux or connect to a Linux workstation over SSH.",
                  "Card.TLabel").pack(anchor="w", pady=(6, 12))
            self.button(card, "Add connection", lambda: self.edit(False), primary=True)
            self.states()
            return
        available = lambda: self.connected
        self.project_primary = self.button(self.header, "Open / New project", self.primary_project_action,
                                           lambda: available() and (
                                               bool(self.selected()) if self.scope.get() == "Trash"
                                               else len(self.tree.selection()) < 2
                                           ),
                                           primary=True, right=True)
        card = ttk.Frame(self.body, style="Card.TFrame", padding=(14, 9))
        card.pack(fill="x")
        self.connection_label = label(card, self.workstation(), "CardName.TLabel")
        self.connection_label.pack(side="left", fill="x", expand=True)
        self.button(card, "Switch connection", self.connections, right=True)
        self.refresh_projects = self.button(card, "Refresh projects", self.refresh,
                                             lambda: self.project_fetch is None, right=True)
        row = bar(self.body, pady=(8, 0))
        self.scope = ttk.Combobox(row, width=15, state="readonly", values=("Projects", "Recent", "Favorites", "Drafts", "Trash"))
        self.scope.set("Recent" if self.profile.get("recent") else "Projects")
        self.scope.pack(side="left")
        self.readonly.append(self.scope)
        self.scope.bind("<<ComboboxSelected>>", lambda _: self.render())
        label(row, "Search", "Muted.TLabel").pack(side="left", padx=(18, 8))
        self.search = tk.StringVar()
        ttk.Entry(row, textvariable=self.search).pack(side="left", expand=True, fill="x")
        self.search.trace_add("write", lambda *_: self.render())
        self.sort = ttk.Combobox(row, width=13, state="readonly", values=("Default order", "Name", "Last modified"))
        self.sort.set("Default order")
        self.sort.pack(side="left", padx=(10, 0))
        self.sort.bind("<<ComboboxSelected>>", lambda _: self.render())
        self.readonly.append(self.sort)
        label(row, "View", "Muted.TLabel").pack(side="left", padx=(14, 6))
        self.project_view = ttk.Combobox(row, width=9, state="readonly", values=("Table", "Gallery"))
        self.project_display = self.project_display if self.project_display in ("Table", "Gallery") else "Table"
        self.project_view.set(self.project_display)
        self.project_view.pack(side="left")
        self.readonly.append(self.project_view)
        catalogue = ttk.Frame(self.body)
        catalogue.pack(fill="both", expand=True)
        self.tree = table(catalogue, {"Project": 240, "Model": 125, "Study status": 120, "Modified": 110}, 4)
        self.project_images = {}
        self.tree.column("#0", width=52, minwidth=52, stretch=False)
        self.tree.configure(selectmode="extended")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.select_project())

        def choose(project):
            self.tree.selection_set(project)
            self.select_project()

        def open_card(project):
            choose(project)
            if self.current and not self.current["trash"] and self.connected and not self.busy:
                self.open()
            return "break"

        def job_menu(event, project=None):
            row_id = project or (self.tree.identify_row(event.y) if event.num == 3 else self.tree.focus())
            row = next((record for record in self.rows if record["project"] == row_id), None)
            if not row or not self.connected or self.busy:
                return
            choose(row_id)
            scope = dict(row, station=self.key)
            commands = tk.Menu(self.tree, tearoff=False)
            commands.add_command(label="View jobs", command=lambda: self.job_page(scope))
            if row["active"]:
                commands.add_command(label="Stop job", command=lambda: self.job_page(scope, stop_project=True))
            commands.bind("<Unmap>", lambda _: self.win.after_idle(commands.destroy))
            commands.tk_popup(event.x_root, event.y_root)
            return "break"

        self.tree.bind("<Button-3>", job_menu)
        self.tree.bind("<Shift-F10>", job_menu)
        for event in ("<Double-1>", "<Return>"):
            self.tree.bind(event, lambda _: self.open() if self.current else None)
        self.gallery = ProjectGallery(catalogue, choose, open_card, job_menu)

        def view_changed(_):
            self.project_display = self.project_view.get()
            self.save_view_preferences(project_display=self.project_display)
            self.render()

        self.project_view.bind("<<ComboboxSelected>>", view_changed)
        self.project_actions = row = bar(self.body, pady=(SPACE, 0))
        project_actions = ttk.Menubutton(row, text="Project actions")
        actions = tk.Menu(project_actions, tearoff=False, postcommand=lambda: self.fill_project_actions(actions))
        project_actions.configure(menu=actions)
        project_actions.pack(side="left")
        self.controls["Project actions"] = project_actions, available
        self.trash_actions = row = bar(self.body)
        self.button(row, "Empty Trash", lambda: self.batch("purge", True),
                    lambda: available() and self.scope.get() == "Trash" and any(r["trash"] for r in self.rows), right=True)
        self.button(row, "Delete permanently", lambda: self.batch("purge"),
                    lambda: available() and self.scope.get() == "Trash" and self.selected(), right=True)
        self.help = label(self.body, "", "Muted.TLabel")
        self.help.pack(anchor="w", pady=(12, 0))
        reflow_label(self.help, self.body, 4*SPACE)
        self.project_preview = ttk.Frame(self.body, style="Card.TFrame", padding=(10, 7))
        self.project_preview_image = label(self.project_preview, "", "Card.TLabel")
        self.project_preview_image.pack(side="left")
        preview_text = ttk.Frame(self.project_preview, style="Card.TFrame", borderwidth=0, relief="flat")
        preview_text.pack(side="left", padx=(12, 0))
        self.project_preview_title = label(preview_text, "", "CardName.TLabel")
        self.project_preview_title.pack(anchor="w")
        reflow_label(self.project_preview_title, self.body, 216)
        self.project_preview_caption = label(preview_text, "", "Card.TLabel")
        self.project_preview_caption.pack(anchor="w", pady=(4, 0))
        cached = read_project_catalogue(self.project_cache())
        if cached:
            self.rows = cached["rows"]
            self.inventory_observed = cached["observed"]
        self.render()
        self.refresh()

    def project_cache(self):
        target = project_cache_identity(self.key, self.profile)
        return self.dev.PROFILES.parent/"project-catalogues"/(target + ".json")

    def primary_project_action(self):
        if self.scope.get() == "Trash":
            self.batch("restore")
        elif self.current and not self.current["trash"]:
            self.open()
        elif not self.tree.selection():
            self.open("new")

    def fill_project_actions(self, menu):
        menu.delete(0, "end")
        row = self.current
        menu.add_command(label="New project", command=lambda: self.open("new"))
        menu.add_command(label="Import .esm…", command=self.import_file)
        if row and not row["trash"]:
            menu.add_separator()
            if self.profile["server"]:
                menu.add_command(label="Open with software graphics", command=lambda: self.open(software=True))
            if not row["active"]:
                menu.add_command(label="Save project…" if row["draft"] else "Rename…",
                                 command=lambda: self.label_project("save" if row["draft"] else "rename"))
                menu.add_command(label="Save a copy…", command=lambda: self.label_project("copy"))
                if row["model"] == "Busbar tutorial":
                    menu.add_command(label="Export .esm", command=self.export_file)
                    menu.add_command(label="Editable copy…", command=self.convert_tutorial)
            pinned = row["project"] in self.profile.get("favorites", ())
            menu.add_command(label="Remove from Favorites" if pinned else "Add to Favorites", command=self.favorite)
        if self.selected():
            menu.add_command(label="Move to Trash…", command=self.trash)

    def project_tools(self):
        if self.scope.get() == "Trash":
            self.project_actions.pack_forget()
            self.trash_actions.pack(fill="x", before=self.help)
        else:
            self.trash_actions.pack_forget()
            self.project_actions.pack(fill="x", before=self.help)

    def refresh(self, focus=None, message=""):
        if self.busy or self.project_fetch:
            return
        target = self.profile
        tree = self.tree
        cache = self.project_cache()

        def display(rows):
            self.rows = rows
            self.connected = True
            self.inventory_observed = time.time()
            if not cache.parent.is_symlink() and not cache.is_symlink():
                try:
                    self.dev.save(cache, dict(version=1, observed=self.inventory_observed,
                                             rows=[{key: row.get(key) for key in PROJECT_CACHE_FIELDS} for row in rows]),
                                  immediate=True)
                except (OSError, ValueError):
                    pass  # A locked local cache must not block the live catalogue.
            self.remember_connection()
            self.connection_label.configure(text=self.workstation()+"  ·  Available")
            self.refresh_projects.configure(text="Refresh projects")
            tree.heading("Study status", text="Study status")
            if self.last:
                self.last = next((r for r in rows if r["project"] == self.last["project"]), None)
            if focus:
                self.scope.set(self.category(focus))
                self.search.set("")
            self.render(focus)
            self.status.configure(text=message, foreground=MUTED)

        def failed(exc):
            self.connected = False
            self.render()
            self.connection_label.configure(text=self.workstation()+"  ·  Offline")
            self.refresh_projects.configure(text="Reconnect")
            tree.heading("Study status", text="Last known status")
            self.status.configure(text="Could not reach the workstation. Choose Reconnect to try again.",
                                  foreground="#9b342c")

        future = self.pool.submit(self.dev.invoke, target, "projects")
        self.project_fetch = future
        if not self.connected:
            tree.heading("Study status", text="Last known status")
        self.status.configure(text="Reading projects and job status…", foreground=MUTED)
        self.states()

        def collect():
            if not tree.winfo_exists() or self.project_fetch is not future:
                return
            if not future.done():
                self.win.after(125, collect)
                return
            self.project_fetch = None
            if self.profile is not target:
                return
            try:
                rows = future.result()
            except Exception as exc:
                failed(exc)
            else:
                display(rows)

        self.win.after(125, collect)

    @staticmethod
    def category(row):
        return "Trash" if row["trash"] else "Drafts" if row["draft"] else "Projects"

    def render(self, focus=None):
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.current = None
        inventory = {row["project"] for row in self.rows}
        self.project_images = {key: value for key, value in self.project_images.items() if key in inventory}
        query = self.search.get().strip().casefold()
        scope = self.scope.get().lower()
        self.project_tools()
        order = self.profile.get(scope, [])
        ranks = {project: i for i, project in enumerate(order)}
        key = {
            "Name": lambda r: r["title"].casefold(),
            "Last modified": lambda r: -(r.get("modified") or 0),
        }.get(self.sort.get(), lambda r: ranks.get(r["project"], len(ranks)))
        gallery = self.project_display == "Gallery"
        entries = []
        for row in sorted(self.rows, key=key):
            if scope in ("recent", "favorites"):
                if row["trash"] or row["project"] not in order:
                    continue
            elif self.scope.get() != self.category(row):
                continue
            model = "3D workspace" if row["model"] == "cad-v1" else row["model"]
            if query not in " ".join([row["title"], model, row["project"], row["status"]]).casefold():
                continue
            project = row["project"]
            thumbnail, images = self.project_images.get(project, (None, None))
            if thumbnail != row.get("thumbnail"):
                thumbnail, images = row.get("thumbnail"), project_thumbnail(row, self.tree)
                self.project_images[project] = thumbnail, images
            if gallery:
                date = self.project_date(row)
                view = f"Saved view r{thumbnail['revision']} · {date}" if images else date
                metadata = "\n".join((model, self.project_status(row), view))
                entries.append((project, row["title"], metadata, images[0] if images else None))
            self.tree.insert("", "end", iid=row["project"], values=(row["title"], model,
                             self.project_status(row), self.project_date(row)),
                             **({"image": images[1]} if images else {}),
                             tags=("alternate",) if len(self.tree.get_children())%2 else ())
        visible = self.tree.get_children()
        self.tree.configure(show="tree headings" if any(self.project_images.get(item, (None, None))[1]
                                                        for item in visible) else "headings")
        if focus and self.tree.exists(focus["project"]):
            self.tree.selection_set(focus["project"])
            self.tree.see(focus["project"])
        elif saved := [item for item in selected if self.tree.exists(item)]:
            self.tree.selection_set(*saved)
        elif scope == "recent" and not query and (items := self.tree.get_children()):
            self.tree.selection_set(items[0])
        if gallery:
            self.tree.master.pack_forget()
            self.gallery.pack(fill="both", expand=True, pady=(8, 12))
            self.gallery.render(entries)
        else:
            self.gallery.pack_forget()
            self.tree.master.pack(fill="both", expand=True, pady=(8, 12))
        guidance = {
            "Projects": "" if self.tree.get_children() else "No matching projects.",
            "Recent": "Recently opened projects on this connection.",
            "Favorites": "Use Project actions to manage Favorites.",
            "Drafts": "Unnamed workspaces stay here until saved. Close an edited draft to save, discard or continue editing.",
            "Trash": "Restore to use a project again. Up to 100 entries are retained, with no automatic deletion.",
        }[self.scope.get()]
        if self.inventory_observed and not self.connected:
            stamp = datetime.fromtimestamp(self.inventory_observed).strftime("%d %b %Y, %H:%M")
            guidance = f"Last checked {stamp}. Project changes require a connection."
        self.help.configure(text=guidance)
        self.select_project()

    @staticmethod
    def job_status(status):
        return {"cancelled": "Stopped", "unknown": "Ownership unconfirmed"}.get(
            status, status.replace("-", " ").capitalize() if status else "No calculation")

    @staticmethod
    def project_status(row):
        return Manager.job_status(row["status"])

    @staticmethod
    def project_date(row):
        stamp = row.get("modified")
        return datetime.fromtimestamp(stamp).strftime("%d %b %Y") if stamp else "—"

    def select_project(self):
        selection = self.tree.selection()
        if self.project_display == "Gallery":
            self.gallery.select(selection)
        self.current = next((row for row in self.rows if row["project"] in selection), None) if len(selection) == 1 else None
        action = "Restore" if self.scope.get() == "Trash" else "Open project" if selection else "New project"
        self.project_primary.configure(text=action)
        thumbnail, images = self.project_images.get(self.current["project"] if self.current else None, (None, None))
        if images and self.project_display == "Table":
            self.project_preview_image.configure(image=images[0])
            self.project_preview_title.configure(text=self.current["title"])
            self.project_preview_caption.configure(text=f"Saved view · r{thumbnail['revision']}")
            actions = self.trash_actions if self.scope.get() == "Trash" else self.project_actions
            self.project_preview.pack(anchor="w", before=actions, pady=(0, SPACE))
        else:
            self.project_preview.pack_forget()
        if self.current and self.connected and not self.busy:
            row = self.current
            self.status.configure(text=f"{row['title']}  ·  {self.project_status(row)}",
                                  foreground=MUTED)
        self.states()

    def request(self, action, row=None, **params):
        if row:
            params.update(project=row["name"], expected=row["project"], base=row["revision"])
        return self.dev.invoke(self.profile, action, **params)

    def change(self, action, row=None, continuation=None, **params):
        def done(result):
            if continuation:
                self.resume(result, continuation)
            else:
                self.refresh(result, f"{result['title']}    ·    r{result['revision']}")
        self.work("Updating project…", lambda: self.request(action, row, **params), done)

    def open(self, action="open", row=None, *, software=False, **params):
        if not self.connected:
            return
        if action == "open":
            row = row or self.current
            if not row or row["trash"]:
                return

        def start(result):
            self.remember("recent", result)
            self.last = result
            self.win.iconify()

            def finished():
                try:
                    intent = self.dev.launch(self.profile, result, managed=True, software=software)
                except Exception as exc:
                    return None, None, exc
                try:
                    # Applied edits can advance the revision while the workbench is open.
                    fresh = self.dev.invoke(self.profile, "open", project=result["name"], expected=result["project"])
                    return fresh, intent, None
                except Exception as exc:
                    return None, None, exc

            def returned(response):
                self.win.deiconify()
                self.win.lift()
                project, intent, error = response
                if error:
                    self.error(error)
                    self.refresh()
                    return
                self.last = project
                self.closed(project, intent)

            self.work("Workbench open. Close the project to return here.", finished, returned)

        self.work("Preparing the project…", lambda: self.request(action, row, **params), start)

    def closed(self, row, intent):
        if intent in ("save", "rename", "saveAs"):
            self.label_project({"saveAs": "copy"}.get(intent, intent), row)
            return
        if row["draft"] and row["revision"] > 1 and not row["active"]:
            decision = messagebox.askyesnocancel("Save new project?",
                f"Save {row['title']} at revision {row['revision']}?\n\n"
                "Yes names the project. No moves this draft to Trash. Cancel returns to editing.",
                default="cancel")
            if decision is None:
                self.open("open", row)
                return
            if decision:
                self.label_project("save", row, intent)
            else:
                self.change("trash", row, continuation=intent, confirm=row["project"])
            return
        self.resume(row, intent)

    def resume(self, row, intent):
        if intent == "new" and messagebox.askyesno("New project", "Open another blank project?"):
            self.open("new")
        elif intent in ("open", "projects") or row["draft"] and row["revision"] == 1:
            self.scope.set("Projects")
            self.search.set("")
            self.refresh(message="Unnamed workspaces are kept in Drafts." if row["draft"] else "")
        else:
            self.refresh(row, "Select Reconnect to inspect running jobs." if row["active"] else "")

    def label_project(self, action, row=None, continuation=None):
        row = row or self.current
        if row["active"]:
            self.refresh(row, "Inspect the active job before changing this project.")
            return
        text = {"save": "Save project", "rename": "Rename project", "copy": "Save as independent copy"}[action]
        hint = ("New title · jobs and builds stay with the original" if action == "copy"
                else "Project title · identity and history are preserved")
        value = simpledialog.askstring(text, hint, initialvalue=row["title"]+(" copy" if action == "copy" else ""),
                                       parent=self.win)
        if value is None:
            if continuation:
                self.open("open", row)
            else:
                self.refresh(row)
            return
        self.change(action, row, continuation=continuation, title=value)

    def convert_tutorial(self):
        row = self.current
        if messagebox.askyesno("Independent scientific project", "Copy the native geometry, parameters and physics "
                "into the general workbench? Rebuild with F8 and review all material and boundary assignments "
                "before solving. Accepted results and history remain in the original.", default="no"):
            self.change("convert", row, confirm=row["project"])

    def selected(self):
        ids = set(self.tree.selection())
        return [r for r in self.rows if r["project"] in ids]

    def remember(self, key, row):
        values = list(self.profile.get(key, []))
        project = row["project"]
        updated = [v for v in values if v != project]
        if key == "recent" or project not in values:
            updated.insert(0, project)
        self.profile[key] = updated[:100] if key == "recent" else updated
        file = self.dev.profile_path(self.key)
        current = self.dev.read_profile(self.key)
        if any(current.get(k) != self.profile.get(k) for k in ("server", "checkout", "pin", "client_dir")):
            raise ValueError("Connection changed. Refresh before opening.")
        self.dev.save(file, dict(current, **{key:self.profile[key]}))

    def favorite(self):
        self.remember("favorites", self.current)
        self.render()

    def batch(self, action, empty=False):
        if not self.connected:
            return
        rows = [r for r in self.rows if r["trash"]] if empty else self.selected()
        verb = {"purge":"Permanently delete", "trash":"Move to Trash", "restore":"Restore"}[action]
        success = {"purge": "Permanently deleted", "trash": "Moved to Trash", "restore": "Restored"}[action]
        detail = "All revisions and results will be lost. This cannot be undone." if action == "purge" else ""
        names = ", ".join(r["title"] for r in rows)
        if not rows or not messagebox.askyesno(verb, f"{verb} {len(rows)} projects?\n{names[:400]}\n{detail}",
                                                default="no"):
            return

        completed = []
        def progress():
            if self.busy and len(completed) < len(rows):
                self.status.configure(text=f"{verb} · {len(completed)} of {len(rows)}")
                self.win.after(120, progress)

        names_by_title = Counter(row["title"] for row in rows)

        def apply():
            report = []
            focus = None
            for row in rows:
                title = row["title"]
                if names_by_title[title] > 1:
                    title += f" ({row['name']})"
                try:
                    focus = self.request(action, row, confirm=row["project"])
                except Exception as exc:
                    message = str(exc).strip()
                    code = message.rpartition(" · ")[2]
                    reason = PROJECT_ACTION_ISSUES.get(code)
                    outcome = "Blocked" if reason else "Unconfirmed"
                    report.append((title, outcome, reason or message[-360:] or "Refresh the project list before trying again."))
                else:
                    report.append((title, success, ""))
                completed.append(True)
            return report, focus

        def done(result):
            report, focus = result
            outcomes = Counter(outcome for _, outcome, _ in report)
            succeeded = outcomes[success]
            summary = f"{verb} · {succeeded} of {len(rows)} completed"
            for outcome in ("Blocked", "Unconfirmed"):
                if outcomes[outcome]:
                    summary += f" · {outcomes[outcome]} {outcome.lower()}"
            if hasattr(self, "batch_details") and self.batch_details.winfo_exists():
                self.batch_details.destroy()
            panel = self.batch_details = bar(self.body)
            header = bar(panel)
            label(header, summary, "Muted.TLabel").pack(side="left")
            content = ttk.Frame(panel)
            details = tk.Text(content, wrap="word", height=min(5, 2*len(report)), font="TkDefaultFont",
                              padx=SPACE, pady=SPACE, bg=PAPER, fg=INK, relief="flat", borderwidth=0)
            scroll = ttk.Scrollbar(content, orient="vertical", command=details.yview)
            details.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            details.pack(side="left", fill="both", expand=True)
            for title, outcome, reason in report:
                details.insert("end", f"{title} · {outcome}\n")
                if reason:
                    details.insert("end", reason+"\n")
            details.configure(state="disabled")

            def toggle():
                if content.winfo_manager():
                    content.pack_forget()
                    disclosure.configure(text="Show outcomes")
                else:
                    content.pack(fill="x")
                    disclosure.configure(text="Hide outcomes")

            disclosure = ttk.Button(header, text="Show outcomes", command=toggle)
            disclosure.pack(side="right")
            if succeeded < len(rows):
                toggle()
            if len(rows) == 1 and not succeeded:
                focus = rows[0]
            elif len(rows) != 1 or action == "purge":
                focus = None
            self.refresh(focus, summary)

        self.work(verb+"…", apply, done)
        progress()

    def trash(self):
        self.batch("trash")

    def import_file(self):
        path = filedialog.askopenfilename(title="Import Busbar tutorial model only", filetypes=[("Studio model", "*.esm")])
        if not path:
            return

        title = simpledialog.askstring("Import tutorial model", "New project title", initialvalue=Path(path).stem,
                                       parent=self.win)
        if not title:
            return

        def read():
            with Path(path).open("rb") as file:
                data = file.read(262145)
            if len(data) > 262144:
                raise ValueError("Model-only interchange is limited to 256 KiB.")
            return self.request("import", archive=base64.b64encode(data).decode("ascii"), title=title)

        self.work("Validating tutorial archive…", read, lambda result: self.refresh(result, "Imported as an independent project."))

    def export_file(self):
        row = self.current
        path = filedialog.asksaveasfilename(title="Export tutorial model to a new file", defaultextension=".esm",
                                            filetypes=[("Studio model", "*.esm")])
        if not path:
            return

        def write():
            if Path(path).suffix != ".esm":
                raise ValueError("Choose an .esm filename.")
            archive = self.request("export", row)
            data = base64.b64decode(archive["archive"], validate=True)
            if len(data) > 262144:
                raise ValueError("Archive too large")
            with Path(path).open("xb") as file:
                file.write(data)
        self.work("Exporting the model…", write, lambda _: self.status.configure(text="Saved "+path))
