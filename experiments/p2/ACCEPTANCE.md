# P2 acceptance hardening · engineering report

Owner decision requested for W2 on [draft PR #18](https://github.com/kertser/Alpha-Numerical-Studio/pull/18).
This increment follows the conditional review of c8c8a07. Service implementation
be5007b, qualification harness through 2b32930, accepted P1 baseline
6bfee7077798c8bd88870ec5278156f366c0be72. All execution evidence below uses
the same core and engineering Python source fingerprint as the final tree.

[Original report and scope](README.md) · [Decisions and migration](DECISIONS.md) ·
[Wire schema](contracts.json) · [OpenAPI](openapi.json) · [TypeScript](contracts.d.ts) ·
[Protocol 1](PROTOCOL.md) · [Test inventory](evidence/hardening-tests.json) ·
[Sweep and signed differences](evidence/hardening-sweep.json)

## Findings and dispositions

* **Supervision.** The [reproducer](contention.py) holds a real SQLite
  write transaction for 11 seconds during a deliberately blocked build,
  then samples the heartbeat three seconds after release. On c8c8a07 the
  thread exited with OperationalError and heartbeat never resumed in that
  window. On the hardened worker it resumed without a thread exception.
  Both probes deliberately end the build with a failure. No solve or
  scientific claim comes from this probe.
* **Cancellation and recovery.** [Decision 5](DECISIONS.md#5-separate-durable-stop-intent-from-supervision-health)
  documents the independent stop record, read path, bounded writer waits,
  claim, recovery and fail-closed behavior. The [job tests](test_jobs.py)
  exercise real serial children and actual inherited attempt and activation
  locks. See the controls below.
* **D5.** The owner authorized correction of the contradictory assertion.
  [Qt](../../tests/test_gui_m2.py) retains 2[m] as a blocked draft with
  300[K] applied, accepts 310[K], and shows the tree warning for a saved
  mismatch on reopen. [Service tests](test_commands.py) cover incomplete
  and invalid drafts, strict commit, untouched v1 text, diagnostics,
  blocked preflight, mesh and solve, repair to 20[degC] with 293.15 K
  and v2 interchange. No changes to the editor, scientific tolerances
  or legacy model reader.
* **Documentation.** The sole generated difference was the generator's
  shortened product name in the description. Corrected the [generator](../../tools/capability_ledger.py)
  and ran --write followed by --check. The regenerated page matches the
  accepted page byte for byte. Ledger entries, evidence and qualification
  status are unchanged. Generated schema and ledger projection checks pass.
* **Hosted checks.** [Workflow](../../.github/workflows/source-checks.yml)
  retains the four source/wheel baselines and adds solver-free wire and
  evidence controls to each. Linux runs commands, transactions, authorization,
  idempotency, loopback and D5 before provisioning the checksum-pinned
  Elmer distribution. Offline job and analytical strip tests follow.
  The engineering job is required by the aggregate gate. Only the installer
  step enables online solver provisioning. This suite does not execute the
  entire six-width sweep on each push.

### Fault controls

| Injection | Observed outcome |
|---|---|
| WAL writer for 11 s with a suspended live solver | Same attempt resumed heartbeating and honored stop |
| WAL writer through supervision budget | Local child terminated, interrupted after lock clearance, no result or fabricated user cancellation |
| RuntimeError or SystemExit in monitor during real solve | Owned solver reaped, attempt interrupted, no supported result |
| Stale before or after stop, owner reopen, v1 backfill | Unknown retained the request and blocked a second reservation. A committed stop reached the runner during a writer lock |
| Kill worker while solver suspended, then request stop | Unknown with stop requested, replay returned same receipt, new key and update activation blocked until orphan exit |
| Missing live lock or replaced attempt | No clearance from a missing identity, stale worker could not heartbeat, publish or claim |
| Reaper startup fault after spawn | Replay found one original mesh job, completion remained recoverable |
| Six forced process exits around claim, stop and publication | Interrupted without partial artifact before commit, completed after commit |
| Missing solver module | Failed, native exit code preserved, diagnostics and no output verified, evidence refused |
| Convergence exhaustion, metadata substitution, corrupted archive | Inconclusive claim, rejected field association/unit/frame, quarantine on reopen respectively |

During test development the orphan could exit before inspection when its
output pipe closed. The final fixture suspends it first and kills the
disposable child in cleanup. An early hosted run caught the existing
workflow guard's exact dependency list. It now requires the added job.
Another exposed native exit 0 for the missing module on hosted Elmer
versus 1 locally. The final assertion checks the recorded exit against
native metadata, failed StudyRunner judgment, missing output, diagnostics
and denied evidence. No production success criterion changed.

## Fresh coupled sweep

One new manual workspace, six sequential revisions, two identical submissions
per width, six distinct attempts. Each returned zero and converged. Reopening
verified artifacts, inputs, mesh hashes, report links and convergence records.
All six match the current runtime fingerprint in the [replay](evidence/hardening-sweep.json).
The first five results are historical. Timing covers StudyRunner, with other
qualification workloads running concurrently. Service meshing, publication
and evaluation are separate.

| Width mm | Nodes | Minimum K | Volume mean K | Maximum K | Solver s |
|---:|---:|---:|---:|---:|---:|
| 50 | 37,268 | 322.430711 | 322.750177 | 330.449784 | 60.9 |
| 60 | 44,305 | 318.239388 | 318.514794 | 326.409906 | 81.0 |
| 70 | 52,884 | 315.075961 | 315.318028 | 323.349515 | 134.1 |
| 80 | 60,795 | 312.632326 | 312.848285 | 320.979632 | 202.2 |
| 90 | 68,520 | 310.660826 | 310.856006 | 319.077773 | 206.2 |
| 100 | 77,372 | 309.058000 | 309.236319 | 317.524602 | 280.6 |

The original protocol passed. Seven domains, 50 mm peak above 300 K,
8.019072 K span below 10 K and strictly decreasing volume-weighted means.
Only 50 mm supports the single-case claim. Later rows are individually
inconclusive by design and contribute to the six-point trend. The largest
absolute difference from [tagged native results](evidence/parity.json)
across six widths and four statistics (including nodal mean) was
8.21 × 10⁻¹¹ K. This is a measured difference. No new tolerance.
The unchanged native tutorial and five analytical strip tests passed,
including relative 1e−6 on both changed temperature rises. No experimental
validation, quantified uncertainty or mesh convergence claim. Native
archives stay local. The driver regenerates them with new IDs and timestamps.

## Regression and commit performance

All final local selections passed with no skips. The [inventory](evidence/hardening-tests.json)
records 61 P2 and migration tests, 47 targeted native/Qt checks, 112 core,
129 broader regression tests (five PyVista future warnings) and six native
scientific tests. Counts overlap. The earlier orphan fixture failure is
discussed above.

The [benchmark](benchmark.py) ran twice on Linux x86-64, Xeon E5620,
local ext4, Python 3.12.3 and SQLite 3.45.1. Each run measured 100 direct
warm Vtot commits alternating 20 and 21 mV after separate previews,
with one client and no competing project writer. The first run overlapped
other regression and native solver work. The second ran after those suites.
One-minute host load averages at start/end were 8.88/10.15 and 2.88/3.12.
A benchmark-only Connection subclass timed the original commit method
inside each call, including any WAL sync and automatic checkpoint. No
storage settings changed. Percentiles are median and nearest-rank p95.
Outside time is the paired difference per sample. Percentiles do not add.

| Samples | Commit p50 / p95 ms | SQLite commit p50 / p95 ms | Outside commit p50 / p95 ms | Over 300 ms |
|---|---:|---:|---:|---:|
| [Concurrent](evidence/latency-loaded.json) | 267.6 / 680.8 | 213.3 / 649.1 | 52.5 / 81.5 | 48/100 |
| [After suites](evidence/latency-quiet.json) | 204.6 / 408.2 | 180.3 / 384.3 | 23.7 / 25.1 | 16/100 |

**Deferred gate.** Both p95 values exceed 300 ms. Even eliminating all
application work outside SQLite commit would miss the target on this host.
Removing the monitor's unnecessary writer acquisitions reduces lock contention
during jobs. These measurements do not quantify that change. Retain FULL
synchronization, atomic receipts and under-lock validation. Before promising
interactive performance, repeat on representative storage, trace sync versus
checkpoint time and test writers alongside an active job. No general throughput
or multi-user claim.

## Hosted qualification

[Source checks on 2b32930](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51573217716)
passed all eight jobs. Ubuntu 24.04 Python 3.10/3.12 and Windows 2025
Python 3.12/3.13 passed source, wheel and portable contracts. Documentation,
secret scan and the aggregate gate passed. The [dedicated Ubuntu job](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51573217716/job/159396752068)
passed 30 solver-independent checks and 28 checks with pinned serial Elmer
available. It includes failure injection. The final documentation/evidence
commit has its own Actions run linked from the PR.

## Reproduction

Use the [original Linux setup and offline environment](README.md#running-the-manual-slice)
with a fresh private scratch directory D. Run the [inventory commands](evidence/hardening-tests.json)
from the repository root. Suites overlap. Do not total their counts.
The following commands compare the two worker versions and regenerate the
scientific and performance evidence. The original comparison uses only the
archived Studio package with the current probe. A solver installation must
be discoverable for reservation. Do not run Python with assertions disabled.

```bash
mkdir "$D/original"
git archive c8c8a0727cc87badc56f2fdcbb5dbb960eda60c3 studio | tar -xf - -C "$D/original"
PYTHONPATH="$D/original:$PYTHONPATH" python3 experiments/p2/contention.py "$D/before"
python3 experiments/p2/contention.py "$D/after"
python3 tools/capability_ledger.py --check
python3 -m experiments.p2.schema --check
python3 experiments/p2/qualify.py "$D/sweep"
python3 experiments/p2/replay.py "$D/sweep" --compare
python3 experiments/p2/benchmark.py "$D/latency"
```

## Retained boundaries and owner gate

This is the local Linux serial busbar service. The Python, CLI and loopback
manual routes use the same validated commands as authorized proposals.
Manual work requires no model provider. Windows contract coverage does
not qualify workspaces, native service execution, process inheritance or
archive ingestion there. No macOS, MPI, production packaging, remote host,
untrusted same-account workspace, production browser or visual fidelity
qualification. Historical wheel and Qt/CLI comparisons retain their original
scope. Unresponsive native code or filesystem operations have no guaranteed
wall-time bound. Preserve and investigate unknown attempts with lost locks.
Never force a retry from elapsed time or process identity.

All [P1 workflow commitments](../p1/PARITY.md) and [migration gates](../p1/MIGRATION.md)
remain in force. One eventual Web/WASM frontend serves browser and desktop.
Qt/PyVista remains the transitional reference. Full manual operation,
professional configurable workspaces, CAD and stable selections, visualization,
scientific analysis and persistent research report composition remain mandatory.
The current chart/table and proposal records establish narrow contracts.
The full editors, visual qualification and general migration remain future work.
No P3 work, merge, release, deployment or production update change.
