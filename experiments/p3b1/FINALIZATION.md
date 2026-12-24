# P3B1 finalization review

**Owner accepted P3B1 on 25 December 2026.** The accepted application commit, physical review and final qualification evidence are recorded in [ACCEPTANCE.md](ACCEPTANCE.md).

The review started at `2c920ecf98fa5f4df0ed70cf80f0d5e29826d73e`. The original code and test series ended at `359afe19eda198584f86d80c2ee5a46135261d54`. The restricted session packaged the work locally. The subsequent recovery qualified and published `12b1c73da3d43f621a54695bc9a697a6f903b306` to [PR #20](https://github.com/kertser/Alpha-Numerical-Studio/pull/20). The [decisions](DECISIONS.md#finalization-review), [capability delta](PARITY.md#finalization-delta) and [follow-up](ROADMAP.md#follow-up-to-the-finalization-candidate) remain applicable.

## Owner walkthrough

1. [Launch Studio](README.md#start) with a disposable CAD project. Add a 3D component. Use **Create feature** to add a unit block and a cylinder of radius 0.32 and height 1.8 at (0.5, 0.5, −0.4). Check the destination printed in the menu. Press F8.
2. Hide the cylinder with its eye. Check the block for a circular imprint in **Surface**, then switch to **Interfaces** to see the partition. Toggle outlines. Restore the cylinder and hide the block. Compare with a true Difference made from the same inputs. The bore should keep both opening rims. Hiding an individual domain exposes its neighbours. Hiding a boundary opens the displayed skin only.
3. Set opacity, make a section and change the camera. Hide a contributor and press F8 again. Repeat with **Build after apply** and a parameter edit. Check Undo and any released overrides in **Measurements**. Use Ctrl K to compare **Show all objects** with **Reset view**. Check the active component again after reopening and rebuilding. Save a named camera view for recall across sessions.
4. Create a Union from two explicit inputs. Add a separate block. Drag that block before Union in **Feature tree** or press Alt ↑ on the block. Inspect the operands and switch to **Build sequence** to verify the actual order. Attempt to move an input past its consumer. A rejected change must leave the revision unchanged.
5. Ctrl-select definitions. Press Delete and cancel once. Try selecting the inputs alone, then the operation and both inputs. Confirm the valid group, verify one revision and use Ctrl Z once to restore the group. **Undo layout** is a separate View command.
6. In **Measurements**, sort by volume, change the digit count and copy a cell. Inspect the native readings and CSV. The CSV identifies its build and uses SI area or volume and labelled coordinate units. Check a bare 90° angle against a unit-bearing expression. Enter finishes local editing and Escape restores the field on focus when suggestions are closed. Apply saves the revision.
7. Open the existing coupled example separately for **Temperature**. Compare Viridis, Cividis and Classic Studio. Choose Blue–red with a meaningful reference inside the temperature range. Check the legend, field and original values together.

## Evidence and boundaries

The reviewed [historical screenshot](evidence/semantics/ssh-hide.png) shows a circular trace on the block. The earlier edge predicate admitted any curve incident to a remaining face. Native fragmentation leaves both plane patches eligible after hiding the cylinder. The new policy considers exposed adjacency and native continuity. Source review also found build-time mask resets, tree ordering restricted to History and a single-definition deletion path. The restricted session stopped before baseline browser interaction. The later Linux browser replay reproduced the owner observations and captured the reviewed and candidate views at normal and emulated high DPI. The before-and-after captures are in the [hosted engineering artifact](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51681520978/artifacts/17807373586).

[Recorded native inventories and timings](evidence/finalization/projection.json) come from [fresh native builds](qualify_display.py) evaluated by the [frontend projection](../../web/qualify-display.mjs) on Linux with Gmsh 4.15.2 and Node 22.23.5. The benchmark uses the earlier edge rule on the same inventory. It reports median CPU microseconds per update over 50 batches of 200 after warm-up.

| Scene | Earlier eligible curves | Surface | Interfaces | Earlier µs | Surface µs |
|---|---:|---:|---:|---:|---:|
| Cylinder hidden on block | 15 | 12 | 15 | 4.51 | 9.12 |
| Cylinder and cone hidden on block | 28 | 12 | 28 | 14.56 | 35.41 |
| Boolean bore | 15 | 14 | 15 | 2.08 | 4.91 |

The bore retains two circular rims. The cylinder alone has two rims. The inventory comparison checks every entity before and after projection. The added CPU work includes face, curve and point eligibility. These numbers exclude native construction, VTK, transfer, GPU work and frame latency. They cannot establish interactive performance on a workstation.

A second native sequence holds a hidden domain and 40% object opacity through a parameter resize and undo. Reordering moves the opacity from object 2 to object 1. Replacing the hidden owner releases its domain mask with a specific warning and leaves the other opacity intact. This checks the data crossing the native and frontend boundary. The later browser replay also exercised preference persistence through Build All, graphics recovery, component switching and reopening.

### Historical results from the restricted session

| Local check | Outcome |
|---|---|
| `python -m pytest -q experiments/p3b1` | 39 passed. The owner authentication test failed on socket creation with EPERM before its assertions. The expanded support-prefix test also passed separately. |
| Selection provenance, STEP import, GUI M2, P2 contracts and commands | 65 passed |
| `experiments/p2/test_jobs.py` | 23 distinct tests passed across two runs. The first stopped by signal after 19 passes. The remaining four ran separately. Collected IDs were compared with the passing IDs. |
| `tests/qualification/test_busbar.py` | 5 passed using the checksum-pinned offline serial Elmer 26.2.1-1 package. MPI bootstrap could not create a local socket. |
| `python -m experiments.p3b1.qualify_display` | All projection and native history assertions passed |
| `npm test` and `npm run build` in web | 13 files and 31 frontend cases passed. TypeScript and production bundle passed with Lucide directive warnings. |
| Structural render | Server-rendered tree with four definitions, three confirmation states and native domain table passed a markup smoke check. No browser layout or input events were exercised. |
| Schema, capability ledger, workflow YAML parsing and script syntax | Passed locally |

## Completed qualification after recovery

The local authentication test passed once loopback was available. Native and service tests, scientific and solver regressions, frontend and production-build checks, and the six-width comparison passed. The sandboxed Linux browser replay exercised the reported CAD paths at 1540 × 950 at 1× and 1240 × 950 at emulated 2×. Hosted engineering and the aggregate gate passed. The owner separately completed physical workstation review and accepted the candidate. [Acceptance and evidence boundaries](ACCEPTANCE.md) · [Hosted Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51681520978)

Quantified camera and selection latency on physical Windows hardware remains open. The zero-sample VTK-Wasm configuration dates to the early WebGL2 path with a background readback check. The history reviewed gives no definitive reason for disabling multisampling. A controlled performance and picking comparison remains future qualification work.

## Limits and deliberate deferrals

The continuity hint uses finite native samples. Complex imported tangencies may need further inspection. Interfaces preserves access to underlying topology. Display reassociation errs toward visible entities when replacement is uncertain. Overrides that exceed the 32 KiB workbench preference budget last for the session with a warning. Local and prefix views are transient. Deletion is bounded to a single component and at most 160 supplied IDs. Unselected children and surviving consumers block group deletion.

The design retains the navy identity and light theme. Full theme switching, multisampling changes, manual or logarithmic ranges, screen scale overlays and further editor decomposition remain [scheduled for separate qualification](ROADMAP.md#follow-up-to-the-finalization-candidate). No new physics, deployment, release or production channel change is included.
