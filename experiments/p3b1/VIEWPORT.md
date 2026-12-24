# P3B1 · Viewport and geometry review

[Finalization candidate, owner checks and remaining acceptance gates](FINALIZATION.md) · Evidence below describes the preceding review.

**Historical review of c9037ca.** The [current walkthrough](SEMANTICS.md) supersedes the tree controls, shared-face visibility rules and open-only sections described below. Review against `e9fc8ef222dbd4ed262b7b21bb18bab89354e2fb`. The earlier physical Windows review covers that candidate. The evidence here comes from Linux runs during stabilization. [Design decisions](DECISIONS.md) · [Parity and limits](PARITY.md) · [Next priorities](ROADMAP.md)

![Uncapped inspection of two independent components](evidence/viewport/combined-section.png)

## What changed in the running application

| Exercise | Reviewed build | Current behavior |
|---|---|---|
| Hide the only block using its eye | [Black canvas](evidence/viewport/before-hidden.png) | [Normal empty view](evidence/viewport/hidden.png). A center pixel read back opaque RGBA 234, 239, 244, 255. Space restored the block without changing the camera or revision. |
| Add a sphere and undo with Build after apply | [r5 saved, r4 displayed](evidence/viewport/before-undo.png) | [One new build at r5](evidence/viewport/undo.png). The block has its r3 topology. Manual mode keeps the historical label and blocks current picking until a build succeeds. |
| Edit a block | [Repeated literal evaluations](evidence/viewport/before-properties.png) | [Compact fields](evidence/viewport/properties.png). Expressions, conversions and errors retain feedback. [Docked](evidence/viewport/docked.png) and [floating](evidence/viewport/floating.png) panels at emulated 200% used 294 and 500 CSS px without horizontal overflow. |

The deletion review distinguished a protected input from a standalone import. A consumed block produced a [dependency explanation](evidence/viewport/references.png). Narrow trees originally hid the Base and Tool roles with the tags. Both roles now [remain visible at 200%](evidence/viewport/narrow.png). A whole independent STEP import was deleted and restored. These runs do not establish that every legacy dependency graph is editable.

## Owner walkthrough

