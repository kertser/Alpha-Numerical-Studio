# P3A implementation register

See [final UX review and evidence](FINAL.md) for current qualification. Earlier [owner review amendment](AMENDMENT.md). The [standard](evidence/amendment/select1.json) and [scaled](evidence/amendment/select2.json) browser checks include window, crossing, multi-select and inversion. [Remote recovery](evidence/amendment/ssh-recovery.json) covers a real SSH disconnect during solving.

Read with the [74 P1 families, baselines and acceptance gates](../p1/PARITY.md). This is an overlay for the web client. It makes no changes to the R0 register, P2 service capabilities or existing qualification levels. **All full-family migration gates remain open.** An operation can be verified on the tutorial within a partial family.

* **Verified** means exercised on the stated local path. **Implemented** means present with incomplete direct test coverage.
* **Partial** means bounded functionality or a remaining requirement. **Blocked** identifies a concrete qualification failure. **Not yet migrated** keeps scope in the original register.
* Unlisted operations within a partial family remain not yet migrated. The desktop remains the reference for them.

Evidence keys are [workflow](evidence/workflow.json), [editing](evidence/editing.json), [concurrency](evidence/concurrent.json), [graphics](evidence/graphics.json), [scaled](evidence/scaled.json), [default](evidence/default.json), [failure](evidence/failure.json), [replay](evidence/replay.json), [host tests](test_host.py), [layout tests](../../web/src/layout.test.mjs) and [packet tests](../../web/src/scene.test.mjs). The [browser driver](../../web/qualify.mjs) defines each assertion. The [report](README.md) distinguishes test coverage from performance.

## Workbench acceptance

| Family | Verified operations | Implemented or partial | Remaining or blocked |
|---|---|---|---|
| D1 · partial | Workflow, editing, graphics and layout tests cover moving, split/tab placement, resize, float, title drag, original-slot redock, grouped layout undo/redo, named save, reset, clamp, visibility, corrupt restore, same canvas, focus on divider resize, drafts and reload | Drag drop zones, tab maximization, panel restore, in-window z-order and keyboard placement | Mandatory [detached system windows and named multi-monitor recovery](MULTI_WINDOW.md) due before or within P3C, independent duplicate views, specialist material/add and log docks, exhaustive focus and monitor matrix |
| D2 · partial | Ctrl Alt Z/Y layout history, Ctrl K search and keyboard activation, F1, arrow resize, Enter preview, Escape discard and blocked dimension commit | Context buttons, disabled reasons, Ctrl S, F6, narrow strip and command search | Remapping, all OS conflicts and keyboard-only traversal at every width |
| D3 · partial | All 47 initial nodes, expand, collapse, reveal, select, missing UUID after deletion, contact and owner navigation | Search ancestors, node identity, diagnostics and draft badges, back and forward | Multi-component ambiguity, uses/users, full result grouping and cross-session scroll restoration |
| D4 · partial | Disabled potential duplicate, delete duplicate, new revision and compensating undo | Object actions from P2 descriptors and history inspector | Generic insertion, reorder, rename, enable, redo and subtree migration |
| D5 · partial | Expression preservation across relocation and reload, dimension rejection, explicit preview and commit, literal Celsius, bracketed mV, stale refresh and re-preview | Conditional fields, per-node drafts, literal choices where supplied, structured diff and read-only values | Completion, multi-node editing, preference/font editors and durable draft recovery after launcher exit |
| D6 · partial | Create, committed revisions, model-only save, restart, exact sealed result reopen, imported exported copy in launcher smoke | Bounded P2 copy import into a new private project, original solved archive download | Full archive inventory, recent UI, general legacy imports, embedded assets and cross-machine handoff |
| D7 · partial | Create a new P2 busbar project and inspect its hierarchy | Single supported template at launch | Blank model, wizard, arbitrary physics and dimensions |
| D8 · partial | Local F1 on Electric Potential, version and criteria in solve evidence | Descriptor-selected local AsciiDoc text and diagnostics | Whole manual browser, field-specific navigation matrix and offline search |
| V1 · partial | Keyboard orbit, pan, projections, Iso, float/resize pose retention, recovery after real context loss at two scales | Drag orbit, right/Shift pan, wheel and stepped zoom, fit, XY, YZ and ZX | Box zoom, 2D modes, custom pivots, mandatory independent and linked views. Sustained timing and broader hardware qualification remain open |
| V2 · partial | CAD, inspection mesh, T with kelvin legend, pick and highlight, unadorned PNG, loss fallback, DPR 1 and 2 | Outlines, axes, wireframe, whole-layer visibility and representation | Transparency, per-entity isolation, grids, material display, labels and calibrated image export |
| S1 · partial | Projected contacts 7, 14, 43 on CAD before and after float and on result, with different DPR | Verified visible front cell, Shift add, Ctrl toggle, clear, through-depth containment and crossing in orthographic and perspective views | Occluded cycle, hover, multi-level and precise edge selection. Pick feedback timing blocked |
| S2 · partial | Contact button, potential reassignment preview and commit, changed pick invalidates plan | Verified boundary and contact filters, checkboxes, all and invert. P2 one-of-three contact assignment and paired grounding | Arbitrary lists, typed ranges, paste and selection tools |
| S3 · partial | Stale revision and incorrect source rejection, retained face numbers and midside support | Native boundary signatures plus project, component, build, topology and revision guard. Previous selections marked stale | General topology edits, named sets, ambiguity repair and sweep remapping |

