"""One isolated native attempt. No shell, client-specified files or dynamic backend."""
from __future__ import annotations

import math
import os
import signal
import sqlite3
import sys
import threading
import time
from pathlib import Path

import psutil

from studio.core import meshing
from studio.core.optics import NoCompleteBatch
from studio.core.study_runner import (
    StudyCancelled,
    StudyNotConverged,
    StudyRunError,
    StudyRunner,
)

from . import domain, evidence, jobs
from .contracts import Error, decode, digest, encode, require
from .storage import load, location, transaction


def owned(db, root, intent):
    row = jobs.get(db, intent["run"])
    live = root / intent["attempt"] / "live"
    require(row["attempt"] == intent["attempt"] and row["status"] in jobs.ACTIVE
            and row["intent"] == encode(intent) and not live.is_symlink()
            and not live.parent.is_symlink() and location(live) == intent["lease"], "fenced")
    return row


def poll(root, intent, progress, runner, write):
    # WAL reads can see a committed stop even behind another writer.
    run = intent["run"]
    with transaction(root, False, timeout=.2) as db:
        row = owned(db, root, intent)
        stopping = jobs.stop_requested(db, run)
        guard = jobs.supervision(db, run) if stopping else None
    if stopping and runner is not None:
        if guard and guard["identity"] and isinstance(runner, StudyRunner):
            runner.request_stop()
        else:
            runner.stop()
    if not write and row["status"] != "unknown":
        return False
    schedule = intent.get("output_schedule", {})
    plan, boundaries = schedule.get("monitor"), schedule.get("heat_monitors")
    if (plan or boundaries) and isinstance(runner, StudyRunner) and progress.get("phase") == "solving" and not stopping:
        from . import domain_monitor
        solution = Path(runner.comp_dir(runner.model.component))/"sol_0_0"
        if plan and (values := domain_monitor.read(solution, plan, partial=True)):
            progress["domain_history"] = values
        if boundaries:
            progress["heat_history"] = {item["tag"]: domain_monitor.read_heat(solution, item, partial=True)
                                       for item in boundaries}
    with transaction(root, timeout=.2) as db:
        row = owned(db, root, intent)
        if row["status"] == "unknown":
            jobs.transition(db, run, "stopping" if jobs.stop_requested(db, run) else "running")
        db.execute("UPDATE jobs SET heartbeat=?,progress=? WHERE run=?",
                   (time.time(), encode(progress.copy()), run))
    return True


def publish(root, intent, result, blob):
    run = intent["run"]
    require(len(blob) <= 64 * 1024**2, "artifact-limit")
    with transaction(root) as db:
        row = owned(db, root, intent)
        _, state = load(db, row["rev"])
        require(intent["input_hash"] == digest(state), "fenced")
        stopping = jobs.stop_requested(db, run)
        if stopping and (row["op"] in ("mesh", "dose") or "optical" in intent or "foam" in intent):
            raise StudyCancelled()
        db.execute("UPDATE jobs SET result=?,seal=?,artifact=? WHERE run=?",
                   (encode(result), digest([row["intent"], result, digest(blob)]), blob, run))
        jobs.finish_worker(db, run, "completed", stop_race=stopping)


