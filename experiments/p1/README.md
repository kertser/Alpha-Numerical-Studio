# Alpha-Numerical Studio · P1 engineering report

**Accepted P1 architecture · W0–W1** · 24 December 2026 · `phase3/p1-architecture` · [R0 source bf00a80](https://github.com/kertser/Alpha-Numerical-Studio/tree/bf00a80ca9c37d7c642ff60b96518cc51c53bcb2) · `alpha-numerical-phase-3-r0`

**Accepted direction.** Use the shared command boundary, investigation workflow and local browser as the next development target. The P1 demonstrator remains experimental. Keep the production renderer, desktop host and cutover gates open. The experiment can display a real solved field and follow it into an editable draft. On this machine no web configuration met all graphics criteria. WebGPU availability, JSPI, shader execution, startup, memory release and strict CSP are material constraints.

[Parity and enhancement matrix](PARITY.md) · [Architecture decisions](DECISIONS.md) · [R0 dependencies and migration](MIGRATION.md) · [Measurements and host choices](CAPABILITY_MATRIX.md) · [Product exploration and walkthrough](PRODUCT.md) · [Draft example](evidence/note.json)

![Manual investigation of the 3D busbar at 50 mm](evidence/gl.png)

## Owner review amendment

Keep the visual direction and the investigation beside the field. The product is a configurable engineering workstation. A complete operational model hierarchy, professional CAD and selection, editable controls for scientific views and a persistent report workspace are part of the design. The P1 screen explores one workflow. Neither its fixed panels nor its note dialog defines an accepted product limit.

The [74-workflow matrix](PARITY.md) assigns a preservation target, improvement, migration increment, qualification task and starting regression tests. The [review index](evidence/parity.json) accounts for all 177 named actions, 255 node kinds, 105 physics feature keys, 18 graphics tools, seven docks and 20 ledger backend records. The regenerated R0 audit matched the saved catalogue. This is inventory coverage only. Every unified frontend gate remains open.

**Two additional parity risks surfaced.** The [targeted R0 run](evidence/parity-tests.json) had 133 passes, one failure and no skips. The desktop plot builder and direct VTK produced different geometry for one isosurface at the same scalar value. The generic expression validator and the quantity editor also disagree on a temperature input with a length unit. See [the measurements and targeted regression run](PARITY.md#additional-r0-evidence). Carry both as explicit decisions before qualifying the affected operations.

## What the evidence changes

* **Preserve the core, extract the consequences of a change.** The registry already describes 255 kinds and 1,171 properties. Settings, model edits, defaults, plot preparation and invalidations still have Qt-specific behavior. Tag reuse, tied geometry matches and an unevaluable but dimensionally silent expression were reproduced. The first shared operation needs revision, selection and consequence checks even if only one property changes. [Inventory](evidence/catalog.json) and [semantic probes](evidence/semantics.json).
* **Keep one local service and one client.** Use the same native commands for Python, CLI, Qt, browser and authorized tools. Give attempts their own storage and lifetime. Introduce a versioned descriptor and data boundary before considering a remote worker. The application has a real existing job and solver lifecycle to preserve. No new infrastructure is required to discover these constraints.
* **Qualify WebGL2 first and WebGPU by feature.** The ordinary browser remains the reference for the service boundary. The same HTML, JS and CSS ran inside two Linux desktop webviews. Qt WebEngine produced a hardware-backed field. WebKitGTK could only display the non-3D workspace with this Wasm binary. The WebGPU success was on a software adapter. No shell or framework dependency has been added to Studio.
* **Keep the reasoning beside the object.** Selecting a contact, comparing two saved cases, rejecting a change and writing a linked finding work without inference. The scripted assistant uses the same comparison and review. Its only extra purpose is to test scope, interruption, rejection and handoff. Numeric data stays attached when a graph changes. There is no chat requirement.

All P1 material is confined to this directory. The prototype uses the public tutorial only. No changes to active application code, accepted Qt workflows, scientific definitions, package requirements, documentation generator, project formats, update channel or solver installs. No model provider, remote worker, production service, installer, publication or migration. This work used the six supplied Phase 3 documents, [repository guide](../../README.md), [contributing notes](../../docs/modules/ROOT/pages/contributing.adoc) and the accepted source. Older snapshots and other products were design inputs only.

## Scientific baseline

[Data manifest](evidence/manifest.json) · [Test and package evidence](evidence/baseline.json) · [Original tutorial](../../tests/test_tutorial_busbar.py) · [Independent strip case](../../tests/qualification/test_busbar.py)

The native runner solved a copper conductor with titanium bolts, 20 mV, stationary Joule heating, 293.15 K ambient and convection coefficient 5 W/(m² K). Host-managed Elmer 26.2, revision reported unknown, compiled 21 December 2026, one process, two OpenMP threads. The native backend calculates the mean by integrating T over all domains and dividing by volume. Extrema are nodal. Values below are rounded to 0.001 K.

| Width (mm) | Nodes | Quadratic tetrahedra | Minimum (K) | Volume mean (K) | Maximum (K) |
|---:|---:|---:|---:|---:|---:|
| 50 | 37,268 | 20,889 | 322.431 | 322.750 | 330.450 |
| 60 | 44,305 | 24,846 | 318.239 | 318.515 | 326.410 |
| 70 | 52,884 | 29,789 | 315.076 | 315.318 | 323.350 |
| 80 | 60,795 | 34,279 | 312.632 | 312.848 | 320.980 |
| 90 | 68,520 | 38,718 | 310.661 | 310.856 | 319.078 |
| 100 | 77,372 | 43,767 | 309.058 | 309.236 | 317.525 |

**Test interpretation.** Seven domains, first peak above 300 K, span 8.019 K below 10 K and strictly decreasing volume means meet the tutorial's existing assertions. All six returned zero and converged. A temporary .esm save/load preserved the first model and the six result records including hashes. At 50 mm the [CLI table](../../studio/core/headless.py) computes a nodal mean of 322.884519 K. It differs from the volume mean by 0.134342 K. The method belongs in every chart and claim. Neither statistic proves a safe design, convergence under mesh refinement, agreement with experiment or generality beyond these samples.

The initial verification run was interrupted by SIGTERM during the long sweep. The first four finished folders were retained. The last two widths were solved as single-value sweeps with the same tutorial construction, physics and StudyRunner. Each retains its original model, metadata and sweep index, including index 0 for each restart. The lab run handles derive from the snapshot hashes. The label `attempt=1` means one imported completed result per handle, without reconstruction of previous process attempts. The archive test bundles these separate results. It does not prove uninterrupted continuation of a six-case study. [prepare.py](prepare.py) also supports a fresh continuous sweep.

## Existing qualification and negative results

Suites overlap. Counts are per invocation. All runs used isolated scratch directories. Detailed measurements and tolerances, software versions, wheel digest and cases are in [baseline.json](evidence/baseline.json).

| Invocation on bf00a80 | Result |
|---|---|
| `python3 tools/verification/run.py core` | 112 passed. Includes archive, migration, solver manager, update and integrity checks. Transmitted power 3.000000000000002 W against 3 W, absolute tolerance 2e−8 W |
| Same runner with `transport`, `gui`, `cfd` | 80, 16 and 19 passed. Hydraulic residence time 0.85744909 s against 0.85714286 s, relative tolerance 0.001. OpenFOAM Foundation 13 normalized axial velocity error 0.00579946 and pressure-drop error −0.00607556, each within ±0.01 |
| Same runner with `fem` | Incomplete. Nine initial cases passed before interruption during the tutorial. Rechecked those in qualification. Ran the other 11 separately, all passed. Transient ratio 0.990050586 against 0.990049834, relative tolerance 0.0002. No aggregate FEM pass claimed |
| `pytest tests/qualification` | 29 passed, including fault controls and changed variants. Analytical 2D strip surface and peak rise use relative tolerance 1e−6. PyVista future warnings remain |
| Focused CLI, selection, units, plot and optical jobs | 37 passed and optional MCP initially skipped. A temporary parent-only PYTHONPATH installation failed in the stdio child. A separate venv shared by both processes passed all three optical job tests, including real MCP validation, execution, evaluation and path refusal |
| Identity, ledger and packaging | Identity scans passed on the R0 tree and the isolated wheel. Ledger validation found no evidence issues. `--check` fails on the R0 generated capabilities description alone, “Alpha-Numerical Studio” versus “Studio”. Left unchanged. Linux wheel 813,239 bytes built from R0 archive, installed to a temporary target, imported Studio and managers and ran help outside the checkout |

Initial missing PyArrow and restricted MPI socket access required temporary dependencies and local host execution. No tolerance or fixture was changed to obtain a pass. The previously installed user launcher was left alone. This is a targeted Linux baseline and wheel smoke test. No Windows, macOS, installed installer lifecycle, full repository suite or independent human evaluation is claimed.

## Running the lab

From the repository root with a working R0 source environment, Python 3.12, pytest, Elmer, Node 22 and a graphical session. Use a fresh local directory outside source control. Network is needed to acquire dependencies once. The viewer itself serves only local assets and saved data. For an already prepared directory, skip to the last line. The first solve can take many minutes.

```bash
D=$(mktemp -d)
export XDG_CACHE_HOME="$D" XDG_CONFIG_HOME="$D" XDG_DATA_HOME="$D" TMPDIR="$D"
export ALPHA_NUMERICAL_OFFLINE=1 ALPHA_NUMERICAL_DATA="$D/data"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
npm install --prefix "$D" --ignore-scripts --no-audit --no-fund --save-exact @kitware/vtk-wasm@3.0.6 playwright@1.66.1
curl -fsSL -H 'Accept: application/vnd.github.raw+json' \
  https://api.github.com/repos/Kitware/vtk-wasm/git/blobs/3a860af0e73ed5d403d8ca9d060121c191124880 -o "$D/vtk.tar.gz"
python3 experiments/p1/prepare.py "$D/data"
python3 experiments/p1/serve.py "$D"
```

Open the printed private loopback address. Append `?assist` for the labeled UX test, `?gpu` for WebGPU. Stop with Ctrl+C. No data upload or live solver route exists. Keep the random address private and use only the trusted fixture. The script checks the two runtime hashes and each binary before serving. The CSP exception is confined to this disposable experiment. No deployment of this server. A fresh sweep may have different metadata, hashes and timings. To reuse a preserved tutorial folder use `prepare.py "$D/data" --from-study /path/to/std1`.

For an interactive hardware-backed review on the tested Linux workstation, run the following from the repository root with the prepared directory. Omit `--assist` for the manual-only experience. This opens the same page as the browser and keeps the Qt view open until closed. The optional download is a local JSON draft at a location you choose. A separate smoke check opened this preview and exported the original six rows using an automated temporary save location.

```bash
python3 experiments/p1/shell.py "$D" . qt --inspect --assist
```

The exact trial family follows. Use a separate output directory for each rerun. The software profiles opt into Chromium test flags and are unsuitable for general browsing. Requested graphics failures produce nonzero exit and a trace. Qt and WebKit are diagnostic hosts which close after sampling.

```bash
export PLAYWRIGHT_BROWSERS_PATH="$D/browsers"
"$D/node_modules/.bin/playwright" install chromium --no-shell
mkdir -p "$D/out"
(
  cd experiments/p1
  python3 native.py "$D/data" > "$D/out/physical.json"
  LIBGL_ALWAYS_SOFTWARE=1 python3 native.py "$D/data" > "$D/out/native.json"
  python3 shell.py "$D" "$D/out" qt
  LIBGL_ALWAYS_SOFTWARE=1 /usr/bin/python3 shell.py "$D" "$D/out" webkit
  node trial.mjs "$D" "$D/out" gl
  node trial.mjs "$D" "$D/out" gpu
  node trial.mjs "$D" "$D/out" default
  node trial.mjs "$D" "$D/out" hw
  node trial.mjs "$D" "$D/out" hwgpu
  node conditions.mjs "$D" "$D/out"
)
```

Qt requires PySide6 WebEngine. GTK uses system Python with PyGObject, Cairo, Gtk 3 and WebKit2 4.1. For the baseline, the R0 environment was supplemented in scratch storage with PyArrow 27.0.0, TUF 7.0.1 and securesystemslib 1.6.0. The separate optical environment included MCP 1.30.0 in the interpreter's import path. Confirm the correct OpenFOAM root for the host. The wheel smoke test used `git archive bf00a80`, `python3 -m pip wheel --no-deps`, `pip install --no-deps --target`, then `python3 -m studio --help` with that target on the path.

```bash
python3 experiments/p1/audit.py "$D/catalog.json"
python3 experiments/p1/parity.py --catalog "$D/catalog.json"
python3 experiments/p1/semantics.py > "$D/semantics.json"
python3 tools/verification/identity.py
python3 tools/capability_ledger.py --check
export OPENFOAM_ROOT=/opt/openfoam13
for suite in core transport gui cfd fem
do
  python3 tools/verification/run.py "$suite" --output "$D/$suite"
done
python3 -m pytest -q -p no:cacheprovider --tb=short --junitxml="$D/qfinal.xml" tests/qualification
python3 -m pytest -q -p no:cacheprovider --tb=short --junitxml="$D/key.xml" tests/test_selection_provenance.py tests/test_plot_selections.py tests/test_optical_jobs.py tests/test_headless_cli.py tests/test_units_dims.py
python3 -m pytest -q -p no:cacheprovider --tb=short --junitxml="$D/fem_rest.xml" tests/test_time_steps.py tests/test_runner_results.py tests/test_particle_integration.py tests/test_optical_demo.py
python3 -m pytest -q -p no:cacheprovider --tb=short --junitxml="$D/optical.xml" tests/test_optical_jobs.py
```

## Plan after review

Apply the [independent review decisions](DECISIONS.md#independent-review-decisions) at every increment. The destination is one maintained Web/WASM frontend, optionally wrapped by a thin desktop host. The legacy Qt/PyVista GUI is transitional. Its availability cannot close a parity gap.

**W2 first gate.** Take one coupled busbar case from bounded import or creation through a unit-aware edit, selection, geometry and mesh, supervised solve, evaluation, saved evidence and reopen. Compare against the R0 tutorial with unchanged tolerances. Demonstrate the complete manual path, refused inputs, cancellation and crash recovery before generalizing. Keep execution, convergence, numerical verification and physical validation distinct through W3 views, W4 tools and W4R reports.

**Open graphics gates.** From W3 through installed-host qualification in W6, require measured renderer performance, hardware compatibility, strict CSP and scientific visualization fidelity per operation. Check the [renderer evidence](CAPABILITY_MATRIX.md), including curved isosurfaces, against independent references and R0. No experimental exception carries into production.

Stage by complete human tasks. W2 establishes the common semantics. W3 starts with the busbar and expands through CAD, inspection and analysis before declaring a usable workstation. W4R can advance independently of provider work. Retain the accepted manual route for every unported operation. Test each newly exposed action without an assistant or network in the local installation. Browser and desktop share a client build. The [row-level exit rules](PARITY.md#exit-rules) apply to every increment.

| Increment | Required outcome | Exit evidence |
|---|---|---|
| P2 / W2 | Prove the first case above with explicit project ownership, persistent identities, validated archive ingestion and shared commands | Compare Qt, Python, CLI and API effects. Resolve D5 for edit, import and execution. Test competing writers, save, reopen, copy, identity and topology changes, unsafe archives and interrupted handoff. Inject crashes across database, artifact and job transitions and verify safe recovery |
| P3 / W3 · workbench | Configurable dockable, resizable, floating and tabbed panels, accessible tree, inspector, shortcuts, contextual commands and layouts. Stable renderer per view | D1–D8, V1–V2. Preserve drafts, focus, picks, camera and running jobs across redocking, display changes and restart. Compare command reachability at R0 sizes and scaling |
| P3 / W3 · modeling | Build a parametric busbar from its work planes. Also import, repair, transform and modify a multi-body part. Apply material, mesh, boundary conditions and coupled electrical/thermal study | G1–G7, S1–S3, B1–B3, M1/M3 and first P/R cases. Compare geometry, hidden picks, selection histories, units, solver inputs, numerical results, stop and reopen. Preserve the rest in R0 |
| P3 / W3 · investigation | Inspect and compare results, move planes and levels with sliders, handles and exact values. Edit plots and tables, insert linked evidence into a saved draft, keep quick export | First L1–L13 and F1 cases. Qualify each exposed filter against actual desktop algorithms and reference cases. Require secure initialization and tested fallback. No claims for unverified operations |
| P4 / W4 | Opt-in explanation, bounded delegated study and manual takeover in the same workspace | A1–A2. Compare commands and errors, review receipts and stale grants, disconnect during manual work. Neither layout nor active model changes without consent |
| P5 / W4R | Independently openable report editor with outline, equations, citations, chart, table and figure editing, cross-references, autosave, review and frozen editions | F2–F3. Complete a report from blank without AI, reopen and edit beside the field, recover, refresh selected evidence, reject stale changes, verify frozen exports and conflict resolution |
| P6 / W5 | Complete outstanding CAD assemblies, discretization, multiple components, all physics, couplings, solvers, probes, derived data, graphics, animations, specialist editors and trusted automation | Close remaining G–O and H1 combinations against the actual ledger, native fixtures and additional workflow tests. Include a thermal-stress or flow/heat chain and a flow → particles → optical dose → response study |
| P6 / W6 | Installed Linux and Windows operation, offline resources, host actions and update lifecycle | Verify H2–H3, project/report portability, hardware matrix, solver management, authorization, recovery and rollback. Repeat applicable workflow gates in both hosts |
| P7 / W7 | Independent reconciliation of every row and supported variant, including dynamic controls, shortcuts and saved projects | No silent omissions, unresolved data loss, blocked manual task or assumed equivalence. Record exceptions and explicit owner disposition. Cutover is a separate decision |

**Rollback.** Close the disposable viewer. Nothing registers itself, migrates a user project or modifies the installed runtime. Keep using R0. Future slices must keep the accepted desktop and a reversible project path until compatibility and cutover are approved.

**P1 accepted.** Independent architectural review and owner acceptance cover the direction and migration criteria. The demonstrator remains experimental. W2 requires separate authorization.
