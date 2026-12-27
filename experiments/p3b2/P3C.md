# P3C specification • scientific datasets and graphics

The owner authorized stacked P3C development before P3B2 acceptance. See the [increment ledger](../p3c/PARITY.md). Inputs are the [parity register](PARITY.md), the [P2 service contract](../p2/DECISIONS.md), the [window plan](../p3a/MULTI_WINDOW.md) and the multiphysics expansion roadmap, sections 2–5 and 9.

## Scope and ownership

Keep the service as the authority for project identity, immutable revisions, native assets, access, cancellation and job evidence. Preserve existing preview and commit semantics. Implement additive, versioned queries and projections. Existing P2 and P3B2 clients and saved projects must still reopen. Never rewrite accepted result files during inspection or migration.

| Responsibility | Identifies | Example |
|---|---|---|
| Physics interface | Physical phenomenon, quantities, domain and constraints | Solid conduction |
| Formulation | Equations, assumptions, material laws and unknowns | Fourier conduction with tensor conductivity |
| Study | Independent variables, steps and convergence policy | Stationary or transient |
| Discretization | Mesh identity, coverage, interpolation, order and association | Quadratic tetrahedra or finite-volume faces |
| Backend | Executable binding, version, validated adapter and limitations | Serial Elmer or an admitted OpenFOAM distribution |
| Coupling | Directed transfers, mapping, units, conservation, iteration and time alignment | Joule source to heat balance |
| Evidence | Native artifacts, input hashes, warnings, convergence, benchmark criteria and uncertainty | Immutable run record |
| Presentation | Camera, plot, cuts, legend, units, panels and windows | Temperature section |

Capability admission checks the complete combination. Experimental entries require a real limited adapter and explicit restrictions. Unknown combinations return a reason before submission. Do not turn a catalogue label or imported scalar into a runnable formulation.

## First vertical slice

1. Inventory existing native outputs and freeze small fixtures for temperature, voltage, velocity, pressure, stress and particle paths where available. Record unavailable samples as gaps. First deliver a read-only adapter over existing P3B2 temperature and potential assets. Cross-check native array order, model units, association, support, min/max, integration and a known probe against the accepted reader. Include corrupt, cancelled, historical and disconnected sessions.
2. Publish a dataset descriptor and bounded binary reads. The stable key includes project, revision, attempt, native artifact digest, dataset, region, mesh/topology epoch and sample ID. Each field declares name, physical dimension, SI conversion, dtype, shape, ordered components, frame, real or complex representation, missing-value mask and association. Include scalar, vector, symmetric and full tensor, phase, orientation, reference pressure and absolute versus gauge meaning. No implicit component order or inferred stress convention.
3. Associations cover point, cell, face, quadrature, particle and global. Preserve polyhedral owner/neighbour and patch orientation, high-order connectivity, integration locations and weights, persistent particle IDs, birth and loss. Index time step and physical time separately, frequency with unit and phase convention, mode with eigenvalue and normalization. Repeated times and remeshing must not alias samples. Refuse incompatible joins and report missing coverage.
4. Separate dataset from plot. Plot recipes reference a pinned descriptor, selection, sample and transform chain. Support surfaces, contours, cuts, vector glyphs, streamlines with seed and stop controls, XY profiles, histories and tables. Keep projection, face interpolation, smoothing, complex phase, component, invariant and unit conversion explicit. Derived values include probes, extrema, area/volume integrals, fluxes and weighted averages. Compute on native support, preserve precision, units, invalid counts and algorithm version in exports. Label display decimation and extrapolation. A color map or camera edit must not invalidate native data.
5. Use one authenticated workbench session with independent graphics views and optional linked camera, sample, selection and range. Windows own placement and renderer resources, never a second writer. Test detached and rejoined plots, mixed DPI, monitor removal, keyboard focus, reconnect and closing a secondary window during a job. Deny stale or foreign window requests. Keep a working docked path throughout.
6. Extend material snapshots with versioned property laws, tensor basis, valid ranges, interpolation and extrapolation policy, dependencies, uncertainty and provenance. Retain old constant snapshots byte-for-byte. Validate units and domains before evaluation. Only enable a law when its formulation, study and adapter support it.

## Exit evidence

Compare probes and integrals with independent analytic or native references under tolerances agreed before running. Include a constant vector through a signed plane, tensor rotation and invariants, complex phase, discontinuous cell values, moving topology and a missing particle. Verify source hashes and incompatible-selection rejection. Exercise the same saved recipe on Linux and a Windows client. Record dataset size, initial load, p95 interaction, GPU and host memory, cancellation, stale result visibility and recovery. Budget limits must produce actionable errors. Preserve the original Busbar tolerances and qualify numerical changes separately.

## Expansion order after the foundation

1. Close legacy parity gaps with reviewed copies and native result adapters.
2. Generalize existing Elmer and OpenFOAM workflows with per-formulation gates.
3. Verify general CAD and CFD mesh interchange including Gmsh, blockMesh, snappyHexMesh, polyMesh and patch maps.
4. Validate RANS wall behavior before open-channel VOF, hydrostatics and free-surface conservation.
5. Extend nonlinear mechanics, dynamics and contact with independent load-path and time-step checks.
6. Qualify fracture mechanics and coupled multiphysics incrementally, beginning with linear elastic reference cases.
7. Run separately approved research backend pilots with licensing, reproducibility, numerical and deployment reviews.

P3C does not authorize new solver families, deployment or a parity claim for planned physics.
