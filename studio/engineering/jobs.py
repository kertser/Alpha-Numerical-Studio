"""Local serial Elmer dispatch. A process-owned lock fences each durable attempt."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from importlib.metadata import version
from pathlib import Path

from studio.core.solver_manager import SolverManager
from studio.core.solver_storage import FileLock, SolverError
from studio.core.update_activity import simulation_lease

from . import domain, evidence
from .contracts import Error, decode, digest, encode, parse, require, uid
from .storage import ACTIVE, event, location, transaction


def binding():
    try:
        manager = SolverManager()
        selected = manager.configuration()["active"].get("elmer")
        inst = manager.resolve("elmer", profile=selected)
        require(inst, "unavailable")
        inst = inst.snapshot()
        return inst, dict(solver="elmer", profile=selected or "auto", binary=digest(Path(inst.solver).read_bytes()),
                          distribution=inst.distribution_digest, processes=1, openmp_threads=2)
    except (OSError, SolverError) as exc:
        raise Error("unavailable") from exc


def implementation():
    # Source and installed wheels use the same relative paths. No machine-local names.
    package = Path(__file__).resolve().parents[1]
    sources = {str(p.relative_to(package)): digest(p.read_bytes())
               for name in ("core", "engineering") for p in sorted((package/name).rglob("*.py"))}
    return dict(source=digest(sources), python=sys.version.split()[0],
                packages={k: version(k) for k in ("gmsh", "numpy", "vtk", "pyvista")})


STALE_SECONDS = 15
STOP_GRACE_SECONDS = 20
PURGEABLE_STATES = frozenset(("completed", "cancelled", "failed", "launch-failed", "interrupted", "terminated"))
RETRYABLE_STATES = PURGEABLE_STATES - {"completed"}


def prepare_supervision(db):
    db.execute("CREATE TABLE IF NOT EXISTS job_supervision (run TEXT PRIMARY KEY, "
               "identity TEXT, stop_at REAL, force_at REAL, problem TEXT, outcome TEXT)")


def supervision(db, run):
    return db.execute("SELECT * FROM job_supervision WHERE run=?", (run,)).fetchone()


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def machine_id():
    try:
        return digest(Path("/etc/machine-id").read_bytes())
    except OSError:
        return None


def process_identity(pid):
    stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return dict(pid=pid, session=int(stat[3]), start=int(stat[19]), boot=boot_id(), machine=machine_id())


def supervisor_alive(record):
    if not record or not record["identity"]:
        return False
    try:
        entry = decode(record["identity"])
        current = process_identity(entry["pid"])
        return entry == current and entry["session"] == entry["pid"]
    except (OSError, ValueError, KeyError, IndexError):
        return False


def view_supervision(db, row):
    record = supervision(db, row["run"])
    stop_at = record["stop_at"] if record else None
    force_at = record["force_at"] if record else None
    problem = record["problem"] if record else None
    state = row["status"]
    available = state in ACTIVE and supervisor_alive(record)
    if state in ACTIVE:
        if force_at is not None:
            if not available:
                problem = "The attempt supervisor is unavailable. Reconnect to inspect the workstation."
            state = "termination-failed" if problem else "terminating"
        elif stop_at is not None and time.time() - stop_at >= STOP_GRACE_SECONDS:
            state = "stop-timed-out"
        elif state == "queued" and available:
            state = "starting"
        elif state == "unknown" and available:
            state = "heartbeat-stale"
            problem = "The supervisor is present. The worker has not reported recent progress."
    return dict(state=state, stop_at=stop_at, force_at=force_at, owned=available,
                can_force=available and force_at is None and row["status"] != "queued",
                can_retry=state in RETRYABLE_STATES,
                problem=problem, grace_s=STOP_GRACE_SECONDS)


def finish_worker(db, run, value, **data):
    record = supervision(db, run)
    if not record or not record["identity"]:
        status(db, run, value, **data)
    else:
        db.execute("UPDATE job_supervision SET outcome=? WHERE run=?",
                   (encode(dict(state=value, data=data)), run))


def stop_requested(db, run):
    return db.execute("SELECT 1 FROM cancellations WHERE run=?", (run,)).fetchone() is not None


def transition(db, run, value):
    # Neither a client stop nor a recovery observation is a worker heartbeat.
    db.execute("UPDATE jobs SET status=? WHERE run=?", (value, run))
    event(db, value, run=run)


def status(db, run, status, **data):
    db.execute("UPDATE jobs SET status=?,heartbeat=? WHERE run=?", (status, time.time(), run))
    event(db, status, run=run, **data)


def get(db, run):
    row = db.execute("SELECT * FROM jobs WHERE run=?", (run,)).fetchone()
    require(row is not None, "missing-run")
    return row


def valid(row):
    try:
        result = decode(row["result"])
        blob_hash = digest(row["artifact"])
        intent = decode(row["intent"])
        source = result.get("source", result)
        return (row["artifact"] is not None
                and intent["attempt"] == row["attempt"] and intent["run"] == row["run"]
                and row["rev"] == intent["revision"] and intent["op"] == row["op"]
                and digest([row["intent"], result, blob_hash]) == row["seal"]
                and blob_hash == source.get("artifact"))
    except (Error, ValueError, TypeError, AttributeError, KeyError):
        return False


def reconcile(root, db, verify=False):
    prepare_supervision(db)
    rows = db.execute("SELECT run,attempt,status,heartbeat,intent FROM jobs").fetchall()
    for row in rows:
        run = row["run"]
        if row["status"] in ACTIVE:
            # A missing or replaced lock is not proof the old computation is dead.
            try:
                attempt = row["attempt"]
                require(re.fullmatch("[a-f0-9]{32}", attempt), "corrupt-attempt")
                live = root / attempt / "live"
                stamp = decode(row["intent"])["lease"]
                require(not live.parent.is_symlink() and not live.is_symlink()
                        and location(live) == stamp, "lease-lost")
                with FileLock(live, wait=0):
                    require(location(live) == stamp, "lease-lost")
                    guardian = supervision(db, run)
                    if guardian and guardian["identity"]:
                        # A supervisor that disappeared without verifying its tree
                        # cannot certify that all its descendants have drained.
                        previous = decode(guardian["identity"])
                        host = machine_id()
                        same_host_rebooted = host and host == previous.get("machine") and boot_id() != previous["boot"]
                        if not same_host_rebooted:
                            if row["status"] != "unknown":
                                transition(db, run, "unknown")
                            continue
                    status(db, run, "interrupted")
            except SolverError:
                if row["status"] != "unknown" and time.time()-row["heartbeat"] > STALE_SECONDS:
                    transition(db, run, "unknown")
            except (Error, OSError, KeyError, TypeError):
                if row["status"] != "unknown":
                    transition(db, run, "unknown")
        elif verify and row["status"] == "completed" and not valid(get(db, run)):
            status(db, run, "quarantined")


def retry(root, db, command, state, stack):
    row = get(db, command.run)
    require(row["attempt"] == command.attempt, "attempt-mismatch")
    require(row["status"] in RETRYABLE_STATES, "job-not-retryable")
    require(row["rev"] == command.base, "retry-historical-job")
    old = decode(row["intent"])
    require(old.get("project") == command.project and old.get("run") == command.run
            and old.get("attempt") == command.attempt and old.get("input_hash") == digest(state),
            "inspect-recovery")
    lease_path = root / command.attempt / "live"
    require(not lease_path.parent.is_symlink() and not lease_path.is_symlink()
            and lease_path.is_file() and location(lease_path) == old.get("lease"), "lease-lost")
    try:
        stack.enter_context(FileLock(lease_path, wait=.5))
    except SolverError as exc:
        raise Error("attempt-lock-held", run=command.run) from exc
    require(location(lease_path) == old["lease"], "lease-lost")
    options = {}
    if not state.get("science"):
        op, options = row["op"], dict(study=old.get("study"))
        require(op in ("mesh", "solve"), "job-not-retryable")
    elif row["op"] == "mesh":
        op, options = "generate-mesh", dict(component=old.get("component"))
    elif row["op"] == "dose":
        op = "particle-dose"
        options = {kind: old.get("dose", {}).get(kind, {}).get("run") for kind in ("flow", "optical")}
        if "power_schedule" in old:
            options["power_schedule"] = old["power_schedule"]
    else:
        require(row["op"] == "solve", "job-not-retryable")
        options["study"] = old.get("study")
        if old.get("foam"):
            op = "solve-foam"
        elif "optical" in old:
            op = "trace-rays"
        elif "sweep" in old:
            op = "solve-sweep-case"
            options["case"] = old["sweep"].get("index")
        else:
            op = "compute"
            options["mesh"] = old.get("mesh_run")
    replacement = parse(dict(version=1, project=command.project, base=command.base, key=command.key,
                             op=op, **options))
    return reserve(root, db, replacement, state, stack, retry_of=old)


def reserve(root, db, command, state, stack, *, retry_of=None):
    require(sys.platform == "linux", "unsupported-platform")
    model = domain.model_at(state)
    require(not any(r[0] in ACTIVE for r in db.execute("SELECT status FROM jobs")), "busy")
    if state.get("science"):
        from .native import reservation
        spec = reservation(db, command, model, state)
        if spec["op"] == "solve" and command.op != "particle-dose":
            from .science import output_schedule, solve_model, solve_scope
            projected = solve_model(model)
            if scope := solve_scope(model, projected, state["ids"]):
                spec["solve_scope"] = scope
            if "output_schedule" not in spec and (schedule := output_schedule(projected)):
                spec["output_schedule"] = schedule
    else:
        require(command.study == state["ids"][model.studies()[0].tag], "missing-study")
        facts = domain.inputs(model)
        geo, _ = domain.geometry_at(facts["wbb"]["si"])
        domain.remap(model, geo)
        spec = dict(study=command.study, op=command.op, profile=binding()[1], protocol=evidence.PROTOCOL,
                    inputs=facts, topology=domain.topology(geo), policy="rebuild on pinned revision")
    if retry_of:
        require(all(key in retry_of and retry_of[key] == value for key, value in spec.items()),
                "retry-settings-changed")
        spec["retry_of"] = retry_of["run"]
    run, attempt = uid(), uid()
    folder = root / attempt
    folder.mkdir(mode=0o700)
    lock = stack.enter_context(FileLock(folder / "live", wait=0))
    lease = stack.enter_context(simulation_lease(share=True))
    intent = dict(project=command.project, revision=command.base, run=run, attempt=attempt,
                  input_hash=digest(state), lease=location(folder/"live"), implementation=implementation(),
                  requested=time.time(), **spec)
    db.execute("INSERT INTO jobs(run,attempt,rev,op,status,intent,heartbeat) VALUES (?,?,?,?,?,?,?)",
               (run, attempt, command.base, intent["op"], "queued", encode(intent), time.time()))
    event(db, "queued", "owner", run=run, attempt=attempt, revision=command.base,
          **({"retry_of": spec["retry_of"]} if retry_of else {}))
    return dict(run=run, attempt=attempt, revision=command.base), (lock.file.fileno(), lease)


def dispatch(root, receipt, fds):
    # The receipt and reservation committed before spawn. Never resubmit on lost acknowledgement.
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "studio.engineering.job_supervisor", str(root), receipt["run"], *map(str, fds)],
            start_new_session=True, pass_fds=fds, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env={**os.environ, "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1"})
    except OSError:
        with transaction(root) as db:
            row = get(db, receipt["run"])
            require(row["attempt"] == receipt["attempt"] and row["status"] in ACTIVE, "fenced")
            status(db, receipt["run"], "launch-failed")
        return
    # A frontend can leave while the independent supervisor holds both leases.
    threading.Thread(target=process.wait, daemon=True).start()


def stop(db, run):
    row = get(db, run)
    if row["status"] in ACTIVE:
        db.execute("INSERT INTO job_supervision(run,stop_at) VALUES(?,?) "
                   "ON CONFLICT(run) DO UPDATE SET stop_at=COALESCE(stop_at,excluded.stop_at)", (run, time.time()))
        if db.execute("INSERT OR IGNORE INTO cancellations VALUES(?)", (run,)).rowcount:
            if row["status"] != "unknown":
                transition(db, run, "stopping")
            else:
                event(db, "stop-requested", "owner", run=run)
    return dict(run=run, status=get(db, run)["status"])


def force(db, run, attempt):
    row = get(db, run)
    require(row["attempt"] == attempt, "attempt-mismatch")
    if row["status"] not in ACTIVE:
        return dict(run=run, status=row["status"])
    record = supervision(db, run)
    if record and record["force_at"] is not None:
        return dict(run=run, status=view_supervision(db, row)["state"])
    require(row["status"] != "queued" and supervisor_alive(record), "job-ownership-unverified")
    stop(db, run)
    db.execute("UPDATE job_supervision SET force_at=? WHERE run=?", (time.time(), run))
    event(db, "force-requested", "owner", run=run, attempt=attempt)
    return dict(run=run, status="terminating")


def display_result(row):
    """Read-only projections of an already validated job. Never rewrite its seal."""
    result = decode(row["result"])
    if row["op"] == "solve" and not result.get("series") and result.get("statistics"):
        from .fields import conduction_catalogue, electrical_catalogue, flow_catalogue
        catalogue, balance = flow_catalogue(result, row["artifact"], row["seal"])
        if balance:
            result["elmer_balance"] = balance
        electrical = electrical_catalogue(result, row["artifact"], row["seal"])
        if electrical:
            result["electrical_balance"] = electrical
        conduction = conduction_catalogue(result, row["artifact"], row["seal"])
        if conduction:
            result["conductive_heat_balance"] = conduction
        for field, statistics in catalogue:
            if field["name"] not in result["statistics"]:
                result["fields"].append(field)
                result["statistics"][field["name"]] = statistics
    # P2 stores the verification status in series. Only native frame
    # lists contain datasets and may receive field display metadata.
    frames = result.get("series")
    frames = frames if isinstance(frames, list) else []
    primary = result.get("source", {}).get("quantity", {}).get("field") if frames else None
    if (row["op"] == "solve" and (primary in ("az_amplitude", "pressure_amplitude", "displacement_amplitude", "displacement_norm")
            or primary == "concentration" and {"velocity", "concentration"} <= {f["name"] for f in frames[0].get("fields", ())}
            or primary == "T" and any(f["name"] == "temperature" for f in frames[0].get("fields", ())))):
        from .fields import series_catalogue
        extras = series_catalogue(result, row["artifact"], row["seal"])
        for entry, records in zip(result["series"], extras):
            for field, statistics, projections in records:
                if field["name"] not in entry["statistics"]:
                    entry["fields"].append(field)
                    entry["statistics"][field["name"]] = statistics
                entry.setdefault("projections", {})[field["name"]] = projections
    if row["op"] == "solve":
        from .fields import quantity_names, section_flow_catalogue
        if frames:
            for index, report in section_flow_catalogue(result, row["artifact"], row["seal"]).items():
                frames[int(index)]["elmer_balance"] = report
        # A native scalar already seals the exact column used by playback.
        for entry in frames:
            for field in entry.get("fields", ()):
                if (field.get("layout") != "native" or field.get("association") != "point" or field.get("components")
                        or field.get("study") not in ("study.time", "study.freq")):
                    continue
                name = field["name"]
                extrema = entry.get("statistics", {}).get(name, {}).get(name)
                if extrema:
                    entry.setdefault("projections", {}).setdefault(name, {})[name] = {
                        "derived": False, "hash": field["hash"],
                        "minimum": extrema["minimum"], "maximum": extrema["maximum"],
                    }
        for dataset in [result, *frames]:
            options = {f["name"]: quantity_names(f) for f in dataset.get("fields", ())
                       if f.get("association") == "point" and f.get("components")}
            if options:
                dataset["quantity_names"] = options
    return result


def read(db, run, head, op):
    row = get(db, run)
    public = dict(run=run, stop_requested=stop_requested(db, run), attempt=row["attempt"], status=row["status"], revision=row["rev"],
                  historical=row["rev"] != head, intent=decode(row["intent"]),
                  progress=decode(row["progress"] or "null"), heartbeat=row["heartbeat"])
    public["supervision"] = view_supervision(db, row)
    if row["status"] == "completed":
        require(valid(row), "integrity")
        public["result"] = display_result(row) if op == "run" else decode(row["result"])
        if op == "run" and public["result"].get("support_reactions"):
            from .traction import archived_support_reactions

            reaction = archived_support_reactions(db, row, public["result"], public["intent"])
            if reaction:
                public["result"]["support_reactions"] = reaction
    elif row["status"] == "failed":
        public["failure"] = decode(row["result"])
        if public["failure"].pop("repair", None):
            public["repairable"] = True
    if op == "run":
        return public
    require(row["op"] == "solve" and row["status"] == "completed", "unavailable")
    return public["result"]