Use a disposable project. Follow the [local setup](README.md#start) and run `./review-studio.sh local-data/viewport --cad` from the checkout root. For [remote operation](../p3a/REMOTE.md) match the checkout revision on both machines, refresh the Linux build with `(cd web && npm run build)` and use the existing **Studio Remote** shortcut with the verified alias and a prepared CAD project. If the installation moved, use `.\Install-StudioRemote.ps1 -ReuseSettings` from the updated Windows checkout. Retain host verification, renderer checks and SSH agent authentication. Close the project before opening another writer.

1. Add a **3D component** in metres, then a default block and press **F8**. Hide it with the eye and restore with **Space** on the tree row. Try Space in a text field. Choose **Build after apply**, add a sphere at x = 3 and **Undo**. Wait for the new build.
2. Choose **Manual build**. Add a cylinder of radius 0.2 and height 3 at (0.5, 0.5, −1) along Z. Add Difference with the block as base and cylinder as tool. Undo once and observe the historical label. Undo again to compensate the undo and press **F8**. Expect seven boundaries and volume 1 − 0.04π m³.
3. Expand Difference in **Composition**. Inspect Base and Tool, try **Del** on the base and review its consumer. Resolve references explicitly before deleting a producer. Shared occurrences lead to one definition. Use **History** for reorder and **Bodies** for actual build output. Visibility hides display patches. Disable suppresses a definition. Deleting an import removes the whole feature from the new revision. Its original bytes and previous revisions remain. Individual generated-body removal and cascade delete are unavailable.
4. Open **Section** and enable clipping. Choose [YZ at 0.45 m](evidence/viewport/hole.png), drag the handle vertically, adjust the slider or enter a coordinate. Try an inclined normal under **Plane normal**, hide Guide and [invert the side](evidence/viewport/inverted.png). The cut is open. Only original entities can be selected. Try [40% opacity](evidence/viewport/opacity.png) in Bodies and cycle overlapping through-click candidates with **N**. Confirm owner and level in Selection.
5. Try **Views**, save a name, change direction and restore it. Select a planar boundary and use **Normal to face**. Inspect Measurements. Up to eight bookmarks retain camera, projection, display mode, edges and section for the active component. Recall uses current geometry. Visibility masks belong to the build and are excluded from bookmarks.
6. Add a second 3D component. In History right-click the original block and copy its definition into the second geometry. Edit the copy to x = 1.6. [Move the copy](evidence/viewport/Move.png) back, then undo. Choose **Build together**. In [Views](evidence/viewport/combined.png), switch the active component, hide the other one and restore it. [Pick the copied block](evidence/viewport/picked.png) with its component active. Verify the two volumes separately. Reopen the project, rebuild together and recall the view. **F8** returns to one component.

## Qualification and limits

* [Browser replay](evidence/viewport/viewport.json) used Chromium 161, SwiftShader and real Gmsh 4.15.2. The through-hole measured 0.874336293856408 m³ within 1e−10 m³ of the analytical value. Plane inversion changed the displayed pixels. Plane edits, activation and context-layer toggles required no additional construction or scene transfer. Injected graphics context loss followed by **Rebuild view** recovered the camera, section offset, opacity and build identity. [History replay](evidence/viewport/history.json) covered focused shortcuts, multi-selection, hover, camera gestures, protected operations, multi-position reorder and reload at emulated 200%.
* [Hollow STEP](evidence/viewport/import.json) used a 10 mm cube with a closed 2 mm cubic cavity. One domain, 12 boundaries and 992 mm³ were recovered. The [inner face](evidence/viewport/internal.png) at z = 4 mm was picked through the opening and measured 4 mm². Undo recovered the import ID, checksum and topology in a new build. [Native tests](test_viewport.py) also checked named references after reopen, a 3 mm circular radius, edge length, centroid, planar normal, unit and dimension rejection, dependency protection and transfer identity. Measurements come from native geometry in the stated frame with kernel precision. Tessellated pixels guide picking. No exact clearance, mass properties or interference claims.
* Combined display is bounded to two or three populated Cartesian 3D sequences at one project revision. Translucent context layers are passive. Activate a component to pick or measure it. No shared numbering, mesh, coupling or union is inferred. Transfers accept independent primitives and imports between compatible top-level sequences with matching units and frame. Copies have new identities. Moves keep identity and reject unsafe references. Group and associative transfers remain deferred.
* One display plane clips surfaces without adding caps, changing topology or deriving a scientific slice. Shared patches have shared opacity and visibility. Blending order, projected edge and vertex occlusion, through boxes, pure wire picking and independent multi-window interaction retain the limits in [Parity](PARITY.md). The new runs cover a drilled solid, a sealed cavity and separated components. Curved pipe networks, large assemblies and mixed frames still require dedicated cases.
* [SSH loopback](evidence/viewport/ssh.json) exercised a rejected native edit at r9, preserved r8, rebuilt r10 on undo and recovered the assignment after restart. [Desktop replay](evidence/viewport/desktop.json) checked authentication failure, a maximized 1920 × 1008 application, restored 1100 × 740 bounds, invalid placement recovery, browser mode and pairing without a password input. Physical Windows shortcut, password-manager behavior, GPU speed, monitor changes and mixed scaling need owner confirmation on this revision.
* [Scientific replay](evidence/viewport/workflow.json) exercised cancellation and the accepted coupled 50 mm example. Protocol 1 retained convergence, domain, peak and span checks. Peak temperature was 330.449784 K and the pinned volume mean was 322.750177 K. Numerical regression provides no experimental validation. [Graphics replay](evidence/viewport/graphics.json) covered selection on both sources, 20 scene swaps, context recovery and network policy. Existing acceptance tolerances and the deferred P2 commit gate are unchanged.

## Timing observations

The [single browser run](evidence/viewport/solo.json) measured median automated tree, selection and orbit actions of 542, 451 and 280 ms on software rendering. With a concurrent native suite the [same probe](evidence/viewport/timing.json) recorded 632, 753 and 411 ms. Each sampled eight tree actions and twelve each for selection and camera, with one scene packet for three build requests and a 16 MiB sampled Wasm heap. This excludes other process and GPU allocations. Draft entry worked during a [simulated seven-second worker pause](evidence/viewport/slow.png) and cancellation was acknowledged. Ten slider keystrokes took 448 ms to dispatch, with 113 ms for the last worker frame. SSH loopback median build response and transfer times were 1115 and 30 ms. These end-to-end automation observations do not qualify hardware frame rates, wide-area networks or long-session memory.

## Reproduction

Use the [review prerequisites](README.md#start), an active Linux display, sandboxed Playwright Chromium and a fresh workspace per run. The browser probes deliberately opt into software rendering. Leave normal launch policy intact.

```bash
source .venv/bin/activate
mkdir -p -m 700 local-data
python -c "from pathlib import Path; from experiments.p3b1.test_imports import fixture; fixture(Path('local-data/void.step'), 'void')"
node --experimental-strip-types web/qualify-viewport.mjs "$PWD/local-data/v1" local-data/check
STUDIO_TEST_STEP="$PWD/local-data/void.step" node --experimental-strip-types web/qualify-viewport.mjs "$PWD/local-data/v2" local-data/step-check
node --experimental-strip-types web/qualify-history.mjs "$PWD/local-data/v3" local-data/history 2
python -m pytest -q experiments/p3b1 experiments/p2/test_contracts.py experiments/p2/test_commands.py experiments/p2/test_local.py experiments/p3a/test_host.py experiments/p3a/test_shortcut.py tests/test_step_import.py tests/test_selection_provenance.py tests/test_tutorial_features.py tests/qualification/test_busbar.py
(cd web && npm test && npm run build)
```

The focused native/service run passed 119 tests and the web suite passed 21. See [previous desktop qualification](REFINEMENT.md) for the launch probes. Hosted checks are tracked against the pushed commit in Draft PR #20.
