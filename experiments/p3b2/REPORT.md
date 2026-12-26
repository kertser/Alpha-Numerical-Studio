# Scientific review candidate · 26 December 2026

[Draft 21](https://github.com/kertser/Alpha-Numerical-Studio/pull/21) · [Owner walkthrough](README.md) · [Protocol](PROTOCOL.md) · [Parity and roadmap](PARITY.md)

Independent scientific, architecture, security and owner review remain open.
Results below are numerical controls on this host. There are no experimental
observations, uncertainty bounds or claims of design fitness.

## Baseline and qualification environment

* Origin is kertser/Alpha-Numerical-Studio over SSH. The main branch and
  peeled alpha-numerical-phase-3-p3b1 checkpoint were both
  `1eca420c2fc27155503a8871fc940a8f7bf119bd`. The tag object was
  `9693b2a9c4d9379346baee9a188b057d41cd2864`. The checkpoint and PR 20
  head `68bb9873e4ca8755bedca62c6282b85654e676d7` shared tree
  `7364bc12746bb0c7eb240d196e080590d43c97c9`. Full Git integrity check
  passed. The new branch started clean in a dedicated worktree at the
  checkpoint. The old local main, recovery tree, other checkouts, original
  AI_GUIDELINES and historical checkpoints were left in place.
* Reviewed the current engineering instructions, original design inputs and
  accepted P1–P3B1 records against the native and service paths. The new
  [decisions](DECISIONS.md) explain where the P2 tutorial assumptions end.
  The original proposals grant no new solver or dependency scope.
* Linux Mint 22.3 x86-64, four online Xeon E5620 logical CPUs, about 23 GiB
  RAM reported by the OS. Host-managed /usr/bin/ElmerSolver 26.2, one process
  and two OpenMP threads, Gmsh 4.15.2, Python 3.12.3, NumPy 2.5.5, VTK 9.7.2,
  PyVista 0.49.3, Node 22.23.5. Native binary and implementation hashes are
  in the run records. CalculiX and OpenFOAM 13/14 were present and outside
  the execution scope. The isolated review installation verified VTK assets.
  No change to production packaging or runtime dependencies.
* Local tests ran under concurrent scientific and browser workloads. These
  are individual observations with variable contention. They do not establish
  a capacity rating. No physical GPU, VRAM or client power measurements.

## A · Conduction

[Three native cases](evidence/heat.json) and [candidate readback](evidence/heat-review.json).
Both model authoring and mesh generation started from a blank CAD workspace.
The verifier evaluates the independent affine profile at every native node,
integrates end flux with outward normals and compares the mesh series.

| Maximum mm | Nodes | Tetrahedra | Max error K | Inlet W | Outlet W | Net W | Gmsh s | Mesh job s | Solve job s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 513 | 228 | 4.38e−12 | −0.400000 | 0.400000 | 3.58e−13 | 0.095 | 3.46 | 6.14 |
| 5 | 2,035 | 1,014 | 7.96e−12 | −0.400000 | 0.400000 | 1.14e−12 | 0.155 | 2.72 | 10.22 |
| 2.5 | 11,576 | 6,676 | 1.72e−11 | −0.400000 | 0.400000 | 2.08e−12 | 1.139 | 4.04 | 21.52 |

Outlet power spread was below 7e−13 W. All three controls passed. Reproduction
of a linear solution does not measure convergence order for curved solutions.

![Local temperature on the 5 mm case](evidence/local-temperature.png)

## B · Coupled conductor

The Service editor created the 14 geometry operations, two library snapshots,
two interfaces, three contact and cooling inputs, coupling, sizing and study.
The separate reference builder only supplies the oracle and reference contact
locations to the harness. The project never enters tutorial ingestion. Width
changes rebind four feature supports and all five physical assignments.
Each case checks ordered geometry signatures, all native node coordinates,
grouped quadratic bulk and face connectivity, and non-comment SIF lines
including restart settings. Stored volume means are compared with the
[pinned P2 series](../p2/evidence/hardening-sweep.json). The nodal average
is recorded separately. Copper and titanium conductivities are 5.998e7 and
7.407e5 S/m, with thermal conductivities 400 and 7.5 W/(m K).

| Width mm | Nodes | Elements | Minimum K | Volume mean K | Maximum K | Δ from P2 K | Gmsh s | Mesh job s | Solve job s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 37,268 | 20,889 | 322.430711 | 322.750177 | 330.449784 | +8.527e-13 | 3.47 | 6.49 | 85.98 |
| 60 | 44,305 | 24,846 | 318.239388 | 318.514794 | 326.409906 | -3.979e-13 | 5.51 | 10.54 | 153.87 |
| 70 | 52,884 | 29,789 | 315.075961 | 315.318028 | 323.349515 | +8.129e-12 | 6.46 | 10.94 | 219.58 |
| 80 | 60,795 | 34,279 | 312.632326 | 312.848285 | 320.979632 | +3.729e-11 | 4.34 | 7.58 | 237.44 |
| 90 | 68,520 | 38,718 | 310.660826 | 310.856006 | 319.077773 | -8.299e-12 | 3.65 | 5.99 | 318.65 |
| 100 | 77,372 | 43,767 | 309.058000 | 309.236319 | 317.524602 | -6.332e-11 | 4.54 | 7.55 | 281.48 |

[All six native attempts](evidence/widths.json) passed the ordered series
control. The 50 mm span was 8.019072 K and the peak exceeded 300 K. All
seven domains were present. Every successive volume mean decreased.
The maximum absolute difference from the pinned means was
6.332e-11 K. There is no added pointwise tolerance.
Only 50 mm has an individual positive finding. The other five individual
findings remain inconclusive under protocol 1.

The complete run used the fixed b5525b2 implementation. The 44b8ee9 harness and 558e175 reader
subsequently [checked the six original archives](evidence/widths-review.json)
against the recorded decks, inputs, mesh and native point arrays, including the
added constraints on disconnected solids. The six original runs retain their
implementation fingerprints. No final-code six-width rerun is implied.
Across 82 new model commits the median was 377 ms and p95 was
622 ms. Reopening took 1.070 s.

[Construction](evidence/busbar-coupled.png) · [Assignments](evidence/busbar-assignments.png) ·
[Mesh](evidence/busbar-mesh.png) · [50 mm result](evidence/busbar-temperature.png) ·
[Reassignment](evidence/reassign.png) · [60 mm replay](evidence/history.json)

The revised workbench reran 50 and 60 mm from ordinary GUI operations.
Both mesh hashes and normalized decks matched the corresponding service
runs. The 60 mm edit and reassignment moved the model from r28 to r39.
The mean changed by -4.235383 K.
The CLI and Python service returned identical scientific projections and
attempt records after reopening [local heat](evidence/local-parity.json),
[SSH heat](evidence/ssh-parity.json) and [coupled history](evidence/coupled-parity.json).

![Comparing the two solved revisions](evidence/comparison.png)

## C and D · Cross-discipline controls

* [Laminar channel](evidence/channel.json) passed. Point velocity uses three
  Cartesian components in m/s. The outlet peak was 0.001494972 m/s versus
  0.0015. Integrated inlet and outlet mass flows were both 0.00996094 kg/(m s)
  versus 0.01. Their signed difference was −4.34e−17 kg/(m s). Elmer mechanical
  pressure has the outlet as its reference. The measured nodal mean drop was
  0.0237476 Pa. No independent pressure accuracy bound was claimed.
* [Plane stress rod](evidence/rod.json) passed. Mean axial tip displacement
  was 4.999999999999409e−6 m against 5e−6 m. The axial stress range was
  999999.9999998092 to 1000000.000000061 Pa against 1 MPa. Boundary checks
  cover the fixed end, rollers and loaded end. Native XX, YY, ZZ and XY arrays
  form the recorded tensor subset. Absent components were never filled in.
* [Particle tracking](evidence/tracks.json) used the existing mesh-field
  fixture with analytic unit translation. Both particles exited on boundary
  2 after 0.9 and 0.8 s. Each trajectory has its own time sequence and
  position field, a native CSV hash and a mesh reference. This control uses
  prescribed velocity and has no Elmer flow validation claim.

## Interpreting a result

Model validity covers dimensions, geometry review and necessary constraints.
Backend compatibility additionally requires the admitted formulation, native
mesh and installed binding. Execution outcome, exit code, observed convergence
and diagnostics remain separate. Verification belongs to the named controls
above. Other results display **Verification not evaluated**. Physical validation
remains unknown for every case. A completed job or a plausible colour map
cannot promote an arbitrary model.

## Timings, browser evidence and recovery

The command samples use monotonic time around Service.execute. Replays have
their own populations. Solve and mesh times include submission, replay and
polling. Reopen includes the first snapshot. The heat project had 12 distinct
commits, median 213 ms and p95 547 ms. It reopened in 0.135 s. The pre-existing
P2 300 ms p95 gate remains open. FULL durability was preserved.

[Cancellation trace](evidence/monitor.json) used a real 1 mm mesh attempt.
Receipt took 109 ms. Retrying, closing and reopening took another 144 ms.
The owner observed queued, running, stopping and cancelled. Acknowledged
termination with no published asset took 13.41 s from the request under load.
A running mesher can take time to reach a safe return. Reconciliation retains
uncertain leases. No PID-based cleanup or premature success was added.

Sandboxed headless Chromium 161.0.8219.4 used SwiftShader. The SSH case used a
disposable loopback OpenSSH server, pinned host key, key-only authentication
and the normal remote launcher. The test listener was stopped and temporary
private keys removed. Scale 2 is an emulated device scale. Loopback timing
cannot predict a remote network. Request sizes below are measured response
body bytes. Durations include scene creation. Arrow samples measure a browser
action to changed draw counter. They are not frame rates.

| Browser run | Mesh bytes / ms | Temperature bytes / ms | Median edit ms | Median arrow ms | Max arrow ms |
|---|---:|---:|---:|---:|---:|
| [Heat local 1×](evidence/local.json) | 92,251 / 512 | 109,219 / 159 | 1,042 | 122 | 2,214 |
| [Heat SSH 2×](evidence/ssh.json) | 92,251 / 380 | 109,219 / 71 | 1,008 | 337 | 2,185 |
| [Coupled 50 mm local 1×](evidence/coupled.json) | 1,552,197 / 727 | 1,851,029 / 478 | 923 | 507 | 1,891 |

Four arrow samples per initial temperature scene show long tails. Both heat replays
reported a 16 MiB heap counter. This is neither total browser memory nor VRAM.
[SSH computational mesh](evidence/ssh-mesh.png) · [SSH result](evidence/ssh-temperature.png)

## Local and hosted inventory

[Per-test names, durations and outcomes](evidence/tests.json) cover 213
distinct Python tests across runs, plus 32 frontend tests. Overlapping reruns
are counted once in that total. Local invocations used the environment in the
[walkthrough](README.md).

```bash
python -m pytest -q experiments/p2/test_commands.py experiments/p2/test_contracts.py experiments/p2/test_local.py experiments/p3a/test_host.py experiments/p3a/test_shortcut.py experiments/p3b1 tests/test_selection_provenance.py tests/test_step_import.py tests/test_gui_m2.py
python -m pytest -q experiments/p2/test_jobs.py
python -m pytest -q tests/qualification tests/test_tutorial_busbar.py tests/test_pipeline.py tests/test_particles.py tests/test_solid_dynamics.py
python -m pytest -q tests/test_particles.py::test_parquet_export_round_trip
python -m pytest -q experiments/p3b2 experiments/p2/test_contracts.py experiments/p2/test_jobs.py::test_monitor_exit_stops_own_solver_without_success
python -m experiments.p2.schema --check
python tools/capability_ledger.py --check
python -m pip check
(cd web && npm test && npm run build)
```

The regression group passed 115 tests. The supervisor suite passed 23 on
rerun. The native group passed 65 and skipped Parquet. The skipped check
passed with the existing CI PyArrow dependency isolated in a test-only
directory. The focused candidate group passed 15 including both monitor-loss
variants. Warnings included PyVista future defaults, JUnit record properties
and bundler module directives. Schema, TypeScript, frontend build, dependency
and generated backend ledger checks passed.

[Initial hosted checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51961773230)
passed all eight jobs on 6e974fd. The draft checks tab is authoritative for
subsequent pushes. Hosted Linux also runs the unchanged P2 jobs and analytical
strip, P3B1 visual replays and the new empty-project heat exercise. The larger
six-width reconstruction and authenticated SSH exercise are local checks.

## Failures retained for review

* A first deck comparison omitted the reference restart option. It failed
  equivalence and was discarded. The oracle now uses StudyRunner's actual
  setting. Earlier long-running local drivers were interrupted. Editing live
  code also broke one 80 mm worker import and a browser submission. None of
  those trials establish a passing width. The replacement series uses a fixed
  source archive. The worker now verifies its implementation again before
  publishing prepared results.
* A service-only archive lacked the matching scene projection. A later cleanup
  removed a required units import and caused six test failures and browser
  errors. The integrated tests passed after restoring the dependency.
* One monitor-loss trial returned unknown instead of interrupted. That trial
  failed its existing assertion. The lease reconciliation distinction is
  safety-relevant. The exact timing cause was not established. The full
  rerun, focused rerun and initial hosted check passed without relaxing the
  assertion or changing lease handling.
* A raw filesystem copy was refused by the location check. Browser testing
  also found a property reply taking focus from Study. Tabs now wait for
  the first property response. A parallel screenshot capture timed out under
  CPU load. The independent browser runs use sequential capture.
* The successful coupled and history replays each logged one HTTP 400
  during CAD construction. The original console logs did not identify those
  requests. A separate instrumented CAD replay reproduced an inactive
  build-activity request after construction. All saved edits, the historical
  read, new mesh and new solve were observed. No page exception was recorded.
* The launcher initially rejected NPZ downloads. A focused transport test
  reproduced this. The managed save path now recognizes only a run ID plus
  SHA-256 basename for a mesh and checks the bytes and size before exclusive
  creation in the existing private export directory. The [download replay](evidence/mesh-download.json)
  compares the saved file with the sealed job artifact. The prior graphics
  captures predate the download fix.

## Open review gates

Review command admission, exact membership on edited parts, per-region
constraints, mesh reuse, native metadata and evidence integrity independently.
Review resource bounds, parser isolation, remote ownership, CSP and supervisor
recovery separately. Existing CAD limits remain in force. No external CAD
asset reaches the science worker. No change was made to TUF, installers or
the production channel. Physical display and real remote network performance,
the deferred durability latency gate, manual owner review and independent
security and scientific sign-off remain open. The [scope register](PARITY.md)
lists deferred science, window and document work.
