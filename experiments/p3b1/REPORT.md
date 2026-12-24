# P3B1 engineering report · owner review

Start with the [current semantic integrity report, owner walkthrough and screenshots](SEMANTICS.md). The latest review supersedes the original shared-patch visibility policy, three-mode tree and open-only clipping. The original OCC fragment topology, solver protocols and tolerances remain in force. See the [desktop and CAD refinement](REFINEMENT.md). See the [professional CAD amendment](AMENDMENT.md) for the updated UI, additional runs and outstanding owner checks. The measurements below describe the earlier draft.

**The CAD migration is partial and awaits independent and owner review.** No release, merge or capability promotion. [Run examples A–D](README.md) · [Protocol established before comparisons](PROTOCOL.md) · [Parity and open gates](PARITY.md) · [Architecture and scoped P3B2 proposal](DECISIONS.md)

Review on 24 December 2026 from P3A tag `alpha-numerical-phase-3-p3a`, commit `5858c3cac4dad921d5a9383ddb452a4482f75090`. The isolated branch is `phase3/p3b1-cad`. The active scientific and engineering sources were frozen for the final comparison at `3bd14391047bc81b7cdea56465d2350ceadf0347`. Subsequent review changes concern tests, evidence, documentation and presentation.

## Gmsh compatibility finding

The owner supplied upstream commit `5d359b6137526cfc89310c397bef01c3b17136f4`. It reports Gmsh 5.0.0 losing volumetric regions on IGES surfaces and STEP solids with cavities, and shutdown failures on Windows. This review used Linux 4.15.2 throughout CAD qualification. It did not reproduce those upstream 5.0.0 failures or test Windows process shutdown.

* The prior exclusion for 5.0.0 on Windows left the next major admissible elsewhere. Package metadata, direct requirements and the archived installation example now specify `gmsh>=4.11,<5` on every platform. The packaging lock and Linux review manifest already pin 4.15.2. The engineering CI job explicitly installs that version. The lower bound describes dependency policy. Only 4.15.2 has this review evidence.
* In the isolated review environment the distribution version, Python module version, Gmsh API version and loaded native library's General.Version each reported 4.15.2. Dependency consistency passed. No wholesale upstream changes were imported.
* A fresh 4.15.2 worker could fail to set the target unit when its very first OCC exchange was IGES. The worker initializes the exchange drivers using one trusted temporary point STEP, deletes the file and clears the model before restricting file access and reading the actual input. The regression cases launch fresh workers. This workaround is confined to this evaluation path.
* In IGES region recovery the native temporary enclosing box could leave 12 loose edges and eight vertices. Removing the box recursively after fragmenting the regions clears its unused topology. The touching-body case now checks exactly 20 edges and 12 points. All native entity owners are checked. The existing repair fallback for cavities remains in place.

### Cavity and surface regressions

These are real OCC-generated files. The [import record](evidence/import-reference.json) includes byte counts, source digests, repair messages, expected and measured volumes, assignment digests, signatures by level, incidence digests and saved numbers. Regenerated file digests can vary with exchange metadata. Byte preservation is tested within each run.

| Source in mm | Domains | Boundaries | Edges | Points | Measured volumes in mm³, rounded |
|---|---:|---:|---:|---:|---|
| STEP sphere, two internal balls removed | 1 | 3 | 9 | 6 | 522.551578 |
| STEP 10 mm box, 2 mm void | 1 | 12 | 24 | 16 | 992 |
| IGES separate boxes | 2 | 12 | 24 | 16 | 64, 64 |
| IGES touching boxes | 2 | 11 | 20 | 12 | 64, 64 |
| IGES nested surfaces | 2 | 12 | 24 | 16 | 8, 992 |

The spherical STEP repair attempted sewing and would have lost the solid. The native fallback retained the cavity geometry and returned a diagnostic. For IGES, a closed surface carries no material-side designation. A nested region is an independently enclosed volume. Comparing the two box cases as though both represented one empty cavity would be incorrect. With repair disabled the surface model has zero 3D domains. The service rejects it as a solid. Existing native checks keep their original tolerances, including the spherical and IGES relative tolerance of 1e-6 and box-void relative tolerance of 1e-9.

