# Capability and parity register

## Final integration overlay

The [owner gate](FINAL.md) and [P3C readiness notes](P3C.md) supersede older UI descriptions below. Native scientific qualifications are unchanged. The live catalogue projects the native registry and P3B2 admission rules. Available combinations are stationary 3D solid conduction and shared-domain electrothermal Joule heating. Standalone currents remain incompatible. Legacy interfaces require migration, experimental status requires a working limited adapter, and planned entries have no executable action.

Managed deletion is restricted to confirmed Trash entries. Clearing the active mesh advances its compatibility generation without destroying historical artifacts. Legacy Busbar can be copied into general authoring with the four construction supports checked on isolated builds and five selections held for review. No imported result becomes evidence for the new project.

## Earlier P3B2 register

Review candidate only. See [current scope and exercises](workflow/README.md) and the [numerical record](workflow/qualification.md). This is an overlay on the [P1 matrix](../p1/CAPABILITY_MATRIX.md),
[P2 decisions](../p2/DECISIONS.md), [P3A window plan](../p3a/MULTI_WINDOW.md)
and [P3B1 CAD register](../p3b1/PARITY.md). The generated
[backend ledger](../../studio/engineering/ledger.json) still describes native
evidence. No solver qualification level was raised by enabling an editor.

| Capability | Service and workbench | Boundary |
|---|---|---|
| Geometry | P3B1 final build, entity owners, selection mapping and bounds | One Cartesian 3D solid component. Excludes imported shapes, retained Boolean tools, selected-edge 3D rounds and bevels, assemblies |
| Definitions | Global parameter table, one constant per component variable, SI quantities, dependencies, sampled functions | Variables and stationary inputs can call parameter-based one-argument functions. Argument and output dimensions checked. Tables use linear interpolation without extrapolation. Constant evaluation only. No field-dependent constitutive laws |
| Materials | [Unified browser](workflow/materials.md), immutable property snapshots, explicit overrides and attributed custom inputs | Positive k, density and heat capacity. Add conductivity for coupled currents. No fluid inference or law fitting |
| Identity | Reviewed domain and exterior face membership, named or explicit, scoped to a project, component, build and revision | Snapshot membership freezes on assignment. Updating a named group does not mutate a saved BC. Refresh groups with F8 and review, then explicitly reapply. Splits, ambiguous signatures and missing references cannot silently bind |
| Heat | All-domain stationary solid conduction. Initial T, temperature, convection, default insulation on the complement | Each face-connected group needs a thermal constraint. No time integrator |
| Electricity | All-domain steady current conservation. Initial potential, prescribed potential and ground, default insulation, shared-domain Joule heating | Needs both contacts globally, a reference per connected group and thermal coupling. No stand-alone currents study |
| Mesh | Independent supervised generation, curvature, growth, min/max sizes, local control on domains, faces, edges and vertices, native minSICN and longest corner edge, worst-cell inspection, NPZ download | One conforming Gmsh quadratic tetrahedral family. View shows four triangles per boundary element or a selected corner hull. Integration uses native topology. Mesher stop waits for a safe return |
| Study | One stationary step, serial Elmer, direct or iterative controls, bounded tolerances, native RELC monitor and SIF inspection | Solver Manager binding, immutable reuse of a compatible mesh. No arbitrary deck execution. P2 sweep remains on its existing route |
| Results | Temperature surface, Tet10 linear subcell slice, contours, area and volume means, historical comparison, CSV, ESM and original inputs | A comparison reports two measurements. It does not imply an equivalent formulation, validation or field transfer |
| Other disciplines | Channel velocity and mechanical pressure, rod displacement and stress, particle trajectories tested via native adapters | Fixture coverage only. Four actual plane stress components. Particle identity, time hashes and position axes are separate from point samples |
| Transactions | Same preview, commit, idempotent key, Undo, revision and supervisor paths for manual UI and trusted Service callers | Generated discriminated command schema and TS. Existing grant restrictions retained. No agent execution path for new writes |
| Delivery | Same host, browser and desktop client. Existing loopback authentication, SSH, lock, CSP, VTK-WASM and fallback | Separate development profile and staging tools. No production deployment or update-channel changes. New CAD histories need a matching reader |

## Failure expectations

