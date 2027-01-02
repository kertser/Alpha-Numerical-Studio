"""Trusted host API. Bind a principal once, outside the command envelope."""
from __future__ import annotations

import time
from contextlib import ExitStack

from . import cad, modeling, contracts, domain, evidence, jobs, sweeps
from .contracts import Error, decode, digest, encode, require, uid
from .storage import Workspace, event, load, save


class Service(Workspace):
    @classmethod
    def create(cls, path):
        return cls(path, domain.initial(domain.reference()))

    @classmethod
    def blank(cls, path):
        return cls(path, modeling.blank())

    def __init__(self, path, state=None, lineage=None, blobs=None):
        self.cad = cad.Evaluator()
        super().__init__(path, state, lineage, blobs)
        try:
            with self.tx() as db:
                from .analyses import prepare as prepare_analyses
                from .reports import prepare as prepare_reports

                # Additive v1 upgrade. Preserve pending stops from pre-hardening workspaces.
                db.execute("CREATE TABLE IF NOT EXISTS cancellations(run TEXT PRIMARY KEY)")
                prepare_analyses(db)
                prepare_reports(db)
                db.execute("CREATE TABLE IF NOT EXISTS sweep_repairs("
                           "revision INTEGER,study TEXT,case_index INTEGER,version INTEGER,body TEXT,"
                           "PRIMARY KEY(revision,study,case_index))")
                db.execute("INSERT OR IGNORE INTO cancellations SELECT run FROM jobs WHERE status='stopping'")
                db.execute("CREATE TABLE IF NOT EXISTS sweep_queue("
                           "study TEXT NOT NULL, revision INTEGER NOT NULL, status TEXT NOT NULL, "
                           "profile TEXT NOT NULL, run TEXT, reason TEXT)")
                jobs.reconcile(self.root, db, verify=True)
                db.execute("INSERT OR IGNORE INTO job_supervision(run,stop_at) "
                           "SELECT run,? FROM jobs WHERE status IN ('stopping','unknown') "
                           "AND run IN (SELECT run FROM cancellations)", (time.time(),))
            sweeps.advance(self.root)
        except BaseException:
            self.close()
            raise

    @classmethod
    def import_copy(cls, path, archive):
        from .ingest import ingest
        state, lineage = ingest(archive)
        return cls(path, state, lineage)

    def export_copy(self, destination, base):
        from .ingest import export_copy
        with self.tx() as db:
            head, state = load(db)
            require(base == head, "stale", head=head)
            require(not state.get("capability"), "cad-workspace-only")
            checksum = export_copy(domain.model_at(state), destination)
            event(db, "exported", "owner", revision=head, checksum=checksum)
            return checksum

    def editable_copy(self, path, base):
        """Explicit owner-only Busbar conversion. No history, results or inferred assignments."""
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from . import science

        with self.tx(False) as db:
            head, state = load(db)
            require(base == head and not state.get("capability"), "tutorial-only")
            require(not any(row[0] in jobs.ACTIVE for row in db.execute("SELECT status FROM jobs")), "busy")
            origin = dict(project=self.project, revision=head, hash=digest(state))
            model = domain.model_at(state)
            modeling.validate(model, db)
        science.supported(model)
        for node in model.component.walk():
            if node.kind == "material":
                library = node.get("libname")
                values = node.get("values")
                require(library in science.LIBRARY, "unrecognized-material")
                node.meta["material_snapshot"] = dict(values)
                node.meta["source"] = dict(library=library, digest=digest(values), overrides=[])
            if node.kind in (*science.BOUNDARY, "material"):
                # Legacy all-domain overrides and exterior complements are not
                # equivalent to explicit disjoint, reviewed native memberships.
                node.meta["review"] = node.selection.to_dict()
                node.selection.all = False
                node.selection.entities = []
                node.selection.sig = {}
            if node.kind in science.PROPS and node.kind not in science.INITIAL:
                node.meta["configured"] = True
        science.evaluate(model)
        state.update(capability="cad-v1", selections={}, supports={}, model=model.to_dict())
        # Face workplanes and sketch corners need the same validated prefix
        # evidence as manual creation. Fail closed before creating the copy.
        with tempfile.TemporaryDirectory() as scratch, Service(Path(scratch) / "review", state, origin) as review:
            ids = state["ids"]
            for node in model.component.walk():
                if node.kind not in modeling.CORNERS and not (
                        node.kind == "geom.workplane" and node.get("ptype") == "face"):
                    continue
                index = node.parent.children.index(node)
                require(index > 0, "missing-input")
                previous = node.parent.children[index-1]
                scene = review.execute(dict(version=1, project=review.project, op="construct",
                                            base=1, attempt=uid(), target=ids[previous.tag]))
                modeling.bind(state, model, node, SimpleNamespace(support=scene["build"]),
                              lambda stamp: review.cad.lookup(stamp, 1))
        return Service(path, state, origin)

    def fork(self, path, base):
        with self.tx() as db:
            head, state = load(db)
            require(base == head, "stale", head=head)
            origin = dict(project=self.project, revision=head, hash=digest(state))
            if state.get("science"):
                # This fork has a new project identity and no local builds or jobs.
                # Keep the parent references as evidence until a fresh review.
                state["science"]["prefix"] = None
            return Service(path, state, origin,
                           cad.assets(db, state) if state.get("capability") else None)

    def original_cad(self, project, base, node):
        """Owner-only retrieval of the original for a committed current import."""
        require(self.project == project, "forbidden")
        with self.tx(False) as db:
            head, state = load(db)
            require(head == base, "stale", head=head)
            require(state.get("capability") == "cad-v1", "unsupported-capability")
            asset = domain.resolve(domain.model_at(state), state["ids"], node)
            require(asset.kind == "geom.import", "unsupported-kind")
            return cad.assets(db, state)[asset.get("file")]

    def artifact(self, request):
        """Exact original mesh NPZ or native solved ESM. No arbitrary file names."""
        try:
            ref = contracts.Artifact.model_validate(request)
        except contracts.ValidationError as exc:
            raise Error("malformed") from exc
        require(ref.project == self.project, "forbidden")
        with self.tx(False) as db:
            row = jobs.get(db, ref.run)
            require(row["status"] == "completed" and jobs.valid(row), "unavailable")
            require(digest(row["artifact"]) == ref.artifact, "artifact-mismatch")
            return row["artifact"]

    def grant(self, base, seconds=600):
        """One local proposal on this revision, no run, egress, event or historical access."""
        require(type(seconds) is int and 0 < seconds <= 3600, "invalid-expiry")
        with self.tx() as db:
            require(base == load(db)[0], "stale")
            principal = uid()
            db.execute("INSERT INTO grants VALUES(?,?,?,0,1)", (principal, base, time.time()+seconds))
            event(db, "granted", "owner", revision=base)
        return principal

    def revoke(self, principal):
        with self.tx() as db:
            require(db.execute("UPDATE grants SET revoked=1 WHERE id=?", (principal,)).rowcount, "missing-grant")
            event(db, "revoked", "owner")

    def _authorize(self, db, principal, cmd, head):
        require(cmd.project == self.project, "forbidden")
        if principal != "owner":
            grant = db.execute("SELECT * FROM grants WHERE id=?", (principal,)).fetchone()
            require(grant and not grant["revoked"] and time.time() < grant["expires"]
                    and grant["base"] == head == getattr(cmd, "base", head)
                    and cmd.op in ("snapshot", "geometry", "preflight", "describe", "draft", "preview", "propose"),
                    "forbidden")

    def execute(self, request):
        """Direct manual route for the trusted local application."""
        return self._execute(request, "owner")

    def agent(self, principal):
        require(principal != "owner", "forbidden")
        return lambda request: self._execute(request, principal)

    def _execute(self, request, principal):
        cmd = contracts.parse(request)
        if isinstance(cmd, (contracts.Construct, contracts.CancelBuild, contracts.BuildActivity)):
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            return self.cad.run(self, cmd)
        if isinstance(cmd, (contracts.NativeSamples, contracts.NodalStatistics, contracts.SpatialSamples,
                            contracts.CellEvaluation, contracts.MeshFaceRange)):
            from .fields import samples
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                row = jobs.get(db, cmd.run)
                intent = decode(row["intent"])
                mesh_only = isinstance(cmd, (contracts.CellEvaluation, contracts.MeshFaceRange)) and intent.get("foam_mesh_only")
                require(row["status"] == "completed" and (row["op"] == "solve" or mesh_only)
                        and jobs.valid(row), "unavailable")
                require(row["rev"] == cmd.revision and digest(row["artifact"]) == cmd.artifact, "artifact-mismatch")
                diffusion_state = None
                named_selections = []
                face_reference = None
                face_reference_issue = None
                if isinstance(cmd, contracts.MeshFaceRange) and cmd.reference:
                    try:
                        reference = jobs.get(db, cmd.reference.run)
                        other = decode(reference["intent"])
                        blob = reference["artifact"]
                        require(other.get("project") == cmd.project and reference["status"] == "completed"
                                and (reference["op"] == "solve" or other.get("foam_mesh_only"))
                                and jobs.valid(reference), "unavailable")
                        require(reference["rev"] == cmd.reference.revision and digest(blob) == cmd.reference.artifact,
                                "artifact-mismatch")
                        result = decode(reference["result"])
                        source = result.get("source") or result.get("foam_mesh", {}).get("source", {})
                        require(source.get("project") == cmd.project and source.get("artifact") == cmd.reference.artifact,
                                "artifact-mismatch")
                        require(intent.get("topology") and intent.get("component") and
                                intent["topology"] == other.get("topology") and intent["component"] == other.get("component"),
                                "face-reference-geometry")
                        face_reference = result, blob
                    except contracts.Error as exc:
                        face_reference_issue = exc.payload()
                if isinstance(cmd, contracts.NodalStatistics) and not intent.get("sweep") and (
                    cmd.field == "concentration" or intent.get("topology")
                ):
                    from .analyses import archived_selections
                    _, state = load(db, cmd.revision)
                    if cmd.field == "concentration" and intent.get("input_hash") == digest(state):
                        diffusion_state = state
                    try:
                        named_selections = archived_selections(state, intent)
                    except contracts.Error:
                        # An older archive can still support explicit native numbers.
                        pass
            result = jobs.display_result(row)
            if isinstance(cmd, contracts.CellEvaluation):
                from .cell_results import evaluate
                return evaluate(result, row["artifact"], cmd.expressions, frame=cmd.frame)
            if isinstance(cmd, contracts.MeshFaceRange):
                from .cell_results import face_range
                measured = face_range(result, row["artifact"], cmd)
                if face_reference:
                    try:
                        compared = face_range(*face_reference, cmd, summary=True)
                        require(compared["planar"] == measured.get("planar", compared["planar"]), "face-reference-geometry")
                        measured["reference"] = compared
                    except contracts.Error as exc:
                        face_reference_issue = exc.payload()
                if face_reference_issue:
                    measured["reference_issue"] = face_reference_issue
                return measured
            if isinstance(cmd, contracts.SpatialSamples):
                from .fields import spatial_samples
                return spatial_samples(cmd, result, row["artifact"])
            reply = samples(cmd, result, row["artifact"], diffusion_state=diffusion_state)
            if named_selections and (integration := reply.get("integration")):
                integration["named"] = [entry for entry in named_selections
                                        if set(entry["numbers"]).issubset(integration[entry["level"]])]
            return reply
        if isinstance(cmd, (contracts.PersonalLibrary, contracts.SaveMaterials)):
            from .personal import library
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            return library(cmd)
        if isinstance(cmd, (contracts.Analyses, contracts.AnalysisReferences, contracts.CellAnalysisSources, contracts.WallAnalysisSources,
                            contracts.EvaluateAnalysis)):
            from . import analyses

            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                if isinstance(cmd, contracts.Analyses):
                    return analyses.listing(db)
                if isinstance(cmd, contracts.AnalysisReferences):
                    return analyses.references(db, cmd)
                if isinstance(cmd, contracts.CellAnalysisSources):
                    return analyses.cell_analysis_sources(db, cmd)
                if isinstance(cmd, contracts.WallAnalysisSources):
                    return analyses.wall_analysis_sources(db, cmd)
                primary, reference = analyses.inputs(db, cmd.spec, cmd.project)
            return analyses.evaluate(cmd.spec, cmd.project, primary, reference)
        if isinstance(cmd, contracts.ProjectReports):
            from .reports import read
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                return read(db, cmd.report)
        if isinstance(cmd, contracts.ProjectPlots):
            from .plots import project_plots
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                return project_plots(db, cmd)
        if isinstance(cmd, contracts.DoseInputs):
            from .dose import candidates
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                return candidates(db)
        if isinstance(cmd, (contracts.OpticalSpectrum, contracts.OpticalVolume, contracts.OpticalMedia, contracts.OpticalPaths)):
            from .optical import detector_spectrum, medium_spectra, optical_volume, path_ranking
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            blob = self.artifact(dict(version=1, project=self.project, run=cmd.run, artifact=cmd.artifact))
            if isinstance(cmd, contracts.OpticalVolume):
                return optical_volume(blob, cmd.quantity, cmd.band, cmd.duration_s)
            if isinstance(cmd, contracts.OpticalMedia):
                return medium_spectra(blob)
            if isinstance(cmd, contracts.OpticalPaths):
                return path_ranking(blob, cmd.band, cmd.page)
            return detector_spectrum(blob, cmd.detector)
        if isinstance(cmd, (contracts.PassiveReference, contracts.InertialReference)):
            from . import analyses, fields
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                result, blob, intent = analyses.verified_run(db, cmd, self.project)
                _, state = load(db, cmd.revision)
                require(not intent.get("sweep") and intent["input_hash"] == digest(state)
                        and result.get("trajectory", {}).get("release"),
                        "particle-reference-unavailable")
            return fields.particle_reference(result, blob, domain.model_at(state),
                                             cmd.inertia if isinstance(cmd, contracts.InertialReference) else None)
        if isinstance(cmd, contracts.ExposureHistory):
            from .dose import history
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            return history(cmd, self.artifact(dict(version=1, project=self.project, run=cmd.run, artifact=cmd.artifact)))
        if isinstance(cmd, contracts.MechanicalContactProfile):
            from . import analyses, structural_contact

            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                result, blob, _ = analyses.verified_run(db, cmd, self.project)
            return structural_contact.edge_profile(result, blob, cmd.pair)
        if isinstance(cmd, (contracts.SweepReview, contracts.SweepResponse)):
            require(principal == "owner" and cmd.project == self.project, "forbidden")
            with self.tx(False) as db:
                if isinstance(cmd, contracts.SweepReview):
                    return sweeps.review(db, cmd.run)[0]
                response = sweeps.response(db, cmd)
            if cmd.probe:
                from . import sweep_probe

                return sweep_probe.evaluate(self, cmd, response)
            return response
        launch = None
        with ExitStack() as stack:
            with self.tx() as db:
                head, state = load(db)
                self._authorize(db, principal, cmd, head)
                jobs.reconcile(self.root, db)
                if hasattr(cmd, "key"):
                    key = (principal, cmd.key)
                    signature = digest(cmd.model_dump())
                    prior = db.execute("SELECT * FROM receipts WHERE principal=? AND key=?", key).fetchone()
                    if prior:
                        require(prior["request"] == signature, "key-conflict")
                        return decode(prior["reply"])
                if isinstance(cmd, contracts.Base):
                    require(cmd.base == head, "stale", head=head, base=cmd.base)
                if isinstance(cmd, contracts.DisplayValue):
                    from . import science
                    require(principal == "owner", "forbidden")
                    reply = science.display_value(cmd)
                elif isinstance(cmd, contracts.RetryJob):
                    require(principal == "owner", "forbidden")
                    reply, launch = jobs.retry(self.root, db, cmd, state, stack)
                elif state.get("capability"):
                    require(state["capability"] == "cad-v1" and principal == "owner", "forbidden")
                    if isinstance(cmd, (contracts.PlotHistory, contracts.SavePlot)) and state.get("science"):
                        from .plots import execute
                        reply = execute(db, cmd)
                    elif isinstance(cmd, (contracts.SaveAnalysis, contracts.RemoveAnalysis)) and state.get("science"):
                        from .analyses import save
                        reply = save(db, cmd)
                    elif isinstance(cmd, (contracts.SaveProjectReport, contracts.RemoveProjectReport)) and state.get("science"):
                        from .reports import save
                        reply = save(db, cmd)
                    elif isinstance(cmd, (contracts.MeshAsset, contracts.TraceRays, contracts.SolveFoam, contracts.Compute, contracts.SolveSweepCase, contracts.ParticleDose)) and state.get("science"):
                        reply, launch = jobs.reserve(self.root, db, cmd, state, stack)
                    elif isinstance(cmd, contracts.ControlSweep) and state.get("science"):
                        reply, queued = sweeps.control(self.root, db, cmd, state, stack)
                        if queued:
                            receipt, launch = queued
                    elif isinstance(cmd, contracts.SaveSweepRepair) and state.get("science"):
                        reply = sweeps.save_repair(db, cmd)
                    elif cmd.op in ("undo", "events") or cmd.op in ("run", "stop", "force-job", "evaluate", "evidence") and db.execute(
                            "SELECT 1 FROM jobs WHERE run=?", (cmd.run,)).fetchone():
                        reply = self._apply(db, cmd, head, state, principal)
                    else:
                        reply = modeling.execute(self, db, cmd, head, state)
                elif isinstance(cmd, (contracts.ModelPreview, contracts.ModelCommit, contracts.ModelHistory, contracts.Library, contracts.CadEvaluate, contracts.Upload, contracts.ControlSweep,
                                        contracts.MeshAsset, contracts.TraceRays, contracts.SolveFoam, contracts.Compute, contracts.SolveSweepCase, contracts.SaveSweepRepair, contracts.ParticleDose, contracts.Science, contracts.SampleFunction)):
                    raise Error("unsupported-capability")
                elif isinstance(cmd, contracts.Submit):
                    reply, launch = jobs.reserve(self.root, db, cmd, state, stack)
                else:
                    reply = self._apply(db, cmd, head, state, principal)
                self._authorize(db, principal, cmd, head)
                if hasattr(cmd, "key"):
                    db.execute("INSERT INTO receipts VALUES(?,?,?,?)", (*key, signature, encode(reply)))
            if launch:
                jobs.dispatch(self.root, receipt if isinstance(cmd, contracts.ControlSweep) else reply, launch)
        return decode(encode(reply))

    def _apply(self, db, cmd, head, state, principal):
        op = cmd.op
        agent = principal != "owner"
        model, ids = domain.model_at(state), state["ids"]
        scope = dict(project=self.project, revision=head)
        if op == "revision":
            _, historical = load(db, cmd.revision)
            record = db.execute("SELECT decision FROM revisions WHERE rev=?", (cmd.revision,)).fetchone()
            return dict(project=self.project, revision=cmd.revision, historical=cmd.revision != head,
                        decision=decode(record["decision"]), ids=historical["ids"],
                        model_hash=digest(historical), **domain.diagnose(domain.model_at(historical)))
        if op == "snapshot":
            nodes = [dict(node=ids[n.tag], tag=n.tag, label=n.label, kind=n.kind,
                          enabled=n.enabled, parent=ids[n.parent.tag] if n.parent else None) for n in model.root.walk()]
            view = dict(**scope, nodes=nodes, **domain.diagnose(model), model_hash=digest(state))
            if not agent:
                view.update(lineage=self.lineage, watermark=db.execute("SELECT MAX(seq) FROM events").fetchone()[0],
                            runs=[dict(r) for r in db.execute("SELECT run,attempt,rev,op,status FROM jobs")],
                            proposals=[dict(id=r["id"], base=r["base"], status=r["status"], diff=decode(r["body"]))
                                       for r in db.execute("SELECT * FROM proposals")])
            return view
        if op == "describe":
            return dict(**scope, **domain.describe(model, ids, cmd.node, agent))
        if op == "geometry":
            return domain.faces(model, ids, self.project, head)
        if op == "preflight":
            from importlib.resources import files
            ledger = decode(files("studio.engineering").joinpath("ledger.json").read_bytes())
            facts = domain.inputs(model)
            geo, _ = domain.geometry_at(facts["wbb"]["si"])
            domain.remap(model, geo)
            try:
                _, profile = jobs.binding()
            except Error:
                profile = None
            return dict(**scope, inputs=facts, solver=profile, available=profile is not None,
                        availability="available" if profile else "unavailable",
                        qualification="preview", capabilities=ledger, protocol=evidence.PROTOCOL)
        if op == "events":
            rows = db.execute("SELECT * FROM events ORDER BY seq").fetchall()
            require(rows[0]["seq"]-1 <= cmd.after <= rows[-1]["seq"], "snapshot-required")
            return dict(events=[dict(version=1, project=self.project, seq=r["seq"], time=r["time"],
                                     producer=r["producer"], kind=r["kind"], data=decode(r["data"]))
                                for r in rows if r["seq"] > cmd.after])
        if op in ("run", "evidence", "evaluate"):
            result = jobs.read(db, cmd.run, head, op)
            if op == "evaluate":
                require(result.get("values") and result["source"]["quantity"] == evidence.FIELD, "unsupported-quantity")
                require(cmd.artifact == result["source"]["artifact"], "artifact-mismatch")
                return dict(source=result["source"], method=cmd.method, value=result["values"][cmd.method],
                            unit="K", convergence=result["convergence"], verification=result["verification"])
            return result
        if op == "stop":
            return jobs.stop(db, cmd.run)
        if op == "force-job":
            return jobs.force(db, cmd.run, cmd.attempt)
        if op == "undo":
            require(head > 1, "nothing-to-undo")
            _, previous = load(db, head-1)
            return dict(revision=save(db, previous, dict(op=op, restored=head-1, parent=head)))
        proposal = None
        if op in ("adopt", "reject"):
            row = db.execute("SELECT * FROM proposals WHERE id=?", (cmd.proposal,)).fetchone()
            require(row and row["base"] == head and row["plan"] == cmd.plan
                    and row["status"] == "pending", "proposal-conflict")
            proposal = cmd.proposal
            db.execute("UPDATE proposals SET status=? WHERE id=?", (op, proposal))
            event(db, op, "owner", proposal=proposal)
            if op == "reject":
                return dict(status="rejected", revision=head)
            cmd = contracts.Preview(version=1, project=self.project, op="preview", base=head,
                                    changes=decode(row["body"])["changes"])
        try:
            candidate, diff = domain.preview(state, cmd, agent)
        except Error as exc:
            if op == "draft":
                return dict(**scope, changes=cmd.model_dump()["changes"], diagnostics=[exc.payload()])
            raise
        if op in ("preview", "draft"):
            return dict(**scope, diagnostics=[], **diff)
        require(diff["plan"] == (row["plan"] if proposal else cmd.plan), "plan-conflict")
        if op == "propose":
            require(agent and db.execute("UPDATE grants SET remaining=remaining-1 WHERE id=? AND remaining>0",
                                         (principal,)).rowcount, "budget")
            proposal = uid()
            db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?)",
                       (proposal, principal, head, cmd.plan, encode(diff), "pending"))
            event(db, "proposed", "agent", proposal=proposal)
            return dict(proposal=proposal, revision=head, plan=cmd.plan)
        rev = save(db, candidate, dict(op=op, proposal=proposal, parent=head, diff=diff))
        return dict(revision=rev, plan=diff["plan"], effects=diff["effects"])