For each file a direct native model assigned Copper to domain 1 and a 300 K temperature condition to the boundaries. After archive save the original input was moved away. Reopen required the embedded bytes, both selections including their stored signatures, object membership, all numbers, all native signatures and both adjacency directions to match. A separate CAD workspace used the same bytes, compared the native inventory and owning feature, saved domain and boundary sets and verified unchanged mappings on restart. The material and temperature checks run in native Studio. No physics editor is exposed in CAD.

## A · Empty-project reconstruction

The [browser driver](../../web/qualify-cad.mjs) used the manual controls. The [closed-project verifier](verify_browser.py) checked that revision 1 had no component, followed by component creation, the parameter table, fourteen insertions and one saved set. It rebuilt the browser-authored revision 18 and separately invoked the native reference builder. No final tutorial model was loaded into the authoring project.

| Comparison | Observed |
|---|---|
| Native membership | 3 resulting objects, 7 domains, 43 boundaries, 84 edges and 52 points |
| Global envelope, mm | x approximately 0 to 105, y −50 to 0, z −5 to 100 |
| Volume | 4.964170314567943e-5 m³ summed over the seven domains |
| Contact faces | 7, 14 and 43, each approximately 1.13097335529233e-4 m² |
| Geometry definitions | Same order, tags, property expressions, sketch coordinates and native dependency edges |
| Frames and topology | All three work-plane frames, per-entity bounds and SI measures within protocol A. Native numbers, signatures, object membership and upward/downward adjacency agree |

[Recorded bounds, frames, areas and volumes](evidence/geometry.json) · [Sketch](evidence/sketch.png) · [Final model](evidence/busbar.png) · [Cyan contact picks](evidence/contacts.png)

## B · Independent CAD workflow

The [second construction](evidence/independent.png) was authored via the SSH workbench. The [native tests](test_cad.py) also checked the isolated block, a through-hole, a 5 m translation, analytical volumes at widths 2 and 3 m, valid and rejected reorders, 2D renumbering, loss after owner deletion and tag reuse, compensation and stale assignments. A negative width caused build failure. The previous packet remained available by its historical address. Global edge selection was checked by the resulting fillet and chamfer volumes and the requirement to rebind after changing the upstream block.

The [additional palette tests](test_palette.py) compared five separated solids to direct native construction, checked 0.5 m³ intersection, 1.5 m³ fused union and three equal 0.5 m³ partitions, a four-body transform sequence, 3π m³ revolution and curve-loop conversion. These examples cover the stated cases only.

## C · Two-body input

A separate [manual import](evidence/import.png) in mm geometry uploaded and retrieved identical 32,572-byte STEP content. After a 2 mm move the first box spans x from 2 to 12 mm. Native checks required two 10 mm cubes totalling 2e-6 m³, repair metadata, topology after copy and directory relocation, and exact saved bytes. Short extensions and BREP also passed. Missing input, malformed content, post-storage corruption, oversized upload, wrong checksum, out-of-order offsets and count quota are covered. Failed builds leave the prior display available. Referenced assets remain in the private workspace. Native diagnostics can reject a file even when its checksum is valid.

## D · Scientific regression

The existing [P3A browser workflow](evidence/coupled-browser.json) completed all 26 checks. It exercised a physical parameter edit and undo, floating and redocking the view, reload, an inspection mesh, real solver cancellation, one completed coupled solve, sealed result reopen and evidence evaluation. The 50 mm solve converged with 37,268 nodes and 20,889 quadratic tetrahedra. Recorded minimum, maximum and volume mean were 322.4307113012, 330.4497835372 and 322.7501770886 K. Individual protocol 1 verification passed. There were no recorded page errors, CSP violations or external page requests.

The [six-width replay and comparison](evidence/coupled-series.json) passed the original series check. The first exploratory run overlapped source edits and had three source fingerprints. It was excluded from this table. A new private workspace was run with fixed implementation digest `75c26ce44cd3dfe611c225f057742ac75f4aa4d2b4875143ce0f7ee07b4797ee`. The existing replay tool reopened the six sealed artifacts, verified mesh and input hashes, checked convergence against the stored solver logs, and compared node counts and quantities with the [independent native reference](../p2/evidence/parity.json). All six solver returns were zero and all converged. The largest observed absolute difference across minimum, maximum, volume mean and nodal mean was 1.138e-10 K. That difference is descriptive only.

