"""Bounded case plans and assignment checks for supervised Elmer studies."""
from itertools import product
from math import prod
from contextlib import ExitStack

from . import domain, modeling
from .contracts import Error, SolveSweepCase, decode, encode, require, uid
from .storage import ACTIVE, load, transaction


def supported(model):
    from . import science

    studies = model.studies()
    return bool(studies and model.components() and not science.foam_study(model) and not science.has_import(model)
                and studies[0].child("study.stationary"))


def cases(config):
    axes = config["axes"]
    if not axes:
        return []
    names = [axis["name"] for axis in axes]
    columns = [axis["values"] for axis in axes]
    require(len(set(names)) == len(names), "duplicate-sweep-parameter")
    if config["mode"] == "paired":
        require(len(set(map(len, columns))) == 1, "unpaired-sweep")
        return [dict(zip(names, row)) for row in zip(*columns)]
    require(prod(map(len, columns)) <= 32, "sweep-limit")
    return [dict(zip(names, row)) for row in product(*columns)]


def override(model, case):
    _, old_dims = modeling.parameters(model)
    require(set(case) <= old_dims.keys(), "unknown-sweep-parameter")
    for node in model.global_defs.children:
        if node.kind == "params" and node.enabled:
            node.props["table"] = [
                dict(row, expr=case[row["name"]]) if row.get("name") in case else row
                for row in node.props.get("table", [])
            ]
    values, new_dims = modeling.parameters(model)
    require(all(new_dims[name][0] == old_dims[name][0] for name in case), "sweep-parameter-units")
    return {key: values[key] for key in case}


def configure(state, model, change):
    require(supported(model), "stationary-elmer-required")
    study = model.studies()[0]
    require(state["ids"][study.tag] == change.study, "missing-study")
    config = change.model_dump(include={"mode", "axes"})
    for trial in cases(config):
        override(domain.model_at({"model": model.to_dict()}), trial)
    if config["axes"]:
        study.meta["sweep"] = config
    else:
        study.meta.pop("sweep", None)
    return study


def prepare(state, intent):
    from . import cad_worker, native, science

    model = domain.model_at(state)
    expressions = intent["sweep"]["parameters"]
    values = override(model, expressions)
    geom = science.supported(model)
    modeling.validate(model, None)  # CAD imports are excluded by supported().
    state["model"] = model.to_dict()
    scene, _ = cad_worker.evaluate(
        state, dict(project=intent["project"], base=intent["revision"], target=state["ids"][geom.tag]),
    )
    science.prepare(state, model, scene)
    problems = science.issues(state, model)
    require(not problems, "sweep-assignment-review", diagnostics=problems)
    state["model"] = model.to_dict()
    return model, native.inputs(model, state), values


def plan(state, study_id):
    model = domain.model_at(state)
    require(supported(model), "stationary-elmer-required")
    study = model.studies()[0]
    require(study_id == state["ids"][study.tag], "missing-study")
    return cases(study.meta.get("sweep", dict(axes=[])))


def queue_state(db):
    row = db.execute(
        "SELECT q.study,q.revision,q.status,q.run,q.reason,j.status AS attempt_status "
        "FROM sweep_queue q LEFT JOIN jobs j ON j.run=q.run"
    ).fetchone()
    return dict(row) if row else None


def reserve_next(root, db, stack, queue, state, trials):
    from . import jobs

    # Include previous individual attempts from this exact plan. Failed cases
    # remain available for targeted retry and do not prevent later cases.
    attempted = {row[0] for row in db.execute(
        "SELECT json_extract(intent,'$.sweep.index') FROM jobs WHERE rev=? AND op='solve'",
        (queue["revision"],),
    )}
    index = next((i for i in range(len(trials)) if i not in attempted), None)
    if index is None:
        db.execute("UPDATE sweep_queue SET status='completed', reason=NULL")
        return None
    project = db.execute("SELECT id FROM project").fetchone()[0]
    command = SolveSweepCase(version=1, project=project, base=queue["revision"], key=uid(),
                             op="solve-sweep-case", study=queue["study"], case=index)
    receipt, fds = jobs.reserve(root, db, command, state, stack)
    expected = decode(db.execute("SELECT profile FROM sweep_queue").fetchone()[0])
    actual = decode(jobs.get(db, receipt["run"])["intent"])["profile"]
    require(expected == actual, "profile-changed")
    db.execute("UPDATE sweep_queue SET run=?, reason=NULL", (receipt["run"],))
    return receipt, fds


def control(root, db, command, state, stack):
    from . import jobs

    current = queue_state(db)
    if command.action in ("pause", "cancel"):
        require(current and current["study"] == command.study, "missing-sweep-queue")
        if command.action == "cancel" and current["status"] in ("running", "paused"):
            db.execute("UPDATE sweep_queue SET status='cancelled', reason=NULL")
            if current["attempt_status"] in ACTIVE:
                jobs.stop(db, current["run"])
        elif current["status"] == "running":
            db.execute("UPDATE sweep_queue SET status='paused', reason=NULL")
        return queue_state(db), None
    require(not current or current["status"] != "running", "sweep-queue-active")
    require(not db.execute(
        "SELECT 1 FROM jobs WHERE status IN (?,?,?,?)", ACTIVE
    ).fetchone(), "busy")
    if command.action == "resume":
        require(current and current["study"] == command.study and current["status"] == "paused",
                "missing-paused-sweep")
        _, state = load(db, current["revision"])
        db.execute("UPDATE sweep_queue SET status='running'")
    else:
        require(not current or current["status"] != "paused", "sweep-queue-paused")
        db.execute("DELETE FROM sweep_queue")
        db.execute("INSERT INTO sweep_queue(study, revision, status, profile) VALUES(?,?,'running',?)",
                   (command.study, command.base, encode(jobs.binding()[1])))
    trials = plan(state, command.study)
    require(trials, "empty-sweep")
    launch = reserve_next(root, db, stack, queue_state(db), state, trials)
    return queue_state(db), launch


def advance(root):
    """Continue a committed queue after a worker exits or its host reopens."""
    from . import jobs

    with ExitStack() as stack:
        with transaction(root) as db:
            queue = queue_state(db)
            if not queue or queue["status"] != "running":
                return
            status = queue["attempt_status"]
            if status in ACTIVE:
                return
            if status not in ("completed", "failed") or jobs.stop_requested(db, queue["run"]):
                db.execute("UPDATE sweep_queue SET status='paused', reason=?", (status,))
                return
            # A separate study run might have been reserved as the previous
            # case finished. Resume after that worker releases the project.
            if db.execute("SELECT 1 FROM jobs WHERE status IN (?,?,?,?)", ACTIVE).fetchone():
                return
            _, state = load(db, queue["revision"])
            db.execute("SAVEPOINT sweep_next")
            try:
                launch = reserve_next(root, db, stack, queue, state, plan(state, queue["study"]))
            except (Error, OSError, RuntimeError) as exc:
                db.execute("ROLLBACK TO sweep_next")
                db.execute("UPDATE sweep_queue SET status='paused', reason=?",
                           (getattr(exc, "code", "launch-failed"),))
                launch = None
            db.execute("RELEASE sweep_next")
        if launch:
            jobs.dispatch(root, *launch)
