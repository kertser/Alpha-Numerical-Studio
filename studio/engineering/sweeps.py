"""Bounded case plans and assignment checks for supervised Elmer studies."""
from itertools import product
from math import isclose, isfinite, prod
from contextlib import ExitStack

from . import domain, modeling
from .contracts import Error, SolveSweepCase, decode, digest, encode, require, uid
from .storage import ACTIVE, event, load, transaction


def series_quantity(model):
    from studio.core import builder

    study = model.studies()[0]
    component = model.component
    interfaces = tuple(node.kind for node in builder.physics_nodes(model))
    linear_solid = (interfaces == ("physics.solid",) and component.get("sdim") == "3D"
                    and not component.child("physics.solid").get("nlgeom"))
    if study.child("study.freq"):
        if linear_solid:
            return "freq", "displacement_amplitude"
        if interfaces == ("physics.acpr",) and component.get("sdim") in ("2D", "3D"):
            return "freq", "pressure_amplitude"
    if (step := study.child("study.time")) and "motion" not in step.meta:
        field = "displacement_norm" if linear_solid else {
            ("physics.ht",): "T", ("physics.tds",): "concentration",
        }.get(interfaces)
        if field:
            return "time", field


def supported(model):
    from . import science

    studies = model.studies()
    if (not studies or not model.components() or science.foam_study(model) or science.has_import(model)
            or science.is_assembly(model)):
        return False
    if studies[0].child("study.stationary"):
        return True
    return series_quantity(model) is not None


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
    from .science import sync_frequencies, sync_times
    study = model.studies()[0]
    if study.child("study.time"):
        sync_times(model)
    elif study.child("study.freq"):
        sync_frequencies(model)
    return {key: values[key] for key in case}


def configure(state, model, change):
    require(supported(model), "sweep-study-incompatible")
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
    if series_quantity(model):
        require(science.output_schedule(model) == intent.get("output_schedule"), "input-mismatch")
    geom = science.supported(model)
    modeling.validate(model, None)  # CAD imports are excluded by supported().
    state["model"] = model.to_dict()
    scene, packet = cad_worker.evaluate(
        state, dict(project=intent["project"], base=intent["revision"], target=state["ids"][geom.tag]),
    )
    science.prepare(state, model, scene)
    scope = state["science"]
    if repair := intent.get("case_repair"):
        require(repair["inventory"] == scope["inventory"], "stale-case-geometry")
        for ref, numbers in repair["selections"].items():
            node = domain.resolve(model, state["ids"], ref)
            require(node.meta.get("review"), "stale-case-selection")
            selected = science.scoped_members(scope, numbers, science.kind_of(node), node.selection.level)
            science.bind_selection(node, scope, selected)
    problems = science.issues(state, model)
    if problems:
        rows = []
        for node in model.component.walk():
            if pending := node.meta.get("review"):
                rows.append(dict(node=state["ids"][node.tag], label=node.label, level=node.selection.level,
                                 kind=science.kind_of(node), retained=pending.get("retained", []),
                                 suggested=pending.get("preview", [])))
        repair = None
        if rows:
            build = {k:scene[k] for k in ("build", "project", "revision", "topology", "component", "dimension", "packet", "entities")}
            materials = {state["ids"][node.tag]:node.selection.entities for node in model.component.child("materials").children
                         if node.meta.get("assignment")}
            repair = dict(inventory=scope["inventory"], build=build, rows=rows, materials=materials)
        raise Error("sweep-assignment-review", diagnostics=problems, repair=repair, packet=packet if repair else None)
    state["model"] = model.to_dict()
    return model, native.inputs(model, state), values


def get_repair(db, revision, study, index):
    row = db.execute("SELECT version,body FROM sweep_repairs WHERE revision=? AND study=? AND case_index=?",
                     (revision, study, index)).fetchone()
    return (row[0], decode(row[1])) if row else (0, None)


def review(db, run):
    from . import jobs

    row = jobs.get(db, run)
    require(row["status"] == "failed" and row["op"] == "solve", "sweep-review-unavailable")
    failure = decode(row["result"])
    intent = decode(row["intent"])
    details = failure.get("repair")
    require(intent.get("sweep") and details and row["artifact"], "sweep-review-unavailable")
    require(details["build"]["packet"] == digest(row["artifact"])
            and row["seal"] == digest([row["intent"], failure, details["build"]["packet"]]), "integrity")
    revision, saved = get_repair(db, row["rev"], intent["study"], intent["sweep"]["index"])
    require(not saved or saved["inventory"] == details["inventory"], "stale-case-geometry")
    return dict(run=run, case=intent["sweep"]["index"], study=intent["study"], version=revision,
                saved=saved["selections"] if saved else {}, **details), row["artifact"]


