"""Owner-invoked Linux development helper. Never exposed as a browser command."""
import base64
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from studio.core import update_activity
from studio.core.solver_storage import FileLock, SolverError
from studio.engineering import jobs
from studio.engineering.contracts import Error, decode, require
from studio.engineering.service import Service
from studio.engineering.ingest import LIMIT
from studio.engineering.storage import location, transaction
from tools.install_review_service import slot_identity
from tools.node_runtime import find_node
from tools.tutorial_models import TUTORIALS, author as author_tutorial
from web import runtime

PROTOCOL = "p3b2-owner-v1"
ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()/".alpha-numerical-studio"/"development"
NAME = re.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,47}")
SHA = re.compile("[0-9a-f]{40}")
UPSTREAM = "https://github.com/kertser/Alpha-Numerical-Studio.git"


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
                                        "GIT_SSH_COMMAND": ("ssh -a -x -o BatchMode=yes -o StrictHostKeyChecking=yes "
                                                            "-o ClearAllForwardings=yes -o ControlPath=none")}).strip()


def identity(root, expected):
    require(SHA.fullmatch(expected), "full-commit-required")
    if slot_identity(root, expected):
        return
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


TRASH_LIMIT = 100
CATALOG = "studio-project.json"


def catalog(path, project):
    file = path/CATALOG
    require(not file.is_symlink(), "unsafe-project-label")
    if not file.exists():
        return dict(title=path.name, draft=False, trash=False)
    require(file.is_file() and file.stat().st_size < 2048, "invalid-project-label")
    with file.open(encoding="utf-8") as source:
        fields = json.load(source)
        fields.setdefault("modified", os.fstat(source.fileno()).st_mtime)
    require(fields["project"] == project, "stale-project-label")
    return fields


def set_label(path, row, **changes):
    previous = catalog(path, row["project"])
    fields = dict(previous, project=row["project"], **changes)
    if "modified" not in previous or ("title" in changes and
            (changes["title"] != previous["title"] or fields["draft"] != previous["draft"])):
        fields["modified"] = time.time()
    with tempfile.NamedTemporaryFile("w", dir=path, delete=False, encoding="utf-8") as file:
        json.dump(fields, file)
        file.flush()
        os.fsync(file.fileno())
    os.replace(file.name, path/CATALOG)
    directory = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def summary(path, *, thumbnail=False):
    view = Service.inspect(path)
    fields = catalog(path, view["project"])
    with transaction(path) as db:
        require(db.execute("SELECT location FROM project").fetchone()[0] == location(path), "unverified-copy")
        jobs.reconcile(path, db)
        last = db.execute("SELECT run,status FROM jobs ORDER BY rowid DESC LIMIT 1").fetchone()
        status = jobs.view_supervision(db, last)["state"] if last else ""
        active = any(r[0] in jobs.ACTIVE for r in db.execute("SELECT status FROM jobs"))
        revision = db.execute("SELECT decision FROM revisions WHERE rev=?", (view["revision"],)).fetchone()
        revised = json.loads(revision["decision"]).get("modified")
        if revised is None:
            # Revisions written by older workbenches only recorded a time in the activity log.
            event = db.execute("SELECT time FROM events WHERE kind='revision' "
                               "AND json_extract(data, '$.revision')=? ORDER BY seq DESC LIMIT 1",
                               (view["revision"],)).fetchone()
            revised = event["time"] if event else None
        if thumbnail:
            from studio.engineering.project_preview import read
            preview = read(db)
            if preview and preview["revision"] > view["revision"]:
                preview = None
        else:
            preview = None
    timestamps = (fields.get("modified"), revised)
    modified = max((stamp for stamp in timestamps if stamp is not None), default=None)
    return dict(name=path.name, project=view["project"], revision=view["revision"], modified=modified,
                model=view["snapshot"].get("capability", "Busbar tutorial"),
                title=fields["title"], draft=fields["draft"], trash=fields["trash"],
                tutorial=fields.get("tutorial"),
                active=active, status=status, **({"thumbnail": preview} if preview else {}))


