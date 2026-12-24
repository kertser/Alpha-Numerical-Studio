# P3A owner review amendment

**Acceptance pending.** Same browser workbench, P2 engine and stationary busbar scope. The original [engineering report](README.md) retains the initial qualification history. See [updated parity](PARITY.md) and [remote launch and Windows benchmark](REMOTE.md). No production update, distribution or P3B change.

## Review installation

```bash
cd /home/mike/Alpha-Numerical-Studio-p3a
./review-studio.sh local-data/p3a
```

The prepared project contains the previous verified revision 3 result. Open Studies → Open result. For a new project use another unused path. A new checkout needs [setup](README.md#install-on-another-linux-workstation). The launcher still requests software rendering locally on the reference machine. Use `--browser-default` to probe the local default. Remote clients start with browser defaults.

![Three selected contact faces and their native owners](evidence/amendment/selection-select1.png)

The [owner JPEG](../../web/public/identity/alpha-numerical-studio.jpeg) is byte-identical to the supplied file. The pairing screen uses the full logo. Keep it on white with its wordmark for document title pages. The [scalable icon](../../web/public/identity/studio.svg) simplifies the alpha, surface and colour progression for small sizes. A white keyline/background preserves contrast on dark and light surfaces. This is the header, compact, application and favicon asset. OS-specific installer integration and report authoring remain separate.

## Boundary inspection

| Action | Control |
|---|---|
| Select a front surface | Click in Surface, Mesh or Temperature |
| Add or toggle | Shift click adds, Ctrl click toggles |
| Rectangle | Click the dashed rectangle or press B with canvas focus. Alt drag is a temporary box where the desktop permits it |
| Window | Drag left to right to enclose every displayed triangle belonging to a boundary |
| Crossing | Drag right to left to include any intersecting boundary, including touching edges |
| Scope and edit set | Open the checklist with the count, choose Boundaries or Contact faces, tick members or follow the feature label |
| All, invert and clear | Inspector buttons, or Ctrl A, Ctrl I and Escape with canvas focus. Escape during drag cancels the gesture |
| Camera | Single-selection mode keeps left orbit and Shift drag pan. Right drag pans in both modes. Wheel zooms |

Both rectangle directions pass through occluding layers. Use Shift or Ctrl with a rectangle to add or toggle. Select all replaces the set with the filter scope. Invert toggles that scope. Clear removes the whole set. A contact filter restricts the front hit, without searching behind an intervening face. Wireframe and hidden surfaces exclude pointer picks. Only the boundary level is supported. The other levels are explicitly unavailable.

[Window gesture](evidence/amendment/rectangle-select1.png) · [Diagnostics](evidence/amendment/diagnostics-select1.png) · [Solved project](evidence/amendment/temperature.png)

Membership is a set of native boundary numbers scoped by project, component, revision, build and topology. The scene carries native signatures and owning node UUIDs. CAD, quadratic mesh and result layers use this common identity. A front pick resolves the VTK cell back to a boundary. The directional query projects the unchanged Float64 coordinates at the actual backing aspect into normalized CSS coordinates. Crossing tests the rectangle and triangle separating axes. Window membership requires all children of an entity. Curved containment is limited by display tessellation. No member is stored as a triangle ID.

Selection is provisional. Only the existing P2 single-contact preview and deliberate commit can change the electrical assignment. Clear does not remove a physical condition. Historical scenes cannot target the current model. Build changes, mismatches and late replies invalidate pick use. The query, selection and named-reference types leave room for additional hit policies and native remapping. Occluded candidate cycling, named-set persistence, arbitrary CAD assignments and edge/point/domain editing remain open.

## Evidence and limits

* [DPR 1](evidence/amendment/select1.json) and [DPR 2](evidence/amendment/select2.json) passed against actual CAD, mesh and temperature scenes. Tests picked 7 and 43, inverted the three-contact scope to 14, tested both box directions at contact 43, restored floating panels, selected all 43 boundaries and inverted to empty. Camera pose and revision stayed unchanged by selection. A perspective run also passed.
* [Fresh browser workflow](evidence/amendment/workflow.json) exercised drafts, unit errors, commit, undo, meshing, Elmer cancellation, another solve across reload, save and restart. Stationary volume mean 322.7501770885789 K. [Replay](evidence/amendment/replay.json) matched 37,268 native points, 298,144 temperature bytes, 10,026 quadratic boundary faces and 40,104 children. Largest absolute difference from P2 was 3.83 × 10⁻¹¹ K. Execution completed, convergence recorded, unchanged single-case verification passed and physical validation remains unknown.
* [SSH fault exercise](evidence/amendment/ssh-recovery.json) used isolated OpenSSH client and server processes on this Linux workstation, a temporary loopback-only key-authenticated test daemon and a headless server session. Killing SSH during solving and reconnecting found one original run. Elmer completed and the verified field opened. This exercises the actual tunnel and owner lifecycle. Separate machines, high-latency WANs, Windows GPU performance and site-specific logout policies remain unqualified.
* The [default probe](evidence/amendment/ssh-default.json) reported Mesa 25.2.8 and the NVIDIA adapter with WebGL enabled. VTK background pixel readback failed. [Explicit SwiftShader](evidence/amendment/ssh-software.json) passed at 497 × 453 backing pixels, 7,218 CAD triangles and 4,378 points. For 40 camera steps worker p50/p95 was 15.3/90.1 ms. Browser action through two frames was 363/739 ms including automation. These observations overlap other tests. No hardware speedup or sustained performance qualification follows. The GTX 1660 Ti requires the owner-side benchmark. P2's deferred latency gate and FULL durability remain unchanged.
* Resize submissions now skip identical backing dimensions. Motion and resize events coalesce at animation frame boundaries. Unchanged layer settings and overlay-only axes changes avoid redundant VTK redraws. The worker caches immutable context details. Picking remains read-only until the UI checks identity. No adaptive geometry reduction, field downcast, browser sandbox exception or relaxation of CSP. Worker frame statistics cover the last 40 submissions and exclude presentation. Hardware acceleration is unverified unless independently confirmed. WebGPU remains disabled.

Run the [original checks](README.md#reproduce-the-checks), then run the following from the same test shell with its solved disposable model. The new profiles reset that test layout. The [SSH instructions](REMOTE.md) give the independent connection, loss and benchmark commands.

```bash
for profile in select1 select2; do
  node web/qualify.mjs "$D/model" "$D/evidence" "$profile"
done
```

Local checks passed with 86 regression tests, six host and CI tests, eight client tests, the production build, P1 register, schema and ledger checks. The draft PR carries the hosted check results for the submitted revision. The Windows gate parses the PowerShell launcher and checks its parameter surface. Interactive Windows testing remains a separate requirement.