| Width mm | Nodes | Minimum K | Maximum K | Volume mean K | Individual verification |
|---:|---:|---:|---:|---:|---|
| 50 | 37,268 | 322.43071130 | 330.44978354 | 322.75017709 | pass |
| 60 | 44,305 | 318.23938790 | 326.40990619 | 318.51479444 | inconclusive |
| 70 | 52,884 | 315.07596142 | 323.34951534 | 315.31802778 | inconclusive |
| 80 | 60,795 | 312.63232638 | 320.97963249 | 312.84828493 | inconclusive |
| 90 | 68,520 | 310.66082589 | 319.07777290 | 310.85600649 | inconclusive |
| 100 | 77,372 | 309.05799964 | 317.52460202 | 309.23631885 | inconclusive |

The 50 mm case exceeds 300 K with a spread below 10 K. The volume mean strictly decreases across all six widths. Only the reference width supports the individual claim. The other five rows remain individually inconclusive under the existing protocol. The separate native tutorial sweep and qualification controls also passed. No accepted scientific tolerance was changed. This is numerical regression evidence. Experimental physical validation, quantified uncertainty and mesh convergence remain outside these claims.

## Performance and interaction

Linux Mint 22.3 x86-64, Intel Xeon E5620, Python 3.12.3, Gmsh 4.15.2, Node 22.23.5, Chromium 161.0.8219.4, VTK-Wasm and ANGLE SwiftShader. The browser runs used a 1536 × 990 viewport. The machine also ran solver and regression work. These are short, loaded observations on real workbench controls. Latencies include Playwright dispatch and waiting. A tree sample covers locating a node and, for containers, opening its palette. Edits include validation, durable save and UI acknowledgement. Selection timing waits for the worker frame with the requested highlight count.

| Profile | Tree median ms (n) | Edit median ms (n) | Pick median ms (n) | First F8 response / displayed ms | First final packet bytes / ms |
|---|---:|---:|---:|---:|---:|
| [A · local](evidence/busbar.json) | 321 (15) | 1,074 (17) | 629 (6) | 2,592 / 2,601 | 251,098 / 16.2 |
| [B · SSH](evidence/independent.json) | 256 (6) | 919 (7) | 519 (6) | 1,460 / 3,295 | 83,136 / 7.5 |
| [C · local](evidence/import.json) | 201 (3) | 873 (5) | 728 (6) | 1,499 / 3,367 | 23,774 / 11.2 |

For A, the five native prefix responses took 1,026–1,751 ms. The first local sketch reached the screen at 3,370 ms including cold renderer initialization. Timings start at the action. Display time is cumulative, so adding response and display times would double count. Transfer is reported by Chromium from request to response end. C also transferred the original 32,572-byte file. No browser approximation was timed as a native construction.

The separate [interaction record](evidence/interaction-loaded.json) is from an independent copy of A during scientific and regression work. Eight feature/property switches had a 932 ms median. Entering a new extrusion draft took 536 ms from rebuild initiation while the build control still showed cancellation. The draft survived completion. Twelve small camera changes took a median 389 ms including a median 124 ms worker frame. Twelve highlight changes took a median 870 ms. The load, repeated identical build and cancelled build used one canvas and just one binary scene request. Camera pose survived all twelve picks. The previous scene remained after cancellation.

After the native sweep and regression processes exited, a [repeat on the same copy](evidence/interaction-after.json) measured medians of 394 ms for property switches, 194 ms for camera changes, 82 ms for worker frames and 309 ms for highlight changes. Draft entry during the build took 388 ms. These two short runs cannot isolate the cost of CPU contention, storage or browser scheduling.

The Wasm heap stayed at 16,777,216 bytes in three samples. Aggregate Chromium renderer RSS was 678,616 KiB on load, 587,320 KiB after the interactions and 579,852 KiB after cancellation. The GPU process reported 296,860, 285,000 and 284,560 KiB respectively. Process RSS can include shared pages. Neither these numbers nor the heap are dedicated GPU memory measurements. They do not establish long-session stability.

