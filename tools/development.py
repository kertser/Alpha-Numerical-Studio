"""Development profile selector. Local Python 3.10+ with optional Tk, Linux service over existing SSH."""
import argparse
from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
from queue import Empty, Queue
from threading import Thread
import urllib.error
import urllib.request

if __package__:
    from .node_runtime import HIDDEN, find_node, supported
else:
    from node_runtime import HIDDEN, find_node, supported

ROOT = Path(__file__).resolve().parents[1]
if (ROOT/"manager.revision").is_file() and sys.platform == "win32":
    # Process-local only. Use Windows OpenSSH and its existing agent and trust store.
    os.environ["PATH"] = os.pathsep.join([str(ROOT/"git/cmd"), str(ROOT/"runtime"), os.environ["PATH"]])
    os.environ["STUDIO_NODE"] = str(ROOT/"runtime/node.exe")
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


def transport_command(profile, command, *, bootstrap=False):
    target = profile["server"]
    checkout = "/" if bootstrap else profile["checkout"]
    if not bootstrap:
        valid(r"/[a-zA-Z0-9_./+ -]+", checkout, "Enter an absolute Linux checkout path")
        if not checkout.strip("/ ") or set(checkout.split("/")) & {".", ".."}:
            raise ValueError("Enter an absolute Linux checkout path")
    if target:
        valid(r"(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*", target, "Invalid SSH alias")
        command = ["ssh", "-T", "-a", "-x", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                   "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=15", "-o", "ControlPath=none",
                   "-o", "ControlMaster=no", target, "cd "+shlex.quote(checkout)+" && exec "+shlex.join(command)]
    elif sys.platform != "linux":
        raise ValueError("Select an SSH alias for a Linux server")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    return command, dict(cwd=ROOT if target else checkout, text=True,
                         encoding="utf-8", errors="replace", creationflags=HIDDEN, env=env)


def send_archive(command, options, archive, timeout, progress):
    """Keep the archive handle private. Only binary pipe bytes reach SSH."""
    options = {k: v for k, v in options.items() if k not in ("text", "encoding", "errors")}
    size = os.fstat(archive.fileno()).st_size
    # File-backed output prevents a full diagnostic pipe from blocking stdin.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err, subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=out, stderr=err, **options) as child:
        failures = []

        def feed():
            sent = 0
            try:
                with child.stdin:
                    while block := archive.read(256 * 1024):
                        sent += child.stdin.write(block)
                        if progress:
                            progress(sent, size)
            except Exception as exc:
                failures.append(exc)

        writer = Thread(target=feed)
        writer.start()
        try:
            child.wait(timeout=timeout)
        except BaseException:
            child.kill()
            child.wait()
            raise
        finally:
            writer.join()
        if failures and not child.returncode:
            raise failures[0]
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(command, child.returncode, out.read().decode("utf-8", "replace"),
                                           err.read().decode("utf-8", "replace"))


def transport(profile, command, request=None, timeout=90, *, bootstrap=False, archive=None, progress=None):
    command, options = transport_command(profile, command, bootstrap=bootstrap)
    if archive is None:
        response = subprocess.run(command, input=json.dumps(request) if request else "",
                                  capture_output=True, timeout=timeout, **options)
    else:
        response = send_archive(command, options, archive, timeout, progress)
    if response.returncode:
        raise RuntimeError(response.stderr.strip()[-1600:] or "Server check failed")
    return response.stdout


def discover(profile):
    # No checkout Python, setup script, repository hook or shell interpolation before approval.
    output = transport(profile, ["/usr/bin/git", "--no-pager", "--no-optional-locks", "rev-parse",
                                 "--verify", "HEAD^{commit}"])
    return pin(output.strip())


def revisions(profile):
    output = transport(profile, ["/usr/bin/git", "--no-pager", "--no-optional-locks", "log",
                                 "--no-show-signature", "--all", "-32", "--format=%H%x09%s"])
    history = {}
    for line in output.split("\n"):
        if line:
            commit, _, subject = line.partition("\t")
            history[pin(commit)] = "".join(c for c in subject if c.isprintable())[:200]
    return history


