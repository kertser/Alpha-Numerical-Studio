# P3B1 · Geometry ownership and solid sections

[Finalization candidate, owner checks and remaining acceptance gates](FINALIZATION.md) · Evidence below describes the preceding review.

Owner review is open. The comparison starts at `c9037ca`. The application uses the existing native Gmsh 4.15.2 / OCC builder, revision service and VTK-Wasm worker. [Decisions](DECISIONS.md) · [Parity](PARITY.md) · [Future priorities](ROADMAP.md)

## What changed in the running workbench

The original [browser replay](evidence/semantics/before.json) kept only one item selected after Ctrl-click and opened no dialog on Del for an empty component. Hiding the cylinder also hid faces needed by the block. Removing every face touched by an object lost the shared material where the cylinder crossed the block. The native model itself contained the correct four volumes.

| Check | Earlier window | Current window |
| --- | --- | --- |
| Component 2 | [Missing delete action](evidence/semantics/before-component.png) | [Component confirmation](evidence/semantics/tree-delete-component.png) |
| Cylinder hidden | [False opening](evidence/semantics/before-hide.png) | [Complete block](evidence/semantics/ssh-hide.png) · [Cylinder alone](evidence/semantics/ssh-cylinder-only.png) |
| Fragment boundaries | [Lost patches](evidence/semantics/before-domain.png) | [Common volume hidden](evidence/semantics/ssh-annulus.png) · [Outer volume hidden](evidence/semantics/ssh-adjacent.png) |
| Section through overlap | [Open clip](evidence/semantics/before-section.png) | [Filled material with interface](evidence/semantics/ssh-overlap.png) |
| Expanded Properties | [Crowded transfer action](evidence/semantics/old-width-grow.png) | [Wrapped actions](evidence/semantics/tree-grow.png) · [Narrow dock at 2×](evidence/semantics/tree-2-docked.png) |

The [old 472 px toolbar](evidence/semantics/old-width.json) allocated 75 px to 130 px of content. The revised toolbar uses labelled icons when narrow and wraps full commands at their intrinsic widths. The six actions fit in the tested docked, floating and enlarged inspectors at 341/422/472 and 266/422/472 CSS pixels. Screenshots are Linux Chromium with SwiftShader, 1540 × 950 at 1× and 1240 × 950 at emulated 2×. Captures span successive development builds. The JSON replays record the checks and native identities for each run.

## Owner walkthrough

