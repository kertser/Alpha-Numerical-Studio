# P3D engineering state

Branch `phase3/p3d-full-workbench-parity` on draft PR #23. Get this checkpoint
with `git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.
[Previous evidence and reproduction commands](CHECKPOINTS.md) cover graphical
assignment repair, materials, shared editors, stationary and transient heat,
Joule heat, electrostatics, structural dynamics, modes, finite deformation,
buckling, harmonic response, species and flow. All are bounded workflows.

[Ledger](ledger.json) contains source pins, limitations and remaining IDs.
List them with `python -c 'import json; print(*[(k,v["state"]) for k,v in json.load(open("experiments/p3d/ledger.json"))["rows"].items()])'`.
178 partial and 604 pending entries include discovery leads. Function-level
coverage remains incomplete. Physical Windows and GPU acceptance, packaging
and full remote regression remain open.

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

### Planar magnetostatics

[Stranded coil](coil.png) reached 5 MA/m² in the browser. The reopened
two-domain wire matched all four analytical samples within 1%. Elmer
reported 0.00157455074 J/m against 0.00157456282 J/m analytically.
Seven new and legacy checks, five inventory and contract checks and 50 web
tests passed. Axisymmetry remains pending.

```sh
python -m pytest -qs experiments/p3d/test_magnetic.py tests/test_circuits_magnetodynamics.py -k 'test_wire or test_coil or mf_stationary or stranded_coil or mf_result'
node web/qualify-authoring.mjs "$(mktemp -d)/coil" mf
```

### Harmonic eddy currents and perfect magnetic conductors

[Copper slab](skin.png) switched frequency and plotted cycle-averaged
loss in Chromium. Reopened quadratic triangles gave skin depths of
9.261 and 2.905 mm against 9.190 and 2.906 mm at 50 and 500 Hz.
The zero-conductivity control gave 35.716 mm at 50 Hz. Median recovered
loss divided by ½σω²|Az|² was 1.000027 at 50 Hz. The stationary strip
with natural side edges recovered 10 mT and the analytical energy within
0.01%. Harmonic drive is limited to prescribed potential.

```sh
python -m pytest -qs experiments/p3d/test_magnetic.py tests/test_circuits_magnetodynamics.py -k 'skin or mf_harmonic or perfect'
node web/qualify-authoring.mjs "$(mktemp -d)/slab" skin
```

### Electrical Circuit

[DC series loop](circuit.png) uses Magnetic Fields followed by Electrical
Circuit before assigning the winding. A 100-turn copper coil of 4 cm²,
1 m deep, with 10 Ω in series gave 0.09599872 A at 1 V. Reopening also
verified a −0.1 A current source at −1.04168056 V, component voltages and
winding loss. Both sources use the original CircuitsAndDynamics solver.
The result reader checks current and voltage balance. One stranded coil
only. A prescribed coil current cannot silently become circuit-driven.

```sh
python -m pytest -qs experiments/p3d/test_circuit.py tests/test_circuits_magnetodynamics.py -k 'series_loop or circuit_dc_current or circuit_needs or two_equal'
node web/qualify-authoring.mjs "$(mktemp -d)/loop" circuit
```

### AC and transient circuits

[AC](circuit-ac.png) and [transient](circuit-rl.png) browser replays
changed frames and checked loop current. The 10 mm field-only reference
gave 4.977744 mH for one metre depth. The coupled solve measured
10.416806 + j1.563804 Ω at 50 Hz and 10.416806 + j3.127609 Ω at 100 Hz.
The 30-step, 50 µs BDF2 response had peak error 0.5554% of steady current
versus 1% allowed. At 1.5 ms current reached 0.09185436 A versus 0.09183953 A.

A 5 mm mesh reached the worker's 128 MiB restart file limit during the
30-step solve. Both reference and coupled runs were repeated at 10 mm.
The worker keeps the limit and distinguishes SIGXFSZ. The new failure message
still needs a browser replay. These checks do not establish mesh convergence.
Only real source amplitudes are exposed.

```sh
python -m pytest -qs experiments/p3d/test_circuit.py tests/test_circuits_magnetodynamics.py -k 'impedance or transient_rl or requires_conductor'
for m in circuit-ac circuit-rl; do node web/qualify-authoring.mjs "$(mktemp -d)/loop" "$m"; done
```

### Massive conductor and evidence reconciliation

[Solid copper](massive.png) at 1 V with a 1 mΩ resistor gave 959.987196 A
and 38.41178 W winding loss. DC voltage only. The cross section must match
the selected domain. The test edits a mismatched area then solves and
reopens. Both original and migrated tests passed. Thirteen checks covering
handoff, shared editors, circuit inputs and legacy AC and RL passed.
Matched duplicate feature and node references for previously tested
thermal, structural, electric and flow workflows. No qualification upgrade.

```sh
python -m pytest -qs experiments/p3d/test_circuit.py tests/test_circuits_magnetodynamics.py -k massive
node web/qualify-authoring.mjs "$(mktemp -d)/solid" massive
```

Next connect Ray Optics to supervised jobs and the two-line absorption benchmark.