def managed_command(revision, *arguments):
    script = """set -eu
root="$HOME/.alpha-numerical-studio/review-service/slots/$1"
test "$(pwd -P)" = "$root"
test -f .service-ready && test ! -L .service-ready
test "$(cat .service-ready)" = "$1"
shift
exec .venv/bin/python -B -m tools.dev_host "$@"
"""
    return ["/bin/sh", "-c", script, "studio", revision, *arguments]


def invoke(profile, action, **params):
    request = dict(action=action, remote=bool(profile["server"]), protocol=PROTOCOL,
                   pin=pin(profile["pin"]), **params)
    timeout = 15 if action in ("jobs", "stop-job", "force-job", "force-project") else 90
    if profile.get("review_service"):
        return json.loads(transport(profile, managed_command(request["pin"]),
                                    request, timeout=1800 if action == "solvers" else timeout))
    # Check *before* launching the candidate interpreter. The host repeats both guards.
    script = """set -e
test "$(/usr/bin/git rev-parse --verify HEAD)" = "$1" || {
    echo "Checkout changed. Discover and approve its revision again." >&2; exit 1; }
changes=$(/usr/bin/git -c core.fsmonitor=false status --porcelain --untracked-files=normal)
test -z "$changes" || { echo "Dirty checkout. Preserve local changes and use a clean checkout." >&2; exit 1; }
test -x .venv/bin/python || { echo "Missing server environment. Choose Repair server." >&2; exit 1; }
exec .venv/bin/python -m tools.dev_host"""
    response = transport(profile, ["/bin/sh", "-c", script, "studio", request["pin"]], request,
                         timeout=1800 if action in ("stage", "solvers") else timeout)
    return json.loads(response)


def profile_path(key):
    file = PROFILES/(name(key)+".json")
    if PROFILES.is_symlink() or file.is_symlink():
        raise ValueError("Redirected profile path")
    return file


def read_profile(key):
    return json.loads(profile_path(key).read_text(encoding="utf-8"))


def save(file, profile, create=False, expected=None, *, immediate=False):
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_path = file.with_name("." + file.name + ".lock")
    if lock_path.is_symlink():
        raise ValueError("Redirected profile lock.")
    with lock_path.open("a+b") as lock:
        if sys.platform == "win32":
            import msvcrt

            if not lock.tell():
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK if immediate else msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if immediate else 0))
        if file.is_symlink():
            raise ValueError("Redirected profile path.")
        if create and file.exists():
            raise FileExistsError(f"This profile already exists: {file.name}")
        if expected is not None and json.loads(file.read_text(encoding="utf-8")) != expected:
            raise RuntimeError("The connection changed during verification.")
        with tempfile.NamedTemporaryFile("w", dir=file.parent, encoding="utf-8", delete=False) as out:
            staged = Path(out.name)
            try:
                json.dump(profile, out)
                out.flush()
                os.fsync(out.fileno())
                out.close()
                os.replace(staged, file)
            finally:
                out.close()
                staged.unlink(missing_ok=True)


CHANNEL = "refs/heads/main"
SOURCE = "https://github.com/kertser/Alpha-Numerical-Studio.git"


def git_client(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True, timeout=600,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), creationflags=HIDDEN, stderr=subprocess.PIPE).strip()


def latest():
    return pin(git_client(ROOT, "ls-remote", SOURCE, CHANNEL).split()[0])