def save_repair(db, command):
    from . import science

    case, _ = review(db, command.run)
    require(case["build"]["revision"] == command.base and case["version"] == command.previous,
            "stale-case-repair")
    scope = dict(source=case["build"], entities=case["build"]["entities"])
    rows = {row["node"]:row for row in case["rows"]}
    require(command.selections.keys() <= rows.keys(), "stale-case-selection")
    selections = dict(case["saved"])
    for node, numbers in command.selections.items():
        selected = science.scoped_members(scope, numbers, rows[node]["kind"], rows[node]["level"])
        selections[node] = [item["number"] for item in selected]
    materials = dict(case.get("materials", {}))
    materials.update({node:ids for node, ids in selections.items()
                      if node in rows and rows[node]["kind"] == "material"})
    occupied = [number for numbers in materials.values() for number in numbers]
    require(len(set(occupied)) == len(occupied), "material-overlap")
    revision = case["version"] + 1
    db.execute("INSERT OR REPLACE INTO sweep_repairs VALUES(?,?,?,?,?)",
               (command.base, case["study"], case["case"], revision,
                encode(dict(inventory=case["inventory"], selections=selections))))
    event(db, "sweep-repair-saved", "owner", run=command.run, case=case["case"], version=revision)
    return dict(version=revision, case=case["case"])


def plan(state, study_id):
    model = domain.model_at(state)
    require(supported(model), "sweep-study-incompatible")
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


