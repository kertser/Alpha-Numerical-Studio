# P3D engineering state

Branch `phase3/p3d-full-workbench-parity`. Current checkpoint resolves with
`git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.

## P3D.0 inventory checkpoint

Regenerate here using
`python experiments/p3d/inventory.py /path/to/main /path/to/extended /path/to/p3c`
with the pinned trusted trees. Run `python -m pytest experiments/p3d`.

Ledger keys cover the union of registered nodes and feature contributors,
source and test file leads, examples and P1 register IDs. Historical backend
qualification and limits are retained under historical by branch. A node has
no individual qualification inferred from its parent. The baseline column
locates reusable core code. No UI or solver parity inferred from matching keys.
Eight node keys have partial evidence. All remaining keys are pending. File leads still need function-level review, including
unregistered workflows, UI actions, example factories and historical checkpoints.
The extended tree adds 17 nodes absent in P3C, including internal electrodes,
electrochemical heating, geometric selections and function types.

## P3D.1 first workbench checkpoint

Build All projects a live final 3D topology through the typed science query.
Preview and commit bind it with the first scientific change. Pure CAD builds
remain nonmutating. Unchanged disconnected solids keep explicit assignments
when their complete connected entity records, numbering, owners, project and
kernel agree. Changed components, named assignments on changed inventories
and project forks still require review. The original prepare command remains
for earlier clients and job submission after rebuilding.

One unassigned domain defaults into the new material form. Unverified custom
snapshots retain attribution and record no checkbox acknowledgement. The
structural route requires E, ν and density. The library and existing preset
editor still need consolidation. [Grade search](grade.png) and [effective
faces](free.png) show software Chromium on Linux. The default inspectors
explain material sources, stationary initialization and boundary overrides.
Physics search includes formulation, dimension, study and backend metadata.
Only existing admitted studies execute.

### Evidence

* Elmer 26.2. The extended and Studio core controls each returned 54 passed
  and one skip. The stationary heat block gave maximum error 6.48e-12 K on
  both trees (512 quadratic mesh nodes, limit 1e-6 K). Both transient controls
  produced 10 outputs with a reported temperature range of 30.651 K.
* The supervised 40 mm bar returned 4.000000000000949e-7 m maximum axial
  displacement and 999999.9999997708 Pa minimum axial stress against 4e-7 m
  and 1e6 Pa. The reopened native sample and scene checks passed. The solver
  control uses 100 GPa and ν = 0. The independent GUI authoring test uses
  1C45 and stops at preflight.
* Both rendered scripts passed. They cover default nodes and face selection,
  direct Apply, property overrides, reference-only records, personal import
  and export, deletion protection and snapshot independence. The web build
  and 43 JavaScript tests passed. Targeted Python runs passed including
  handoff, undo, reopen, invalid targets, changed solids and native heat.
  Long combined pytest invocations were terminated by the execution host.
  The full regression suite remains open.

Run the first command in each core checkout, with paths adapted to the
installed development environment. Use a private HOME for browser tests
and existing Playwright binaries. Use separate new directories per run.

```sh
python -m pytest -q -s tests/test_particles.py tests/test_optics.py tests/test_pipeline.py -k 'particles or optics or heat_block_linear or transient_heat'
python -m experiments.p2.schema --check
python -m pytest -q experiments/p3d experiments/p3b2/test_materials.py experiments/p3c/test_personal.py experiments/p2/test_contracts.py
python -m pytest -q experiments/p3b2/test_science.py -k 'test_author or fork_requires or test_native or disconnected'
python -m pytest -q experiments/p3c/test_routes.py
(cd web && npm run build && npm test)
out=$(mktemp -d)
node web/qualify-authoring.mjs "$out/beam"
node web/qualify-materials.mjs "$out/materials" "$out/screens"
```

Remaining IDs are all keys in ledger.json with state Migration pending or
Partially qualified. Next address register P1 and the material editor by
linking the shared default and feature descriptors to grouped context menus
and a single assignment editor. Test graphical retargeting after rebuild.
P3D.2–5, complete inventory, installation, SSH, physical Windows and GPU
review, and owner acceptance remain open. No release or merge.
