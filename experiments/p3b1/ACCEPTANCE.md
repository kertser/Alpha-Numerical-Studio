# Phase 3 · P3B1 owner acceptance

On 25 December 2026 the owner confirmed completion of the physical workstation review and formally accepted P3B1 at commit `12b1c73da3d43f621a54695bc9a697a6f903b306` with tree `f725217c9a850fdc04d2ecbd244a2dbab3a9722b`. The owner accepted the remaining minor UX issues and advanced capabilities as nonblocking roadmap items. The acceptance documentation records that decision without changing the qualified application code. The intended annotated checkpoint is `alpha-numerical-phase-3-p3b1`. [PR #20](https://github.com/kertser/Alpha-Numerical-Studio/pull/20)

## Accepted capabilities

- Native parametric CAD definitions, explicit Boolean inputs, independent ordering in the primary feature tree, chronological build sequence and atomic group deletion with one Undo.
- Contributor-aware visibility, clean exterior surfaces, native interface inspection and display facets. A hidden contributor no longer leaves the reviewed circular imprint. Real holes, shared topology and scientific provenance remain intact.
- Scoped view preferences across rebuilds, checked reassociation of native references, isolation, transparency, section inspection and explicit view reset.
- Scientific coordinates and units, configurable precision, sortable native domain data, full-precision CSV with provenance and shared scalar color maps.
- The unified Web/WASM workbench supports manual operation, component-scoped construction, context recovery and historical model inspection.

## Evidence and qualification boundaries

| Evidence | Scope |
|---|---|
| Physical owner review | Workstation use and acceptance of the named candidate. The owner supplied no new timing dataset or hardware matrix for this acceptance. |
| Browser and screenshots | Real sandboxed Chromium on Linux with SwiftShader at 1540 × 950 at 1× and 1240 × 950 at emulated 2×. Before-and-after evidence covers the hidden-cylinder trace, rebuild persistence, ordering and group deletion. Additional local runs covered nested Booleans, section areas, a hollow pipe, a STEP cavity, context recovery and reopening. |
| Native and scientific regressions | 115 native and service tests and 28 scientific and solver tests passed. The previously blocked local authentication test passed separately and in the suite. The local six-width scientific protocol passed against its pinned reference. |
| Frontend and build | Frontend tests, TypeScript, production build, schema and capability ledger checks passed. |
| Hosted qualification | All eight jobs, including the aggregate gate, passed on the accepted application commit. The hosted artifact contains native reports, a revision record and browser replay evidence. |

[Hosted Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51681520978) · [Hosted engineering artifact](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/51681520978/artifacts/17807373586) · [Owner walkthrough and earlier engineering evidence](FINALIZATION.md) · [Native projection measurements](evidence/finalization/projection.json)

The quantitative projection benchmark measures CPU visibility processing. Linux SwiftShader evidence and physical owner acceptance do not establish latency, throughput, long-session stability or coverage across GPU and driver combinations. Windows wheel and source checks also do not measure physical GPU performance.

## Limits and deferred requirements

- Native continuity hints sample curves. Complex imported tangencies may need inspection in Interfaces. Ambiguous display overrides are released and reported for explicit reassociation.
- View overrides beyond the preference budget last for the session. Local and prefix views are transient. Atomic group deletion is scoped to one component, takes at most 160 supplied IDs and rejects surviving dependents or unselected nested definitions.
- Minor UX refinements, dark theme, antialiasing improvements, manual and logarithmic field ranges, scale and bounding overlays and further editor modularization remain deferred.
- Quantified physical GPU performance, long-session stability, larger industrial CAD cases and broader platform and capability parity remain independent qualification work. The existing geometry, multiphysics and Human–AI roadmaps retain their own engineering gates.

The complete [capability parity register](PARITY.md), [engineering decisions](DECISIONS.md) and [CAD roadmap](ROADMAP.md) remain the scope and evidence references for future work. This acceptance closes P3B1 and records no release or deployment decision.