def manage_jobs(request):
    action = request["action"]
    if action == "jobs":
        records = []
        for path in inventory():
            private(path)
            with transaction(path) as db:
                identity = db.execute("SELECT id,location FROM project").fetchone()
                require(identity["location"] == location(path), "unverified-copy")
                labels = catalog(path, identity["id"])
                jobs.reconcile(path, db)
                head = db.execute("SELECT max(rev) FROM revisions").fetchone()[0]
                for row in db.execute("SELECT run,attempt,rev,op,status,intent,progress,heartbeat FROM jobs "
                                      "WHERE status IN ('queued','running','unknown','stopping') OR rowid IN "
                                      "(SELECT rowid FROM jobs ORDER BY rowid DESC LIMIT 12) ORDER BY rowid DESC"):
                    intent = decode(row["intent"])
                    progress = decode(row["progress"] or "{}")
                    scope = dict(project=identity["id"], name=path.name, title=labels["title"], run=row["run"],
                                 attempt=row["attempt"], revision=row["rev"], op=row["op"], status=row["status"],
                                 heartbeat=row["heartbeat"], requested=intent["requested"], owner="Project owner",
                                 retry_of=intent.get("retry_of"))
                    supervision = jobs.view_supervision(db, row)
                    supervision["can_retry"] &= not labels["trash"] and row["rev"] == head and "input_hash" in intent
                    records.append(dict(scope, supervision=supervision,
                                        progress={key: progress[key] for key in
                                                  ("phase", "message", "fraction", "iteration", "log") if key in progress}))
        return records

    name = request.get("project", "")
    require(isinstance(name, str) and NAME.fullmatch(name), "invalid-project-name")
    path = folder("projects")/name
    require(path in inventory(), "unknown-project")
    private(path)
    if action == "retry-job":
        with Service(path) as service:
            require(service.project == request.get("expected") and not catalog(path, service.project)["trash"],
                    "project-changed")
            return service.execute(dict(version=1, project=service.project, op=action, base=request.get("base"),
                                        key=request.get("key"), run=request.get("run"), attempt=request.get("attempt")))
    with transaction(path) as db:
        identity = db.execute("SELECT id,location FROM project").fetchone()
        require(identity["id"] == request.get("expected") and identity["location"] == location(path), "project-changed")
        jobs.reconcile(path, db)
        if action == "force-project":
            active = [[row["run"], row["attempt"]] for row in db.execute(
                "SELECT run,attempt FROM jobs WHERE status IN ('queued','running','stopping','unknown') ORDER BY run")]
            confirmed = request.get("jobs")
            require(active and isinstance(confirmed, list) and confirmed == active, "jobs-changed")
            replies = [jobs.force(db, run, attempt) for run, attempt in active]
            db.execute("UPDATE sweep_queue SET status='cancelled', reason='project-termination' "
                       "WHERE status IN ('running','paused')")
            return replies
        run, attempt = request.get("run"), request.get("attempt")
        row = jobs.get(db, run)
        require(row["attempt"] == attempt, "attempt-mismatch")
        return jobs.force(db, run, attempt) if action == "force-job" else jobs.stop(db, run)


def clear(path, stack):
    # Re-read under the writer lock, including durable unknown/stopping attempts.
    stack.enter_context(FileLock(path/"writer.lock", wait=0))
    row = summary(path)
    require(not row["active"], "active-job")
    return row


def projects(*, thumbnails=False):
    return sorted((summary(p, thumbnail=thumbnails) for p in inventory()), key=lambda v: v["title"].casefold())


@contextmanager
def deployment_idle():
    with ExitStack() as stack:
        stack.enter_context(update_activity.idle_for_activation(update_activity.default_update_root()))
        stack.enter_context(FileLock(folder("projects")/".manager.lock", wait=5))
        for path in inventory():
            clear(path, stack)
        yield