| Deliberate change | Expected observation | Evidence location |
|---|---|---|
| Invalid unit, invalid range or extrapolation | Refuse the operation before commit or sampling | test_author, test_definitions |
| Missing properties, conflicting assignments, unanchored second solid | Keep editable revision, identify gaps and refuse solve | test_author, test_definitions, test_disconnected_solids |
| Different membership, invalid entity, ambiguous signature, edited geometry, stale size | Refuse use or require new geometry review. Retain old attempt | test_named_scope_and_incomplete, test_author, test_native |
| Copy to another project | Fresh inventory review and explicit reassignment in a fork. Refuse an unverified filesystem copy | test_fork_requires_local_review, owner lock checks |
| Unsupported study or backend | Refuse at schema or compatibility check | test_named_scope_and_incomplete |
| Out-of-bounds, negative or repeated element node | Reject connectivity | test_bad_connectivity_and_field |
| Correct samples with wrong units, association or hash | Reject field | test_bad_connectivity_and_field, P2 evidence controls |
| Damaged NPZ | No run evidence or download | test_independent_mesh |
| Duplicate submit, stop then disconnect | Return existing receipt, reconcile observed stop, no mesh publication | run_job, test_cancel_and_recover, monitor |
| Exit zero but nonconverged, monitor loss, worker death | No positive verification. Retain nonconvergence, unknown ownership or interrupted state as observed | Unchanged P2 test_jobs |
| Failed rebuild, Undo, prior run after new inputs | Retain prior revision and explicit historical labels | P3B1 CAD regressions, test_author, test_native, six-width history checks |

## Dependencies for later increments

1. Preserve [P3B1 scale and import isolation](../p3b1/SCALABILITY.md). Add
   validated region lineage, material frames and orientation-aware adjacency
   before assembly contacts, polyhedral zones, polyMesh, prism layers or
   Netgen. Keep versioned node maps, higher-order ordering and quadrature
   separate from display surfaces. Require transfer error and conservation
   checks before changing topology in time or adaptive refinement.
2. Extend physical-property laws with axes, valid ranges, uncertainty,
   tensor frame, nonlinear state and history checkpoints. Add equation and
   closure coverage per region. Reconcile the existing native transient,
   eigenfrequency, harmonic, nonlinear and explicit paths with step identity,
   temporal sampling, complex conventions, restarts and solver-specific limits.
   Each backend needs a new qualification matrix. No new CFD, turbulence,
   multiphase, structural, fracture, XFEM or phase-field solver is included.
3. General postprocessing needs association-specific integration and
   transfer tests, field and coordinate transforms, a versioned query and
   export contract and reproducibility checks. Keep species, phase, frequency
   and mode distinct from time. Require quantitative performance evidence
   for large meshes and independent physical displays.
4. Keep the Connection Manager, detached monitors, editable scientific
   documents and agent proposals on the existing roadmap. They depend on
   scoped grants, project ownership and reconnect semantics, revision-pinned
   evidence and manual review. No orchestration or P3C changes are included.

## Owner corrections after 12ce8f9

- Empty-path discovery and provisioning use a transport-only root. Normal checkout validation and strict SSH remain. Manager entries use native text commands and a shared context menu. Batch operations keep one confirmation and report inline with expandable failures.
- Run the unsigned review Manager EXE on Windows x64 with Windows tar and OpenSSH. Launch Studio Manager (Review) in Start, add a connection and choose Find server. Use Windows OpenSSH with a trusted key and authorized agent. Confirm the candidate, then allow private client and server preparation. Network access and repository read access are required. Update, repair and rollback manage checkouts. Uninstall the bootstrap from Apps. Profiles, managed checkouts, projects and results remain. No release or trust enrollment. Physical Windows execution and layout checks remain open.
- Builders run `python packaging/build_manager.py OUT` with NSIS on Linux. The Linux archive uses existing Python/Tk, Git and Node. Extract to a permanent folder and run install-manager.sh. This reuses the development desktop entry and refuses to overwrite it.
- Both adapters now use Workbench, MainMenus and Dock. Legacy properties, tree operations and supported graphics tools retain their own implementations. No conversion on open. Materials has one library command. Choose Physics before geometry to create a pending interface in a 3D component. Only a reviewed final build supplies native selections. No new solver qualification.