def response(db, cmd):
    """Compare the newest attempts at a shared physical output coordinate."""
    from studio.core import units
    from . import jobs

    _, state = load(db, cmd.revision)
    trials = plan(state, cmd.study)
    require(trials, "missing-sweep-case")
    model = domain.model_at(state)
    study_kind, series_field = series_quantity(model) or (None, None)
    require((cmd.time_s is None or study_kind == "time") and (cmd.frequency_Hz is None or study_kind == "freq"),
            "unexpected-frame")
    coordinate_key = "frequency_Hz" if study_kind == "freq" else "time_s"
    coordinate_list = "frequencies_Hz" if study_kind == "freq" else "coordinates_s"
    config = model.studies()[0].meta["sweep"]
    _, dims = modeling.parameters(model)
    axes = []
    for axis in config["axes"]:
        name = axis["name"]
        unit = units.fmt_dim(dims[name][0])
        axes.append(dict(name=name, unit="1/s" if unit == "Hz" else unit))
    latest = {}
    for row in db.execute(
        "SELECT run,status,json_extract(intent,'$.sweep.index') AS idx FROM jobs "
        "WHERE rev=? AND op='solve' AND json_extract(intent,'$.study')=? "
        "AND json_type(intent,'$.sweep')='object' ORDER BY rowid DESC", (cmd.revision, cmd.study)
    ):
        latest.setdefault(row["idx"], row)
    points = []
    probe_fields = {}
    archives = []
    identity = digest(state)
    for index, parameters in enumerate(trials):
        attempt = latest.get(index)
        point = dict(index=index, parameters=parameters, status="pending", measures=[])
        points.append(point)
        if not attempt:
            continue
        point.update(status=attempt["status"], run=attempt["run"])
        if attempt["status"] != "completed":
            continue
        row = jobs.get(db, attempt["run"])
        require(jobs.valid(row), "integrity")
        intent, result = decode(row["intent"]), decode(row["result"])
        sweep = result["sweep"]
        require(intent["input_hash"] == identity and intent["project"] == cmd.project
                and sweep["index"] == index and sweep["parameters"] == parameters
                and intent["sweep"]["parameters"] == parameters and set(sweep["si"]) == set(parameters),
                "integrity")
        point.update(status=result["convergence"], si=sweep["si"], artifact=result["source"]["artifact"],
                     repair=sweep.get("repair", 0))
        if result["convergence"] != "converged" and not (
            study_kind and result["convergence"] == "unknown" and result.get("returncode") == 0
        ):
            continue
        if study_kind:
            frames = result.get("series", ())
            schedule = intent.get("output_schedule", {})
            coordinates = schedule.get("coordinates", ())
            require(schedule.get("kind") == ("frequency" if study_kind == "freq" else "time")
                    and 0 < len(frames) == len(coordinates) <= 64, "frame-mismatch")
            for frame, (entry, stamp) in enumerate(zip(frames, coordinates, strict=True)):
                source = entry["source"]
                quantity = source["quantity"]
                require(quantity["study"] == study_kind and quantity["field"] == series_field and quantity["frame"] == frame
                        and quantity["configuration"] == "undeformed" and isfinite(stamp) and stamp > 0
                        and isclose(stamp, quantity[coordinate_key], rel_tol=1e-12)
                        and source["run"] == attempt["run"] and source["artifact"] == point["artifact"]
                        and source["revision"] == cmd.revision, "frame-mismatch")
            monitor = schedule.get("monitor")
            history = result.get("domain_history")
            archive_means = None
            if series_field == "concentration" and monitor and history:
                require(monitor["field"] == "concentration" and monitor["unit"] == "mol/m^3"
                        and monitor["measure"] in ("area", "volume") and len(history) == monitor["count"]
                        and len(history) % len(coordinates) == 0, "monitor-mismatch")
                stride = len(history) // len(coordinates)
                archive_means = {}
                for requested, (time, _, mean, _) in zip(coordinates, history[stride-1::stride], strict=True):
                    require(isclose(time, requested, rel_tol=1e-12) and isfinite(mean), "monitor-mismatch")
                    archive_means[requested] = (mean, monitor["measure"])
            archives.append((point, dict(zip(coordinates, frames, strict=True)), archive_means))
        else:
            response_measures(point, result, probe_fields)
    report = dict(axes=axes, mode=config["mode"], points=points)
    if study_kind:
        counts = {}
        for coordinate in sorted(t for _, frames, _ in archives for t in frames):
            # Match the numerical tolerance used when admitting native output coordinates.
            if counts and isclose(last := next(reversed(counts)), coordinate, rel_tol=1e-12):
                counts[last] += 1
            else:
                counts[coordinate] = 1
        requested = getattr(cmd, coordinate_key)
        selected = requested if requested is not None else max(counts, key=lambda t: (counts[t], t), default=None)
        if selected is not None:
            selected = next((time for time in counts if isclose(time, selected, rel_tol=1e-12)), None)
            require(selected is not None, "missing-sweep-frame")
            for point, frames, means in archives:
                time = next((time for time in frames if isclose(time, selected, rel_tol=1e-12)), None)
                if time is not None:
                    point["source"] = frames[time]["source"]
                    response_measures(point, frames[time], probe_fields)
                    if means:
                        mean, measure = means[time]
                        point["measures"].insert(0, dict(name="Concentration · Domain mean", unit="mol/m^3", value=mean))
                        point["method"] = "Archived Elmer domain monitor · " + measure + "-weighted mean"
        report.update({coordinate_list: list(counts), coordinate_key: selected})
    report["probe_fields"] = (sorted(probe_fields.values(), key=lambda item: item["field"])
                              if model.component.get("sdim") != "2Daxi" else [])
    return report


def response_measures(point, result, probe_fields):
    from . import fields, sweep_probe

    metrics = point["measures"]
    if result.get("values") and result["source"]["quantity"]["field"] == "T":
        for key, label in (("volume_mean", "Domain mean"), ("nodal_mean", "Nodal mean")):
            metrics.append(dict(name="Temperature · "+label, unit="K", value=result["values"][key]))
        point["method"] = result["volume_method"]
    if response := result.get("harmonic_displacement"):
        for name, value in response.items():
            metrics.append(dict(name="Displacement · "+name, unit="m", value=value))
    if response := result.get("harmonic_pressure"):
        for name, value in response.items():
            metrics.append(dict(name="Acoustic pressure · "+name, unit="Pa", value=value))
    for field in result["fields"]:
        if candidate := sweep_probe.choice(field):
            probe_fields[candidate["field"]] = candidate
        name = field["name"]
        region = fields.selection(field)
        for component, extrema in result["statistics"][name].items():
            title = name.replace("_", " ").capitalize()
            if component != name:
                title += " · "+component
            if region != "all domains":
                title += " · "+region
            for key in ("minimum", "maximum"):
                metrics.append(dict(name=title+" · Nodal "+key, unit=field["unit"], value=extrema[key]))
    for key, unit in (("capacitance_F", "F"), ("capacitance_F_per_m", "F/m"),
                      ("energy_J", "J"), ("energy_J_per_m", "J/m")):
        if key in result:
            metrics.append(dict(name=key.split("_")[0].capitalize(), unit=unit, value=result[key]))
