"""Owner-invoked Linux development helper. Never exposed as a browser command."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from studio.core import update_activity
from studio.core.solver_storage import FileLock
from studio.engineering import jobs
from studio.engineering.contracts import require
from studio.engineering.service import Service
from web import runtime

PROTOCOL = "p3b2-owner-v1"
ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()/".alpha-numerical-studio"/"development"
NAME = re.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,47}")
SHA = re.compile("[0-9a-f]{40}")
UPSTREAM = "git@github.com:kertser/Alpha-Numerical-Studio.git"


def private(path):
    if not path.exists():
        path.mkdir(mode=0o700)
    require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode & 0o077, "private-directory-required")
    return path


def folder(name):
    return private(private(private(HOME.parent)/HOME.name)/name)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                   env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                                        "GIT_SSH_COMMAND": "ssh -a -x -o BatchMode=yes -o StrictHostKeyChecking=yes"}).strip()


def identity(root, expected):
    require(SHA.fullmatch(expected), "full-commit-required")
    require(git(root, "rev-parse", "HEAD") == expected, "candidate-mismatch")
    require(not git(root, "status", "--porcelain", "--untracked-files=normal"), "dirty-checkout")


def stage(pin, remote, install=True):
    require(SHA.fullmatch(pin), "full-commit-required")
    target = folder("candidates")/pin
    target.mkdir(mode=0o700)  # Never reuse or clean a partial installation.
    git(target, "init", "--quiet")
    available = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", pin+"^{commit}"]).returncode == 0
    git(target, "fetch", "--no-tags", str(ROOT) if available else UPSTREAM, pin)
    git(target, "checkout", "--detach", pin)
    identity(target, pin)
    if install:
        require((target/"tools/dev_host.py").is_file(), "no-development-protocol")
        subprocess.run(["bash", "setup-workbench.sh", *(["--server-only"] if remote else [])],
                       cwd=target, check=True, stdout=sys.stderr)
        identity(target, pin)
    return dict(checkout=str(target), pin=pin)


def inventory():
    return [p for p in folder("projects").iterdir()
            if NAME.fullmatch(p.name) and not p.is_symlink() and p.is_dir()
            and (p/"project.sqlite").is_file() and not (p/"project.sqlite").is_symlink()]


def summary(path):
    view = Service.inspect(path)
    return dict(name=path.name, project=view["project"], revision=view["revision"],
                model=view["snapshot"].get("capability", "Busbar tutorial"))


def clear(path, stack):
    # Check the schema with the candidate reader before considering activation.
    summary(path)
    stack.enter_context(FileLock(path/"writer.lock", wait=0))
    from studio.engineering.storage import connect, location
    db = connect(path)
    try:
        require(db.execute("SELECT location FROM project").fetchone()[0] == location(path), "unverified-copy")
        require(not any(row[0] in jobs.ACTIVE for row in db.execute("SELECT status FROM jobs")), "active-job")
    finally:
        db.close()


def execute(request):
    require(request["protocol"] == PROTOCOL, "protocol-mismatch")
    identity(ROOT, request["pin"])
    op = request["action"]
    if op == "stage":
        return stage(request["candidate"], request["remote"])
    if op in ("check", "activate"):
        require((ROOT/"web/dist/index.html").is_file(), "build-web-first")
        runtime.assets()
        with ExitStack() as stack:
            if op == "activate":
                stack.enter_context(update_activity.idle_for_activation(update_activity.default_update_root()))
                for path in inventory():
                    clear(path, stack)
            try:
                solver = jobs.binding()[1]["profile"]
            except Exception as exc:
                solver = "Unavailable · "+str(exc)
            return dict(pin=request["pin"], protocol=PROTOCOL, schema=1, python=sys.version.split()[0],
                        checkout=str(ROOT), candidate_root=str(folder("candidates")), elmer=solver, installed=[p.name for p in folder("candidates").iterdir()
                        if SHA.fullmatch(p.name) and not p.is_symlink() and (p/"web/dist/index.html").is_file()])
    if op == "projects":
        return sorted((summary(p) for p in inventory()), key=lambda v:v["name"])
    name = request["project"]
    require(NAME.fullmatch(name), "invalid-project-name")
    path = folder("projects")/name
    if op in ("new", "example"):
        require(not path.is_symlink() and not path.exists(), "project-exists")
        with (Service.blank if op == "new" else Service.create)(path):
            pass
    elif op == "copy":
        require(path in inventory(), "unknown-project")
        require(NAME.fullmatch(request["copy"]), "invalid-copy-name")
        target = path.parent/request["copy"]
        require(not target.is_symlink() and not target.exists(), "project-exists")
        with Service(path) as source, source.fork(target, summary(path)["revision"]):
            pass
        path = target
    else:
        require(op == "open" and path in inventory(), "unknown-project")
    return dict(**summary(path), path=str(path))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(execute(json.loads(sys.stdin.buffer.read(4096)))))
    except Exception as exc:
        sys.exit(f"Studio development check failed · {exc}")
