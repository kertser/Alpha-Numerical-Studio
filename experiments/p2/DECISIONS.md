# W2 implementation decisions and migration limits

These decisions apply to the coupled tutorial on a single Linux host. They refine
[P1](../p1/DECISIONS.md). All [workflow rows](../p1/PARITY.md) remain open for
the unified Web/WASM product. The desktop supplies a compatibility route during
migration, with no new frontend or renderer here.

## 1. Bind commands to a private project

A trusted local host opens one private directory. Its owner holds the OS writer
lock, a database owner nonce and the original directory, database and lock
identities. Check them on entry and again before commit. SQLite WAL on local
storage serializes multiple clients of that owner. A competing open fails.
A host may inspect a checksum-verified model through `Service.inspect` in
read-only mode without taking ownership. This API assumes the host controls
the workspace. Database checksums detect damage, they do not authenticate an
adversary with write access to the same OS account. Never open someone else's
SQLite workspace as an archive.

The database is the authoritative save. Every commit writes a new complete
Studio model, the tag to UUID map, decision, receipt and event together.
Restoration creates a new revision, including for undo of the previous undo.
The preceding revision retains deleted identities. A disabled duplicate of
the potential feature demonstrates tag recycling. No arbitrary tree patch,
move, group deletion or automatic rebase. A command targets an exact project,
base and node. Picking adds a build, topology, component, native boundary,
owner and signature. Signatures and ancestry are verified against a native
build. Compare the best and second best candidates using the core score and
existing MATCH_LIMIT before core remapping. Reject ties, lost targets and
many-to-one mappings. Only the independently identified terminal disks can be
picked. Assigning the potential atomically grounds the other two contacts.
A changed width requires a new pick in a separate transaction.

Move a closed idle workspace by same-filesystem directory rename. A copied
directory fails the location check. Save As through `fork` creates a new
project with a pinned parent project, revision and hash. IDs inside the
tree resolve under the new project. A fork copies the current model only.
Historical evidence stays with its original project. Keep that original for
linked work. There is no live relocation, multi-host ownership or portable
workspace backup protocol in this increment.

## 2. Restrict the first scientific input

The original tutorial construction now lives in
[core](../../studio/core/tutorial_busbar.py). Its test still owns the sweep
and the original numerical assertions. The separate library example differs.
The W2 command set allows the six tutorial widths, Vtot and htc, potential V0,
heat flux h and Text, and initial T0. The remaining CAD, materials, formulation,
solver settings, mesh program and links must match the tutorial. A custom
arithmetic grammar limits resource usage before the Studio evaluator handles
symbols, units, cycles and dimensions. Functions, powers outside limited unit
exponents, field-dependent expressions and absolute SI values above 1e9 are
outside the slice. These restrictions govern service admission only.
They add no solver tolerances. Component descriptions call registry predicates
with [shared Qt context](../../studio/core/editing.py). Unknown predicates
disable the operation. Writable fields are an explicit subset. The bundled
backend evidence is a generated projection of the capability ledger.

### D5 disposition

| Boundary | Policy and evidence |
|---|---|
| Draft | Return raw text, diagnostics and current revision. The caller keeps the draft. No model mutation, job or implicit save. Incomplete syntax, unknown names, nonfinite values and incompatible units are separate failures. |
| Typed edit | Convert bare display literals using Studio quantity conversion. Retain bracketed expressions and parameter references. A property literal defaults to its SI unit. New dimensional parameters need explicit units or a display unit. Resolve every admitted active expression on the complete candidate. Reject wrong or unresolved dimensions, cycles and unavailable fields. |
| External import | Preserve raw legacy expressions, diagnose invalid inputs and flag implicit property SI. Original warnings remain in lineage. An imported wrong or unbound value can be opened and repaired. Legacy numeric picks require independent fixture agreement. A broken graph or unverifiable signature refuses import. |
| Execution | Revalidate on preflight, reservation and inside the worker. A missing unit warning alone proves nothing. Invalid revisions cannot launch mesh or solve. |
| Transitional Qt | Generic warnings still diagnose legacy data. The quantity editor already blocks a substituted dimension. The offscreen keyboard probe verified that 2[m] retained 300[K], followed by successful 310[K]. Older trusted editors can retain unresolved names and have broader semantics. Their saved copies must pass W2 admission again. |

Following owner authorization, the [Qt regression](../../tests/test_gui_m2.py)
now drives the connected editingFinished handler. It checks the retained draft
and applied value separately, commits a correction and reopens a saved model
with a pre-existing mismatch to check the tree warning. [Service tests](test_commands.py)
preserve v1 input text, diagnose, refuse preflight and both execution routes,
repair and round-trip v2. No change to production validation or physics.

The isolated importer accepts only model.json and optionally manifest.json,
256 KiB compressed and expanded totals, at most two regular entries, stored
or deflated. CPU, wall clock, file descriptors, output size and address space
are bounded. Check CRC, JSON uniqueness, schema, exact tree shape, selections
and references. The native model reader handles the historical marker.
There is no original model digest in this interchange. Record the received
archive digest and never imply source authenticity. No external asset lookup,
extraction, arbitrary native arrays or saved result import. Preserve the
original and use native Studio for unsupported files. Export a model-only v2
snapshot through the existing writer, sync and link without replacement.
A solved native archive from a verified run is separately available to Qt.
No project identifier is smuggled into legacy files.

## 3. Supervise serial native attempts

