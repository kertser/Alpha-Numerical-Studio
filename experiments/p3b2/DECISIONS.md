# P3B2 design review and dependency map

## 01 · Additive authoring on cad-v1

P2 domain.reference and ingest verify a closed native tutorial tree. domain.inputs
depends on three parameter names, six widths and four specific editable
properties. geometry_at reconstructs only that tutorial. jobs.reserve and worker
repeat the same assumptions. The evidence protocol assumes upper and lower
contacts. P3B1 modeling.blank builds a native empty Model with persistent UUIDs.
Its final CAD inventory includes ownership and adjacency. Service explicitly
blocks solver operations there. Even a numerically identical face number is
insufficient authority to cross this boundary.

Use opt-in, versioned scope on the existing cad-v1 revision. Capture a reviewed
final inventory from the isolated evaluator. Operate on native Model nodes with
the existing deterministic preview, receipt, FULL commit and compensating Undo.
Keep P2 inputs, ingestion, export, service and protocols separately readable.
No schema rewrite. Roll back by opening a pre-change copy with its matching
code. Preserve new history with this reader. Do not export an unqualified CAD
workspace through P2. Revisit after cross-version archive and fork tests.

## 02 · Dependencies and compatibility

| Concern | Source of truth and execution boundary |
|---|---|
| Equations | core.physics and builder defaults for ht and ec, one Cartesian 3D component, all domains |
| Property laws | core.materials constant isotropic library snapshot or explicit quantities with source. Require coverage. Future tables need range, axes, frame, history and uncertainty |
| Formulation | Native solid conduction and steady current conservation with insulation defaults, fixed temperature or film cooling and electrical contacts. No arbitrary solver keywords |
| Discretization | core.meshing Gmsh free tetrahedra, native polynomial order, groups, signed quality, immutable original NPZ. No temporal discretization in stationary studies |
| Study | builder.add_study, separate from mesh creation. Existing P2 sweep and native time, eigen, frequency, nonlinear and explicit routes retain their own scope |
| Runtime | Solver Manager profile, binary and implementation fingerprints, serial StudyRunner and SIF translator. Project ledger status is independent of installed availability |
| Coupling | Native mp.jh transfers electrical dissipation on shared domains. Independent grids require conservative transfer tests, mesh lineage and frame mapping |
| Results | Native Solution, sealed attempts and source-qualified fields. Numeric verification uses independent protocols. Physical validation requires observations |

Do not admit imports to the solver worker. It lacks the CAD parser sandbox.
Keep CAD budgets and fail closed on topology disagreement between kernels.
A changed construction requires review. Never carry an assignment across a
split or tie by matching the ordinal. Named sets retain exact membership.
A computational mesh is its own sealed attempt. A stationary run must identify
and consume a compatible asset. Retain native connectivity and distinguish
view triangulation from integration. Revisit with orientation, face owner and
neighbour, region zones, patch and layer checks before polyMesh, Netgen or AMR.

## Implementation sequence

1. Extend the discriminated change union and generate schema, OpenAPI and TS.
   Add model and compatibility diagnostics, bounded definition evaluation,
   assignments and exact historical inspection. Test invalid transitions.
2. Reuse reservation, lease, monitor and result integrity. Verify original
   mesh and field metadata, convergence and numerical controls independently.
3. Project contextual controls into the current docked workbench and render
   pinned native data through the existing authenticated scene adapter.
4. Exercise blank-project controls, channel, rod, particle provenance,
   browser replay, reconnect, corruptions and timing. Report evidence and gaps.

The P1 parity register, P2 decisions, P3A window plan and P3B1 scalability
budgets remain in force. The original WebGUI, Human–AI, Harness, Stokes and
multiphysics documents inform these boundaries. Detached views, general
postprocessing, agent drafts for new commands and report authoring need
separate grants, revision-pinned sources and independent acceptance.