## Required multi-monitor extension

| Operations | P3A status | Required qualification |
|---|---|---|
| D1–D2 · dock and float | Verified within one application window | Preserve keyboard access, drafts, return slots and independent layout history across all three panel states |
| D1, H2–H3 · system windows | Not yet migrated | Authenticated detachment, previous-position return, named arrangements, monitor disconnect, resolution, placement and scale recovery |
| V1–V2, S1–S3 · simultaneous views | Not yet migrated | Independent and explicitly linked views, cameras and selections across sources, correct provenance and GPU recovery |
| L9–L11, F2, A1–A2 · detached research surfaces | Not yet migrated | Independent plots, tables, editable reports and optional collaboration without any AI dependency |

The [dedicated increment and acceptance matrix](MULTI_WINDOW.md) define the dependencies and schedule. Current single-window verification does not qualify detached operation.

## Adjacent capabilities

| Families | Status in this client | Scope and handoff |
|---|---|---|
| G1 | Partial | Verified display of native CAD, feature owner navigation and ordered nodes. Construction and sequence editing remain P3B |
| G2–G8 | Not yet migrated | Primitives, work planes, booleans, transforms, edge editing, import and finalization |
| B1 | Partial | Verified busbar voltage parameter and native dimensional diagnostics. Width and heat coefficient use the same editor. No variable/function authoring |
| B2–B4 | Not yet migrated | Operator definitions, material authoring and probes. Inspecting existing materials grants no edit permission |
| M1–M2, M4 | Not yet migrated | Sizing, meshing recipes and moving mesh |
| M3 | Partial | Verified build and display of actual quadratic inspection mesh. Attempt detail implemented. Quality tools and manual clear remain open |
| P1, P2, P4, P9 | Partial | Descriptor inspection and fixed tutorial coupling, verified initial temperature and terminal edits, stationary solve. Four condition fields exposed. No general interface builder |
| P3, P5–P8, P10 | Not yet migrated | Other physics, multiple components and transfers |
| R1, R4, R6 | Partial | Verified stationary preflight, mesh, real serial Elmer, progress, stop, cancellation, reconnection and evidence. One active job. No study graph editor, alternate solver host or live log tail |
| R2–R3, R5 | Not yet migrated | Sweep and solver editors, SIF and case tools |
| L1, L4 | Partial | Verified explicit run choice, one stationary point scalar and boundary mesh. No full dataset or volume pipeline |
| L2–L3, L5, L7–L8, L12 | Not yet migrated | Datasets, layered plots, slices, vector plots, scientific picking and animation. P3C filter contracts only |
| L6 | Blocked | No isosurface pipeline. P1 curved-element discrepancy and desktop preprocessing qualification remain open |
| L9–L11 | Partial | Verified native volume mean and comparison with distinct nodal statistic. Verified configurable significant digits, engineering notation, native temperature scales, raw inspection and historical labels. Min/max actions, open-run table and range chart implemented. No persistent user table or general graph editor |
| L13 | Partial | Verified viewport PNG, evidence JSON and model copy. CSV and native solved archive controls implemented. No full VTU/image export workflow |
| O1–O8 | Not yet migrated | Specialist optics, flow tracing, dose and calibration |
| F1, F3 | Not yet migrated | HTML export and document release workflow |
| F2 | Partial | Verified linked P2 draft block in evidence. Typed references implemented. Independent authoring remains P5 |
| A1 | Partial | Verified offline manual paths. Explicit context types and proposal review controls implemented. No provider or inference |
| A2 | Not yet migrated | Orchestration, investigation grants and task handoff |
| H1 | Not yet migrated | Existing headless interfaces retained, no new scripting UI |
| H2–H3 | Partial | Local and headless SSH launch, solver availability, tunnel loss and client rendering verified on Linux. Owner verified a Windows Quadro RTX 5000 remote session. Owner verified desktop launch with PowerShell 7.6 after correcting the target. Windows software rendering remains open. Distribution, managed updates, browser fleet, signed installer and desktop host still open |