def client_root(profile):
    if revision := profile.get("review_client"):
        pin(revision)
        if ROOT.parent.name != "slots" or not (ROOT/"manager.revision").is_file():
            raise RuntimeError("The review client must be opened from its installed shortcut.")
        directory = ROOT.parent/(revision[:12] if sys.platform == "win32" else revision)
        marker = directory/"manager.revision"
        if __package__:
            from .verify_manager_slot import slot_file
        else:
            from verify_manager_slot import slot_file
        if (not slot_file(directory, "manager.revision")
                or marker.read_text().strip() != revision):
            raise RuntimeError("The selected review client slot is missing or incompatible.")
        return directory
    if not profile.get("client_dir"):
        return ROOT
    root = Path(profile["client_dir"])
    if (root.parent != PROFILES.parent/"clients" or root.is_symlink()
            or git_client(root, "rev-parse", "HEAD") != pin(profile["client_pin"])
            or git_client(root, "status", "--porcelain")):
        raise RuntimeError("Managed client changed. Repair the installation.")
    return root


def node_for(root):
    if root != ROOT and (root/"manager.revision").is_file():
        binary = root/"runtime"/("node.exe" if sys.platform == "win32" else "bin/node")
        version = subprocess.check_output([str(binary), "--version"], text=True, timeout=6,
                                          creationflags=HIDDEN).strip()
        if not supported(version):
            raise RuntimeError("The candidate’s bundled Node runtime is incompatible.")
        return str(binary), version
    return find_node()


def probe(root):
    executable, version = node_for(root)
    script = """const {chromium} = require('playwright')
        require('fs').accessSync(chromium.executablePath())
        ;(async () => {
          const browser=await chromium.launch({chromiumSandbox:true,executablePath:chromium.executablePath()})
          await browser.close()
        })().catch(()=>process.exit(2))"""
    for args in (["--check", "remote.mjs"], ["-e", script]):
        deps = subprocess.run([executable, *args], cwd=root/"web", capture_output=True,
                              creationflags=HIDDEN, timeout=30)
        if deps.returncode:
            raise RuntimeError(f"Node {version} failed the launcher or Playwright Chromium check. "
                               "Choose Repair client and check browser dependencies.")
    return executable, version


