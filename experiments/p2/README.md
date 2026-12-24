# Alpha-Numerical Studio · P2 engineering report

**Current gate** · [Acceptance hardening and final qualification](ACCEPTANCE.md)
supersedes the initial results below. The original evidence remains available
for comparison, including the previous D5 failure and generated page mismatch.

**Original W2 acceptance review · 24 December 2026**
Branch `phase3/p2-engineering-api` · implementation `d6a6d99` · accepted
P1 `6bfee7077798c8bd88870ec5278156f366c0be72` tagged `alpha-numerical-phase-3-p1`

**Recommendation. Review the local service increment with the limitations below.**
The 3D coupled busbar completed the existing tutorial checks. No experimental
validation or general backend qualification follows. Commit latency, a
contradictory inherited Qt assertion and generated capability documentation
remain open. No UI cutover, P3 work, merge, release or production update change.

[Decisions and migration](DECISIONS.md) · [Pinned checks](PROTOCOL.md) ·
[Python service](../../studio/engineering/service.py) · [Wire schema](contracts.json) ·
[OpenAPI](openapi.json) · [Generated types](contracts.d.ts) · [Same-origin adapter](client.ts) ·
[Tests by invocation](evidence/verification.json)

## What works

| Path | Delivered boundary | Remaining scope |
|---|---|---|
| Project | Create, validate and import a model-only tutorial .esm, transactional save, read-only inspection, reopen, same-volume move, fork with lineage, non-replacing .esm handoff | External re-import starts a new lineage. No shared editable workdir, portable database copy, saved-array or CAD asset ingestion |
| Model | Registry descriptors and help, SI and display units, expression dependencies, terminal assignment, six widths, disabled potential duplicate/delete, exact preview, commit, compensating undo, historical revision query | No general tree editor, general expressions, named picks, arbitrary CAD or multiple components |
| Execution | Real Gmsh geometry and quadratic mesh, serial host Elmer, per-attempt directories, profile binding, persistent receipts, stop, bounded event replay, recovery and late historical results | Linux local only. No MPI, remote scheduler, automatic restart, streaming logs, quotas across projects or storage collection |
| Results | Immutable native solved .esm or mesh NPZ, stationary point T in K, volume mean, nodal mean and extrema, versioned quantity, check, claim and linked chart/table block | No other field/frame, rendered scene, comparison UI, editable document workspace or export editor |
| Access | Direct Python, CLI, authenticated loopback requests and a local single-proposal grant. Human preview, correction, rejection and adoption without an AI runtime | No inference, delegated compute, cloud identity, TLS deployment, browser assets or production launcher integration |

The service owns the active project. The transitional desktop and the existing
`python -m studio run` can operate on isolated snapshots. They retain all their
existing unported paths. The [shared edit operations](../../studio/core/editing.py),
native registry, units, geometry matcher, mesher, SolverManager, StudyRunner
and Solution supply the engineering behavior. No second physics model or
browser validator was introduced. The generated ledger retains the distinct
Elmer status of **partly qualified** for electric currents and **qualified**
for heat at the original ledger scope. The service itself is a preview.

## Scientific evidence

The [protocol](PROTOCOL.md) was pinned at `05010cb` before the service runs.
The native control used the unmodified tagged source in a scratch directory.
The manual [qualification driver](qualify.py) created one project, changed
wbb in six validated transactions and submitted each solve twice with the
same key. Six distinct attempts completed. Each row uses that revision's
original point values, mesh and volume quadrature. Timings below are
StudyRunner elapsed seconds, excluding the separate service mesh build,
evaluation, archive and dispatch. Values are rounded here.

| Width, mm | Nodes | Minimum, K | Volume mean, K | Maximum, K | Solve, s |
|---:|---:|---:|---:|---:|---:|
| 50 | 37,268 | 322.431 | 322.750 | 330.450 | 55.7 |
| 60 | 44,305 | 318.239 | 318.515 | 326.410 | 76.0 |
| 70 | 52,884 | 315.076 | 315.318 | 323.350 | 110.2 |
| 80 | 60,795 | 312.632 | 312.848 | 320.980 | 136.9 |
| 90 | 68,520 | 310.661 | 310.856 | 319.078 | 175.2 |
| 100 | 77,372 | 309.058 | 309.236 | 317.525 | 244.3 |

