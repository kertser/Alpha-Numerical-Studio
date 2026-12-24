# P3A engineering decisions

The [amendment](AMENDMENT.md) extends these decisions to SSH, branding, diagnostics and boundary sets.

Local owner-review scope, derived from the [accepted architecture](../p1/DECISIONS.md), [product studies](../p1/PRODUCT.md), [migration register](../p1/MIGRATION.md) and [P2 decisions](../p2/DECISIONS.md). The [report](README.md) gives the operating limits. These are implementation choices for this increment.

## 1. A single browser workbench

Build one static React and TypeScript client with Vite. The launcher runs the production bundle with a sandboxed browser. A future desktop host must load these assets and satisfy the same pairing, rendering and operation checks. The Qt application stays available for compatibility and qualification. No second model editor, JS unit engine, remote dependencies at runtime or new solver route.

The initial screen pairs the focused model object with its properties across a large central canvas. A shared study and evidence area keeps numerical status visible without opening a modal. Physical inputs, contact assignment and solve controls are directly reachable. This suits building as well as checking an existing run. The comparison-first P1 design informs the results table and linked range plot. The investigation-first design informs evidence and review contracts. A large matrix and a conversation both cost primary work area before a second sample or collaborator exists. Neither occupies a required dock.

Use semantic buttons, inputs, details, dialog, separators, tree items and a native destination menu. Information has text as well as colour. Keyboard and narrow layouts expose the same project actions. Browser zoom, assistive technology and OS shortcut conflicts still need a broader acceptance matrix.

## 2. Docking and lifetime