Use the [setup and remote instructions](README.md#start), matching client and server versions. Rebuild the frontend with `(cd web && npm run build)`. Use the existing Studio Remote shortcut with a fresh private CAD directory, or launch `./review-studio.sh local-data/sem-review --cad`. Use separate projects for the examples. Keep one writer per project.

1. Add a **3D component** and a unit block. Select the project root and add another 3D component. Press **Del** on Component 2, cancel with **Esc**, then right-click and confirm deletion. **Ctrl Z** restores its identity. Try deleting Component 1 to see the blocker. Only the untouched default container structure is disposable. Even disabled features and stored selection references can block removal. Container settings leave with the empty component. Resolve dependencies explicitly. There is no cascading removal. Deleting the last empty component returns to the supported blank project.
2. In the first geometry add a vertical cylinder at (0.5, 0.5, −0.4) m, radius 0.32 m and height 1.8 m. Press **F8**. Toggle each feature with its eye or **Space**. In **Bodies**, inspect the final domains. A contributor remains represented wherever another visible contributor also owns the material. An interface seam can remain on a closed surface. Hiding the shared *domain* explicitly removes that volume from view. Hiding a *boundary* deliberately opens its surface. **Show all** resets these overrides.
3. Enable **Section**, XY at z = 0.5 m. Turn off the guide, invert and drag the plane. Inspect both sides, then try **Open clip** under **Cut surface**. With ordinary visible picking, clicking material fill selects no native face. Through selection intentionally reaches eligible native geometry behind it. A section changes the view only.
4. In a fresh model add a unit block, a cylinder at (0.5, 0.5, −1) m with radius 0.2 m and height 3 m, and another unit block starting at x = 1.6 m. Shift-click from first to last, Ctrl-click the last to remove it. **Esc** clears the group. Try Shift+Arrow and Ctrl+Space with tree focus. [Choose Difference](evidence/semantics/tree-multiple.png) and [explicitly keep Block 1](evidence/semantics/tree-choose-base.png). Review Base and Tools before adding. Select the Difference and the remaining block, then add Union.
5. Expand Union and Difference in **Feature tree**. Double-click the subordinate block, set width to 1.1 m, apply, then **F8**. Inspect the [two disconnected domains](evidence/semantics/tree-disconnected.png). Links open the same definition even for a shared input. Use **Build sequence** for chronological drag ordering. **F7** inspects a consumed operand at its original step. It has no independent final solid to hide. A selection group supplies compatible definitions within one sequence. It grants no authority to delete a group or assign physics.

## Regression evidence

* [Tree 1×](evidence/semantics/tree.json) and [2×](evidence/semantics/tree-2.json) each passed six checks, including component identity after undo, rejection of incompatible selection, explicit Difference direction and nested editing. Native volumes were 0.974336294 and 1 m³. The displayed cut agreed with 2.1 − 0.04π m² within 0.003 m². [History replay](evidence/semantics/history.json) covers editing, keyboard focus and reordering.
* [SSH loopback](evidence/semantics/ssh.json) exercised a real authenticated service via a private verified tunnel. The block contributed D1 and D3, the cylinder D2, D3 and D4. Three of 13 faces had two neighbors. The [unit block](evidence/semantics/ssh-block.png) and the overlap each gave 1 m². The two tessellated parts at mid-height measured 0.68039244 and 0.31960756 m². Hiding the cylinder kept both. Hiding D3 retained only the first. Restoring all recovered both. Just two builds were needed, before and after adding the cylinder. The [native test](test_viewport.py) checks incidence and analytical volumes independently.
* [Pipe replay](evidence/semantics/pipe.json) used a 2 m tall cylinder of radius 1 m minus an overlength coaxial cylinder of radius 0.5 m. [Oblique](evidence/semantics/pipe-pipe.png), [axial](evidence/semantics/pipe-pipe-top.png) and [open](evidence/semantics/pipe-open.png) views show the bore. The display area was 2.34102 m², within 2% of 0.75π. Native volumes before and after [intersection with a half-space block](evidence/semantics/pipe-intersection.png) agreed with 1.5π and 0.75π m³ within 1e−10 m³.
* [STEP replay](evidence/semantics/step.json) checked a 10 mm cube with a closed 2 mm cubic cavity. The [central cut](evidence/semantics/step-cavity.png) gave 96 mm², preserving the opening and access to the [original 4 mm² inner face](evidence/semantics/step-internal.png). Native volume was 992 mm³ with 12 faces. Import deletion and undo restored topology and the original asset digest.
* [Viewport replay](evidence/semantics/viewport.json) covers manual and automatic undo, geometry transfer, context recovery, independent component layers, partial visibility and reopening. The native and service suite passed 121 tests and the frontend suite passed 24. No solver acceptance threshold changed.
* The [coupled busbar replay](evidence/semantics/workflow.json) exercised cancellation, reload, solve, export and reopening the same sealed run. Protocol 1 passed on revision 3. The volume mean was 322.750177 K and the nodal mean 322.884519 K. The result remains numerically verified with physical validation unknown. No page errors, CSP violations or external page requests occurred.

## Reproduce

Use the activated review environment and installed Playwright Chromium. Use new directories on each run. See the [viewport checks](VIEWPORT.md) for the broader suite.

```bash
mkdir -p -m 700 local-data
for case in tree sections pipe; do
  STUDIO_CASE="$case" node --experimental-strip-types web/qualify-viewport.mjs \
    "$PWD/local-data/review-$case" "local-data/evidence-$case" 1
done
STUDIO_CASE=tree node --experimental-strip-types web/qualify-viewport.mjs \
  "$PWD/local-data/tree2" local-data/tree2-check 2
python -c "from pathlib import Path; from experiments.p3b1.test_imports import fixture; fixture(Path('local-data/void.step'), 'void')"
STUDIO_TEST_STEP="$PWD/local-data/void.step" node --experimental-strip-types \
  web/qualify-viewport.mjs "$PWD/local-data/v2" local-data/step-check 2
```

## Limits and owner checks

Filled sections approximate the display tessellation of each visible solid domain. Closed loops are paired by parity. A coplanar facet, invalid contour or exhausted work budget causes an explicit open fallback. Wire display stays open. The cut cannot supply assignments, native CAD measurements, scientific slices or split bodies. Shared faces use the more opaque visible side unless explicitly overridden. Transparent sorting, projected edge and point selection and through boxes retain their existing limits. Activate a component to pick it in a combined scene. Cross-sequence Boolean groups, arbitrary container deletion and deletion of individual generated fragments are outside this increment.

The earlier physical Windows review predates these changes. Repeat the walkthrough there, particularly remote startup, mixed-DPI resizing, clipping latency and selection on the physical GPU. Local SSH loopback does not measure WAN latency. The deferred durability performance and platform gates remain open.