* **Command and execution.** Each admitted solve used the upper contact at
  20 mV, both lower contacts grounded, 293.15 K and 5 W/(m² K). The native
  serial Elmer 26.2 build reported revision unknown, compilation date
  21 December 2026 and two OpenMP threads. All six exited zero with
  converged status. [Replay](replay.py) reopened all artifacts, checked the
  snapshot and mesh hashes, report links and actual solver change records.
  The first five were historical. See [full records](evidence/sweep.json).
* **Verification.** Seven domains, peak above 300 K, span 8.019072 K below
  10 K, then strictly decreasing volume means. Largest absolute difference
  from the native run across all 24 statistic comparisons was
  7.13 × 10⁻¹¹ K. This is a measurement, with no added tolerance.
  The separate analytical strip controls passed, including relative 1e−6
  on both rises in the changed variant. [Precision and controls](evidence/parity.json).
* **Method matters.** At 50 mm the service volume mean was 322.750177088604 K
  and the arithmetic nodal mean was 322.884518659260 K. An offscreen
  [Qt solve](qt_check.py) of the exported model gave 322.750177088629 K
  through Derived Values. The existing headless CLI gave 322.884518659245 K
  through its nodal table. The Qt probe used keyboard and pointer input
  for the D5 control. The offscreen platform reported unavailable OpenGL
  buffers. No visual fidelity or human usability conclusion is drawn.
* **Evidence scope.** The [example evidence and report block](evidence/report-block.json)
  records raw linked data, separate specifications, units and claim limits.
  A substituted unit, cell association or frame failed the check. The
  unchanged copy passed. A below-threshold copy failed without deleting
  the run. A zero exit with an injected exhausted convergence history
  retained exploratory output and blocked support. Missing coupling records
  produce unknown. Corrupted payloads fail integrity and are quarantined
  on reopen. These checks cannot detect every physically wrong but
  internally consistent field. No refinement study, quantified uncertainty,
  experimental observation or design safety determination was made.

The complete sweep ran during incremental development, before the final
worker fingerprint and convergence recording refinements. Its original
evidence is preserved. The final implementation replayed all six artifacts
and executed a fresh 50 mm solve plus adverse runs. No claim of a second
full sweep on the final commit. The checked-in files contain summary data,
provenance and hashes. Reproduce the large native bytes locally with the
driver. IDs, timings and archive hashes vary per run.

## Qualification and remaining issues

[Machine-readable test inventory](evidence/verification.json) records exact
selections and outcomes. Suites overlap. No skips in the recorded invocations.

| Invocation | Outcome |
|---|---|
| Tagged tutorial and independent strip tests | 6 passed |
| Core verification suite, including solver management, recovery and updates | 112 passed |
| Qualification directory plus focused Studio regression modules | 129 passed, five PyVista future warnings |
| Final P2 and alpha migration run | 48 passed in 187.90 s, including 23 command/import, 14 job, 3 transport and 8 migration tests |
| Transitional targeted native run including test_gui_m2 | 46 passed, one inherited D5 failure |

[Job fault controls](test_jobs.py) killed disposable processes before launch,
after claim, during stop, before artifact publication, inside its transaction
and after commit. They also killed the worker with a live solver, tested
activation protection, confirmed a real process stop and broke an actual
SIF module reference to exercise Elmer failure. The first orphan-test
attempt had a missing test import. Its leftover worker was stopped through
the service. The corrected case passed on its own and in the final run.
[Command tests](test_commands.py) cover hostile input, expiry and replay,
duplicate and recycled tags, ambiguity, competing writers, ownership loss,
interrupted handoff, stale references and compensation.
[Transport tests](test_local.py) compare Python, CLI and HTTP, exercise wrong
hosts, origins, sessions, cookie injection and revoked grants.

