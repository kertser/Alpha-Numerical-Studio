# Engineering and scientific checks

[Owner exercises](README.md) · [Earlier complete sweeps](../recovery/README.md) · [MPI and supervision investigation](../recovery/LEASE.md)

The implementation digest in the [Busbar record](reference.json) and the [reopened heat case](verified.json) is identical. Browser checks progressed from authoring at `1ed1cc8` through reopening, export and cancellation at `bd0848e`. No accepted tolerances changed. The earlier three mesh and six width results remain historical evidence. No claim of physical validation follows from these controls.

| Check | Finding |
|---|---|
| Stationary conduction | The rendered r15 block is 100 × 20 × 10 mm. The 310 and 290 K end faces gave 300 K volume mean and 298.64203 K nodal mean. The saved 2,391-node, 1,179-element Tet10 field had maximum absolute error 7.22 × 10⁻¹² K against 310 − 200x with x in metres. Integrated outward powers were −0.39999999999968 W and +0.40000000000051 W. Net 8.32 × 10⁻¹³ W. All four original 10⁻⁵ checks passed. |
| Coupled Busbar | One 50 mm point through the original protocol. Compared domain, boundary, edge and point signatures, node arrays, bulk and boundary connectivity and normalized solver input. Default Copper and Titanium beta-21S assignments retained. 322.7501770885625 K volume mean, difference −5.18 × 10⁻¹¹ K from the pinned mean. Upper 0.02 V terminal, 5 W/(m² K) and 293.15 K ambient. Reopened reference checks passed. |
| Mesh | With 8 mm global maximum and 0.5 mm minimum, 1 mm on a single face changed 374 tetrahedra to 2,063 and the asset digest. Point and edge selection round trips and removal invalidated and restored matching mesh lookup. These two levels were not numerically benchmarked separately. Quality is native minSICN. Size is the longest straight corner edge. Surface views report the lower-quality neighbor at shared faces. |
| Solution cuts | [Browser evidence](heat.json) verifies 0.0002 m² cuts with means 300 K at 50 mm and 305 K at 25 mm. Tested rotation, XZ contours, original mesh outline, exported CSV and plane definition, and [restoration](history.json). Each Tet10 is split into eight display tetrahedra. The renderer uses piecewise-linear interpolation without bridging domains. A disconnected analytical fixture checks coordinates, values, area and gaps. Native integration retains the computational solution. |
| Solver | Tested a bounded GMRES configuration including 832 iterations and 10⁻¹¹ tolerance in generated input. A separate analytical and interpolation control yielded 310 and 290 K in the deck. The graphical direct solve completed. The monitor reports observed ComputeChange relative changes per equation and category, up to 160 observations and 40 log lines. An isolated point is a single observation. It cannot establish a trend. |
| Recovery | A second solve reached confirmed cancellation. After editing and deleting a condition and removing local size, r18 still reopened r15. The independent reader checked the immutable input hash, solver implementation, matched mesh, pointwise solution and powers. Four lease fault cases preserve unknown ownership while the original lease remains held. Confirmed interruption requires recovery of the exclusive lock. No lease or timeout was shortened. |
| UI | Headless sandboxed Chromium 161 with SwiftShader, plus a 1240 × 950 Linux Xvfb replay at 2×. [Docking and feature tree checks](dpi.json) include component deletion and Undo, group selections, nested Booleans, sequence order and toolbar fit. [Compact library](material-checks.json) used 980 × 720. [Tk](MANAGERS.md) used a private test home. |

## Defects encountered during integration

- Applying solver settings initially invoked discard confirmation. Apply now owns its own draft. Unrelated navigation still protects pending edits.
- The first two-face replay produced a 290 K field. The r9 and r10 records showed a single condition moving from face 1 to face 6. A saved inspector now requires explicit retargeting. The replay asserts two distinct temperature nodes and the original analytical mean. Native physics and tolerances were unchanged.
- A tree test initially matched two nested containers. It now checks the active display mode on the outer tree. A 16 px global icon style compressed the monitor graph. Reopening now verifies the chart width as well as its samples.
- An edit to the development checkout during a manager replay blocked Restore as intended. All 11 steps passed after holding the checkout clean. The final bridge uses visible title actions to close and save.

## Reproduction

Use a new private directory under a prepared checkout. Linux requires local sockets, the sandboxed Playwright browser, pinned assets, Gmsh and a working Elmer binding. Use the setup guide before running from the repository root.

```bash
set -euo pipefail
umask 077
source .venv/bin/activate
export STUDIO_HEADLESS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 QT_QPA_PLATFORM=offscreen ALPHA_NUMERICAL_OFFLINE=1
mkdir -p .cache
run=$(mktemp -d "$PWD/.cache/owner.XXXXXX")
STUDIO_WORKFLOW=1 node web/qualify-cad.mjs "$run/heat" "$run/images" heat
node web/qualify-workflow-history.mjs "$run/heat" "$run/images" resume-disposable-replay
python -m experiments.p3b2.workflow.verify_heat "$run/heat"
python -m experiments.p3b2.workflow.reference "$run/busbar"
node web/qualify-materials.mjs "$run/material" "$run/library"
STUDIO_CASE=tree xvfb-run -a node --experimental-strip-types web/qualify-viewport.mjs "$run/tree" "$run/dpi" 2
```

Local checks included the TypeScript production build, 42 frontend tests, seven CI wiring and contract tests, generated schema verification, and focused projection, control, material, manager, upload and supervision tests. See the linked per-area reports and the PR for hosted platform results. Baseline controls for laminar, structural and particle cases were retained. No new solver routes were qualified.