def perform(root, run, fds):
    phase = "building"
    progress = {"phase": phase, "worker": os.getpid(), "started": psutil.Process().create_time()}
    with transaction(root) as db:
        row = jobs.get(db, run)
        intent = decode(row["intent"])
        attempt = intent["attempt"]
        folder = root / attempt
        require(location(folder / "live") == intent["lease"] and os.path.samestat(os.fstat(fds[0]), (folder / "live").stat())
                and row["attempt"] == attempt and intent["run"] == run, "fenced")
        owned(db, root, intent)
        require(row["progress"] is None, "already-claimed")
        if jobs.stop_requested(db, run):
            jobs.finish_worker(db, run, "cancelled")
            return
        require(row["status"] == "queued", "fenced")
        _, state = load(db, row["rev"])
        db.execute("UPDATE jobs SET progress=? WHERE run=?", (encode(progress), run))
        jobs.status(db, run, "running", pid=progress["worker"], started=progress["started"])
    done = threading.Event()
    runner = None

    lost = threading.Event()
    cancel = threading.Event()

    def supervise():
        last = time.monotonic()
        last_phase = None
        try:
            while not done.wait(.25):
                current = progress["phase"]
                try:
                    if poll(root, intent, progress, runner, current != last_phase or time.monotonic()-last >= 2):
                        last, last_phase = time.monotonic(), current
                except sqlite3.OperationalError as exc:
                    # SQLite primary BUSY/LOCKED codes, with Python 3.10 fallback.
                    code = getattr(exc, "sqlite_errorcode", 0) & 255
                    if code not in (5, 6) and str(exc) not in ("database is locked", "database table is locked"):
                        raise
                    if time.monotonic()-last >= jobs.STALE_SECONDS:
                        raise
        except BaseException:
            # Includes SystemExit. Never publish a scientific result from a blind attempt.
            lost.set()
            cancel.set()
        finally:
            if not done.is_set():
                lost.set()
                # Repeat across the StudyRunner Popen/assignment window. Only the
                # local runner owns the child handle. Recovery never signals a PID.
                while not done.is_set():
                    if runner is not None:
                        try:
                            runner.stop()
                        except Exception:
                            # A failed stop is not confirmation. Retry on the same handle.
                            pass
                    done.wait(.25)

    monitor = threading.Thread(target=supervise, daemon=True)
    monitor.start()

    def finish():
        done.set()
        monitor.join()
        if lost.is_set():
            # Leave the active reservation for lock-based reconciliation.
            with transaction(root) as db:
                if owned(db, root, intent)["status"] != "unknown":
                    jobs.transition(db, run, "unknown")
            return False
        return True

    try:
        require(digest(state) == intent["input_hash"], "input-mismatch")
        require(intent["implementation"] == jobs.implementation(), "runtime-changed")
        if intent["op"] == "dose":
            from types import SimpleNamespace
            from . import dose
            progress["phase"] = phase = "evaluating"
            runner = SimpleNamespace(stop=cancel.set, _proc=None)

            def exposing(count, total):
                progress.update(fraction=count/total, message=f"Integrating exposure along trajectory {count} of {total}")

            result, blob = dose.run(root, intent, folder, cancel, exposing)
            require(intent["implementation"] == jobs.implementation(), "runtime-changed")
            if finish():
                publish(root, intent, result, blob)
            return
        model = domain.model_at(state)
        prepared = state.get("science")
        tracing = prepared and "optical" in intent
        foam_run = prepared and intent.get("foam")
        foam_install = None
        if foam_run:
            from . import foam, science
            study = model.studies()[0]
            foam_install, profile = foam.binding(foam.study_version(study), foam.study_processes(study),
                                                 tetrahedral=foam.uses_tetrahedral_mesh(model, study),
                                                 tank=bool(foam.free_surface(study)))
            require(profile == intent["profile"], "profile-changed")
            require(science.foam_study(model) and not science.issues(state, model)
                    and intent["inputs"] == science.evaluate(model)
                    and intent["topology"] == science.current(state, model)["inventory"], "input-mismatch")
            inst, mesh = None, None
        elif tracing:
            from . import optical, science
            require(intent["profile"] == optical.profile(), "profile-changed")
            require(not science.issues(state, model) and intent["inputs"] == science.evaluate(model)
                    and intent["topology"] == science.current(state, model)["inventory"], "input-mismatch")
            inst, mesh = None, None
        elif not prepared or intent["op"] == "solve":
            inst, profile = jobs.binding()
            require(intent["profile"] == profile, "profile-changed")
        execution = intent
        sweep = intent.get("sweep")
        if sweep:
            from . import native, sweeps
            model, facts, values = sweeps.prepare(state, intent)
            execution = dict(intent, **facts)
            mesh = native.build(root, model, state, execution, remesh=True)
            mesh_result, _ = evidence.mesh_record(mesh, folder)
            execution["mesh_artifact"] = mesh_result["artifact"]
        elif prepared and not tracing and not foam_run:
            from . import native
            mesh = native.build(root, model, state, intent, fds=fds)
        elif not prepared:
            require(intent["protocol"] == evidence.PROTOCOL and domain.inputs(model) == intent["inputs"],
                    "input-mismatch")
            mesh = meshing.build_mesh(model, inst=inst)
            require(domain.topology(mesh.geometry) == intent["topology"], "stale-topology")
            domain.remap(model, mesh.geometry)
        if lost.is_set():
            raise Error("monitor-lost")
        require(digest(model.to_dict()) == digest(state["model"]), "input-mismatch")
        if intent["op"] == "mesh" and not foam_run:
            result, blob = native.record(mesh, folder, intent) if prepared else evidence.mesh_record(mesh, folder)
        else:
            progress["phase"] = phase = "building" if intent.get("foam_mesh_only") else "solving"
            def observe(kind, payload):
                # Copy on append. The supervisor snapshots progress on its existing heartbeat.
                if not prepared:
                    if kind == "conv":
                        progress.update(iteration=int(payload[-1]), equation=str(payload[1])[:80])
                    return
                if (tracing or foam_run) and kind == "progress":
                    progress.update(fraction=float(payload[0]), message=str(payload[1])[:160])
                if kind == "load-step":
                    current, count = payload
                    progress.update(fraction=(current-1)/count, message=f"Solving load increment {current} of {count}")
                if kind in ("log", "message", "warning", "error_line"):
                    line = str(payload).strip()[:240]
                    if line:
                        key = "log" if kind in ("log", "message") else "warnings"
                        progress[key] = progress.get(key, [])[-39:] + [line]
                if kind == "conv":
                    _, equation, category, value, iteration = payload
                    if math.isfinite(value):
                        progress["changes"] = progress.get("changes", [])[-159:] + [
                            [str(equation)[:80], category, int(iteration), float(value)]]
                    progress["iteration"] = int(payload[-1])
                    progress["equation"] = str(payload[1])[:80]

            if tracing:
                optical.bind(model, intent["inputs"], folder, state["ids"])
                if science.has_import(model):
                    from studio.core.ray_optics import optical_mesh_model
                    from .cad import tetrahedral_mesh
                    progress.update(fraction=.01, message="Meshing optical geometry")
                    mesh = tetrahedral_mesh(root, state, optical_mesh_model(model, model.studies()[0]), fds)
            elif foam_run:
                science.bind_constants(model, intent["inputs"])
                cells, mesh = foam.prepare(root, model, state, fds)
                if mesh is not None:
                    model.studies()[0].meta["foam_tetrahedral"] = True
                if intent.get("foam_mesh_only"):
                    model.studies()[0].meta["foam_mesh_only"] = True
            elif prepared:
                from .science import bind_constants, solve_model, solve_scope
                projected = solve_model(model)
                require(solve_scope(model, projected, state["ids"]) == intent.get("solve_scope"), "input-mismatch")
                model = projected
                bind_constants(model, execution["inputs"])
                native.validate_radiation(model, mesh, execution["inputs"])
            restart = None
            if reference := intent.get("initial_temperature"):
                from . import temperature_restart
                restart, transfer = temperature_restart.prepare(root, reference, mesh, folder/"_initial-temperature.result",
                                                                 intent.get("temperature_geometry"))
                if transfer:
                    execution = dict(execution, temperature_transfer=transfer)
            runner = StudyRunner(model, model.studies()[0], str(folder), inst, mesh_cache=mesh,
                                 initial_restart=restart,
                                 on_event=observe, lease_fds=fds, foam=foam_install)
            with transaction(root, False) as db:
                owned(db, root, intent)
                if lost.is_set() or jobs.stop_requested(db, run):
                    raise StudyCancelled()
            try:
                paths = runner.run()
                require(len(paths) == 1, "missing-output")
                solution = paths[0]
            except StudyNotConverged as exc:
                solution = exc.folder
            except (NoCompleteBatch, RuntimeError) as exc:
                if tracing and runner._stop.is_set():
                    raise StudyCancelled() from exc
                raise
            progress["phase"] = phase = "evaluating"
            if tracing:
                if runner._stop.is_set():
                    raise StudyCancelled()
                result, blob = optical.measure(model, intent, folder, solution, runner._stop, state["ids"])
            elif foam_run:
                if intent.get("foam_mesh_only"):
                    result, blob = foam.measure_mesh(intent, solution, mesh)
                else:
                    result, blob = foam.measure(model, intent, folder, solution, cells, mesh,
                                                cancel=lambda: lost.is_set() or runner._stop.is_set())
            elif prepared:
                result, blob = native.measure(solution, model, mesh, execution, folder,
                                              cancel=lambda: lost.is_set() or runner._stop.is_set())
                if sweep:
                    scope = state["science"]
                    result["sweep"] = dict(sweep, si=values, geometry={
                        key: scope[key] for key in ("inventory", "entities", "source")
                    })
            else:
                result, blob = evidence.measure(solution, model, mesh, intent, folder)
        if prepared:
            require(intent["implementation"] == jobs.implementation(), "runtime-changed")
        if finish():
            if prepared:
                result["monitor"] = dict(phase=phase, seconds=max(0., time.time()-progress["started"]),
                                         **{k:progress[k] for k in ("log", "warnings", "changes") if k in progress})
            publish(root, intent, result, blob)
    except Exception as exc:
        # Even an exception while consuming solver output must not release
        # the reservation while the child can still be executing.
        if runner is not None and runner._proc is not None:
            runner.stop()
            runner._proc.wait()
        if not finish():
            return
        if isinstance(exc, StudyCancelled):
            with transaction(root) as db:
                owned(db, root, intent)
                require(jobs.stop_requested(db, run), "unexpected-cancellation")
                jobs.finish_worker(db, run, "cancelled")
            return
        if isinstance(exc, Error) and exc.code == "cad-mesh-interrupted":
            with transaction(root) as db:
                owned(db, root, intent)
                if jobs.stop_requested(db, run):
                    jobs.finish_worker(db, run, "cancelled")
                    return
        reason = exc.code if isinstance(exc, Error) else type(exc).__name__
        failure = dict(phase=phase, code=reason)
        review_packet = None
        if isinstance(exc, Error) and reason == "sweep-assignment-review":
            failure["diagnostics"] = exc.details["diagnostics"]
            if review := exc.details.get("repair"):
                failure["repair"] = review
                review_packet = exc.details["packet"]
        if isinstance(exc, Error) and reason in ("conductivity-outside-table", "heat-capacity-outside-table",
                                                 "electrical-conductivity-outside-table", "dynamic-viscosity-outside-table"):
            low, high = exc.details["valid_interval_K"]
            actual_low, actual_high = exc.details["interval_K"]
            failure["diagnostics"] = [f'{exc.details["material"]} covers {low:g}–{high:g} K. '
                                      f'The saved temperature field spans {actual_low:g}–{actual_high:g} K.']
        if isinstance(exc, Error) and reason == "openfoam-not-converged":
            failure.update(exc.details)
        if isinstance(exc, Error) and reason == "initial-temperature-coverage":
            failure["diagnostics"] = [
                f'{exc.details["uncovered"]} of {exc.details["nodes"]} target nodes are outside the valid archived field. '
                "Reuse the original mesh, or choose Initial Values in Study."
            ]
        if isinstance(exc, StudyRunError) and exc.folder:
            metadata = Path(exc.folder)/"meta.json"
            failure["diagnostics"] = exc.diagnostics
            if metadata.is_file():
                meta = decode(metadata.read_bytes())
                failure.update(returncode=meta.get("returncode"), convergence=meta.get("status"))
            if sys.platform.startswith("linux") and failure.get("returncode") == -signal.SIGXFSZ:
                failure["code"] = "solver-file-limit"
        with transaction(root) as db:
            row = owned(db, root, intent)
            seal = digest([row["intent"], failure, digest(review_packet)]) if review_packet else None
            db.execute("UPDATE jobs SET result=?,seal=?,artifact=? WHERE run=?", (encode(failure), seal, review_packet, run))
            jobs.finish_worker(db, run, "failed", **{k:v for k,v in failure.items() if k != "repair"})
    finally:
        done.set()
        monitor.join()


if __name__ == "__main__":
    # Only the supervised child and its serial solver inherit these Linux limits.
    import resource

    for limit, bound in ((resource.RLIMIT_CPU, 1800), (resource.RLIMIT_FSIZE, 128 * 1024**2),
                         (resource.RLIMIT_AS, 8 * 1024**3)):
        soft, hard = resource.getrlimit(limit)
        cap = min(x for x in (soft, hard, bound) if x != resource.RLIM_INFINITY)
        resource.setrlimit(limit, (cap, cap))
    root = Path(sys.argv[1])
    perform(root, sys.argv[2], tuple(map(int, sys.argv[3:])))
