# P3B2 recovery and qualification · 26 December 2026

**Draft for independent review and manual owner acceptance.** No checkpoint or production update.

[Start on Linux or Windows](START.md) · [Owner issues and limits](register.md) · [Material inventory](library.md) · [MPI and lease investigation](LEASE.md) · [Owner walkthrough](../README.md) · [Draft 21](https://github.com/kertser/Alpha-Numerical-Studio/pull/21)

## Identity and scope

Use application pin `41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47`. This report and its verification scripts follow the application commit. The GitHub PR records the publication SHA and hosted checks.

The [recovery log](recovery.log) includes 38 verified checksums, six remote checkpoint tags and their peeled ancestors. The published development tip was `bba8a74f7ea111a44bc277f337ce87f80d0aa219`, also the bundle prerequisite. Used review-candidate.sh --checkout-only for an independent checkout. The bundle tip `72d4d96515abd1956bb02e8814701489fec2441c` and independent replay of all twelve patches both yielded tree `b545325849c64015444494f481d1e2d340d1d67b`. Original workspaces and recovery files remain in place.

The six-width process began on `0d75e271fb673fe4c68c79e3ae096573af98f12a`. During that process the importer, browser and tests changed. All native code, service, solver inputs, protocol and scientific harness remained byte-identical through the application pin. Each receipt records the implementation digest, packages and solver binding. The final reader reloaded all nine runs and checked revision hashes, convergence, status, field descriptors, samples and native integration. The saved [audit](audit.py) links the three independent sets of records by actual mesh digest, run and implementation. The GUI tests use separate projects.

## Native measurements

The [protocol](../PROTOCOL.md) and [tutorial criteria](../../p2/PROTOCOL.md) are unchanged. Gmsh 4.15.2 and host Elmer 26.2 ran on Linux x86-64, one serial process with two OpenMP threads. No new solver tolerances. These are numerical controls. Experimental validity and uncertainty remain unknown.

| Block maximum size (mm) | Quadratic tetrahedra | Maximum absolute error (K) | Net outward power (W) |
|---:|---:|---:|---:|
| 10 | 228 | 6.20e-12 | 6.13e-13 |
| 5 | 1,014 | 7.79e-12 | 1.07e-12 |
| 2.5 | 6,676 | 1.46e-11 | 1.90e-12 |

All nodes reproduced the affine solution within 1e-5 K. End powers met −0.4 and +0.4 W within 1e-5 W, with outlet spread below 5e-13 W. [Heat attempts](heat.json) · [Reopened fields](heat-review.json) · [Input audit](inputs/heat-inputs.json)

| Busbar width (mm) | Tetrahedra | Volume mean (K) | Difference from pinned P2 mean (K) |
|---:|---:|---:|---:|
| 50 | 20,889 | 322.750177089 | +7.3953e-11 |
| 60 | 24,846 | 318.514794436 | +1.0914e-11 |
| 70 | 29,789 | 315.318027780 | −6.3778e-11 |
| 80 | 34,279 | 312.848284935 | +4.6498e-11 |
| 90 | 38,718 | 310.856006486 | +2.0634e-11 |
| 100 | 43,767 | 309.236318845 | −6.7303e-11 |

All six converged in order with seven domains and strictly decreasing volume means. At 50 mm the maximum was 330.449784 K and the span was 8.019072 K. The single-case check applies only to 50 mm. Its other five entries remain inconclusive as specified. The separate series criterion passed. The native receipts retain their original verification labels.

[Busbar attempts](widths.json) · [Reopened fields and controls](widths-review.json) · [Input audit](inputs/coupled-inputs.json) · [Recovered assignment and normalized deck comparison](comparison.json)

The harness checked boundary signatures, exact nodes, bulk and boundary connectivity, material snapshots, coupling, terminal, grounds, convection and normalized solver input against the native tutorial. Both Copper and Titanium beta-21S retained their original property values. All nine normalized deck digests and assignments match the recovered records. Each prior result remains historical at the original revision.

* [Channel](fields/channel.json) peak 0.001494972 m/s, inlet and outlet 0.00996094 kg/(m s), pressure drop 0.0237476 Pa. The 1% controls passed.
* [Rod](fields/rod.json) tip 5e-6 m, stress 1 MPa. Both relative errors were below 1e-4.
* [Particles](fields/tracks.json) retained separate trajectory identities, outlet times 0.9 and 0.8 s, monotonic time and finite positions and velocities.
* [Disconnect and cancellation](monitor.json) recovered the original mesher receipt, observed stopping then cancelled, and published no result. A different [monitor-loss probe](LEASE.md) distinguished uncertain ownership from interruption.

## Rendered evidence

Chromium 161 ran sandboxed with software rendering. Screenshots below come from the application. Inspector state, assignments and native results were checked separately. The desktop selector used Tk on Xvfb. The selector capture at f96e4db predates the expression correction. The wizard and refinement replay ran with the final UI from 4af75f8. The coupled, CAD interaction, heat and paired SSH results use the final UI and harness.

| Exercise | Review images and records |
|---|---|
| Managed local and SSH projects | [Wizard](wiz.png) · [Close](project-menu2.png) · [Reopen](reopen3.png) · [Profile](tunnel2.png) · [Switched project](remote.png) |
| Parameters, expressions and navigation | [Enter and rows](ux-img/parameters.png) · [64-row filter](paste-filter.png) · [Undo](paste-undo.png) · [Completion](ux-img/expression.png) · [18 checks](ux-img/interaction.json) |
| Single tree and settings | [Wizard ready](owner1/wizard-ready.png) · [Preflight](owner1/incomplete.png) · [Convection](owner1/convection.png) · [Floating inspector](owner1/floating.png) · [Replay](owner1/owner.json) |
| Materials | [Optical reference](owner1/spectrum.png) · [Override](owner1/override.png) · [Copper](v4/copper.png) · [Assignments](v4/assignments.png) |
| Computational mesh | [Refinement](owner1/local-size.png) · [Cell](owner1/cell.png) · [Stale](owner1/stale.png) · [Cancel](owner1/cancelled.png) |
| Heat | [Study menu](heat-img/study-menu.png) · [300 K volume mean](heat-img/temperature.png) · [Interactions](heat-img/heat.json) · [Service parity](block-parity.json) |
| Busbar | [Construction](v4/sketch.png) · [Mesh](v4/mesh.png) · [Temperature](v4/temperature.png) · [r28 to r39 comparison](v4/comparison.png) · [First solve](v4/coupled.json) · [History](v4/history.json) · [Service parity](bus-parity.json) |
| SSH | [2× menu](remote-img/study-menu.png) · [2× result](remote-img/temperature.png) · [Interactions](remote-img/heat.json) · [Service parity](remote-parity.json) · [Reconnected attempt](tunnel-history.png) · [Identity](ssh.log) |

Early rendered runs exposed a lost Apply click after selection blur, boundary defaults shown at domain level, completion covering Apply on an exact Vtot, and Chromium declining the desktop close command. Corrected these and repeated the affected paths. One capture timed out during heavy load. Only the screenshot budget was extended. A late activity request also returned HTTP 400 during [heat](browser.log). The replay completed with a matching field. This warrants follow-up. The [remaining owner checks](register.md) include layout and discoverability.

A repeat on 0fce43f timed out on the first DOM match for cancelled. The [trace](cancellation.log) shows a hidden attempt option before the visible status. The application displayed the cancelled state. The replay now requires both the visible status and the matching selected option. [Corrected replay](owner1/stop-repeat.json) · [Cancelled attempt](owner1/stop-repeat.png). Only the test and review evidence changed after 0fce43f.

The 300 ms commit p95 target remains unmet. Heat had 12 commits with median 191 ms and p95 391 ms. Busbar had 82 commits with median 400 ms and p95 715 ms. Browser edit p95 was 2361 ms for heat and 2819 ms for the initial coupled construction. These include rendering and contention. No isolated speedup is established.

## Connections and regression coverage

The [manager](manager.log) created separate local identities and an SSH project, then staged the recovered commit with setup in a separate installation. The Linux client used an isolated key-only OpenSSH server on loopback with strict host verification, no agent forwarding and private profiles. [Matched versions](pair.log), [dirty local and SSH refusals](dirty.log), [host key rejection](trust.log), [wrong candidate and active simulation refusals](activation.log) and [activation and rollback](roll.log) are recorded separately. The rollback exercise changed a test profile only. The older installation opened qTunnel at revision 11 and rollback restored 41a2756 with the same project and revision. The launcher reports both commits. Compatible different commits can be displayed together. A server differing from its profile pin is rejected. Coordination remains necessary around activation. No production trust or release paths were used.

The 2× SSH run used a fresh project. A separate replay deliberately disconnected during the tutorial solve, resumed one job and verified the historical result after a model edit. Loopback cannot establish off-host latency, Windows desktop behavior or hardware DPI. No test keys are distributed.

[Python results](regressions.json) cover 414 distinct tests including all 44 previously reported problems. Service, command, local, CAD, geometry and selection tests passed (137), as did job tests (23). The scientific, dynamics, particle and optics group passed 119 and initially skipped two optional cases. Both then passed in a dedicated environment with optional dependencies installed. A target-only install had left the MCP subprocess without dependencies. The domain error exercise emitted a square-root warning. An additional 133 tests on 0fce43f passed, covering the native property repository and its GUI, unit and study semantics, recovery, scaling, results, updates and the capability ledger. The [35 browser-side unit tests](npm-final.log), frontend type check and build, capability ledger, schema and generated type comparison passed. Vite emitted nonfatal directives and bundle-size warnings. Hosted results are recorded against the final SHA on the PR.

## Reproduce

Use a checkout containing this report for the audit scripts. The application pin predates this evidence folder. Start at repository root.

```bash
set -e
(cd experiments/p3b2/recovery && sha256sum -c SHA256SUMS)
python3 experiments/p3b2/recovery/audit.py
git diff --exit-code 0d75e271fb673fe4c68c79e3ae096573af98f12a 41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47 -- studio experiments web/host.py web/scene.py
```

Run the [repeatable checks](../README.md#repeatable-checks) with fresh directories. Keep the environment exports. For additional visible interactions use the following from the root of the checkout containing this report.

```bash
export STUDIO_HEADLESS=1
out=$(mktemp -d)
node web/qualify-cad-ux.mjs "$out/cad" "$out/cad-img"
node web/qualify-owner.mjs "$out/wizard" "$out/wizard-img"
node experiments/p3b2/recovery/paste.mjs "$out/sheet"
npm --prefix web test
npm --prefix web run build
python tools/capability_ledger.py --check
python -m experiments.p2.schema --check
```

For the disconnect test use `node web/qualify-ssh.mjs ALIAS /absolute/server/checkout /private/server/parent "$out/disconnect.png"` with a disposable workspace under a prepared private parent. See [lease reproduction](LEASE.md). The raw project databases and solver output trees stay outside Git. The disposable SSH listener was stopped and its temporary private keys removed. JSON reports preserve runtime and artifact fingerprints. Original failed runs and current results remain distinct.