def hold_activation():
    import select

    request = json.loads(sys.stdin.buffer.readline(4096))
    require(request["protocol"] == PROTOCOL, "protocol-mismatch")
    identity(ROOT, request["pin"])
    require(slot_identity(ROOT, request["pin"]), "managed-service-required")
    require((ROOT/"web/dist/index.html").is_file(), "build-web-first")
    runtime.assets()
    with deployment_idle():
        print(json.dumps(dict(pin=request["pin"], ready=True)), flush=True)
        # Release even if an interrupted client cannot close the SSH input.
        if select.select([sys.stdin], [], [], 40)[0]:
            sys.stdin.read(1)


def title(value, excluding=None):
    require(isinstance(value, str) and 1 <= len(value.strip()) <= 80 and value.isprintable(),
            "invalid-project-title")
    value = value.strip()
    require(not any(r["title"].casefold() == value.casefold() for r in projects()
                    if r["project"] != excluding), "project-title-exists")
    return value


def fresh(prefix):
    rows = projects()
    used = {r["title"].casefold() for r in rows}
    for i in range(1, 100000):
        name = f"{prefix}-{i}"
        path = folder("projects")/name
        if name.casefold() not in used and not path.is_symlink() and not path.exists():
            return path
    raise ValueError("No free project name")


def selection(row, request):
    require(request.get("expected", row["project"]) == row["project"], "project-changed")
    require(request.get("base", row["revision"]) == row["revision"], "stale")
    return row


def measure(path, strict=False):
    """Reject redirects, nested mounts (including bind mounts) and special files."""
    import stat
    size = 0
    if strict:
        require(path.resolve() == path and shutil.rmtree.avoids_symlink_attacks, "unsafe-root")
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            mount = Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), line.split()[4]))
            require(not mount.is_relative_to(path), "mounted-project")
    def visit(parent):
        nonlocal size
        for item in parent.iterdir():
            info = item.lstat()
            if strict:
                require(info.st_uid == os.getuid() and (stat.S_ISDIR(info.st_mode) or info.st_nlink == 1),
                        "unsafe-project-entry")
                require(parent == path or item.name != "project.sqlite", "nested-project")
            if stat.S_ISDIR(info.st_mode):
                visit(item)
            elif stat.S_ISREG(info.st_mode):
                size += info.st_size
            elif strict:
                raise ValueError("Unsafe project entry")
    visit(path)
    return size