The same strict command types serve Python, the JSON lines CLI, local HTTP
and grant-bound proposal tools. No actor field is accepted. The receipt key
is scoped to project and principal. The canonical typed request must match.
Reserve one active attempt per project. Intent includes the revision hash,
solver profile and executable digest, source and package fingerprint, topology,
inputs, protocol and resource policy. Resolve again at launch. Build a fresh
mesh for each attempt and supply that exact mesh to StudyRunner. A standalone
mesh job is an inspection artifact. No stale cache is implicitly reused.

Hold the attempt lock and simulation lease before publication of the queue
entry. Pass both locked descriptors through the detached Linux worker to
serial Elmer. This keeps update activation fenced even if the supervisor
dies. The worker records process identity and coalesced progress. It polls
stop intent every 250 ms while able to run, uses StudyRunner.stop and records
cancellation after the runner confirms termination. A late completed solve
can win the stop race. An uninterruptible mesh may finish before discard.
No process is signalled by a recovered PID. Stale heartbeat over 15 seconds
with an occupied lock gives unknown. A missing or replaced lock cannot
authorize retry. Once the actual lock is free, a stranded attempt becomes
interrupted. A lost launch acknowledgment never triggers automatic replay.
Use a fresh key only after reconciliation. No worker migration or automatic
resume. Retain private attempt folders for diagnosis. Worker and solver inherit
limits of 1,800 CPU seconds per process, 8 GiB address space and 128 MiB per
file. There is no strict wall-time guarantee on a stalled native call.

At this size a 64 MiB cap on published bytes permits one SQLite transaction
for payload, checksum, measurement, completion and event. This removes the
filesystem rename versus database commit gap. A crash before commit exposes
no partial success. Verify on read and at reopen, quarantine corrupt output.
No automatic cleanup or quota on lifetime project growth. Larger datasets
need a separate publication and garbage collection review. Solver logs stay
in native storage. The last 128 compact events support cursor polling,
with a snapshot watermark on gaps. Job state, revisions and decisions survive
event retention. Revisit streaming and read contention with W3 measurements.

## 4. Keep authority narrow

The optional Pydantic extra keeps the command schema out of R0 startup.
The reference adapter uses same-origin JSON POST on a random IPv4 loopback
port. Exact Host and Origin, short single-use launch secret, a one-hour
in-memory session, separate CSRF header, no cookies, CORS, cache, static
assets, secrets in URLs or arbitrary file routes. A host supplies the
credential via private IPC or controlling terminal. No production browser
bootstrap is implemented. The standard-library adapter handles one request at
a time. Review slow-client isolation, authentication, binary range requests and
TLS before expanding beyond the local host. No remote listener or remote
worker. A Python host is trusted and must never give an untrusted agent a
service instance, callable interpreter or filesystem. Give it the scoped
HTTP session only.

One server-side grant allows current tutorial inspection and one isolated
proposal on a pinned revision. It cannot launch, read historical results,
write the model, adopt, publish or transmit data. Revocation prevents further
agent actions. A human can still review an existing draft and deliberately
adopt the exact revalidated plan, reject it, or edit independently. No model
provider, task graph, autonomous execution or multi-agent runtime. A report
block pins the simulation data and a separate editable display specification.
There is no document editor, release, transmission or claim of physical safety.


## 5. Separate durable stop intent from supervision health

**Finding.** In c8c8a07 a single database timeout could end the monitor
while StudyRunner was blocked reading solver output. Stopping also overwrote
the last heartbeat and was exempt from stale detection. A longer database
timeout alone would still hide loss and delay a committed stop.

**Decision.** Keep the same process and lease architecture. Store each
accepted stop in an additive cancellations table in the same transaction
as its receipt. Backfill v1 stopping rows at open. Drain and reconcile
before changing service versions. Mixed live worker versions are unsupported.
The immutable intent, active attempt and original live lock identity fence
worker writes. Initial progress is the claim marker. Stop and reconciliation
do not manufacture a fresh worker heartbeat.

* Poll committed intent through a WAL reader at 250 ms intervals when
  scheduled. Call stop outside the transaction. Write on phase change,
  recovery or after two seconds. Retry BUSY/LOCKED with a short SQLite
  wait (200 ms per operation) until 15 seconds since the last successful
  heartbeat. Both running and stopping can become unknown on reconciliation.
  A matching worker can restore running or stopping with a fresh heartbeat.
* On prolonged contention, exception or unexpected monitor exit, latch
  supervision loss, repeat local stop across child creation, and withhold
  publication. Join before finalization. A reader exception with a live
  solver requires stopping and waiting before terminal failure. No result
  can qualify from an attempt with detected monitor loss. A worker unable
  to persist unknown leaves its reservation for normal recovery.
* The run query exposes stop_requested even when status is unknown.
  A stop receipt reports its original processing status. Poll run for the
  current outcome. A confirmed user cancellation remains distinct from
  monitor failure. A late successful solve may still win a stop race.
  The stop bit records the request in either case.
* With missing or replaced lock identity, keep unknown. With a held lock,
  reserve the attempt even through heartbeat loss. Only a free matching
  lock permits recovery to interrupted. Activation also requires its own
  inherited lease to clear. No retry loop, PID-based killing or recovery
  launch. A stopped or lost worker can leave a living solver holding both
  locks until actual exit. Manual investigation may be required.

**Limits.** Watchdog intervals are scheduling targets. Full filesystem stalls,
uninterruptible native calls, suspended processes or an unavailable database
can delay observation and termination. There is no independent daemon.
Revisit process-tree containment and liveness before MPI, remote execution
or other platforms. See [reproduction and controls](ACCEPTANCE.md).