B used the accepted SSH launcher against an ephemeral loopback OpenSSH server on this Linux machine with a private key, strict host-key checking and the forwarded-session indicator. It verified the transport and application path, hover on a moved boundary, point placement at (5, 0, 0) and no extra scene request for candidate inspection. It supplies no WAN, Windows, hardware GPU or physical multi-monitor performance evidence.

**Latency remains open.** The measured delays are noticeable, especially during solver contention. This increment makes no claim of a production interaction budget or a pass of the deferred [P2 300 ms p95 gate](../p2/ACCEPTANCE.md). No reduction to synchronous FULL is proposed. The general project capability excludes scientific jobs, so simultaneous editing and solver execution used separate projects. A native build accepting an intervening commit, rejecting stale publication and cancelling by attempt ID is tested separately within one project.

## Security, persistence and verification

The [owner tests](test_owner.py) exercise real loopback requests for scene data and original bytes. Wrong-project requests, missing authentication, invalid origin, bad CSRF, delegated credentials, path fields and removed imports cannot retrieve a file. Shape packets require a matching build and revision. The browser validates lengths, payload digest, scope, finite coordinates, connectivity and index ranges. A forged in-process return object cannot change the cached inventory. The host and worker retain separate resource budgets. The [decision record](DECISIONS.md) identifies residual parser risk.

The writer recovery test exits a child without closing the workspace after commit, reopens and replays the same command. Exactly one component revision survives. Changed-key payloads, stale bases and raw patches are refused. Upload tests cover rollback of the 33rd record. The independent native tests include the original selection provenance cases, STEP meshing and solve and the P2 supervisor's crash and negative controls.

The [unchanged P2 benchmark](evidence/p2-latency.json) measured 100 warm commits on the local filesystem during the qualification work. Direct p50 and p95 were 216.3 and 595.5 ms. SQLite commit p50 and p95 were 193.7 and 573.4 ms. Forty-four requests exceeded 300 ms. The 1-minute load average was 4.30 at start and 4.32 at finish. This matters separately from the browser measurements. Each phase has its own percentile sample.

### Local checks

Run the following from the prepared checkout using the environment in the [walkthrough](README.md). Some of these selections overlap. Do not sum test counts as independent evidence.

```bash
python -m pip check
python tools/verification/identity.py
python tools/capability_ledger.py --check
python -m experiments.p1.parity
python -m experiments.p2.schema --check
web/node_modules/.bin/tsc --strict --noEmit --target ES2022 experiments/p2/client.ts
(cd web && npm test && npm run build)
python -m pytest -q experiments/p3b1 experiments/p2/test_commands.py experiments/p2/test_contracts.py experiments/p2/test_local.py experiments/p3a/test_host.py experiments/p3a/test_shortcut.py tests/test_tutorial_features.py tests/test_step_import.py tests/test_selection_provenance.py tests/test_gui_m2.py tests/test_studio_identity.py
python -m pytest -q experiments/p2/test_jobs.py experiments/p2/test_local.py experiments/p3a/test_shortcut.py tests/test_tutorial_busbar.py tests/qualification/test_busbar.py
python experiments/p2/benchmark.py local-data/latency
```

The final focused run passed 117 Python tests with no skips, using temporary test directories on a memory-backed filesystem. A local-disk run of 114 of these tests and a separate three-case owner and subtree run also passed. One earlier combined run ended after six cases without a pytest summary. Its cause was not confirmed. Worker stdin is now staged before publishing a cancellable process so an immediate cancellation never races a write into a closed pipe. Cancellation and stale-publication cases passed on rerun. The separate supervisor, local, shortcut, native tutorial sweep and analytical qualification selection passed 33 tests. The browser unit suite passed 17 tests. TypeScript compilation, production bundle, generated contract comparison, ledger, P1 register, dependency and identity checks passed locally. Vite reported the existing lucide-react module directive warnings.

The existing source workflow retains its prior checks and adds the CAD, selection and STEP tests after the pinned Elmer installation. Hosted jobs, the owner's actual machine, Windows shutdown and sustained session behavior remain separate from this local evidence. The [parity register](PARITY.md) lists the unsolved parts of each family. Stop at independent review and owner acceptance.