def purge(request):
    # Called under the manager lock. Never expand an old Empty Trash confirmation
    # to include new arrivals. Hold every process lease until unlink completes.
    name = request["project"]
    require(NAME.fullmatch(name) and request.get("expected") and "base" in request
            and request.get("confirm") == request["expected"], "confirmation-required")
    root = folder("projects")
    path = root/name
    require(path in inventory(), "unmanaged-project")
    identity_before = location(path)
    require((path/"writer.lock").is_file(), "missing-writer-lock")
    measure(path, True)
    with ExitStack() as stack:
        row = selection(clear(path, stack), request)
        require(row["trash"] is True, "trash-only")
        with transaction(path, write=False) as db:
            require(db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "storage-damaged")
            allowed = {"writer.lock", CATALOG, "workbench.json", "project.sqlite",
                       "project.sqlite-shm", "project.sqlite-wal"}
            for job in db.execute("SELECT * FROM jobs"):
                attempt = job["attempt"]
                require(job["status"] in jobs.PURGEABLE_STATES
                        and isinstance(attempt, str)
                        and re.fullmatch("[a-f0-9]{32}", attempt), "inspect-recovery")
                require(job["status"] != "completed" or jobs.valid(job), "inspect-evidence")
                allowed.add(attempt)
                live = path/attempt/"live"
                try:
                    intent = decode(job["intent"])
                except (Error, TypeError) as exc:
                    raise Error("inspect-recovery") from exc
                require(isinstance(intent, dict) and isinstance(intent.get("lease"), str), "inspect-recovery")
                stamp = intent["lease"]
                require(not live.parent.is_symlink() and not live.is_symlink() and live.is_file()
                        and location(live) == stamp, "lease-lost")
                try:
                    stack.enter_context(FileLock(live, wait=0))
                except SolverError as exc:
                    raise Error("attempt-lock-held") from exc
                require(not live.parent.is_symlink() and not live.is_symlink() and live.is_file()
                        and location(live) == stamp, "lease-lost")
            require(all(entry.name in allowed and
                        (entry.is_dir() == bool(re.fullmatch("[a-f0-9]{32}", entry.name)))
                        for entry in path.iterdir()), "inspect-unrecognized-files")
        # The atomic rename commits the deletion. Interrupted cleanup stays
        # isolated under its original ID for explicit administrator inspection.
        import uuid
        tomb = root/(".purging-"+row["project"]+"-"+uuid.uuid4().hex)
        require(re.fullmatch("[a-f0-9]{32}", row["project"]), "invalid-id")
        directory = os.open(root, os.O_DIRECTORY)
        try:
            require(location(path) == identity_before and not path.is_symlink(), "project-changed")
            os.rename(name, tomb.name, src_dir_fd=directory, dst_dir_fd=directory)
            require(location(tomb) == identity_before and not tomb.is_symlink(), "project-changed")
            os.fsync(directory)
            shutil.rmtree(tomb.name, dir_fd=directory)
            os.fsync(directory)
        finally:
            os.close(directory)
    return row


def manage(request):
    op = request["action"]
    if op == "purge":
        return purge(request)
    if op == "projects":
        rows = projects(thumbnails=True)
        for row in rows:
            row["bytes"] = measure(folder("projects")/row["name"])
        return rows
    name = request.get("project", "")
    if name or op not in ("new", "example", "import", "tutorial"):
        require(NAME.fullmatch(name), "invalid-project-name")
    path = folder("projects")/name
    if op == "tutorial":
        key = request.get("tutorial")
        require(isinstance(key, str) and key in TUTORIALS, "unknown-tutorial")
        path = fresh("Tutorial")
        with (Service.create(path) if key == "busbar" else Service.blank(path)) as service:
            if key != "busbar":
                author_tutorial(service, key)
            set_label(path, dict(project=service.project), title=TUTORIALS[key].title, draft=False, tutorial=key)
    elif op in ("new", "example", "import"):
        if not name:
            path = fresh({"new": "Untitled", "example": "Busbar", "import": "Imported"}[op])
        require(not path.is_symlink() and not path.exists(), "project-exists")
        label = title(request.get("title", path.name))
        if op == "import":
            stream = base64.b64decode(request["archive"], validate=True)
            service = Service.import_copy(path, stream)
        else:
            service = (Service.blank if op == "new" else Service.create)(path)
        with service:
            set_label(path, dict(project=service.project), title=label, draft=not name and op == "new")
    else:
        require(path in inventory(), "unknown-project")
        row = selection(summary(path), request)
        require(row["trash"] == (op == "restore"), "project-in-trash")
        if op in ("rename", "save", "trash", "restore"):
            require("expected" in request and "base" in request, "select-project-again")
            with ExitStack() as stack:
                row = selection(clear(path, stack), request)
                if op == "trash":
                    require(request.get("confirm") == row["project"], "confirmation-required")
                    require(sum(p["trash"] for p in projects()) < TRASH_LIMIT, "trash-full")
                    set_label(path, row, trash=True)
                elif op == "restore":
                    set_label(path, row, trash=False, draft=False)
                else:
                    label = title(request.get("title", row["title"]), row["project"])
                    set_label(path, row, title=label, draft=False)
        elif op in ("copy", "export", "convert"):
            require(not row["active"], "active-job")
            with Service(path) as source:
                locked = selection(summary(path), request)
                require(not locked["active"], "active-job")
                require(locked["project"] == row["project"] and locked["revision"] == row["revision"], "stale")
                if op == "export":
                    require(row["model"] == "Busbar tutorial", "tutorial-only")
                    with tempfile.TemporaryDirectory(dir=folder("projects")) as temp:
                        destination = Path(temp)/"model.esm"
                        source.export_copy(destination, row["revision"])
                        require(destination.stat().st_size <= LIMIT, "archive-limit")
                        return dict(archive=base64.b64encode(destination.read_bytes()).decode("ascii"))
                copy = request.get("copy")
                require(not copy or NAME.fullmatch(copy), "invalid-copy-name")
                target = path.parent/copy if copy else fresh("Copy")
                require(not target.is_symlink() and not target.exists(), "project-exists")
                label = title(request.get("title", target.name))
                if op == "convert":
                    require(request.get("confirm") == row["project"] and "base" in request, "confirmation-required")
                create = source.editable_copy if op == "convert" else source.fork
                with create(target, row["revision"]) as child:
                    set_label(target, dict(project=child.project), title=label)
                path = target
        else:
            require(op == "open", "unknown-project")
    return dict(**summary(path), path=str(path))


