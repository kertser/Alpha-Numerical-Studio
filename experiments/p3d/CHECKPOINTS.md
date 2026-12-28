# P3D engineering state

Branch `phase3/p3d-full-workbench-parity`. Current checkpoint resolves with
`git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.

## P3D.0 inventory checkpoint

Regenerate here using
`python experiments/p3d/inventory.py /path/to/main /path/to/extended /path/to/p3c`
with the pinned trusted trees. Run `python -m pytest experiments/p3d`.

Ledger keys cover the union of registered nodes and feature contributors,
source and test file leads, examples and P1 register IDs. Historical backend
qualification and limits are retained under historical by branch. A node has
no individual qualification inferred from its parent. The baseline column
locates reusable core code. No UI or solver parity inferred from matching keys.
See ledger.json for current partial evidence and pending IDs. File leads still need function-level review, including
unregistered workflows, UI actions, example factories and historical checkpoints.
The extended tree adds 17 nodes absent in P3C, including internal electrodes,
electrochemical heating, geometric selections and function types.

## P3D.1 first workbench checkpoint

Build All projects a live final 3D topology through the typed science query.
Preview and commit bind it with the first scientific change. Pure CAD builds
remain nonmutating. Unchanged disconnected solids keep explicit assignments
when their complete connected entity records, numbering, owners, project and
kernel agree. Changed components, named assignments on changed inventories
and project forks still require review. The original prepare command remains
for earlier clients and job submission after rebuilding.

One unassigned domain defaults into the new material form. Unverified custom
snapshots retain attribution and record no checkbox acknowledgement. The
structural route requires E, ν and density. All grades, presets and custom records now use the same selector. [Grade search](grade.png) and [effective
faces](free.png) show software Chromium on Linux. The default inspectors
explain material sources, stationary initialization and boundary overrides.
Physics search includes formulation, dimension, study and backend metadata.
Only existing admitted studies execute.

### Evidence

* Elmer 26.2. The extended and Studio core controls each returned 54 passed
  and one skip. The stationary heat block gave maximum error 6.48e-12 K on
  both trees (512 quadratic mesh nodes, limit 1e-6 K). Both transient controls
  produced 10 outputs with a reported temperature range of 30.651 K.
* The supervised 40 mm bar returned 4.000000000000949e-7 m maximum axial
  displacement and 999999.9999997708 Pa minimum axial stress against 4e-7 m
  and 1e6 Pa. The reopened native sample and scene checks passed. The solver
  control uses 100 GPa and ν = 0. The independent GUI authoring test uses
  1C45 and stops at preflight.
* Both rendered scripts passed. They cover default nodes and face selection,
  direct Apply, property overrides, reference-only records, personal import
  and export, deletion protection and snapshot independence. The web build
  and 43 JavaScript tests passed. Targeted Python runs passed including
  handoff, undo, reopen, invalid targets, changed solids and native heat.
  Long combined pytest invocations were terminated by the execution host.
  The full regression suite remains open.

Run the first command in each core checkout, with paths adapted to the
installed development environment. Use a private HOME for browser tests
and existing Playwright binaries. Use separate new directories per run.

```sh
python -m pytest -q -s tests/test_particles.py tests/test_optics.py tests/test_pipeline.py -k 'particles or optics or heat_block_linear or transient_heat'
python -m experiments.p2.schema --check
python -m pytest -q experiments/p3d experiments/p3b2/test_materials.py experiments/p3c/test_personal.py experiments/p2/test_contracts.py
python -m pytest -q experiments/p3b2/test_science.py -k 'test_author or fork_requires or test_native or disconnected'
python -m pytest -q experiments/p3c/test_routes.py
(cd web && npm run build && npm test)
out=$(mktemp -d)
node web/qualify-authoring.mjs "$out/beam"
node web/qualify-materials.mjs "$out/materials" "$out/screens"
```

Remaining IDs are all keys in ledger.json with state Migration pending or
Partially qualified. Next extend the physics feature editor beyond the stationary subset. Test graphical retargeting after rebuild.
P3D.2–5, complete inventory, installation, SSH, physical Windows and GPU
review, and owner acceptance remain open. No release or merge.


### Assignment and physics menus

The main menu, tree and viewport open the same material selector. Use in
Properties supports material-first editing. Clear material values starts
manual entry. The editor identifies conflicting assignments and the API
rejects an overlapping material without mutating the project. Physics menu
groups now use the backend feature descriptors. Both Chromium authoring
and material scripts passed after adding waits for confirmed personal
library revisions on delete, import and update. Nine focused API checks
passed including overlap, invalid units, named scope and snapshot recovery.

The first laminar solve was invalidated at evaluation by a runtime source
change. The unchanged supervision guard rejected it. An isolated rerun of
test_stationary[spf] passed in 417.43 s. Reopening the project with
`python -m experiments.p3d.recheck spf PROJECT` confirmed peak axial speed
0.00205371761 m/s and outlet time 15.26822 s against the historical screening
values 0.002096 m/s and 14.313 s (8% relative tolerance). This is the
P3C one-particle control only.

### L9 first result evaluation checkpoint

Typed nodal-statistics verifies the same run, mesh, artifact and field as
native-samples. Locate extrema returns node indices and SI coordinates for
scalar and vector components, vector magnitude, Cartesian 3D von Mises and
ordered principal stresses. These are extrema over nodes only. Evaluation
and CSV export passed in Chromium on reopened flow and beam projects.
The beam's nodal von Mises range was 999999.9999997582 to 1000000.0000004092
Pa. Hydrostatic, pure shear, rotated uniaxial, vector, tied extrema and
missing-component tests are in test_nodal.py. Recheck a solved bar with
`python -m experiments.p3d.test_nodal SOLID_PROJECT`. Run
`node web/qualify-routes.mjs SOLID_PROJECT FLOW_PROJECT SCREEN_DIR` for both.

### L5 and L9 field plots

Reopened bar and flow passed the same browser command including manual limit
validation and switching derived quantities. See solid-section.png, spf-section.png
and spf-extrema.png. The bar midplane measured 0.0001 m² with a mean maximum
principal stress of 1 MPa. The section interpolates nodal quantities on linear
subcells. Automatic limits pad nearly uniform data for display only. Both registers remain partial.

### L5 saved sections

Save cut and Export cut now bind the plane, palette, reference and limits
to the exact source and nodal evaluation. Earlier geometry-only cuts remain
readable on the primary field. Browser storage is origin-specific. Portable
JSON carries the browser cut between origins. Web build and 48 tests passed.
qualify-routes.mjs passed both reopened cases including switching fields,
rejecting cross-field restore and recovering the saved view and manual range.
Targeted Python suite passed 10 tests under experiments/p3d,
experiments/p2/test_contracts.py and experiments/p3b2/test_projection.py.

### L5 project plot history

Save plot to project records an evaluated surface or cut and its color
settings in project.sqlite. Each exact run, artifact, mesh, field, checksum
and evaluation has independent append-only versions. Save validates against
the sealed job. Replaying the same command key returns its receipt. A stale
version fails. Display edits leave the solver revision and model hash intact.
The version selector opens the latest 32 versions. The typed history query
supports paging. Reopen the attempt and plot the same evaluated quantity to
access Open plot. Named plot groups, camera persistence, automatic workspace
restoration, dedicated undo and redo, primary-field project views and remote
qualification remain open. Personal browser cuts remain available separately.

Reproduce on disposable solved P3C projects. These tests append plot versions.

```sh
python -m experiments.p3d.test_plots "$solid"
node web/qualify-routes.mjs "$solid" "$flow" "$out"
node web/qualify-routes.mjs "$solid" "$flow" "$out" reopen
```

Web build, schema check, 48 web tests and 15 targeted Python tests passed.
Both scripts above passed including separate server and browser restarts.
See solid-reopened.png (1 MPa) and spf-reopened.png (0.000918444 m/s).

### P3D.1 graphical assignment review

An unchanged disconnected solid retains its named assignments when a new
solid is added. Replacing the named set invalidates changed assignments.
Removing the name keeps the current explicit snapshot. Changed components
require review. Old target numbers are shown for reference only. Repair of a
previous named set requires an explicit choice. Other affected assignments
stay blocked. Named replacement, wrong name rejection and undo passed in
test_handoff.py. Multi-component and general remapping remain open.

The rendered replay resized a named 30 mm bar to 40 mm and picked the domain,
clamp and loaded end in the canvas. See reassignment.png. The reopened r14
project restored LoadedEnd. Supervised Gmsh and Elmer 26.2 returned
4.000000000000949e-7 m and 999999.9999997708 Pa, matching the 40 mm
reference with the original tolerances. Reproduce with a fresh directory.

```sh
out=$(mktemp -d)
python -m experiments.p3d.reassign seed "$out/beam"
node web/qualify-reassign.mjs "$out/beam" "$out"
python -m experiments.p3d.reassign solve "$out/beam"
```

### P3D.2 stationary feature controls

Shared descriptors use the core physics properties. Boundary Load now
offers traction, total force and pressure. Prescribed Displacement selects
components. Heat Flux offers general inward and convective flux. The browser
authored the bar and switched between all three load types, saved edits
and checked the target and formulation through r10 (pressure.png).

Native Elmer controls in test_features.py on a 40 mm bar with 100 mm² ends
gave +4e-7 m and +1 MPa under 100 N, and -4e-7 m and -1 MPa under 1 MPa
pressure. Prescribed x displacement with roller and symmetry returned 1 MPa.
Gravity and equivalent body force both returned 6.240000000000788e-10 m.
With a volumetric source and inward flux the analytical mean is 302.6 K.
VTK subdivision returned 302.5994764284714 K. Exact affine P2 integration
returned 302.60000000000554 K. Curved elements use the previous VTK path.
The original native heat regression passed. No tolerances changed.

Run `python -m pytest -qs experiments/p3d/test_features.py` and
`P3D_LOAD="$out/pressure.png" node web/qualify-authoring.mjs "$out/load"`.
Only the load variants have rendered coverage in this batch. Spring, rotating
frame and radiation have editor paths but no native verification yet. Shared
features remain limited to 3D stationary models. Next integrate scalar
electrical studies including electrostatics and standalone currents.

### P3D.2 electrical interfaces

Electrostatics now requires relative permittivity. Standalone Electric
Currents requires conductivity. The combined heat and current route retains
its existing material requirements. Reopened parallel plates under 1 V gave
maximum voltage errors of 4.66e-15 V (electrostatics) and 6.00e-15 V
(currents). One 1 V terminal against ground gave 8.85418781279988e-14 F
versus 8.8541878128e-14 F. The native constraint mode retains separate
identity. No general capacitance matrix, infinity boundary or multi-domain
standalone qualification yet. Additional density conditions need benchmarks.

Both projects were also created from blank and solved through the controls
in Chromium, with potential plotted in V. See capacitor.png and current.png.
48 web tests passed. A combined Python run was stopped by the host after
30 tests. A split rerun passed both electrical cases and three existing
catalogue and wizard controls after correcting the coupled catalogue status.

```sh
python -m pytest -q experiments/p3d/test_electrical.py
out=$(mktemp -d)
node web/qualify-authoring.mjs "$out/capacitor" es
node web/qualify-authoring.mjs "$out/current" ec
```

Next restore Stokes flow, flow rate, velocity, wall and domain settings.

### P3D.2 Elmer flow

The interface now selects laminar or Stokes flow. Added field, pressure,
mass-rate and volume-rate inlets, normal-flow outlet, open boundary, symmetry,
explicit slip and no-slip walls, editable initial values, gravity and volume
force. Elmer rotates intersecting normal conditions at shared nodes. A test
combining inlet and slip gave a false maximum of 0.004008 m/s. The compiler
now resolves those configured conditions into Cartesian components. Only
axis-aligned slip/symmetry combinations with verified end-face normal inlets
are admitted. The default wall remains protected. Turbulence remains pending.

Both rates returned 0.001 m/s throughout the channel (maximum difference
1.87e-16 m/s). Both gravity and equivalent volume force returned a 392.4 Pa
pressure difference. Five tests passed including legacy controls. The
browser created, meshed, solved and displayed the Stokes gravity column from
blank in r9. See hydrostatic.png. Remaining flow variants need native and
rendered tests. Next add transient heat studies and time-addressed results.

```sh
python -m pytest -qs experiments/p3d/test_flow.py tests/test_flow_body_force.py tests/test_*inlet* -k 'not openfoam'
node web/qualify-authoring.mjs "$(mktemp -d)/column" spf
```

### P3D.2 transient conduction

Uniform step intervals accept units and global parameters. Choose backward
Euler or BDF2, up to 64 outputs and 512 internal steps. Results are bounded
to 128 MiB total VTU content. The stationary wire format remains separate.
Native samples, plots, cuts, CSV and extrema bind the frame and time. The
temperature table exports every saved time. Reopened data rejected missing
and mismatched frames. Mixed physics and nonuniform schedules remain open.

Supervised 3D insulated heating with Q = 2 MW/m³, density 1000 kg/m³ and
Cp = 1000 J/(kg K) gave 300.1 to 301 K across ten 50 ms frames with two
substeps each. All frame means and extrema matched 300 + 2t within 1e-6 K.
The stationary convergence observer reports unknown for transient output
without steady iteration records. The run completed and passed the energy
balance. No claim of time-step convergence. Chromium authored and solved
the model then selected and probed the first frame (transient.png). Web
build, 48 web tests, schema check and 13 focused Python checks passed.

```sh
python -m pytest -q experiments/p3d/test_transient.py
node web/qualify-authoring.mjs "$(mktemp -d)/transient" ht
```

Next use the frame identity infrastructure for structural eigenfrequency
studies and verify cantilever frequency and native mode shapes.

## P3D.2 structural modes after d7a216e

Partially qualified node:study.eigen. Unloaded isotropic 3D solid with fixed
support, 1–12 modes and unit-checked search frequency. Solved beam after
reopening gave 40.80946 Hz against 40.76886 Hz analytical (legacy test
40.92 Hz on its own mesh, unchanged 3% tolerance). Four distinct native
mode arrays, zero displacement on the fixed face and wrong-frame rejection
passed. Browser creation, solve, mode 3 selection, extrema and probe passed
(modal.png). Mode amplitudes have arbitrary normalization. Build and 48 web
tests passed. Time and mode editor drafts now block accidental solves.

```sh
python -m pytest -qs experiments/p3d/test_modal.py tests/test_pipeline.py::test_eigen_beam tests/test_eigen_modeshapes.py
node web/qualify-authoring.mjs "$(mktemp -d)/modal" eigen
```

Next extend node:study.eigen to prestressed modes and signed linear
buckling factors. All ledger rows outside verified states remain open.

## P3D.2 loaded structural modes after 1d9a27b

Extended node:study.eigen. Fully clamped end, 3D isotropic column with
10 MPa compression, no load and 10 MPa tension gave 38.80914, 40.70339
and 42.49061 Hz. Linear buckling factor 10.26323 versus fixed-free Euler
10.28084. Reversed traction gave −10.26323 but Elmer 26.2 wrote all-zero
mode vectors. That attempt is rejected, with an explanation in the GUI.
No buckling factor is converted to Hz. All 14 original gossamer tests
passed. Rendered buckling authoring, solve, mode selection, probe and
extrema passed (buckling.png). Prestress interaction coverage remains open.

```sh
python -m pytest -qs experiments/p3d/test_modal.py::test_loaded tests/test_gossamer_structures.py
node web/qualify-authoring.mjs "$(mktemp -d)/buckling" buckling
```

Next expose stationary finite deformation with a constitutive control.

## P3D.2 finite deformation after 95cca37

node:physics.solid and node:solid.lemm now use the same kinematics command.
Finite deformation selects the existing stationary ElasticSolve implementation.
The reopened 40 mm bar gave 4.000 mm extension with Saint Venant–Kirchhoff
and 4.620 mm with small strain under 115500 Pa (E = 1 MPa, ν = 0).
Both converged and matched analytical values within the historical 1e-6
relative tolerance. Browser creation via Linear Elastic Material, solve and
extrema passed (stretch.png). No continuation, plasticity or contact. The
legacy follower-pressure benchmark reports loss of convergence above
roughly 0.07 E in compression. Finite deformation with eigenfrequency and
iteration overrides on the fixed direct eigensolver are explicitly rejected.
Schema, web build and 48 web checks passed.

```sh
python -m pytest -qs experiments/p3d/test_stretch.py experiments/p3d/test_modal.py::test_cantilever experiments/p3d/test_transient.py
node web/qualify-authoring.mjs "$(mktemp -d)/stretch" stretch
```

Next address node:study.freq and node:solid.damp with the exact phasor
control in tests/test_solid_dynamics.py.

## P3D.2 forced harmonic response after 2bd4797

node:study.freq, node:solid.damp and feature:solid.damp are partial.
Fixed 3D rod, real traction, nonnegative Rayleigh coefficients, direct
complex solve. Original six frequencies including 1261.88616 Hz resonance.
Maximum relative complex tip error 6.69e-7 versus legacy 2e-4 tolerance.
Six legacy dynamics checks passed. Real and imaginary arrays use the core
HarmonicMode1 normalization. The displacement amplitude is the vector
phasor norm. No harmonic stresses. Reopen, samples, extrema and rendering
passed. Browser created damping and changed frequency from 1 Hz to 1 kHz
after solving, then located extrema and probed a node (freq.png).
Build, schema, 48 web and three inventory and nodal checks passed.

```sh
python -m pytest -qs experiments/p3d/test_harmonic.py tests/test_solid_dynamics.py
node web/qualify-authoring.mjs "$(mktemp -d)/freq" freq
```

Next handle renumbering of disconnected solids and named assignments
after a topology deletion, then structural time response.

## P3D.1 renumbering after 74acee5

register:S3 retains assignments on intact connected solids across ordinal
changes only with exact geometry, owners and one-to-one adjacency at all
levels. Named mappings must independently agree. Deleting block one of two
previously cleared the other material. The new regression retained Copper
from domain 2 on 1 and both named faces from 7/12 on 1/6 after reopen.
The removed material still needed review. Removing it and solving produced
310 K within 1e-6 K. All four handoff cases passed across split runs. The
rendered resize replay above passed again, including the 4e-7 m solve.
Changed connected solids and splits still require graphical review.
Multi-component topology remains open.

```sh
python -m pytest -qs experiments/p3d/test_handoff.py
```

Next restore node:study.time structural response using Bossak integration.

## P3D.2 structural time response after 06c9cdf

node:study.time now includes fixed 3D solids with zero initial conditions,
constant or sinusoidal boundary loads and Rayleigh damping. The existing
Elmer Bossak solver integrated 600 steps over the legacy 12 cycles. At
the five saved times per cycle, the largest error relative to the steady
harmonic amplitude fell from 27.08% in cycle one to 0.08686% in the final
cycle (historical bound 1%). All 60 displacement frames persisted.
The historical 50 samples per cycle test ran in the legacy dynamics suite.
No transient stress UI or general load functions yet. Web solve from
blank and output-time change, extrema and probe passed (dynamics.png).
Schema, build, 48 web and ten Python regression checks also passed.

```sh
python -m pytest -qs experiments/p3d/test_dynamics.py
node web/qualify-authoring.mjs "$(mktemp -d)/dynamics" dynamics
```

Next add node:physics.tds with the existing Elmer diffusion and transport
implementations. Keep migration and electrochemical coupling separate.

## P3D.2 species transport after 47621d6

node:physics.tds and the listed node/feature rows in ledger.json are
partially qualified. Prescribed velocity, diffusion, constant source, first
order loss, concentration, general inward flux, mass transfer, symmetry,
outflow and default no flux use the original Elmer implementations.
First-order loss with SUPG blocks submission until Galerkin is selected.
No material card is needed for an explicitly defined diffusion coefficient.
Largest absolute errors in mol/m³ were 1.27e-14 (legacy 2D diffusion),
7.22e-15 (3D diffusion), 1.17e-14 (manufactured convection and source),
1.07e-14 (reaction), 6.42e-14 (flux), 3.20e-14 (transfer) and 1.44e-14
(outflow). Browser authored a Galerkin reaction case through concentration
extrema and a probe (tds.png). Five legacy checks and 48 web checks passed.

```sh
python -m pytest -qs tests/test_pipeline.py::test_diffusion_1d_like tests/test_stabilization.py experiments/p3d/test_species.py
node web/qualify-authoring.mjs "$(mktemp -d)/tds" tds
```

Next extend node:study.time to species, then address more core physics.

## P3D.2 transient transport after 2be7c68

node:study.time now handles single-species decay and single-phase flow.
Saved frames share field and axis checks for temperature, concentration,
pressure/velocity and solid displacement/stress. The 3D reaction decay
matched exp(−t) within 0.03% across five outputs. Browser solve and first
frame checks passed (decay.png). The transient plug-flow run maintained
1 mm/s. A particle moved from x=10 to 10.4 mm between 0.1 and 0.5 s
and reported end_of_data. No extrapolation or outlet recovery assumed.

```sh
python -m pytest -qs experiments/p3d/test_transport_time.py
node web/qualify-authoring.mjs "$(mktemp -d)/decay" decay
```

Next integrate the core flux-weighted release, RTD and V/Q controls.


## Repeated inlet release

Signed pressure correction changes Elmer traction for prescribed physical
pressure. Uniform −2 and +3 Pa controls passed. The 40 mm plug flow gave
39.99999990 s weighted residence vs 40 s V/Q and 40 Pa s integrated pressure
at +1 Pa. Two flux-weighted pulses of six reached the outlet. A shortened
area-weighted run censored all twelve with no mean. [Browser evidence](pulse.png)
covers a blank project through solve, RTD and trajectory inspection. Flow and
cancellation checks passed (7), web tests passed (48). Reproduce after web build.

```sh
python -m pytest -q experiments/p3d/test_{flow,release,transport_time}.py
node web/qualify-authoring.mjs "$(mktemp -d)/pulse" pulse
```

Limits include 64 parcels across all assigned inlets and eight pulses.
Independent wall controls, reuse of historical solutions, additional source
types, animation and dose remain open.

## Stationary thermal expansion

Shared interface compatibility and material requirements now admit HT and
small-strain Solid Mechanics on one 3D domain. Edit strain reference temperature
in Physics > Thermal Expansion. At 313.15 K with a 303.15 K reference, E 200
GPa, ν 0.25 and α 10⁻⁵/K, the restrained cube and [browser bar](expansion.png)
gave −40 MPa in all normal directions. A uniform 1 µm displacement on all faces
keeps strain zero while avoiding an ill-conditioned relative convergence test.
The earlier zero-displacement control reached the same stresses but exhausted
30 iterations near a displacement norm of 10⁻²⁰. No tolerances changed.

```sh
python -m pytest -qs experiments/p3d/test_expansion.py
node web/qualify-authoring.mjs "$(mktemp -d)/expansion" expansion
```

Dynamics, transient heat, harmonic and modal solver regression passed (5).
Stationary and transient CFD with particle unit tests passed (22, one skip).

## Computed convection

Single-domain 3D stationary Nonisothermal Flow uses computed velocity with
fluid conductivity, density, heat capacity and viscosity. The manufactured
plug-flow control has a 1 mm/s Stokes field, 100 kW/m³ source and inward
1 kW/m² conductive flux on the outlet. Conductive fluxes cancel and the
0.4 W source equals the advected enthalpy rise. API results were 300–304 K,
volume mean 302 K. The initial trial used the opposite outlet flux sign and
gave 302.3433 K maximum. Correcting the input restored the analytical linear
profile extrema and mean with unchanged 10⁻⁶ K tolerance.

```sh
python -m pytest -q experiments/p3d/test_convection.py
node web/qualify-authoring.mjs "$(mktemp -d)/convection" convection
```

Expansion, handoff, features, inventory and P3B2 science checks passed across
runs after updating the old eigenstudy rejection assertion. Unknown studies
are malformed. A known eigenstudy on pure heat is an unsupported combination.
See [browser solve](convection.png).

## Boussinesq coupling

Physics > Nonisothermal Flow supports optional Boussinesq buoyancy with
fixed gravity −Z, material expansion coefficient and reference
temperature. Explicit gravity is rejected in this mode. For the 40 mm vertical
Stokes column at 310 K, Tref 300 K, α 10⁻⁴/K and 1 Pa outlet, the browser
and API solves converged with inlet pressure 0.607734 Pa vs 0.607734 Pa
analytical. Reproduce with test_convection.py and the browser command above
using `buoyancy` in place of `convection`. [Browser evidence](buoyancy.png).

## Coefficient Form PDE

Single 3D domain with dimensionless u and constant SI coefficients.
The native array u is identified by pde.u to avoid interpreting it as
x displacement. [Stationary browser solve](pde.png) uses Dirichlet and
Robin data. The analytical maximum 1 was reproduced within 1.2×10⁻¹⁴.
The unit-square Poisson control extruded with zero-flux caps gave 0.07362320
against 0.07367135, within the original 3%. Transient decay gave 0.60656628
at 0.5 s vs 0.60653066. The generic steady-state convergence observer reports
unknown on this time history. No nonlinear, eigen or frequency-domain claim.
Nine buoyancy, expansion, handoff, inventory and named selection tests passed.
Web suite passed (48). Reproduce with

```sh
python -m pytest -q experiments/p3d/test_pde.py tests/test_pde_instances.py
node web/qualify-authoring.mjs "$(mktemp -d)/pde" pde
```

## Current distribution

One stationary 3D electrolyte with constant conductivity. The legacy strip
was extruded to 100 µm depth. Six converged Elmer solves reproduced the
primary, linearized and full Butler–Volmer, limiting and both Tafel controls
within the original 10⁻⁹ relative current tolerance. Anodic and cathodic
Tafel gave ±329.9625873 A/m². [Browser linearized strip](cd.png) reported
1.908938 µA into the electrolyte. Current comes from native reaction loads.

```sh
python -m pytest -qs experiments/p3d/test_electrodes.py
node web/qualify-authoring.mjs "$(mktemp -d)/cd" cd
```

Total-current control uses the same kinetic laws and legacy secant solver.
Only one controlled surface is permitted with an independent potential reference.
The [browser solve](current.png) and reopened API project at +4 µA gave
0.111637189 V vs 0.111637136 V. At −2.5 µA the API returned −0.087143232 V
vs −0.087143233 V. Both retained the original current and potential tolerances.
A separate normal current and volumetric source solve gave exactly 1.1 mV
within 10⁻⁸ relative. Run the electrode tests above and the browser command
with `current` replacing `cd`. Film resistance, competing reactions, custom
kinetics, electrode deformation and species coupling remain open.

## Review mixed named assignments

Deleting one of two solids offers intact, renumbered entities as a draft.
Changed targets stay unassigned until explicit application. Rebuilding again
rechecks the suggested subset. [Browser replay](mixed.png) restored Metals
and HotEnds after deletion. The reopened model solved to 310 K. The resized
beam replay still gave 0.4 µm and 1 MPa. Thirty combined electrochemistry
and current-control tests passed, plus the signed source test.

```sh
out=$(mktemp -d)
python -m experiments.p3d.mixed seed "$out/model"
node web/qualify-reassign.mjs "$out/model" "$out" mixed
python -m experiments.p3d.mixed solve "$out/model"
```

## Material reference data

[Optical graph](silver-samples.png) covers measured n and k with source
sample selection. All 104,993 rows in 130 wavelength tables parsed without
dropping repeated wavelengths. Formula-only references stay textual.
The owner and material browser replays exercised project overrides, personal
library import and export, local mesh size, stale meshes and cancellation.
49 web tests passed. Run `node web/qualify-materials.mjs PROJECT OUT` and
`node web/qualify-owner.mjs PROJECT OUT` with separate new paths.

## Physics search

Search now indexes shared features and formulation choices. Couplings require
their actual parent interfaces. The [browser replay](current-search.png)
searched Butler from blank and Total current after material assignment,
opened the editor and solved the 4 µA control. Use the current replay above.

## Frequency-domain pressure acoustics

The [duct replay](acpr.png) solved a 3D air column and inspected the
second frequency. For the soft outlet the original 2D 100 Hz benchmark
gave 1.60×10⁻⁶ Pa maximum error. The 3D extrusion gave 1.56×10⁻⁶ Pa
at 100 Hz and 2.54×10⁻⁵ Pa at 200 Hz vs 0.02 Pa allowed. Plane-wave
radiation and matched impedance each gave errors below 1.5×10⁻⁵ Pa
against complex travelling waves. Reopened results include real and
imaginary pressure and amplitude. One fluid domain, real excitations.

```sh
python -m pytest -qs tests/test_pipeline.py::test_acoustic_duct experiments/p3d/test_acoustics.py
node web/qualify-authoring.mjs "$(mktemp -d)/acpr" acpr
```

The normal acceleration control reproduced complex travelling waves with
maximum errors of 1.24×10⁻⁶ and 4.92×10⁻⁶ Pa. The same browser replay
now opens [sound pressure level](spl.png) at 200 Hz. This is derived at
nodes from RMS relative to 20 µPa using the legacy 10⁻³⁰ Pa display floor.

[Exterior pressure](exterior.png) uses the legacy Kirchhoff–Helmholtz
operator on a closed spherical radiation boundary. The four external
points of the 500 Hz pulsating sphere gave a maximum normalized error of
0.647% within the original 2% threshold. Interior probes and mismatched
surfaces block solving. Directivity and incident waves remain pending.
The viewport now accepts closed triangulated surfaces without feature lines.

```sh
python -m pytest -q experiments/p3d/test_{sphere,acoustics}.py tests/test_tutorial_acoustics.py::test_pulsating_sphere_3d_exterior_field
root=$(mktemp -d)/sphere
args=$(python -m experiments.p3d.test_sphere "$root")
node web/qualify-acoustics.mjs "$root" $args
```

## Computed velocity in species transport

[Rendered channel](transport.png) from an empty project, including slip
walls, inflow, outlet, concentration boundaries, reaction, meshing, solve,
extrema and probe. On reopening the 40 mm channel, the maximum absolute
nodal errors against c = 1 − 25 x (x in m) were 8.50×10⁻¹⁵ mol/m³ for SUPG
and 7.61×10⁻¹⁵ for Galerkin. Both used computed 1 mm/s Stokes velocity.
Only stationary one-way flow is admitted with transport.

```sh
python -m pytest -qs experiments/p3d/test_species.py::test_flow_transport
node web/qualify-authoring.mjs "$(mktemp -d)/channel" transport
```

## Nernst–Planck transport

[Migration replay](ions.png) from a blank project through 50 mV excitation,
mesh, stationary solve, concentration extrema and probe. Reopened 3D
solutions with 4,855 nodes matched the exponential profile to 3.57×10⁻⁷
mol/m³ for z = +1 and 3.84×10⁻⁶ for z = −2. Both original 2D tests passed.
Legacy limits remain 10⁻⁴ and 10⁻³. Restricted to one-way migration,
constant temperature and matched concentration and potential boundaries.
Eight species, transient transport and convection tests also passed at 8ded4e2.

```sh
python -m pytest -qs experiments/p3d/test_ions.py tests/test_migration.py
node web/qualify-authoring.mjs "$(mktemp -d)/ions" ions
```

## Electrode Surface Coupling

[Rendered 3D cell](faraday.png) from a blank project. Select the exact
electrode faces and choose Faraday flux, optionally with linearized Nernst
feedback for unit product stoichiometry. A 2 µm layer filling the cell gave
23,529.411765 A/m² without feedback and 19,047.619048 A/m² with feedback.
Surface concentration was 909.577214 and 863.126706 mol/m³ respectively.
Both meet the legacy relative limits (10⁻⁸ for current and 10⁻⁶ for
enrichment). The original two-domain 2D control passed separately.
The new workflow requires one domain, stationary diffusion, zero velocity
and a potential-controlled electrode. Only linear kinetics benchmarked
with feedback. A nonpositive Nernst reference is rejected.

```sh
python -m pytest -qs experiments/p3d/test_{faraday,ions}.py tests/test_electrochemistry.py::test_tertiary_three_resistances tests/test_migration.py
node web/qualify-authoring.mjs "$(mktemp -d)/cell" faraday
```

## Planar acoustic duct

[2D browser replay](duct2d.png) through rectangle, edge assignments, mesh,
100 and 200 Hz solve, pressure extrema and SPL. The 353-node mesh uses
140 quadratic triangles. All three midside samples are retained in display.
Pressure errors were 3.78×10⁻⁷ and 5.82×10⁻⁶ Pa (original limit 0.02 Pa).
Mesh quality, size and domain are per triangle. Volume cuts and spherical
exterior evaluation are excluded on planar components.

```sh
python -m pytest -qs experiments/p3d/test_acoustics.py tests/test_pipeline.py::test_acoustic_duct experiments/p3b2/test_science.py::test_independent_mesh
node web/qualify-authoring.mjs "$(mktemp -d)/duct" duct2d
```

## Plane stress and plane strain

Two blank-project replays set orthogonal prescribed displacements, applied
1 MPa traction and checked the x displacement and von Mises extrema.
[Plane stress](plane-stress.png) gave 0.2000 µm and 1 MPa. [Plane strain](plane-strain.png)
gave 0.1875 µm and 0.901388 MPa including the native 0.25 MPa transverse
normal stress. Reopened solutions also passed lateral contraction checks.
Single-domain stationary small strain only. P3C's incompatible-pair check
now uses direct fluid–structure coupling since thermal coupling is supported.

```sh
python -m pytest -q experiments/p3d/test_planar.py experiments/p3c/test_routes.py experiments/p3d/test_nodal.py
for mode in plane-stress plane-strain; do node web/qualify-authoring.mjs "$(mktemp -d)/patch" "$mode"; done
```

## Reissner–Mindlin plate

[Stationary](plate.png) and [mode 3](plate-modes.png) from blank projects.
Smitc uses linear triangles. Deflection and rotations have separate m and
rad fields. The signed deflection of an eigenmode has arbitrary amplitude.
For the legacy 1 m square with 10 mm thickness, peak deflection was
0.197415 mm clamped and 0.636586 mm simply supported (references
0.197340 and 0.633672 mm, tolerance 1.5%). Doubling thickness reduced the
clamped peak by 7.96. First simply supported frequencies were 48.295,
120.967, 120.980 and 193.525 Hz, within 1%. Clamping gave 88.270 Hz.
Prescribed tip deflection and rotation passed. All ten legacy plate tests
passed separately. Single midsurface domain. No foundation law or mapped
quad authoring in the new workflow.

```sh
python -m pytest -qs experiments/p3d/test_plate.py tests/test_plate.py
for mode in plate plate-modes; do node web/qualify-authoring.mjs "$(mktemp -d)/plate" "$mode"; done
```