Design review against [D1](../p1/PARITY.md#workbench-model-and-project-lifecycle), without a third-party integration benchmark.

| Approach | Strength | Disposition |
|---|---|---|
| Fixed CSS grid | Simple native focus order and layout | Cannot express arbitrary nested groups and in-window floats alone |
| Full docking package such as Dockview or FlexLayout | Rich docking, drop targets, layout APIs and potential window support | Defer. Require a measured proof of stable canvas and editor identity, keyboard coverage, CSP, licence and upgrade compatibility before adoption |
| Persistent React roots with a small split tree | Explicit instance identity and geometry, no extra code running with project access | Selected for eight panels. Studio owns drag/drop, keyboard equivalents, constraints, schema migration and accessibility testing |

[Layout](../../web/src/layout.ts) models binary splits, tab lists, active tab, hidden keys, maximize state and ordered in-window rectangles. [Dock](../../web/src/Dock.tsx) positions keyed sibling sections from measured rectangles. A move changes coordinates and visibility. Tabs and inactive panels retain their components. This avoids reparenting a transferred canvas and retains text selection during resize. Pointer drags have keyboard-accessible menu alternatives. Layout names, sizes and membership are checked on restore. Offscreen floats are clamped. At less than 860 px available width or 420 px available height a single tab strip overlays the arrangement. Closing and restoring a dock preserves its slot. A named copy is independent. OS windows and duplicate live 3D panels remain future work.

Panel keys currently identify singletons. Additional tools can register keys, captions and content in the same host. For several instances of one type, allocate instance keys separately from the editor type, migrate layout membership and give each view its own adapter and camera. Keep document undo, model undo and view history independent. A hidden expensive view will need a memory and suspension policy.

## 3. Ownership of state

| Owner | Lifetime and rules |
|---|---|
| P2 Service | Exclusive private project, full SQLite durability, UUIDs, model revisions, receipts, selection signatures, attempt supervision, original artifacts, evidence and authorization |
| Layout book | Per private project, up to 12 arrangements, 32 KiB, version 1, atomic replacement of workbench.json. A corrupt book falls back to Engineering. Last layout writer wins across sessions. Never read as model data |
| [Studio](../../web/src/Studio.tsx) | Selected node and history, expanded IDs, raw per-field expressions with source revision, review plan, geometry reference, chosen layer, open evidence and study monitor are separate. A hash from a successful P2 preview is required for commit |
| Session recovery | A random tab key in sessionStorage identifies server-memory view state. Up to 64 tabs. Ordered coalesced saves after 100 ms and a best-effort pagehide flush. Drafts, selected IDs, expansion, current panel, scene, style and pose survive a normal reload in the same session. No credential storage. Failed saves, session loss, eviction and launcher exit can lose provisional state |
| Viewport | One OffscreenCanvas worker per live viewport. Pose changes stay local to the view and feed recovery. A pinned historical run remains explicitly historical when the project advances |
| Investigation and document | Opened result records and exported P2 linked draft blocks only. A document revision or investigation branch will be addressed independently of model revision |

[Client](../../web/src/api.ts) uses the generated P2 command union plus four small host operations. P2 owns expression interpretation, dimensions, geometry, proposal authority, numerical evaluation and scientific claims. No changes to the P2 schema, database or tolerance rules. Async requests leave controls responsive to further editing. Busy guards prevent overlapping local writes. Commit removes only matching submitted drafts. A stale draft needs deliberate review against the latest head. Conflicts never automatically resubmit.

Poll snapshots and live run details about every 1.1 s while active and 3.6 s when idle, plus request time. Manual refresh adopts a new head. Background updates populate availability, progress and proposals without opening results or moving focus. An explicit local decision refreshes the snapshot. Request ordering, revision checks and selection epochs suppress late previews, picks and result switches. A stop request is distinct from final cancellation. On uncertain delivery, inspect history and runs before trying again. A reconnecting durable client command queue and event-stream replay remain open.

## 4. Browser trust boundary

[Launcher](../../web/launch.mjs) starts [Host](../../web/host.py) in a child process with private pipes and a fresh browser context. The launcher only pairs the exact loopback root after checking the page origin. The invitation is consumed via P2, has a 60 s lifetime and never travels in a URL, command line or saved preference. Session and anti-CSRF secrets stay in memory. Reload requests a new invitation. The browser context blocks service workers and aborts non-host routed requests. Same-origin CSP and the service authentication checks remain necessary independently of Playwright.

Only allowlisted in-memory build assets and pinned runtime files are public GETs. No directory listing or project path lookup. P2 authenticates POST using exact Host and Origin, JSON, size limits, bearer and CSRF credential. Read and write grants are enforced by the existing owner or grant execution path. A bounded 12-slot host admits concurrent HTTP requests. Project ownership and Gmsh serialization remain native. Four extensions are restricted to the bound owner and project.

| Operation | Bound input | Result |
|---|---|---|
| scene | Revision, optional sealed run and artifact digest | Checked binary display surface |
| help | Base revision and node UUID | Local reference excerpt selected by the native descriptor, rendered as text |
| export | Base revision | Native model-only copy, digest verified. The browser never supplies a server path |
| preferences | Tab ID, sequence and optional layout/view strings | Opaque presentation state, isolated from engineering commands |

Authorized browser downloads persist under the project's private exports directory. Restricted basenames, owner and folder checks, random prefixes and exclusive creation prevent accidental replacement. Only a user action requests a download. Keep the trusted installation and private workspace local. Same-user machine compromise, hostile native installations, network shares and arbitrary imported archives are outside this review boundary. The network check observes page traffic, not host-wide packets.

## 5. Scientific rendering

[Runtime](../../web/runtime.py) verifies the entire Kitware distribution and Wasm digest before serving it. For this specific archive, replace the two dynamic Emscripten invocation factories with closures using the existing conversions, destructor handling and JSPI paths. Expose the special canvas registry and bridge OffscreenCanvas sizes. Fail closed on mismatched bytes or remaining dynamic factories. [Vite](../../web/vite.config.mjs) verifies the pinned worker module before bypassing an unused window-only archive initializer. CSP allows Wasm compilation and same-origin scripts. Arbitrary JavaScript evaluation, inline scripts, blob workers and external scripts are excluded. This narrow adaptation qualifies the exercised calls only. Rebuild from reviewed sources with static bindings and upstream the changes before broadening the surface.

[Worker](../../web/src/render.worker.ts) requires an OpenGL render window, WebGL2 context, successful render, known background pixel and clean GL status before requesting project arrays. Driver strings are diagnostics only. WebGPU has no enabled path. Software rendering is requested explicitly for the review browser. Browser default remains a separate probe. A failed probe, timeout or lost context leaves the manual panels available. Rebuild creates a fresh canvas and worker from the source and camera. The worker coalesces gestures with one frame outstanding, releases scene handles on replacement and finalizes or terminates on disposal. The backing budget is 4096 per side and six million pixels.

[Scene projection](../../web/scene.py) reads the specified P2 revision and verifies topology, input, original artifact, attempt, mesh and temperature identity as applicable. CAD uses native display tessellation. The solve uses the sealed mesh and stationary point T in K. Binary little-endian data uses a length-prefixed JSON manifest and checked payload of Float64 XYZ in metres, optional Float64 T, Int32 triangles, boundary IDs and outline segments. The server caps points and triangles at 250,000 each and payload at 16 MiB. [Client checks](../../web/src/scene.ts) include counts, connectivity, finite values, source and quantity metadata and payload SHA-256. The hash detects damage. Trust comes from the authenticated host and sealed source.

Each quadratic boundary triangle yields four linear display triangles sharing all six original nodes and the parent boundary ID. This is an approximation between nodes. The legend uses whole-field extrema. GPU colours, picks and PNGs carry no authority for evaluation. Only the main actor is pickable. Stale, historical and wireframe assignment paths are restricted. Only scoped P2 terminal references can change a contact. The Filter type reserves source, parameters and sequence for P3C. No qualified slices, probes, isosurfaces or curved-element interpolation. The P1 isosurface discrepancy remains open.

## 6. Optional collaboration and research

Explicitly select shared references in a future UI. SharedContext contains scoped object IDs, optional investigation and document handles and chosen evidence. It grants no access. CollaborationEvent separates explanation, suggestion, proposal, approval, execution and evidence. Diagnostics exposes the existing P2 proposal review path. An adopt action records a revision, never an automatic study. Hide the panel without losing any modeling capability. No provider, model invocation, task broker, context upload or document writer.

EvaluationRef binds the P2 source, protocol and method. FigureRef preserves camera, style, representation and renderer. DocumentRef identifies an independent revision, block revision, evaluations, linked or frozen content and chart/table/figure. Preserve source and evidence when a future document is docked, opened separately or focused. Keep human edits, review, explicit relinking, snapshots, release and document undo independent. No report editor selection in P3A.

## 7. Dependency tradeoffs

| Direct dependency | Version and declared licence | Role and cost |
|---|---|---|
| React and React DOM | 19.3.1 MIT | Keyed components and controlled forms. Bound the rerender cost by keeping camera frames outside the parent |
| TypeScript and Vite | 7.1.2 Apache-2.0 and 8.4.6 MIT | Static checking and bundling, no development server at review time. Vite's output needs a separate type check |
| Lucide React | 1.96.0 ISC | Local SVG controls with labels and tooltips, no icon server or large widget system |
| Kitware VTK-Wasm JS | 3.0.6 Apache-2.0 | Native VTK API, specialist maintenance and startup/memory costs. The separate pinned VTK binary needs its own redistribution and third-party notice review |
| Playwright | 1.66.1 Apache-2.0 | Reproducible Chromium and pipe control for local review and testing. Browser footprint, platform dependencies and a separate browser security update cadence preclude a packaging decision |
| Prettier | 3.10.3 MIT | Development-only formatting |

[Node lock](../../web/package-lock.json) pins transitive inputs. Setup disables dependency install scripts. [Linux pins](../../web/review-linux.txt) reproduce the native service environment including its existing Qt and PyVista dependencies. Browser UI has no Qt bridge. The [setup script](../../setup-workbench.sh) obtains one digest-checked archive during installation. No public CDN or external egress is required to work. A reproducible native build, dependency inventory, binary provenance, redistribution review, update and rollback qualification remain release gates.

## 8. Mandatory multi-window workspace

**Decision at P3A acceptance.** The final Studio must support three reversible states for a panel instance. A docked panel occupies a split or tab in the main workspace. An in-window float moves within an application window. A detached panel occupies an independent system window that the user can move to another physical monitor. P3A implements the first two states. [The staged plan](MULTI_WINDOW.md) reserves a dedicated implementation and qualification increment before or within P3C. The window manager, host mechanism and interaction design remain open.

- **Authority and access.** All windows run the same maintained Web/WASM client and belong to one authorized workspace with one authoritative engineering service per project. They issue the same permission-checked commands with project ID, base revision and operation identity. A second window cannot create another project writer or replay an uncertain command. Authenticate each additional window before transferring private context. Scope access to the intended workspace, verify peer and origin, expire unused grants, handle revocation and reject replay. Keep strict CSP, sandboxing and SSH loopback isolation. No credentials in URLs, layouts, shared storage or unauthenticated messages.
- **Scientific identity.** Identify panel instances separately from editor types. Keep view, investigation and document revisions independent. Preserve project, model revision, topology signature, run, attempt, field, frame, units and artifact identity. Users explicitly link or unlink selections and cameras. Check compatibility and event origin, suppress feedback and refuse stale picks. Historical views retain pinned sources. No synchronization silently changes focus, edits, model, evidence or execution.
- **Lifetime.** Retain a renderer during ordinary layout changes. When a new graphics context is necessary, restore the verified scene, representation, presentation settings, camera and valid selection before retiring the prior renderer. Recompute backing size and picking transforms. Account for GPU memory per view and release obsolete workers, contexts and buffers. On failure keep numerical access and a recoverable view. Preserve draft text, dirty documents and running jobs through moves, window closure and display loss. Require explicit resolution before discarding edits. Closing a view never cancels a computation.
- **Persistence.** Save versioned, named multi-monitor arrangements with instance membership, link preferences, dock anchors, previous bounds and display geometry. Coordinate layout updates to prevent competing window saves. Keep layout history independent of model and document undo. Redock at the last valid position and restore prior detached placement when available. Reconcile changed display origin, resolution, scale or monitor removal against visible work areas. Recover inaccessible panels on a remaining display without resetting scientific state. Every workflow must work with the assistant hidden and no AI provider.
