"""Tk client for an owner-managed development checkout. All host calls run off the UI thread."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

INK, MUTED, BLUE = "#153049", "#526679", "#135ca2"
PAPER, PANEL, LINE = "#ffffff", "#f3f6f9", "#d2dee8"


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
        if field.winfo_class() in ("Entry", "TEntry", "TCombobox", "Text"):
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
    theme.configure("TButton", padding=(10, 7), background=PAPER, bordercolor=LINE, relief="flat")
    theme.map("TButton", background=[("active", "#e4eef8")], foreground=[("disabled", "#8292a1")])
    theme.configure("Primary.TButton", background=BLUE, foreground=PAPER, bordercolor=BLUE)
    theme.map("Primary.TButton", background=[("disabled", LINE), ("active", "#094986")])
    theme.configure("Muted.TLabel", foreground=MUTED)
    theme.configure("Title.TLabel", font=("Segoe UI" if sys.platform == "win32" else "DejaVu Sans", 16, "bold"))
    theme.configure("Strong.TLabel", font=("TkDefaultFont", 10, "bold"))
    theme.configure("TCombobox", padding=6, arrowsize=14)
    theme.map("TCombobox", fieldbackground=[("readonly", PAPER)], foreground=[("readonly", INK)])
    theme.configure("TEntry", padding=7)
    theme.configure("Treeview", rowheight=max(32, round(win.winfo_fpixels("24p"))), background=PAPER, fieldbackground=PAPER, bordercolor=LINE)
    theme.configure("Treeview.Heading", padding=7, relief="flat", background="#e6edf3")
    theme.map("Treeview", background=[("selected", "#d9eafe")], foreground=[("selected", INK)])


def label(parent, text, look="TLabel", **kw):
    return ttk.Label(parent, text=text, style=look, **kw)


def table(parent, columns, height):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=(8, 12))
    tree = ttk.Treeview(frame, columns=list(columns), show="headings", selectmode="browse", height=height)
    for key, size in columns.items():
        tree.column(key, width=size, minwidth=60, anchor="w")
        tree.heading(key, text=key, anchor="w")
    tree.tag_configure("alternate", background="#f7fafd")
    scroll = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    return tree


def bar(parent, **kw):
    frame = ttk.Frame(parent)
    frame.pack(fill="x", **kw)
    return frame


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
        win.minsize(860, 570)
        win.geometry("990x700")
        win.protocol("WM_DELETE_WINDOW", self.close)
        top = tk.Frame(win, bg=INK, padx=24, pady=13)
        top.pack(fill="x")
        tk.Label(top, text="Alpha-Numerical Studio Manager", bg=INK, fg=PAPER,
                 font=("TkDefaultFont", 12, "bold")).pack(side="left")
        tk.Label(top, text="Channel  ·  Development", bg=INK, fg="#b6d4ee").pack(side="right")
        self.body = ttk.Frame(win, padding=(24, 18, 24, 12))
        self.status = label(win, "", "Muted.TLabel", padding=(24, 10), wraplength=830)
        self.status.pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(win, mode="indeterminate")
        self.body.pack(fill="both", expand=True)
        self.busy = False
        self.info = self.profile = self.current = None
        self.key = ""
        self.connections()

    def run(self):
        self.win.mainloop()

    def close(self):
        if self.busy:
            messagebox.showinfo("Operation in progress", "Close the workbench or wait for the operation to finish.")
            return
        self.pool.shutdown(wait=False)
        self.win.destroy()

    def reset(self, heading):
        for child in self.body.winfo_children():
            child.destroy()
        self.controls = {}
        self.readonly = []
        self.header = bar(self.body, pady=(0, 16))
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

    def work(self, message, task, done, cancellable=False):
        if self.busy:
            return
        self.busy = True
        self.states()
        self.status.configure(text=message, foreground=MUTED)
        self.progress.pack(side="bottom", fill="x", before=self.body)
        self.progress.start(12)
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
                self.error(exc)

        self.win.after(100, poll)

    def shortcut(self):
        def install():
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                            str(self.dev.ROOT/"Install-StudioDevelopment.ps1")], check=True,
                           creationflags=self.dev.HIDDEN)
        self.work("Creating desktop shortcut…", install,
                  lambda _: self.status.configure(text="Studio Manager shortcut installed."))

    def production(self):
        # Use the installed Phase 2 dialog in isolation from this checkout.
        # No development profile, checkout path or candidate flows into TUF.
        def open_dialog():
            command = [sys.executable, "-I", "-c",
                "from PySide6.QtWidgets import QApplication; from studio.ui.update_manager import UpdateDialog; "
                "app=QApplication([]); UpdateDialog().exec()"]
            result = subprocess.run(command, capture_output=True, creationflags=self.dev.HIDDEN)
            if result.returncode:
                raise RuntimeError("Trusted updates require an installed Phase 2 Studio desktop with Qt "
                                   "in this Python environment and an enrolled trust root.")
        self.work("Opening installed Studio update controls…", open_dialog, lambda _: None)

    def solvers(self):
        def show(data):
            win = tk.Toplevel(self.win)
            win.title("Solver Manager")
            win.transient(self.win)
            win.grab_set()
            frame = ttk.Frame(win, padding=18)
            frame.pack()
            label(frame, "Server installations", "Title.TLabel").pack(anchor="w")
            for item in data["inventory"]:
                label(frame, item).pack(anchor="w")
            label(frame, "Elmer · "+data["active"], "Strong.TLabel").pack(anchor="w", pady=10)
            profile = ttk.Combobox(frame, values=["auto", *data["profiles"]], state="readonly")
            profile.set(data["active"])
            profile.pack(fill="x")

            def apply(action):
                name = profile.get()
                if not messagebox.askyesno("Solver Manager", action+" on this server?\n"
                        "Install downloads the approved Elmer distribution into your personal store.",
                        default="no", parent=win):
                    return
                win.destroy()
                self.work(action+"…", lambda: self.dev.invoke(self.profile, "solvers", operation=action,
                                                               selection=name), show)
            row = bar(frame, pady=10)
            for action in ["Install", "Activate", "Roll back"]:
                ttk.Button(row, text=action, command=lambda a=action: apply(a)).pack(side="left")
        self.work("Reading Solver Manager…", lambda: self.dev.invoke(self.profile, "solvers"), show)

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
                      lambda _: (self.connections(), self.check()))
        self.work("Preparing dependencies and verifying installation…", stage, ready, cancellable=True)

    def connections(self):
        self.reset("Connections & settings")
        if sys.platform == "win32" and not (self.dev.ROOT/"manager.revision").exists():
            self.button(self.header, "Create shortcut", self.shortcut, right=True)
        self.button(self.header, "Trusted updates", self.production, right=True)
        self.button(self.header, "Solver Manager", self.solvers, lambda: self.info, right=True)
        self.button(self.header, "Refresh", self.reload_connections, right=True)
        row = bar(self.body)
        self.profiles = ttk.Combobox(row, width=28, state="readonly")
        self.profiles.pack(side="left", padx=(0, 12))
        self.readonly.append(self.profiles)
        keys = sorted(p.stem for p in self.dev.PROFILES.glob("*.json") if not p.is_symlink())
        self.profiles["values"] = keys
        self.profiles.set(self.key if self.key in keys else keys[0] if keys else "")
        self.profiles.bind("<<ComboboxSelected>>", lambda _: self.select())
        self.button(row, "Add connection", lambda: self.edit(False))
        self.button(row, "Edit", lambda: self.edit(True), lambda: self.profile)
        self.button(row, "Remove", self.remove, lambda: self.key)
        self.button(row, "Connect", lambda: self.check(True), lambda: self.profile, True, True)
        self.button(row, "Check", self.check, lambda: self.profile, right=True)
        self.address = label(self.body, "", "Strong.TLabel", wraplength=815)
        self.address.pack(anchor="w", pady=(16, 4))
        self.pin = label(self.body, "", "Muted.TLabel")
        self.pin.pack(anchor="w")
        self.diagnostics = label(self.body, "", background=PAPER, padding=14, wraplength=815, justify="left")
        self.diagnostics.pack(fill="x", pady=16)
        label(self.body, "Development updates", "Strong.TLabel").pack(anchor="w")
        self.versions = table(self.body, {"Revision": 125, "Commit": 390, "Source": 135, "State": 105}, 3)
        self.versions.bind("<<TreeviewSelect>>", lambda _: self.revision_selected())
        row = bar(self.body)
        self.button(row, "Stage", lambda: self.update("stage"), lambda: self.can_update("Available") and self.info.get("can_stage", False))
        self.button(row, "Activate", lambda: self.update("activate"), lambda: self.can_update("Staged"))
        self.button(row, "Roll back", lambda: self.update("rollback"),
                    lambda: self.info and self.profile.get("previous"))
        self.button(row, "Check for updates", self.updates, lambda: self.info, right=True)
        row = bar(self.body, pady=(6, 0))
        for choice in ["Update client", "Update server", "Update both"]:
            self.button(row, choice, lambda c=choice: self.install(c), lambda: self.info and self.versions.selection())
        self.button(row, "Repair server", lambda: self.install("Repair server"), lambda: self.profile, right=True)
        self.button(row, "Repair client", lambda: self.install("Repair client"), lambda: self.profile, right=True)
        self.select()

    def reload_connections(self):
        self.connections()
        if self.profile:
            self.check()

    def select(self):
        self.key = self.profiles.get()
        self.info = self.profile = None
        self.versions.delete(*self.versions.get_children())
        self.address.configure(text="Create a connection to a prepared Linux checkout.")
        self.pin.configure(text="Local Linux or verified OpenSSH with key authentication")
        self.diagnostics.configure(text="Add a profile to discover the server revision. No credentials are saved here.")
        if self.key:
            try:
                profile = self.dev.read_profile(self.key)
                self.address.configure(text=(profile["server"] or "Local Linux"))
                self.pin.configure(text="Development version    "+self.dev.pin(profile["pin"])[:12])
                self.diagnostics.configure(text="Check compatibility and installed revisions or connect to browse projects.")
                self.profile = profile
            except Exception as exc:
                self.error(exc)
        self.states()

    def edit(self, editing):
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
            self.connections()

    def inspect(self, profile):
        return self.dev.check(profile), self.dev.revisions(profile)

    def check(self, connect=False):
        profile = self.profile
        self.info = None
        self.versions.delete(*self.versions.get_children())
        self.diagnostics.configure(text="Connect or check again after resolving any reported problem.")

        def done(result):
            self.checked(result)
            if connect:
                self.projects()
        self.work("Checking connection…", lambda: self.inspect(profile), done)

    def checked(self, result):
        self.info, history = result
        d = self.info
        self.diagnostics.configure(text=(
            f"Compatible    ·    Client {d['client'][:12]}    ·    Interrupted deletions requiring inspection {d.get('pending', 0)}\n"
            f"Client    Node {d['node']}    ·    Playwright    ·    {d['browser']}\n"
            f"Server   Python {d['python']}    ·    Node {d['node_server']}    ·    Elmer {d['elmer']}    ·    {d.get('setup', 'Check setup tools manually')}"))
        for i, rev in enumerate(dict.fromkeys([d["pin"], *d["installed"], d["client"], *history])):
            source = "Client checkout" if rev == d["client"] else "Server Git" if rev in history else "Candidate"
            state = "Active" if rev == d["pin"] else "Staged" if rev in d["installed"] else "Available"
            subject = history.get(rev, "Review the selected checkout")
            if len(subject) > 48:
                subject = subject[:47]+"…"
            self.versions.insert("", "end", iid=rev, values=(rev[:12], subject, source, state),
                                 tags=("alternate",) if i % 2 else ())
        self.states()
        self.status.configure(text="Connection verified. Connect to browse managed projects.", foreground=MUTED)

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
            self.connections()
            self.check()

        self.work(what+" "+revision[:12]+"…", apply, done)

    def projects(self):
        self.reset("Project Manager")
        self.button(self.header, "Connections", self.connections, right=True)
        self.button(self.header, "Refresh", self.refresh, right=True)
        self.current = None
        self.rows = []
        self.last = None
        label(self.body, f"{self.key}    ·    {self.profile['server'] or 'Local Linux'}    ·    "
              "Development channel", "Muted.TLabel").pack(anchor="w")
        row = bar(self.body, pady=(16, 6))
        self.button(row, "New blank", lambda: self.open("new"), primary=True)
        self.button(row, "Busbar example", lambda: self.open("example"))
        self.button(row, "Import .esm", self.import_file)
        self.button(row, "Reconnect", lambda: self.open("open", self.current or self.last),
                    lambda: (self.current or self.last) and not (self.current or self.last)["trash"], right=True)
        self.button(row, "Open", self.open, lambda: self.current and not self.current["trash"], True, True)
        row = bar(self.body, pady=(8, 0))
        self.scope = ttk.Combobox(row, width=15, state="readonly", values=("Projects", "Recent", "Favorites", "Drafts", "Trash"))
        self.scope.set("Projects")
        self.scope.pack(side="left")
        self.readonly.append(self.scope)
        self.scope.bind("<<ComboboxSelected>>", lambda _: self.render())
        label(row, "Search", "Muted.TLabel").pack(side="left", padx=(18, 8))
        self.search = tk.StringVar()
        ttk.Entry(row, textvariable=self.search).pack(side="left", expand=True, fill="x")
        self.search.trace_add("write", lambda *_: self.render())
        self.tree = table(self.body, {"Project": 280, "Model": 140, "Revision": 85, "Last attempt": 130,
                                      "Storage": 105}, 4)
        self.tree.configure(selectmode="extended")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.select_project())
        for event in ("<Double-1>", "<Return>"):
            self.tree.bind(event, lambda _: self.controls["Open"][0].invoke())
        row = bar(self.body)
        writable = lambda: self.current and not self.current["active"] and not self.current["trash"]
        self.button(row, "Save", lambda: self.label_project("save"), writable)
        self.button(row, "Rename", lambda: self.label_project("rename"), writable)
        self.button(row, "Save as…", lambda: self.label_project("copy"), writable)
        self.button(row, "Export .esm", self.export_file,
                    lambda: writable() and self.current["model"] == "Busbar tutorial")
        self.button(row, "Move to Trash", self.trash, lambda: self.selected() and self.scope.get() != "Trash", right=True)
        self.button(row, "Restore", lambda: self.batch("restore"),
                    lambda: self.selected() and self.scope.get() == "Trash", right=True)
        row = bar(self.body, pady=(6, 0))
        self.button(row, "Editable copy…", self.convert_tutorial,
                    lambda: writable() and self.current["model"] == "Busbar tutorial")
        self.button(row, "Toggle favorite", self.favorite, lambda: self.current and not self.current["trash"])
        self.button(row, "Empty Trash", lambda: self.batch("purge", True),
                    lambda: self.scope.get() == "Trash" and any(r["trash"] for r in self.rows), right=True)
        self.button(row, "Delete permanently", lambda: self.batch("purge"),
                    lambda: self.scope.get() == "Trash" and self.selected(), right=True)
        self.help = label(self.body, "", "Muted.TLabel", wraplength=800)
        self.help.pack(anchor="w", pady=(12, 0))
        self.refresh()

    def refresh(self, focus=None, message=""):
        def display(rows):
            self.rows = rows
            if self.last:
                self.last = next((r for r in rows if r["project"] == self.last["project"]), None)
            if focus:
                self.scope.set(self.category(focus))
                self.search.set("")
            self.render(focus)
            self.status.configure(text=message or f"{len(rows)} managed projects including drafts and Trash.",
                                  foreground=MUTED)

        self.work("Reading projects and job status…", lambda: self.dev.invoke(self.profile, "projects"), display)

    @staticmethod
    def category(row):
        return "Trash" if row["trash"] else "Drafts" if row["draft"] else "Projects"

    def render(self, focus=None):
        self.tree.delete(*self.tree.get_children())
        self.current = None
        query = self.search.get().strip().casefold()
        scope = self.scope.get().lower()
        order = self.profile.get(scope, [])
        for row in sorted(self.rows, key=lambda r: order.index(r["project"]) if r["project"] in order else len(order)):
            if scope in ("recent", "favorites"):
                if row["trash"] or row["project"] not in order:
                    continue
            elif self.scope.get() != self.category(row):
                continue
            model = "3D workspace" if row["model"] == "cad-v1" else row["model"]
            if query not in " ".join([row["title"], model, row["project"], row["status"]]).casefold():
                continue
            self.tree.insert("", "end", iid=row["project"], values=(row["title"], model,
                             f"r{row['revision']}", row["status"] or "—", f"{row.get('bytes', 0)/1048576:.2f} MiB"),
                             tags=("alternate",) if len(self.tree.get_children())%2 else ())
        if focus and self.tree.exists(focus["project"]):
            self.tree.selection_set(focus["project"])
            self.tree.see(focus["project"])
            self.select_project()
        self.help.configure(text={
            "Projects": "Applied revisions are durable. Save as creates an independent copy without jobs. "
                        "Model-only .esm interchange supports the Busbar tutorial.",
            "Recent": "Recently opened projects on this connection.",
            "Favorites": "Use Toggle favorite to pin or unpin a project.",
            "Drafts": "Unnamed workspaces stay here until saved. Close an edited draft to save, discard or continue editing.",
            "Trash": "Restore to use a project again. Up to 100 entries are retained, with no automatic deletion.",
        }[self.scope.get()])
        self.states()

    def select_project(self):
        selection = self.tree.selection()
        self.current = next((row for row in self.rows if row["project"] in selection), None) if len(selection) == 1 else None
        if self.current and not self.busy:
            row = self.current
            self.status.configure(text=f"{row['title']}    ·    r{row['revision']}",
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

    def open(self, action="open", row=None):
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
                    intent = self.dev.launch(self.profile, result, managed=True)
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

        self.work("Preparing the project…", lambda: self.request(action, row), start)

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
        rows = [r for r in self.rows if r["trash"]] if empty else self.selected()
        verb = {"purge":"Permanently delete", "trash":"Move to Trash", "restore":"Restore"}[action]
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

        def apply():
            report = []
            focus = None
            for row in rows:
                try:
                    focus = self.request(action, row, confirm=row["project"])
                except Exception as exc:
                    report.append(row["title"] + " — " + str(exc)[-360:])
                completed.append(True)
            return report, focus

        def done(result):
            failures, focus = result
            summary = f"{verb} · {len(rows)-len(failures)} of {len(rows)} completed"
            if failures:
                summary += f" · {len(failures)} incomplete"
            if hasattr(self, "batch_details") and self.batch_details.winfo_exists():
                self.batch_details.destroy()
            if failures:
                panel = self.batch_details = bar(self.body)
                details = tk.Text(panel, wrap="word", height=5)
                details.insert("end", "\n".join(failures))
                details.configure(state="disabled")
                def toggle():
                    if details.winfo_manager():
                        details.pack_forget()
                    else:
                        details.pack(fill="x")
                ttk.Button(panel, text=summary + " · Show/hide details", command=toggle).pack(anchor="w")
            self.refresh(focus if len(rows) == 1 and action != "purge" else None, summary)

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