def stage_client(revision):
    import shutil
    clients = PROFILES.parent/"clients"
    clients.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=clients))
    git_client(root, "init")
    source = str(ROOT) if (ROOT/".git").exists() and revision == client_version() else SOURCE
    git_client(root, "fetch", "--no-tags", source, pin(revision))
    git_client(root, "checkout", "--detach", revision)
    candidate = dict(client_dir=str(root), client_pin=revision)
    client_root(candidate)
    node, _ = find_node()
    env = dict(os.environ, PATH=str(Path(node).parent)+os.pathsep+os.environ.get("PATH", ""))
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm", path=env["PATH"])
    if not npm:
        raise RuntimeError("Install Node with its npm package manager.")
    for command in ([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
                    [node, "node_modules/playwright/cli.js", "install", "chromium"]):
        subprocess.run(command, cwd=root/"web", check=True, timeout=900, env=env,
                       creationflags=HIDDEN, capture_output=True)
    probe(client_root(candidate))
    return candidate


def prepare_browser(profile):
    root = client_root(profile)
    executable, _ = node_for(root)
    command = [executable, str(root/"web/node_modules/playwright/cli.js"), "install", "chromium"]
    if not Path(command[1]).is_file():
        raise RuntimeError("The installed Manager is missing the Workbench launcher. Install the matching review client.")
    subprocess.run(command, cwd=root/"web", check=True, timeout=900, creationflags=HIDDEN,
                   capture_output=True)
    return probe(root)


def bootstrap_service():
    revision = pin(client_version())
    try:
        manifest = json.loads((ROOT/"manager.bootstrap.json").read_text(encoding="utf-8"))
        service = manifest["service"]
        if (manifest["schema"] != 1 or manifest["revision"] != revision
                or service["name"] != f"Studio-Server-{revision[:12]}-linux.tar.gz"
                or type(service["bytes"]) is not int or not 0 < service["bytes"] <= 4 * 2**30
                or not re.fullmatch(r"[a-f0-9]{64}", service["sha256"])):
            raise ValueError("Invalid bootstrap metadata.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("Service verification information is missing or damaged. Reinstall Manager from its trusted installer.") from exc
    return service


def download_bootstrap_service(folder):
    service = bootstrap_service()
    revision = pin(client_version())
    url = (f"https://github.com/kertser/Alpha-Numerical-Studio/releases/download/"
           f"studio-preview-{revision}/{service['name']}")
    path = Path(folder) / service["name"]
    checksum = sha256()
    remaining = service["bytes"]
    try:
        if os.environ.get("STUDIO_GITHUB_UPDATE_TOKEN"):
            from studio.core.update_repository import GITHUB_SOURCE, GitHubAssets
            stream = GitHubAssets(GITHUB_SOURCE, "preview", build=revision).open_asset(service["name"])
        else:
            stream = urllib.request.urlopen(url, timeout=30)
    except FileNotFoundError as exc:
        raise ValueError("This build’s service download is unavailable. Choose the matching offline service package.") from exc
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError("This build’s service download is unavailable. Choose the matching offline service package.") from exc
        raise
    with stream, path.open("xb") as out:
        while remaining:
            block = stream.read(min(remaining, 1024 * 1024))
            if not block:
                raise ValueError("The service download was interrupted. Retry to download a fresh copy.")
            out.write(block)
            remaining -= len(block)
            checksum.update(block)
        if stream.read(1) or checksum.hexdigest() != service["sha256"]:
            raise ValueError("The download failed verification. Retry to download a fresh copy.")
    return path


def stage_review_pair(profile, path):
    return stage_review_service(profile, path, client_version(), bootstrap_service())


def stage_review_service(profile, path, revision, service, *, progress=None):
    pin(revision)
    if path.name != service["name"]:
        raise ValueError("Choose the Linux service package that accompanies this Manager installer.")
    if path.is_symlink() or not path.is_file():
        raise ValueError("Choose a regular service package.")
    expected = service["sha256"]
    installer = (ROOT/"tools/install_review_service.py").read_text(encoding="utf-8")
    if progress:
        progress("Verifying Linux service package", None, None)
    with path.open("rb") as archive:
        size = os.fstat(archive.fileno()).st_size
        if size != service["bytes"]:
            raise ValueError("The service package size differs from the installed Manager’s build metadata.")
        checksum = sha256()
        for block in iter(lambda: archive.read(1024 * 1024), b""):
            checksum.update(block)
        if checksum.hexdigest() != expected:
            raise ValueError("The service package failed verification. Download a fresh copy for this Manager build.")
        archive.seek(0)
        transfer = None
        if progress:
            stage = "Sending Linux service over SSH" if profile["server"] else "Sending Linux service to local installer"
            progress(stage, 0, size)

            def transfer(done, total):
                if done < total:
                    progress(stage, done, total)
                else:
                    progress("Verifying and preparing the service on Linux", None, None)

        checkout = transport(profile, ["python3.12", "-I", "-B", "-c", installer,
                                      revision, str(size), expected], timeout=1800,
                             bootstrap=True, archive=archive, progress=transfer).strip()
    if not checkout.endswith("/.alpha-numerical-studio/review-service/slots/"+revision):
        raise RuntimeError("The workstation returned an invalid service slot.")
    candidate = {k: v for k, v in profile.items() if k not in ("client_dir", "client_pin", "previous")}
    candidate.update(checkout=checkout, pin=revision, review_service=True, review_client=revision)
    if progress:
        progress("Checking the prepared Linux service", None, None)
    invoke(candidate, "check")
    return candidate


def missing_checkout(profile):
    """Prove absence independently of shell messages or checkout code."""
    checkout = profile["checkout"]
    transport_command(profile, ["true"])  # Validate the absolute path before bootstrap.
    probe = """import os, stat, sys
from pathlib import Path
path = Path("/")
for part in Path(sys.argv[1]).parts[1:]:
    path /= part
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        print("missing")
        break
    if not stat.S_ISDIR(mode):
        sys.exit("The service path is redirected or is not a directory.")
else:
    print("present")
"""
    state = transport(profile, ["python3.12", "-I", "-B", "-c", probe, checkout], bootstrap=True).strip()
    if state not in ("present", "missing"):
        raise RuntimeError("Could not verify the previous service directory.")
    return state == "missing"


def edit_review_host(key, current, server):
    """Validate both ends before changing a managed alias. Keep its slot pins."""
    candidate = dict(current, server=server)
    if server != current["server"]:
        invoke(current, "activate")
    health = check(candidate, "activate")
    if "update-lease-1" not in health.get("features", ()):
        raise RuntimeError("Repair the connection with a current service before editing its host.")
    with hold_activation(candidate):
        save(profile_path(key), candidate, expected=current, immediate=True)


def activate_review_pair(key, current, candidate, *, create=False, repair=False):
    file = profile_path(key)
    if candidate["server"] != current.get("server", candidate["server"]):
        raise ValueError("The selected package belongs to a different workstation.")
    if (create and file.exists()) or (not create and read_profile(key) != current):
        raise RuntimeError("The connection changed. Reopen Updates and try again.")
    absent = repair and missing_checkout(current)
    if current.get("pin") and not absent:
        invoke(current, "activate")
    health = check(candidate, "activate")
    binding = {k: v for k, v in candidate.items() if k != "previous"}
    binding.update(preferences(current))
    same = all(current.get(k) == candidate.get(k) for k in ("pin", "checkout", "review_client"))
    if (absent or same) and current.get("previous"):
        binding["previous"] = current["previous"]
    elif current.get("pin") and not absent and not same:
        binding["previous"] = {k: v for k, v in current.items() if k != "previous"}
    guarded = isinstance(health, dict) and "update-lease-1" in health.get("features", ())
    if repair and (not guarded or not candidate.get("review_service")):
        raise RuntimeError("Repair requires a managed service with an activation lock.")
    lease = hold_activation(candidate) if guarded else nullcontext()
    with lease:
        if absent and not missing_checkout(current):
            raise RuntimeError("The previous service directory reappeared. Test the connection again.")
        save(file, binding, create=create, expected=None if create else current, immediate=guarded)


@contextmanager
def hold_activation(profile):
    revision = pin(profile["pin"])
    cmd, options = transport_command(profile, managed_command(revision, "--hold-activation"))
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as errors:
        process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, **options)
        response = Queue(maxsize=1)

        def read_ready():
            response.put(process.stdout.readline(4096))

        reader = Thread(target=read_ready, daemon=True)
        reader.start()
        try:
            process.stdin.write(json.dumps(dict(protocol=PROTOCOL, pin=revision)) + "\n")
            process.stdin.flush()
            try:
                ready = json.loads(response.get(timeout=90))
            except (Empty, ValueError) as exc:
                errors.seek(0)
                raise RuntimeError(errors.read()[-1200:].strip() or "The workstation did not hold the activation lock.") from exc
            if ready != {"ready": True, "pin": revision} or process.poll() is not None:
                raise RuntimeError("The connected service changed or disconnected before activation.")
            yield
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            reader.join(timeout=1)
            process.stdout.close()


def locate(profile):
    # Only inspect conventional locations. Arbitrary paths require Advanced.
    script = """set -e
for root in "$HOME"/.alpha-numerical-studio/development/candidates/* "$HOME"/Alpha-Numerical-Studio*; do
    if [ -f "$root/tools/dev_host.py" ] && [ -x "$root/.venv/bin/python" ] && [ -f "$root/web/dist/index.html" ]; then
        printf '%s\\n' "$root"
    fi
done"""
    return transport(profile, ["/bin/sh", "-c", script, "studio"], bootstrap=True).splitlines()


def prepare(profile, revision):
    # Bootstrap only a fresh per-user directory, never an existing installation.
    script = """set -eu
umask 077
parent="$HOME/.alpha-numerical-studio/development/candidates"
mkdir -p "$parent"
cd "$parent"
test "$(pwd -P)" = "$parent"
target=$(mktemp -d "$1.XXXXXXXX")
cd "$target"
git init -q
GIT_TERMINAL_PROMPT=0 git fetch -q --no-tags "$2" "$1"
git checkout -q --detach "$1"
test "$(git rev-parse HEAD)" = "$1"
test -z "$(git status --porcelain)"
bash setup-workbench.sh ${3:+"$3"} >&2
pwd -P"""
    return transport(profile, ["/bin/sh", "-c", script, "studio", pin(revision), SOURCE, "--server-only" if profile["server"] else ""],
                     timeout=1800, bootstrap=True).strip()


def host_key(alias):
    import base64
    import hashlib
    host = valid(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", alias.split("@")[-1], "Enter a DNS name or IPv4 address")
    answer = subprocess.check_output(["ssh-keyscan", "-T", "6", "-t", "ed25519", host],
                                     creationflags=HIDDEN, timeout=15, stderr=subprocess.PIPE, text=True)
    _, kind, data = answer.splitlines()[0].split()
    if kind != "ssh-ed25519":
        raise RuntimeError("Expected an Ed25519 host key")
    fingerprint = base64.b64encode(hashlib.sha256(base64.b64decode(data, validate=True)).digest()).decode()
    return host, fingerprint.rstrip("="), f"{host} {kind} {data}\n"


def trust_new_host(host, line):
    file = Path.home()/".ssh"/"known_hosts"
    file.parent.mkdir(mode=0o700, exist_ok=True)
    if file.exists():
        result = subprocess.run(["ssh-keygen", "-F", host, "-f", str(file)], capture_output=True,
                                creationflags=HIDDEN)
        if result.returncode != 1:
            raise ValueError("Existing host record. Have your administrator verify it before connecting.")
    with file.open("a", encoding="utf8") as out:
        out.write("\n"+line)


def client_version():
    if not (ROOT/".git").exists() and (ROOT/"manager.revision").is_file():
        return pin((ROOT/"manager.revision").read_text().strip())
    return pin(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
                                       creationflags=HIDDEN, stderr=subprocess.DEVNULL).strip())


def check(profile, action="check"):
    data = invoke(profile, action)
    if ((data["protocol"], data["schema"], data["pin"]) != (PROTOCOL, 1, profile["pin"])
            or "project-manager-1" not in data.get("features", [])):
        raise RuntimeError("Incompatible server. Use a prepared Project Manager checkout with schema 1.")
    executable, node = probe(client_root(profile))
    node += " · reference" if node.startswith("v22.") else " · compatible, outside reference"
    return dict(**data, client=profile.get("review_client") or profile.get("client_pin") or client_version(), client_protocol=PROTOCOL, node=node,
                executable=executable, browser="Chromium installed")


def launch(profile, row, managed=False, *, software=False):
    root = client_root(profile)
    executable, _ = node_for(root)
    env = dict(os.environ, PATH=str(Path(executable).parent)+os.pathsep+os.environ.get("PATH", ""))
    env.pop("STUDIO_MANAGER_TITLE", None)
    env.pop("STUDIO_TUTORIAL", None)
    env.pop("STUDIO_LESSON", None)
    if managed:
        env["STUDIO_MANAGER_TITLE"] = row["title"]
        if isinstance(row.get("tutorial"), str):
            if __package__:
                from .tutorial_models import TUTORIALS
            else:
                from tutorial_models import TUTORIALS
            lesson = TUTORIALS.get(row["tutorial"])
            if lesson:
                env["STUDIO_TUTORIAL"] = row["tutorial"]
                env["STUDIO_LESSON"] = json.dumps(dict(title=lesson.title, physics=lesson.physics,
                    objective=lesson.objective, steps=[lesson.steps] if isinstance(lesson.steps, str) else lesson.steps,
                    expected=lesson.expected, category=lesson.category))
        env["STUDIO_CONNECTION"] = profile["server"] or "Local workstation"
    if profile["server"]:
        command = [executable, str(root/"web/remote.mjs"), profile["server"], profile["checkout"]]
    else:
        command = [executable, str(root/"web/launch.mjs")]
        env.update(PYTHONPATH=profile["checkout"], ALPHA_NUMERICAL_OFFLINE="1", OPENBLAS_NUM_THREADS="1",
                   OMP_NUM_THREADS="2", PATH=profile["checkout"]+"/.venv/bin:"+env["PATH"])
        root = Path(profile["checkout"])
    command.append(row["path"])
    if software and profile["server"]:
        command.append("--software")
    run = subprocess.run(command, cwd=root, env=env, creationflags=HIDDEN,
                         encoding="utf-8", errors="replace", capture_output=managed, check=True)
    if managed:
        for line in (run.stdout or "").splitlines():
            if re.fullmatch(r"studio-manager (new|open|save|saveAs|rename|projects)", line):
                return line.split()[1]


def preferences(profile):
    return {k:profile[k] for k in ("recent", "favorites") if k in profile}


def perform(args):
    file = profile_path(args.profile)
    action = args.action
    if action == "profile":
        profile = dict(server=args.server, checkout=args.checkout, pin=pin(args.pin))
        result = check(profile)
        save(file, profile, True)
        return result
    profile = read_profile(args.profile)
    if action == "check":
        return check(profile)
    if action == "stage":
        return invoke(profile, action, candidate=pin(args.pin))
    if action in ("activate", "rollback"):
        current = {k:profile[k] for k in ("checkout", "server", "pin", "client_pin", "client_dir") if k in profile}
        if action == "rollback":
            if not profile.get("previous"):
                raise ValueError("No previous candidate recorded")
            candidate = profile["previous"]
        else:
            info = check(current)
            if pin(args.pin) not in info["installed"]:
                raise ValueError("Stage this commit first")
            candidate = dict(current, server=current["server"], checkout=info["candidate_root"]+"/"+args.pin, pin=args.pin)
        check(current, "activate")
        result = check(candidate, "activate")
        save(file, dict(candidate, previous=current, **preferences(profile)))
        return result
    if action == "projects":
        return invoke(profile, action)
    if action in ("new", "example", "open"):
        info = check(profile)
        print(json.dumps(info), flush=True)
    result = invoke(profile, action, project=name(args.project) if args.project else "", copy=args.copy)
    if action in ("new", "example", "open") and not args.no_open:
        launch(profile, result)
    return result


def install_shortcut():
    if sys.platform != "linux":
        raise ValueError("Use Install-StudioDevelopment.ps1 on Windows")
    import tkinter
    if not tkinter.TkVersion:
        raise RuntimeError("Install Python Tk first")
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"applications"
    root.mkdir(parents=True, exist_ok=True)
    target = root/"alpha-numerical-studio-development.desktop"
    script = Path(__file__).resolve()
    if any(c in str(script)+sys.executable for c in '\n\r"\\$`%'):
        raise ValueError("Choose a simple checkout path for this desktop launcher.")
    with target.open("x", encoding="utf-8") as desktop:
        desktop.write(f"""[Desktop Entry]
Type=Application
Name=Alpha-Numerical Studio Manager
Comment=Manage Alpha-Numerical Studio projects and connections
Exec="{sys.executable}" "{script}"
Icon={ROOT}/studio/identity/studio.png
Terminal=false
Categories=Science;Engineering;
""")
    target.chmod(0o700)
    print(f"Installed {target}")


def manager():
    if __package__:
        from .dev_manager import Manager
    else:
        from dev_manager import Manager
    Manager(sys.modules[__name__]).run()


ACTIONS = ("profile", "check", "projects", "open", "new", "example", "copy", "stage", "activate", "rollback")
if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["--install-shortcut"]:
        try:
            install_shortcut()
        except Exception as exc:
            sys.exit(str(exc))
    elif len(sys.argv) == 1:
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
