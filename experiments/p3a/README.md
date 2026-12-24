# Alpha-Numerical Studio · P3A owner review

**Final owner UX review** · [Acceptance report, scientific display, layout shortcuts and screenshots](FINAL.md) · [One-click Windows setup](REMOTE.md#one-click-windows-startup). These results supersede earlier qualification notes below.

**Owner review amendment** · [Updated engineering report, selection and branding](AMENDMENT.md) · [SSH connection and Windows GPU benchmark](REMOTE.md). These updates supersede the corresponding initial observations below.

**[P3A owner acceptance and qualification limits](ACCEPTANCE.md)** · [Mandatory multi-monitor plan](MULTI_WINDOW.md). Branch `phase3/p3a-workbench` starts at `alpha-numerical-phase-3-p2` (`ee38583edea5c1ccf0de46f20d9732e0a088e62f`). The runnable scope is the P2 stationary busbar. Software WebGL2 works on the reference machine. The owner verified one Windows Quadro RTX 5000 configuration. Wider hardware and performance qualification remain open. No release, product cutover or production update change.

[Engineering decisions](DECISIONS.md) · [Operation status against all P1 families](PARITY.md) · [Native workflow evidence](evidence/workflow.json) · [Display replay](evidence/replay.json) · [Accepted service](../p2/ACCEPTANCE.md)

![Temperature on the solved 50 mm busbar, with model hierarchy, parameters and separate scientific status indicators](evidence/temperature.png)

## Open the prepared project

On the review workstation the build, pinned runtime and completed tutorial are installed in the isolated worktree. From a graphical terminal run

```bash
cd /home/mike/Alpha-Numerical-Studio-p3a
./review-studio.sh local-data/p3a
```

For a one-time Linux application-menu shortcut, run the following in this checkout after setup.

~~~bash
./install-studio-local.py local-data/p3a
~~~

Choose **Alpha-Numerical Studio** in the application menu. With Zenity installed, P3B1 defaults to a quiet menu launch. For visible diagnostics install with `--terminal`, also the fallback without Zenity. If a terminal opens, keep it open until you close Studio. The launcher manages the local server and displays **Local session**. Rerun the installer to change the project. Remove the user entry at $XDG_DATA_HOME/applications/alpha-numerical-studio.desktop (normally ~/.local/share/applications) to uninstall the shortcut. For server management from a client, use [the SSH launcher](REMOTE.md) to open and release the project on demand. No service installation or separate stop command is required.

Choose **Studies → Open result** on the completed Elmer row. Run `dd46e838` is on revision 3. Open the mesh row to compare the independent inspection mesh. **Geometry** returns to the current CAD. The project also contains a cancelled solve. A cold start can take several seconds. The editing surface normally appears before the 3D view.

For a direct launch keep the terminal open during review. Use `--browser` for browser controls. This is independent of `--browser-default` for the graphics adapter. Close the workbench window to release the owner. Runs continue under P2 supervision. Use **Stop job** for intentional cancellation, then wait for the recorded outcome. Reopening the same path restores the committed model, layouts, run history and immutable artifacts. A reload in the same managed tab pairs again and can recover the latest saved draft and pose. Closing the launcher ends provisional view storage. Commit wanted changes before exit.

## Install on another Linux workstation

Use a trusted local checkout of this branch on x86-64 Linux. Preparation needs internet access. Review itself works offline. Tested on Linux Mint 22.3 with CPython 3.12, Node 22.23.5, npm, curl, glibc, OpenGL/EGL and GLU system libraries, a graphical desktop with sandboxed Chromium support, and serial ElmerSolver 26.2 available to [Studio's solver manager](../../studio). Select Node 22.18 or later within the 22 line. Use a checkout dedicated to review because setup populates its .venv and replaces web/node_modules. On Ubuntu-family systems with Python 3.12, the native libraries include libgl1, libegl1, libglu1-mesa and libgl1-mesa-dri. Provide the normal Chromium desktop dependencies and python3.12-venv. Elmer is a separate native prerequisite. Verify it with the Studies preflight. Installation does not update the solver.

```bash
node --version
python3.12 --version
command -v ElmerSolver
./setup-workbench.sh
./review-studio.sh
```

[Setup](../../setup-workbench.sh) installs the pinned Python wheels, npm lock and Playwright Chromium, downloads and verifies the VTK archive, and type-checks and bundles the assets. Retain the checkout, .venv, web/node_modules, web/dist, .cache/vtk.tar.gz and the Playwright browser cache (normally ~/.cache/ms-playwright on Linux). No running development server, other checkout or temporary installation is required. Keep the browser sandbox enabled. On an unprovisioned host, resolve missing libraries or sandbox support before launch.

The [review command](../../review-studio.sh) creates or opens `$XDG_DATA_HOME/alpha-numerical-workbench/busbar`, defaulting to `~/.local/share/alpha-numerical-workbench/busbar`. To preserve a solved project, use another new directory for the walkthrough. Relative paths resolve from this checkout. Use a private local filesystem. One P2 owner opens a project at a time.

```bash
mkdir -p local-data
./review-studio.sh local-data/my-busbar
# Example for a separate new project from a supported model-only copy
./review-studio.sh local-data/imported --import-copy /absolute/path/to/model.esm
```

**Save copy** writes a model-only archive. Downloads are placed in the project’s private `exports/` directory with unique prefixes. Check the terminal for the saved path or an export failure before closing. Use **Results → Native solved .esm** for the full native artifact. Copy import is P2's bounded tutorial path (256 KiB input). Keep arbitrary legacy or solved archives in their existing workflows. Never replace a live database with an export. Rollback is to close the client, retain its private project and use the existing supported application for compatible files. There is no production installation step.

## Manual acceptance route

1. Start a fresh busbar. The Model Builder expands to 47 native nodes. Search tags, reveal the selected object and inspect **Object identity**. Use Ctrl K to search commands and nodes. F1 opens the local descriptor reference.
2. Choose **Contacts**. Select a circular terminal in the view or a face in Properties. Inspect the owning feature or jump to the potential setting. Previewing assignment shows the old and new disk. Changing the pick clears the plan. Keep the original upper contact for the reference calculation.
3. In **Parameters**, type `21[` for Vtot. Enter requests a preview. Try `2[m]` to see a dimension error. No revision changes. Use the panel menu to float or split a panel, resize with a divider and save a named arrangement under **Panels**. Test reload after the save. Escape discards the focused draft.
4. Preview `21[mV]`, inspect changes and invalidations, then **Commit revision**. Revision 2 contains the change. **Undo** creates revision 3 with the original `20[mV]`. Revisions exposes the stored decision. A second client advancing the project requires an explicit refresh and review of stale drafts.
5. **Build mesh** and open the completed mesh. **Solve** builds its own fresh mesh. Observe native phase and iteration progress. Stop during solving and wait for cancellation. Launch again and reload during execution. Open the completed result explicitly. Editing, manual inspection and job control require no assistant.
6. Inspect the four status indicators. Compare **Volume mean** and **Nodal mean**. Download evidence, CSV or a native artifact. Use the camera icon for the rendered viewport without UI overlays. Save a model copy, close, reopen the same project and check the original run ID.

Drag to orbit, right drag or Shift drag to pan, wheel or +/− to zoom. Focus the view for arrows, Shift arrows and F to fit. Use the projection toggle, principal planes or Iso. F6 moves among visible panel headers. Drag a tab over a dock to split or group, or use its destination menu. Double-click a tab to maximize or restore. Arrow keys resize a focused divider. **Panels** reopens hidden tools and resets the current layout. Use Ctrl S for a model copy. The toolbar provides visible alternatives to browser shortcuts.

[Contact inspection](evidence/contact-graphics.png) · [Review before commit](evidence/preview.png) · [Quadratic mesh](evidence/mesh.png) · [Live solver](evidence/running.png) · [Narrow view](evidence/narrow-graphics.png) · [Viewport PNG](evidence/viewport-graphics.png) · [Lost context](evidence/lost-graphics.png) · [Missing Wasm](evidence/failure.png)

## Scientific result

The [final review run](evidence/workflow.json) used one host-managed Elmer process with two OpenMP threads. Its solver record reports 56.69 s. Stationary Joule heating used the 50 mm tutorial, 0.02 V upper contact, 293.15 K initial and external temperature and heat transfer coefficient 5 W/(m²·K). Seven domains, 37,268 nodes and 20,889 quadratic tetrahedra. Return code 0, execution completed and the recorded solver criteria converged.

| Quantity over all domains | P3A, K | Difference from [P2 replay](../p2/evidence/hardening-sweep.json), K |
|---|---:|---:|
| Minimum | 322.4307113012522 | +3.41 × 10⁻¹¹ |
| Volume-weighted mean | 322.7501770886477 | +3.34 × 10⁻¹¹ |
| Nodal mean | 322.88451865930364 | +3.26 × 10⁻¹¹ |
| Maximum | 330.44978353725674 | +3.07 × 10⁻¹¹ |

**Numerical verification passed for the single 50 mm case** under [unchanged protocol 1](../p2/PROTOCOL.md). The peak exceeded 300 K and span was about 8.019072 K, below 10 K. The reported differences are observations. The six-width trend was not rerun. There is no mesh convergence, quantified uncertainty or experimental comparison. **Physical validation is unknown.**

[Independent replay](check_run.py) reopened this project and compared the transmitted XYZ and T bytes against the original mesh and sealed field hash. The 298,144 field bytes represent Float64 point temperatures, stationary step/frame zero. Across 10,026 native quadratic boundary triangles, the 40,104 linear children retained all midside nodes and all 43 boundary IDs. Wrong archive and revision were refused. This checks the source and display arrays before rasterization. Linear subtriangles approximate the curved surface. A screenshot cannot establish pointwise error or physical accuracy.

## Security, recovery and qualification

On 24 December 2026 the local [regression selections](evidence/regression.json) passed with zero skips or failures. The first 86 covered P2, migration, Qt D5, units, selection provenance and native analytical busbar checks using the existing development environment plus Pydantic. The five CI wiring and workbench host tests ran in the new review environment. The P1 register check reported 74 families, 20 ledger records, 177 actions, 255 node entries, 105 features, 18 graphics entries and seven docks. Schema and ledger checks passed. The desktop and P2 implementation files are unchanged.

The four client tests passed. The build passed TypeScript and Vite with two Lucide module directive warnings. The application runs entirely client-side. npm audit reported zero known vulnerabilities for this lock at test time. That check does not cover native binaries or establish general security. [Engineering CI](../../.github/workflows/source-checks.yml) now also runs the host tests and Node tests/build. Hosted jobs were not triggered. These are selected local checks. Full R0, hosted, adversarial, packaging and cross-host qualification remain separate.

The seven browser profiles used the built bundle, real service, sandboxed Chromium 161.0.8219.4, offline Studio settings and local-only page routing. No recorded external page requests, CSP violations or page exceptions. The [host tests](test_host.py) exercise exact origin and host, invite replay, missing credentials, CSRF, cross-site requests, grant isolation, project ownership checks, path rejection and preference ordering. [Packet tests](../../web/src/scene.test.mjs) reject altered bytes, size, connectivity, association, units and source identity. The loading policy allows Wasm compilation. No arbitrary JS evaluation exception or sandbox bypass was added.

* [Editing](evidence/editing.json) tested local F1, changing a contact after preview, committing assignment, duplicating and deleting a disabled potential, entering Celsius and restarting with a damaged layout file. Revision 5 survived layout recovery.
* [Two clients](evidence/concurrent.json) exercised a remote commit while the first user retained focus and a partial expression. Refresh retained the stale draft. Review against the new revision enabled a fresh preview.
* [Missing Wasm](evidence/failure.json) and [browser defaults](evidence/default.json) both preserved manual preview. The default browser configuration failed the background pixel readback on this machine. Use the optional `--browser-default` flag only to probe another installation. No successful hardware path is claimed.
* [Graphics](evidence/graphics.json) and [scaled graphics](evidence/scaled.json) confirmed all three contact centres on CAD, floating CAD and the solved surface, exported PNG and real WEBGL_lose_context recovery. The table remained available during loss. The replacement worker restored camera state. The default review path explicitly requests ANGLE SwiftShader and requires a VTK OpenGL render, WebGL2 context and correct pixel. WebGPU remains disabled.
* [Workflow](evidence/workflow.json) covered creation, preview, commit, undo, mesh, real solver stop, another solve across a reload, ordered evidence, saved copy and process restart. A separate shell smoke test opened an exported copy with the review launcher and a clean executable search path.

## Reproduce the checks

From the repository root after setup, use a graphical session with local Elmer. The paths under the new test directory are disposable. Never run the fault profiles against an owner's project.

```bash
set -e
source .venv/bin/activate
D="$PWD/.cache/qa-$(date +%s)"
mkdir -m 700 "$D"
export PYTHONPATH="$PWD" ALPHA_NUMERICAL_OFFLINE=1 ALPHA_NUMERICAL_DATA="$D/data"
export ALPHA_NUMERICAL_RECOVERY_DIR="$D/recovery" XDG_CONFIG_HOME="$D/config"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 QT_QPA_PLATFORM=offscreen
python -m pytest -q experiments/p3a/test_host.py tests/test_ci_wiring.py
python experiments/p1/parity.py
python -m experiments.p2.schema --check
python tools/capability_ledger.py --check
(cd web && npm test && npm run build)
node web/qualify.mjs "$D/model" "$D/evidence" workflow
python -m experiments.p3a.check_run "$D/model" "$D/evidence/workflow.json" > "$D/evidence/replay.json"
for profile in graphics scaled; do
  node web/qualify.mjs "$D/model" "$D/evidence" "$profile"
done
for profile in editing concurrent failure default; do
  node web/qualify.mjs "$D/$profile" "$D/evidence" "$profile"
done
```

The profiles write local JSON and PNGs. A completed default profile means the capability outcome was recorded and manual operation verified. Inspect the display field for graphics success. New model, run and attempt IDs are expected. Use the [P2 test environment](../p2/README.md#running-the-manual-slice) for the broader regression selection.

```bash
python -m pytest -q experiments/p2 tests/test_alpha_migration.py \
  tests/test_quantity_units.py tests/test_units_dims.py tests/test_selection_provenance.py \
  tests/test_gui_m2.py tests/qualification/test_busbar.py
```

## Performance and outstanding gates

Code through `3ae5556`. One Linux Mint 22.3 workstation, kernel 7.0.0-44, four online Xeon E5620 CPUs at 2.40 GHz, 23 GiB RAM, GeForce GT 730 and local ext4. The [P1 reference](../p1/CAPABILITY_MATRIX.md) records the graphics stack. The desktop remained in normal use. These are small, variable, unisolated samples.

The final workflow overlapped other checks. It reached the Vtot input 0.81 s after navigation and the initial view at 9.56 s including a 200 ms settling wait. Launch through that view took 15.79 s including owner and browser startup. A reload reached the view at 6.69 s. A single end-to-end revision commit took 1.14 s including browser and refresh work. Keep the [P2 300 ms p95 service gate](../p2/ACCEPTANCE.md#regression-and-commit-performance) deferred. Its direct warm p95 was 408.2 ms after suites and 680.8 ms under load. SQLite synchronization stays FULL. The browser observations do not isolate storage flush time.

The final graphics runs used another solved copy of the tutorial at 1480 × 980 CSS pixels, then 760 × 680. Initial CAD backing sizes were 792 × 498 and 1584 × 997. Navigation to the initial view took 5.36 s and 6.43 s respectively. Measurements below are nearest-rank p50 / p95 in milliseconds. Small sample sizes and scheduling noise limit comparisons between scales.

| Measurement | Samples per scale | [DPR 1](evidence/graphics.json) | [DPR 2](evidence/scaled.json) |
|---|---:|---:|---:|
| Synthetic editor input dispatch | 20 | 10.7 / 21.5 | 10.7 / 19.3 |
| Same input through two animation frames | 20 | 131.7 / 779.8 | 137.0 / 582.0 |
| VTK worker frame on the solved surface | 20 | 26.2 / 411.0 | 28.9 / 72.0 |
| Browser key action through observed draw and two frames | 20 | 235.9 / 348.4 | 355.9 / 736.5 |
| Click to observed matching boundary label | 9 | 227.1 / 834.7 | 162.5 / 1323.4 |

Worker time excludes final presentation. Browser action timing includes Playwright transport, locator waits and polling. Two animation frames are a proxy for presentation. The pick measurement ends at the matching UI label and excludes confirmation of the rendered highlight. A separate [earlier scaled trial](evidence/scaled-overlap.json) overlapped the native workflow before the camera and pick optimization. Its action-through-frames p95 was 943 ms. This was an uncontrolled workload, with no causal comparison. Exact pointer-to-pixel latency, dropped frames, two linked views and larger meshes need instrumented profiling. The current evidence does **not** qualify sustained interactive use against the [P1 targets](../p1/CAPABILITY_MATRIX.md).

The worker heap grew from 16 MiB for CAD to 19.25 MiB for temperature and stayed there at swaps 10 and 20. Chromium renderer RSS for temperature, swap 10 and swap 20 was 584, 598 and 628 MiB. The last sum across observed browser processes was about 1,341 MiB. Shared pages may be counted multiple times. These are /proc samples, excluding native service, solver and VRAM. One worker survived all 20 swaps. Stable Wasm heap size cannot rule out browser-side growth. A longer soak and disposal audit are needed.

## Staged work after P3A

Reserve a [dedicated multi-window increment](MULTI_WINDOW.md) before or within P3C, subject to owner approval of its dependencies and implementation plan. P3B requires separate authorization.

### Recommendations before expanding P3B

1. Keep this busbar as a regression fixture. Measure compositor, worker, service and database spans separately on current hardware and a second machine with representative accelerated graphics and storage. Fix frame pacing and isolate the renderer RSS increase. Requalify static bindings and context recovery before enabling any additional graphics backend.
2. Build native feature insertion, dependency and selection repair contracts first. Add explicit geometry build stages and editor instances to the workbench. Exercise ambiguous, hidden, coincident and lost entities across topology changes. Keep numerical equivalence a separate gate from visual fidelity.
3. Add recoverable draft journaling with explicit retention controls, revision-aware event replay and command receipt reconciliation. Exercise sustained edits with active jobs. Extend the keyboard, scaling, screen reader and disconnected-session matrix before broader deployment.
4. Preserve independent document, investigation and model revisions. Keep scientific filters in P3C, full writing tools in P5 and optional orchestration behind separately granted scopes. No production channel work is part of this gate.