**D5.** The original warning-only test fails at line 96. Its expected commit
would violate the accepted dimensional policy. The stricter editor was left
intact, and the new probe confirmed the blocked draft and corrected commit.
See the [four validation boundaries](DECISIONS.md#d5-disposition).
**Documentation.** Ledger validation reported zero broken evidence links.
`python3 tools/capability_ledger.py --check` still reports the generated
capabilities page as out of date, as at P1. No regeneration of unrelated
production pages. Schema freshness, strict TypeScript compilation and
tracked-source and wheel identity scans passed.

**Performance.** The [latency samples](evidence/latency.json) were taken on
an Intel Xeon E5620 at 2.40 GHz, Linux x86-64, local ext4, Python 3.12.3,
Gmsh 4.15.2, NumPy 2.5.5, VTK 9.7.2 and PyVista 0.49.3. Other verification
work ran concurrently. For 25 warm direct calls each, final p95 was 14.0 ms
for snapshot, 8.3 ms for describe, 41.6 ms for preview and **405.7 ms for
commit**. The commit median was 75.5 ms. Two earlier runs gave commit p95
of 921 and 785 ms. A separate 25-insert SQLite WAL/FULL control gave 222 ms
p95. Host load varied. The 300 ms target remains missed. Caching matches by
width, topology and original signature reduced repeated preview work. Native
mesh validation stays independent. Keep full durability and profile storage
latency before treating commits as interactive. Single final observations
were 1.07 s create, 305 ms first geometry, 433 ms reopen without solutions
and 2.01 s isolated import. Peak benchmark host RSS was 87,168 KiB, excluding
workers. Published archives ranged from 5.15 to 10.99 MB. Multi-user and
large-project performance are unqualified.

## Running the manual slice

Use Linux with Elmer available through the existing solver manager. Install
the engineering extra in a separate environment with the normal Studio
dependencies. All data below is disposable. The examples assume the
repository root and use isolated offline Studio settings.

```bash
python3 -m pip install '.[engineering]' pytest pyyaml pyarrow
D=$(mktemp -d)
export PYTHONPATH="$PWD" ALPHA_NUMERICAL_DATA="$D/data" ALPHA_NUMERICAL_OFFLINE=1
export ALPHA_NUMERICAL_RECOVERY_DIR="$D/recovery" XDG_CONFIG_HOME="$D/config"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 QT_QPA_PLATFORM=offscreen
python3 -m studio.engineering "$D/model" --create </dev/null
python3 -m studio.engineering "$D/model" --inspect
python3 -m studio.engineering "$D/model" --export-copy "$D/model.esm" --base 1
python3 -m studio.engineering "$D/copy" --import-copy "$D/model.esm" </dev/null
python3 -m studio run "$D/model.esm" --param 'wbb=50[mm]' --json "$D/cli.json"
python3 experiments/p2/qualify.py "$D/series"
python3 experiments/p2/replay.py "$D/series"
python3 experiments/p2/benchmark.py "$D/latency"
mkdir "$D/qt"
python3 experiments/p2/qt_check.py "$D/qt"
python3 -m pytest -q experiments/p2 tests/test_alpha_migration.py
python3 experiments/p2/schema.py --check
```

For interactive CLI use `python3 -m studio.engineering "$D/model"`. The first
line gives the project ID. Send one JSON command per line including version
1 and that project ID. Start with `snapshot`. Use the returned revision as
`base` and select the node UUID from the returned tree. The
[driver](qualify.py) shows the same calls in Python. Use `geometry` to
obtain a full terminal reference, `preview` before `commit`, and `run`
to reconcile a receipt after disconnect. Use a unique key for each intended
write. Reuse the identical request to recover its receipt. For local HTTP,
`--serve` prints the origin and single-use credential to a controlling
terminal. The authenticated contract is for host integration only. It does
not serve a web page.

To regenerate projections, run `python3 experiments/p2/schema.py` with
Pydantic 2.14.4 and PyYAML, then use json-schema-to-typescript 15.0.4 and
TypeScript 5.9.3 in an isolated tools installation.

```bash
json2ts -i experiments/p2/contracts.json -o experiments/p2/contracts.d.ts --maxItems -1
tsc --strict --noEmit --target ES2022 experiments/p2/client.ts
```

**Packaging and rollback.** The [Linux wheel smoke test](evidence/wheel.json)
used a temporary install outside the source checkout. Its implementation
hash matched the working source. It exercised native help, service import,
create, reopen, preflight, ledger and isolated interchange. No frozen binary,
installer, Windows or macOS qualification. The extra is optional. No update
configuration or release channel change. To roll back, finish or stop
active work and reconcile the receipt first. Keep the workspace and exported
snapshots, close the service and use the accepted Studio installation with a
separate verified .esm. A legacy save alone does not contain service history.

The owner authorized correction of the inherited D5 assertion after independent
review of c8c8a07. See the [dispositions and outstanding gates](ACCEPTANCE.md).
