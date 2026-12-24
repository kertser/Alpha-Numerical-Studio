# From a contact to a defensible finding

**Selected direction · An investigation beside the field.** An engineer should be able to point to a feature, establish what was prescribed there, test a change, and write down what the evidence supports without losing the original question. The measure of success is whether a second person can retrace that decision.

[Run the trial](README.md#running-the-lab) · [Manual at 1024 × 768](evidence/gl-compact.png) · [Mesh](evidence/gl-mesh.png) · [Midplane](evidence/gl-section.png) · [Contour](evidence/gl-iso.png) · [Draft artifact](evidence/note.json)

![The field with a six-point width sweep, model navigation and no assistant surface](evidence/gl.png)

## Three studies of the same job

These are design explorations. Only A was built. The question in all three is whether widening a Joule-heated busbar affects temperature under the same prescribed 20 mV.

### A · Field first — chosen for the everyday workbench

Start with the object large enough to acquire a contact. Follow **Electric potential → face 43 → 20 mV** in either direction. Keep the question in sight while changing the view. Choose a specimen in the row of solved widths. The graph follows it, the inspector changes with the object, the question stays. For a recurring task, a single selection goes straight to an existing run. Comparing the impact before opening another run is a separate, deliberate path.

Give the field pale neutral space and the reading surfaces white paper. Reserve the thermal ramp for measured or computed magnitude. Use deep teal for actions and the active specimen, orange for inspection, and type plus units for meaning. A high-contrast band carries project and document identity. Tabular numbers align the sweep. The small axis indicator rotates with the object. At laptop width, reduce labels before reducing the space for the conductor. Keep the alternative boundary list. A spatial selection should never require seeing through the model.

### B · Notebook first — strongest for a researcher working with a colleague

Open on an argument in reading order. Drop a field into the margin of a paragraph and promote any expression to an executable evaluation. An inline colleague might challenge the quantity definition and propose a competing test. A reader reviews the evidence in situ and can fork the paragraph with a different run. A report emerges from revisions of this page.

```text
Does a wider strip run cooler at 20 mV?                Draft 03

     ⟨T⟩ = ∫Ω T dV / ∫Ω dV          all domains  ·  stationary
     50 mm     322.750 K            [inspect source]
     80 mm     312.848 K            [inspect source]

     Could a local hot spot survive the lower mean?
     → Insert nodal maximum series  ·  compare all six widths
```

This invites explanation early. It buries topology and makes switching from a hot spot to the correct boundary a detour through an embedded viewport. Retain the reading order for the report and make every evidence link reopen the exact view.

### C · Comparison first — strongest for a principal investigator

Begin with aligned small multiples indexed by the controlled parameter. A shared crosshair on the chart moves a common plane through all specimens. Pin one as a reference, partition exceptional values into a review queue, open any pair at full scale. In the future the queue also holds blocked jobs, disputed claims, grants near their budget and pending decisions. Delegation never changes the order of a comparison in progress.

```text
                         50       60       70       80       90      100   mm
Volume mean / K       322.750  318.515  315.318  312.848  310.856  309.236
Nodal maximum / K     330.450  326.410  323.350  320.980  319.078  317.525
                      pinned                     compare
Evidence still needed      mesh sensitivity · operating criterion · validation
```

This is compelling for ranking, weak for construction and risky on low-memory clients. Comparing panels also requires an explicit common range and comparable support. Keep its synchronized strip and a future paired, locked-scale comparison. Do not open six live renderers.

**Choice.** A minimizes the distance from boundary to property, has a persistent place for the inspector and avoids requiring a document or campaign before an engineer can begin. It borrows one-click evidence insertion from B and the navigation strip from C. B is the better writing mode and C the better batch review mode. Both should reopen the same object and evidence, never fork the scientific state implicitly. These are design judgements. No user preference or speed advantage over Qt has been measured.

## Owner review · One project, several ways to work

Keep the field and investigation visually connected. A user may instead start in a dense model-building arrangement, work across several plots, or open a paper full screen. These are examples of user-configured arrangements, with one shared command set. The six-row prototype is a research instrument. Its short tree, fixed views and dialog are not the extent of the workstation. See the [preservation and enhancement register](PARITY.md).

### Journey 1 · Repair a part and change a boundary

Open an imported assembly. Inspect the file unit, proposed repair, solids and voids before committing. Filter the hierarchy by an electrode label, follow the boundary back to the feature, then reveal the complete geometry sequence. Build through the feature, orient to its work plane, inspect the normal and change a dimension. Compare the next build with the last valid shape. Review identities lost or split across the edit before applying it to the mesh and coupled model.

Float the property editor and resize the graphics area. Cycle through the hits under the cursor, inspect both sides of an interface and verify the intended feature with labels or by entering numbers. Highlight all members of a named selection without losing the working set. Review what a lower boundary condition overrides. A graph or task update never steals the active picking target. Return via history to the exact node and restore its expanded neighbors.

### Journey 2 · Test a hot spot, then write about it

Link two views of the same saved sweep with a shared camera and an explicitly locked temperature scale. Keep the 50 mm reference pinned while exploring the 80 mm run. Slide the plane through the contact. Step to an exact coordinate with the keyboard or type it with a unit. Add perpendicular planes, isolate a domain and adjust an isosurface by threshold or count. A precise readout names the value, frame, units and whether a proxy is showing. A changed threshold can invalidate the current pick. An empty contour is a visible result, distinct from a failed filter.

Select an original result point, inspect the material coordinates and compare its evaluation to the volume mean, with weighting visible. Insert a linked figure, table and series into the current report section. Keep the report open while adjusting the plot. The author decides whether to refresh the inserted figure, add a second one, or leave the evidence as cited. Changing a view never changes the meaning of an existing sentence.

### Journey 3 · Alternate between independent and assisted work

Start a report offline before any solve. Keep it open beside the model, rearrange sections, enter equations and cite the chosen material law. Dock the residual plot beside a table during a thermal-stress study. If assistance is available, ask for a critique scoped to one assumption and one run. A suggested paragraph and alternate chart appear as a reviewable change at that location. The human can accept the chart only, revise its caption or reject both. A manual route to the same chart and the underlying evaluation remains available throughout.

Take over after disconnect. Inspect the run and remaining authorization, stop or retain the job, continue editing, then recover after closing and reopening the project. Restore the cursor, source links, pending suggestions and unsaved work independently of where the windows were placed. Freeze a reviewed edition and retain the original when later results arrive.

## Task walkthroughs on the working prototype

[Browser checks](trial.mjs) automate the paths. Counts below describe intentional actions on the loaded 50 mm example. They exclude field entry, waiting, camera positioning and scrolling. The UI names the local experiment and saved results throughout.

| Task | Deliberate path | Observation and hazard |
|---|---|---|
| Inspect a boundary with AI off | Click a protruding bolt end, or choose Electric potential in the model, or use Boundary ID | Each route should show the prescribed condition. The two ground contacts have different IDs. Orange covers field colour, so deselect for the thermal reading. All-domain plot scope stays explicit. |
| Examine the interior | Slice → Field or Mesh → Field | The section at y = −25 mm cuts the potential bolt. A derived cell cannot be used as a source face. Selecting a boundary in the list returns to the surface. |
| Reject a bad edit | Type 80 K and press Enter. Try 80 mm, Preview → Reject | A saved width in mm is required. The first path cannot open anything. The second preserves the run. This deliberately narrow lookup is the only input grammar in the trial. Full Studio expressions remain a native responsibility. |
| Compare without assistance | For the prefilled 80 mm use Preview → Open candidate. For direct inspection use the 80 sample | Two activations with review or one direct selection. The change in volume mean is −9.902 K. Opening clears the old face. No model is edited and no solve starts. |
| Write a finding | Insert plot and table → edit series, precision and text → Save draft JSON | Two activations plus edits. Visiting another run leaves the note pinned. It says when its source differs. The marker on the graph identifies the source width. |
| Work with a colleague | Opt in with `?assist`. Select Electric potential → Explain selection → Test assistant → Allow once | Scripted UX only. Explanation identifies the run and boundary. A read scope names both saved summaries and the quantity. Deny preserves manual controls. No real credentials, inference, security enforcement or accounting. |
| Challenge the proposal | Change the run or quantity during review. Reject the stale proposal. Repeat and choose Simulate offline → Take over → Open candidate | Stale review loses Open. The second path reaches exactly the manual 80 mm record. The proposal can be read without its producer. Manual comparison and drafting continue. |
| Lose the display | Inject WebGL context loss, insert a table, retry WebGL2 | All six rows remain. The retry builds a fresh view from the selected record. Camera restoration is still needed. |

![A scripted, bounded comparison with the selected voltage contact, explicit change and manual review](evidence/gl-review.png)

[Offline takeover](evidence/gl-offline.png) keeps the proposal in place. The test assistant adds work for a trivial comparison. A two-click lookup warrants a direct control. Assistance earns space when it can explain an ambiguous choice, propose a discriminating test, watch an expensive run or find counterevidence. No empty conversation rail or mandatory account is present in manual mode.

## Authoring as engineering work

![Manual composition with an editable series and source pin](evidence/gl-note.png)

[Table, equation and citation](evidence/gl-table.png) · [Source values and hashes](evidence/note.json) · [Version and release design](DECISIONS.md#11--editable-scientific-documents)

The plot may show the nodal maximum while the interpretation discusses the volume mean. The linked table includes both. The distinction is intentional and the author should be prompted to check the caption and claim when a series changes. Numeric rows are read-only, with editable precision. Graph and table are regenerated from structured records. Editing prose, changing a series, selecting precision, or closing and reopening the note leaves underlying values intact. A run switch alone cannot update evidence. Pin current run or insert again deliberately replaces the one local binding. The export counter is session-local. Refreshing the browser discards unsaved work. The JSON is inspectable and has no importer in P1. Equations and citations are text, with no bibliographic resolution or typesetting.

**Target workspace.** Reports open independently, support multiple drafts and retain the author’s place when moved, docked or maximized. A writer can start without an investigation, model selection, solver or AI. The document owns an outline, cross-references, revision history, recovery and export checks. Select a dataset, expression or part of a chart and insert at the current writing position. Enter a full-page document with a margin for source, assumptions and unresolved checks. Return to the exact view with the cursor preserved. Pin a figure with its camera and scale, link its underlying table, and edit axes and references independently. A researcher can request a draft explanation of a single selection, compare it inline, adopt sentences individually or keep the original. Rejecting prose preserves the measurements. Concurrent edits to the same block require a three-way review. A reviewed edition is frozen. A later refresh shows a new edition alongside the original.

## Beyond this fixture — behavior to test, not implemented in the lab

* **Build manually.** Start with component, dimension and physics, create geometry and inspect named sets. Give each property a dimensional preview, exact local help and a route to all dependents. Build mesh, set study, preflight, resolve installation, run and stop from the study. Keep the original tree, model navigation, shortcuts, results, scripts under existing local trust, recovery and reports available in Qt until equivalent accepted paths exist. Each new web operation must work with assistance absent.
* **Investigate.** A selected quantity can seed an editable question with subject, spatial support, frame, assumption and criterion. Try a competing explanation such as mesh concentration near a contact. A change from fixed voltage to fixed current needs a different model. No claim about that alternative belongs to this sweep. Save plans even when a requested operation is unavailable. Show unsupported physics, missing installation, insufficient evidence and denied permission distinctly.
* **Delegate.** Show the exact proposed branch, data crossing the boundary, maximum runs, compute, spend, expiry and stopping rule before a grant. In this example a future researcher might authorize only two mesh checks, offline, with no publication. Let humans submit the same plan themselves. Display queued, running, blocked, failed and unknown work in the study, with unobtrusive progress and a route to logs. No cursor movement. A disagreement appears at the affected assumption, with alternatives and evidence. A reviewer can ask for a revision without adopting anything.
* **Interrupt.** Pause future launches, revoke access, stop a named run, or take over the branch independently. Name any jobs still running and show cancellation pending until confirmed. Preserve failures, partial outputs and reservations. A returning human or authorized successor sees objective, decisions, receipts, resource balance, current branch, open claims and next test. A new human edit invalidates overlapping proposals. Resume requires rechecking scope. A provider outage cannot disable manual commands.
* **Review.** Group changes by scientific consequence. Recheck topology and validation for the selected subset, including newly orphaned dependencies. Allow adoption only after preview. A converged run with no established accuracy stays exploratory. Require limitations even when all six points agree. An alternative criterion produces a new decision record.

## UX risk and next test

The first three journeys above are proposed usability tests. The screenshots and automated walkthrough below the journeys cover only the smaller P1 trial. The most consequential failures involve plausible-looking results and lost work.

| Risk | Evidence or hypothesis | Next gate |
|---|---|---|
| Silent loss behind a compact interface | Toolbar checks alone omit context-only sketch operations, property dialogs and coupled workflows | Replay the complete CAD-to-solve path from tree, commands and keyboard. Preserve an unfiltered hierarchy and reasons for disabled operations. Track every exception by register ID |
| Layout damage or lost edits | Reparenting a canvas can reset camera and picking geometry. A detached panel can disappear with a display | Test split, resize, tab, detach and restore with an active draft, a running job and a report cursor. Recover all windows on a single screen and verify exact picks |
| Stale slice becomes evidence | Rapid dragging may finish out of order. Desktop and direct quadratic contours differ on the measured busbar | Reverse slider direction under load. Require last-value agreement with exact input, cancellable preview and no export from stale or approximate frames |
| Misleading model edits | Similar part names, scope changes, implicit overrides and conflicting unit policies can change the physical problem | Compare generated inputs and invalidation before adoption. Explicitly adjudicate the [temperature editor discrepancy](evidence/unit-editor.json) before claiming shared validation |
| Report becomes a snapshot gallery | Modal editing loses context and makes linked revisions hard to inspect | Keep editor and evidence open simultaneously. Test independent save/recovery, manual edits, rejection of stale refreshes, conflicting block changes and immutable published values |
| Apparently identical colours between widths | Each view uses its own full range and cube-root scale. A yellow spot can be cooler than a different blue one | Lock the scale by default for paired views. Require readers to identify units, statistic, run and range before interpreting colour |
| False selection confidence | The same three numbers recur across different geometry hashes. A mesh highlight can obscure temperature | Show source revision, clear or reconfirm selection, add outline-only highlight, candidate cycling and linked keyboard navigation. Zero wrong bindings |
| Lost context or focus | The compact layout fits the tested width. The review may need vertical scrolling and rebuilding controls can lose focus | Test tab order, 200% zoom, high contrast, screen reader and focus return. Announce review changes without taking focus. No task should require a pointer |
| Transient controls feel inert | Software rendering can block input. The lab ignores concurrent scene requests while busy | Show queue state, coalesce the latest camera input only, preserve typed drafts, cancel stale loads. Measure action through visible feedback, including emphasis |
| Overconfidence in assistant or graph | A smooth connecting line joins six samples. A proposed change may be mistaken for a completed run | Distinguish sampled values, estimates, checks and claims. Require a reviewer to explain what happened after reject, stale review, interruption and adoption |
| Draft or evidence loss | One in-memory note and explicit JSON save only | Durable drafts, crash recovery, conflict and stale-source tests before relying on web authoring |

Next run a counterbalanced comparison with experienced Studio users, a first-time engineer and a research lead. Start in either R0 or the new client, alternate order, keep the model and prompts identical. Ask them to find the voltage boundary, distinguish the two means, reject a stale proposal, recover after interruption, and author a finding without assistance. Include a second task on an imported part and a coupled study. Ask the participant to restore a lost panel, move an exact slice and reopen a report after a rerun. Record task completion, misbindings, intervention, time to first correct choice, keyboard-only completion and ability to explain what changed. Treat any incorrect scientific attribution, unintended adoption, blocked manual task or lost draft as a release blocker. The automated walkthrough establishes operability only.
