# P3B1 · Native parametric CAD review

[Finalization candidate, owner checks and remaining acceptance gates](FINALIZATION.md) · Evidence below describes the preceding review.

[Earlier ownership and section evidence](SEMANTICS.md) · [Earlier viewport review](VIEWPORT.md) · [Future priorities](ROADMAP.md) · [Desktop review, evidence and owner checks](REFINEMENT.md) · [Workbench amendment and acceptance evidence](AMENDMENT.md) · [Engineering report](REPORT.md) · [Qualification protocol](PROTOCOL.md) · [Decisions and P3B2 proposal](DECISIONS.md) · [Parity](PARITY.md)

This is a geometry preview on the P3A workbench. The owner decides acceptance. A new CAD project has no component, solver or physical interpretation. The existing coupled example stays available in its own project.

## Start

Use a private local directory on x86-64 Linux. Follow the [P3A setup prerequisites](../p3a/README.md#install-on-another-linux-workstation). File imports additionally need Landlock ABI 3 or later and libseccomp.so.2. On an unprepared checkout, run `./setup-workbench.sh` once. Use the pinned Python 3.12 environment, Gmsh 4.15.2 and Node 22.18+ within the 22 line. From the checkout root run

```bash
./review-studio.sh --cad
```

The first window opens maximized in application mode. Append `--browser` for normal browser controls. The launcher creates or reopens the separate `cad` project in the per-user workbench data directory. For the examples below use a **new directory per exercise**. Use a different suffix on subsequent runs. Keep the terminal open. Close the window before opening the same project with another writer.

```bash
mkdir -p -m 700 local-data
./review-studio.sh local-data/cad-a --cad
```

For remote use, prepare the server as in [P3A remote setup](../p3a/REMOTE.md) and initialize the new directory once on that server from this checkout.

```bash
.venv/bin/python -m studio.engineering "$PWD/local-data/cad-remote" --cad </dev/null
```

Use the same checkout revision on the client. Give the accepted SSH launcher the verified SSH alias, absolute server checkout and absolute project directory. The directory selects a project only at trusted launch. There is no path field in the web application. Keep host-key checking, sandboxing and the default renderer checks enabled.

## Use the editor

* Choose **3D component** or **2D component**. Select the root to add another. Use Geometry to choose the working units before entering dimensions. Bare lengths use the geometry unit. Bracketed lengths such as `5[mm]` convert from explicit units. In **Parameters**, enter a name, expression and optional description per row. SI values and units update after a short pause. Press Enter to continue down a column or paste tab-separated name, expression and description columns. **Text entry** accepts one definition per line. Choose **Use in table** and **Apply parameters**.
* Choose Geometry or a Work Plane in the tree. Filter the native feature menu with **Ctrl K**. Enter expressions and select input objects from earlier in the sequence. Use **Add feature** or **Apply changes**. Each successful action commits a revision. Unapplied fields and graphical picks are local drafts. Closing the window discards them.
* **F7** builds through the selected feature. Select a sketch child to inspect local coordinates. **F8** builds and finalizes the component. Inspect Measurements for frame, bounds, SI measures, messages and import provenance. A previous scene remains historical after an edit or failure. Correct the offending definition or use **Undo**. Build after apply also rebuilds a populated sequence on Undo. In manual mode press **F8**. **Cancel build** stops the active construction. The service discards late results.
* **Feature tree** expands linked inputs. Ctrl-click toggles features, Shift selects a range and Escape clears the group. Pick a Boolean in Properties. Choose the base explicitly for Difference. **Bodies** lists contributors and native domains of the active build. **Section** fills closed material contours by default. Select **Open clip** to see through the cut.
* Filter by name or tag. Choose **Build sequence** and clear the filter to drag vertically within a sequence. Drop above or below a peer. **Alt ↑/↓** or **Earlier/Later** move one position. Double-click to edit, use **F2** to rename and **Del** with tree focus to review deletion. Right-click for dependencies, duplicate, enable, disable and delete. **Space** toggles the view of a built object. Remove consumers before deleting their inputs. **Ctrl Z** outside text fields compensates the last committed edit. A second invocation compensates that undo. Layout undo has its own controls.
* Right-click a graphical pick for **Reveal in tree**, **Zoom to selection** and applicable visibility controls. Use the ruler for two native vertices. Click running activity at the bottom for Diagnostics. Use **Selection** to choose object, domain, boundary, edge or point as appropriate. A visible surface click uses the displayed tessellation. Choose **Through click** and press **N** with canvas focus to cycle candidates. Shift adds and Ctrl toggles. Use **B** or Alt-drag for through boxes, left to right for containment and right to left for crossing. Object and body clicks follow face membership. Edge and point clicks use projected distance. Use the list for exact native numbers, e.g. `1,3-5`. Ctrl A, Ctrl I and Escape in the view select all, invert and clear.
* Hover for a candidate and owner. Use Hide, Isolate and Show all on surface-backed entities. To position a new primitive, select one point and choose a compatible feature in the same frame. **Place at vertex** copies coordinates into the draft. It creates no constraint. Inspect values before applying.
* A pick remains provisional until you use it in a command. Save a named set on a final build, rebuild and inspect each old and new number. Clicking a resolved set restores picks. Replace or remove explicitly. For a face plane or corner operation use **Build previous step** first. After upstream edits, rebuild and reconfirm its supporting entities in order. A matching display number alone cannot authorize a selection.

## Owner check · From blank project to a parametric through-hole

Start a fresh project with `./review-studio.sh local-data/plate --cad`. The same steps work with a fresh remote project. In the workbench confirm the footer identifies the intended connection.

1. Add a 3D component in metres. Open **Parameters**. Enter `period` with `1[s]`, `width` with `2[m]` and `bore` with `0.2[m]`. Add descriptions and try **Export draft**, remove a row and **Import JSON**. Apply the table. Reapplying unchanged values should close quietly.
2. Right-click **Geometry 1** and choose **Block**. In Width enter `period` and wait for the dimension diagnostic. Clear the field. Press **Ctrl Space**, choose `width` with the arrows and Enter. Keep depth and height at 1 and press **Add feature**. To create a new symbol from a field, type an unused name, choose **Define**, complete and apply its table row, then return to the draft.
3. Focus Geometry 1 and press **Shift F10**. Collapse the branch. Right arrow expands it again. With **Ctrl K** search for Cylinder. Set x to `width/2`, y to `0.5`, z to `-1`, radius to `bore` and height to `3`. Add it and press **F7**. Verify two separate input domains.
4. Choose **Geometry → Difference**. Click **Pick base** and pick the block away from the cylinder. Click **Pick tools** and pick the projecting end of the cylinder. Compare the [input preview](evidence/ux/operands.png) with the tree labels. Try **Replace** on the block and click the cylinder. Resolve the overlap by keeping it in the tool group. Remove the block chip, press **Pick base**, click the block in the tree and choose **Done picking**. Add the feature and press **F8**. Check one domain, seven boundaries and about 1.8743363 m³.
5. On **Selection**, choose Domain, pick domain 1, name the set `Part` and choose **Save set**. Switch **Manual build** to **Build after apply** and change `width` to `3[m]` in Parameters. Check the new 2.8743363 m³ native volume and the remapped domain. This preference applies to supported feature and parameter edits in the working component. For local sketch children it builds the child prefix. For an edit during a running attempt, wait for the attempt to finish or cancel it and build explicitly.
6. Set the block width to `-1` and **Apply changes**. The definition saves but the kernel refuses construction. Inspect the historical geometry label and open **Diagnostics**. Use **Undo** and wait for the assisted rebuild. In manual mode press **F8**. **Project → Export viewport PNG** saves a picture. Every applied edit already has its own saved revision. Closing drops unapplied drafts.
7. Collapse Geometry 1, close the window and let the writer exit. Launch the same directory again, expand the branch and press **F8**. Check saved revisions, descriptions and topology in Measurements. Recall **Part** and verify its source revision. An ambiguous or lost reference requires explicit reselection.

## A · Reconstruct the busbar

Start with the empty `cad-a` above and a 3D component in metres. In Parameters choose **Text entry**, paste all seven definitions, choose **Use in table** and **Apply parameters**.

```text
L = 9[cm]
rad_1 = 6[mm]
tbb = 5[mm]
wbb = 5[cm]
mh = 3[mm]
htc = 5[W/(m^2*K)]
Vtot = 20[mV]
```

Keep unspecified fields at their defaults. The numbers below are valid only for the listed native sequence. Check positions before applying.

| Parent | Add | Inputs and action |
|---|---|---|
| Geometry | Work Plane 1 | Quick plane XZ |
| Plane 1 | Rectangle 1 | Width `L+2*tbb`, height `0.1` |
| Plane 1 | Rectangle 2 | Width `L+tbb`, height `0.1-tbb`, local y `tbb` |
| Plane 1 | Difference | Rectangle 1 minus Rectangle 2. F7 |
| Plane 1 | Fillet | Local point 3, radius `tbb`. F7 |
| Plane 1 | Fillet | Local point 6, radius `2*tbb`. F7 |
| Geometry | Extrude 1 | Plane 1, distance `wbb`. F7 |
| Geometry | Work Plane 2 | Face parallel, boundary 8 |
| Plane 2 | Circle | Radius `rad_1` at the local origin |
| Geometry | Extrude 2 | Plane 2, distance `-2*tbb`. F7 |
| Geometry | Work Plane 3 | Face parallel, boundary 4 |
| Plane 3 | Circle | Radius `rad_1`, local x `-L/2+1.5[cm]`, y `-wbb/4` |
| Plane 3 | Copy | That circle, local y displacement `wbb/2` |
| Geometry | Extrude 3 | Plane 3, distance `-2*tbb`. F8 |

Expect seven domains and 43 boundaries. Inspect boundaries 7, 14 and 43. These are the contact faces in the separate scientific fixture. Select domain 1 alone, save a set named `Body` and press F8. The last step commits revision 18 if you followed this exact sequence. Close the window and run the comparison below. The verifier requires this exact history and set.

```bash
.venv/bin/python -m experiments.p3b1.verify_browser local-data/cad-a
```

[Local sketch](evidence/sketch.png) · [Final build](evidence/busbar.png) · [Contact selection](evidence/contacts.png)

## B · Independent part

Open `./review-studio.sh local-data/cad-b --cad`. Add a 3D component and `width = 2[m]`. Insert a block of width `width`, depth and height 1. F7 gives 2 m³. Add a cylinder at `(width/2, 0.5, -1)`, radius `0.2`, height 3. Subtract the cylinder from the block. Move the result by 5 along x. F8 gives one domain with volume `width - π × 0.2²` in cubic metres for width expressed in metres. [Independent part](evidence/independent.png)

1. Save domain 1 as Part. Move the cylinder earlier, set width to `3[m]`, build all and inspect the remap. Moving Move ahead of Difference must be refused.
2. Enter `1[s]` for block width to see a dimensional rejection. Enter `-1` and build to test the kernel failure path. Undo and rebuild.
3. Delete Move and recreate it with the same displacement. Rebuild. The old owner is lost even when its short tag is reused. Inspect the old revision. Reselect before replacing the set.
4. In a separate 2D component create a rectangle of width 2 and height 0.4. Build and check 0.8 m². Duplicate it, disable the copy, move it beyond the original before enabling it, then delete and undo.

## C · Import and reopen

Generate a real two-solid STEP outside the project.

```bash
.venv/bin/python -c 'from pathlib import Path; from experiments.p3b1.test_cad import cubes; cubes(Path("local-data/two.step").resolve())'
./review-studio.sh local-data/cad-c --cad
```

Add a 3D component. Change Geometry to mm and apply. Add Import, choose the STEP and leave repair enabled. Download original from the saved Import and compare bytes with the source. Use Move with that input and x displacement `2[mm]`. F8 gives two domains totalling 2e-6 m³. The first box spans x from 2 to 12 mm. Inspect the [import](evidence/import.png), provenance and adjacency. Save a set, rebuild, close, reopen the directory and build again. The input is stored by checksum. No external CAD path is needed.

For a private independent copy, close the writer and supply the actual head revision. This copies the head model and referenced assets to a new identity. Keep the original for its complete history.

```bash
.venv/bin/python -m studio.engineering "$PWD/local-data/cad-c" --fork "$PWD/local-data/copy-c" --base 6
```

Move the complete closed project directory for relocation. Keep SQLite sidecars together. CAD archive export is gated. Use the existing desktop archive route for projects containing solutions or unsupported definitions.

## D · Scientific regression and reproducibility

Launch `./review-studio.sh local-data/reference-d` without the CAD option. Follow the [accepted coupled walkthrough](../p3a/README.md). No model constructed in A–C can invoke those checks.

The browser driver uses the visible workbench controls in sandboxed Chromium on a graphical Linux session. Supply new project paths. Do not reuse a project from a manual walkthrough. For C generate the STEP as above. Run from the checkout root.

```bash
export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD" ALPHA_NUMERICAL_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 QT_QPA_PLATFORM=offscreen
node web/qualify-cad.mjs "$PWD/local-data/ui-a" local-data/shots
python -m experiments.p3b1.verify_browser local-data/ui-a
node --experimental-strip-types web/qualify-cad-ux.mjs "$PWD/local-data/ui-plate" local-data/plate-check
node web/qualify-cad.mjs "$PWD/local-data/ui-b" local-data/shots independent
node web/qualify-cad.mjs "$PWD/local-data/ui-c" local-data/shots import "$PWD/local-data/two.step"
python -m pytest -q experiments/p3b1 tests/test_selection_provenance.py tests/test_step_import.py
node web/qualify.mjs "$PWD/local-data/ui-d" local-data/science workflow
python experiments/p2/qualify.py local-data/series
python experiments/p2/replay.py local-data/series --compare
```

Keep sources, packages and solver fixed during a full comparison. The independent protocol and evidence limits are in the [report](REPORT.md).

For the compatibility record and a separate interaction run on a disposable copy of the browser project, continue in the same shell. The observer writes new files and will refuse an existing report.

```bash
python -m experiments.p3b1.verify_imports local-data/imports.json
python -m studio.engineering "$PWD/local-data/ui-a" --fork "$PWD/local-data/measure-a" --base 18
node web/measure-cad.mjs "$PWD/local-data/measure-a" local-data/interaction.json
```

For an SSH replay of B, initialize an empty CAD directory on the host as described above. Pass the absolute host project path, a **local** output directory, the independent profile, an empty asset argument, the verified SSH alias and the absolute host checkout path.

```bash
node web/qualify-cad.mjs "$REMOTE_CAD" local-data/ssh-shots independent '' "$SSH_ALIAS" "$REMOTE_CHECKOUT"
```

For the amended workflow use another newly initialized empty CAD project on the SSH host. The driver exits and reconnects to the same project.

```bash
node --experimental-strip-types web/qualify-cad-ux.mjs "$REMOTE_PLATE" local-data/ssh-plate "$SSH_ALIAS" "$REMOTE_CHECKOUT"
```