def execute(request):
    require(request["protocol"] == PROTOCOL, "protocol-mismatch")
    identity(ROOT, request["pin"])
    op = request["action"]
    if op == "stage":
        require(not slot_identity(ROOT, request["pin"]), "use-a-reviewed-service-package")
        return stage(request["candidate"], request["remote"])
    if op == "solvers":
        from studio.core.solver_manager import SolverManager
        from tools.manager_solvers import execute as manage_solvers
        return manage_solvers(SolverManager(), request)
    if op in ("jobs", "stop-job", "force-job", "force-project", "retry-job"):
        # Project catalogue mutations share this lock. Running Workbenches
        # continue using normal project transactions independently.
        with FileLock(folder("projects")/".manager.lock", wait=5):
            return manage_jobs(request)
    if op in ("check", "activate"):
        require((ROOT/"web/dist/index.html").is_file(), "build-web-first")
        runtime.assets()
        with ExitStack() as stack:
            if op == "activate":
                stack.enter_context(deployment_idle())
            try:
                solver = jobs.binding()[1]["profile"]
            except Exception as exc:
                solver = "Unavailable · "+str(exc)
            managed_service = slot_identity(ROOT, request["pin"])
            try:
                if managed_service:
                    raise RuntimeError("Offline service package")
                binary, node = find_node()
                search = str(Path(binary).parent)+os.pathsep+os.environ.get("PATH", "")
                needs = [name for name in ("npm", "python3.12", "curl") if not shutil.which(name, path=search)]
            except (RuntimeError, ValueError) as exc:
                node, needs = str(exc), ["Node"]
            candidates = ROOT.parent if managed_service else folder("candidates")
            installed = [p.name for p in candidates.iterdir() if SHA.fullmatch(p.name)
                         and not p.is_symlink() and (p/"web/dist/index.html").is_file()]
            return dict(node_server=node, features=["project-manager-1", "job-supervision-1", *(["review-service-1", "update-lease-1"] if managed_service else [])], pin=request["pin"],
                        protocol=PROTOCOL, schema=1, python=sys.version.split()[0],
                        checkout=str(ROOT), candidate_root=str(candidates), elmer=solver,
                        pending=len(list(folder("projects").glob(".purging-*"))), installed=installed, can_stage=not needs,
                        setup="Staging needs "+", ".join(needs) if needs else "Setup tools found")
    with FileLock(folder("projects")/".manager.lock", wait=5):
        return manage(request)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        if sys.argv[1:] == ["--hold-activation"]:
            hold_activation()
        else:
            payload = sys.stdin.buffer.read(360001)
            require(len(payload) <= 360000, "request-too-large")
            print(json.dumps(execute(json.loads(payload))))
    except Exception as exc:
        sys.exit(f"Studio development check failed · {exc}")
