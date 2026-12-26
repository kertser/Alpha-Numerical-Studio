"""Development profile selector. Local Python 3.10+ with optional Tk, Linux service over existing SSH."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROFILES = Path.home()/".alpha-numerical-studio"/"review-profiles"
PROTOCOL = "p3b2-owner-v1"


def valid(pattern, text, message):
    if not re.fullmatch(pattern, text or ""):
        raise ValueError(message)
    return text


def name(value):
    return valid("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", value, "Use a short name with letters, digits, - or _")


def pin(value):
    return valid("[a-f0-9]{40}", value, "Choose a full lowercase commit SHA")


def invoke(profile, action, **params):
    target, checkout = profile["server"], profile["checkout"]
    valid(r"/[a-zA-Z0-9_./+ -]+", checkout, "Expected absolute Linux checkout")
    request = dict(action=action, remote=bool(target), protocol=PROTOCOL, pin=pin(profile["pin"]), **params)
    command = [".venv/bin/python", "-m", "tools.dev_host"]
    if target:
        valid(r"(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*", target, "Invalid SSH alias")
        command = ["ssh", "-T", "-a", "-x", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                   "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=15", "-o", "ControlPath=none",
                   target, "cd "+shlex.quote(checkout)+" && exec "+shlex.join(command)]
    response = subprocess.run(command, cwd=ROOT if target else checkout, text=True, capture_output=True,
                              env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")},
                              input=json.dumps(request), timeout=1800 if action == "stage" else 90)
    if response.returncode:
        raise RuntimeError(response.stderr[-1800:] or "Server check failed")
    return json.loads(response.stdout)


def save(file, profile, create=False):
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if create:
        with file.open("x") as out:
            json.dump(profile, out)
    else:
        with tempfile.NamedTemporaryFile("w", dir=file.parent, delete=False) as out:
            json.dump(profile, out)
        os.replace(out.name, file)


def check(profile, action="check"):
    data = invoke(profile, action)
    if (data["protocol"], data["schema"], data["pin"]) != (PROTOCOL, 1, profile["pin"]):
        raise RuntimeError("Incompatible server protocol, schema or commit")
    node = subprocess.check_output(["node", "--version"], text=True).strip()
    if not re.fullmatch(r"v22\.(?:1[89]|[2-9]\d)\.\d+", node):
        raise RuntimeError("Use Node 22.18+ in the Node 22 line")
    subprocess.run(["node", "-e", "require.resolve('playwright')"], cwd=ROOT/"web", check=True)
    client = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    return dict(**data, client=client, client_protocol=PROTOCOL, node=node)


def perform(args):
    file = PROFILES/(name(args.profile)+".json")
    action = args.action
    if action == "profile":
        profile = dict(server=args.server, checkout=args.checkout, pin=pin(args.pin))
        result = check(profile)
        save(file, profile, True)
        return result
    profile = json.loads(file.read_text())
    if action == "check":
        return check(profile)
    if action == "stage":
        return invoke(profile, action, candidate=pin(args.pin))
    if action in ("activate", "rollback"):
        current = {k:profile[k] for k in ("checkout", "server", "pin")}
        if action == "rollback":
            if not profile.get("previous"):
                raise ValueError("No previous candidate recorded")
            candidate = profile["previous"]
        else:
            info = check(current)
            if pin(args.pin) not in info["installed"]:
                raise ValueError("Stage this commit first")
            candidate = dict(server=current["server"], checkout=info["candidate_root"]+"/"+args.pin, pin=args.pin)
        check(current, "activate")
        result = check(candidate, "activate")
        save(file, dict(**candidate, previous=current))
        return result
    if action == "projects":
        return invoke(profile, action)
    if action in ("new", "example", "open"):
        info = check(profile)
        print(json.dumps(info), flush=True)
    result = invoke(profile, action, project=name(args.project), copy=args.copy)
    if action in ("new", "example", "open") and not args.no_open:
        command = (["node", "web/remote.mjs", profile["server"], profile["checkout"]] if profile["server"]
                   else ["bash", str(Path(profile["checkout"])/"review-studio.sh")])
        subprocess.run([*command, result["path"]], cwd=ROOT, check=True)
    return result


def manager():
    import tkinter as tk
    from tkinter import ttk
    win = tk.Tk()
    win.title("Studio · Development connections")
    frame = ttk.Frame(win, padding=14)
    frame.pack(fill="both", expand=True)
    fields = {}
    for i, key in enumerate(("Profile", "Server", "Checkout", "Pin", "Project", "Copy")):
        ttk.Label(frame, text=dict(Server="SSH alias (empty for local)", Pin="Full candidate SHA",
                                  Copy="Independent copy name").get(key, key)).grid(row=i, column=0, sticky="w")
        fields[key] = ttk.Combobox(frame, width=55)
        fields[key].grid(row=i, column=1, columnspan=3, sticky="ew", pady=3)
    fields["Checkout"].set(str(ROOT))
    output = tk.Text(frame, width=78, height=14, wrap="word")
    output.grid(row=10, column=0, columnspan=4, sticky="nsew", pady=10)
    buttons = []
    def refresh():
        fields["Profile"]["values"] = sorted(p.stem for p in PROFILES.glob("*.json"))
    def start(action):
        output.delete("1.0", "end")
        output.insert("end", action+"…\n")
        args = [sys.executable, str(Path(__file__).resolve()), action, fields["Profile"].get()]
        for key, entry in fields.items():
            if key != "Profile" and entry.get():
                args.extend(["--"+key.lower(), entry.get()])
        stream = tempfile.TemporaryFile("w+b")
        proc = subprocess.Popen(args, stdout=stream, stderr=subprocess.STDOUT)
        for b in buttons:
            b.configure(state="disabled")
        def poll():
            if proc.poll() is None:
                win.after(350, poll)
                return
            stream.seek(0)
            log = stream.read().decode(errors="replace")
            stream.close()
            output.insert("end", log[-5000:])
            for b in buttons:
                b.configure(state="normal")
            refresh()
            if not proc.returncode and action == "projects":
                fields["Project"]["values"] = [p["name"] for p in json.loads(log)]
        poll()
    refresh()
    for i, action in enumerate(ACTIONS):
        label = dict(profile="Add profile", projects="List projects", new="New blank", open="Open / reconnect")
        button = ttk.Button(frame, text=label.get(action, action.title()), command=lambda a=action:start(a))
        button.grid(row=7+i//4, column=i%4, sticky="ew", pady=2)
        buttons.append(button)
    win.mainloop()


ACTIONS = ("profile", "check", "projects", "open", "new", "example", "copy", "stage", "activate", "rollback")
if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 1:
        manager()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("action", choices=ACTIONS)
        parser.add_argument("profile")
        for key in ("server", "checkout", "pin", "project", "copy"):
            parser.add_argument("--"+key, default=str(ROOT) if key == "checkout" else "")
        parser.add_argument("--no-open", action="store_true")
        try:
            print(json.dumps(perform(parser.parse_args()), indent=2))
        except Exception as exc:
            sys.exit(str(exc))
