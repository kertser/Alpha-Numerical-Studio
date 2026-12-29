# P3D engineering state

Branch `phase3/p3d-full-workbench-parity` on draft PR #23. Get this checkpoint
with `git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.
[Previous evidence and reproduction commands](CHECKPOINTS.md) cover graphical
assignment repair, materials, shared editors, stationary and transient heat,
Joule heat, electrostatics, structural dynamics, modes, finite deformation,
buckling, harmonic response, species and flow. All are bounded workflows.

[Ledger](ledger.json) contains source pins, limitations and remaining IDs.
List them with `python -c 'import json; print(*[(k,v["state"]) for k,v in json.load(open("experiments/p3d/ledger.json"))["rows"].items()])'`.
230 partial and 552 pending entries include discovery leads. Function-level
coverage remains incomplete. Physical Windows and GPU acceptance, packaging
and full remote regression remain open.

Later evidence in the same archive covers power and species coupling,
particle releases, electrochemistry, acoustics, planar elasticity and plates.

### Planar magnetostatics

[Stranded coil](coil.png) reached 5 MA/m² in the browser. The reopened
two-domain wire matched all four analytical samples within 1%. Elmer
reported 0.00157455074 J/m against 0.00157456282 J/m analytically.
Seven new and legacy checks, five inventory and contract checks and 50 web
tests passed. For stationary axisymmetric external currents see the iron-core control below.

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

### P3D.3 Native optical transport

[Two-line slab](optical.png) uses typed optical medium and boundary
assignments, discrete spectral weights and an independent linear Gmsh
mesh and fluence grid. The supervised trace-rays command runs the native
CPU backend with a 512 MiB transport budget and 1–2 threads. No Elmer
binding is needed. Development installs use the existing C++/OpenMP
compiler cache. The result records the kernel digest and archives the ESM.

At 450/650 nm with 0.6/0.4 W, measured detector power 0.6207276651 W
and absorbed power 0.3792723349 W match the legacy exponential reference
within 1e−9 relative. Residual −1.33e−15 W. All ten archived grid cells
passed at 1e−6 relative. Chromium authored and solved the slab. Cancellation
during a million-packet job reopened as cancelled with no published field.
Single homogeneous domain with discrete wavelengths.
Optical grid rendering, independent material spectra, remote and packaged
backend qualification remain pending.

```sh
python -m pytest -qs experiments/p3d/test_optical.py tests/test_ray_optics.py
node web/qualify-optics.mjs "$(mktemp -d)/light"
```

### Optical interfaces

[Mirror benchmark](mirror.png) supplied 2500 W/m² across 4 cm².
Chromium measured 1 W incident and 0.25 W absorbed with 75% specular
reflection. Absorber and absolute partition tests gave 1 W and 0.25 W
absorbed. Lambertian and uniform-solid-angle cones both reproduced
30% of the measured incident power as absorbed at a diffuse reflector.
Five supervised checks passed, plus schema, inventory and 50 web checks.
Thin films, tabulated scattering and independent material spectra remain open.

```sh
python -m pytest -qs experiments/p3d/test_optical.py
node web/qualify-optics.mjs "$(mktemp -d)/mirror" mirror
```

### Region sources

[Collimated volume](region.png) emitted 1 W toward −X. Chromium recovered
1 W at the facing detector. A separate isotropic point with 256,000
packets in an 8³ grid gave 2.7263% relative RMS error and mean squared
standardized residual 1.472 versus legacy limits of 4% and 2. Original
voxel quadrature and exclusion radius retained. Zero direction rejected.
Line, planar and oblique cases remain unqualified. The earlier integrated
optics, circuit, magnetic, editor and handoff run passed 80 tests.

```sh
python -m pytest -qs experiments/p3d/test_optical.py -k 'point or collimated'
node web/qualify-optics.mjs "$(mktemp -d)/region" region
```

### Measured ray sources

[Chromium import](rays.png) verified two wavelengths from outside the slab.
50 seeded rays from −5 mm emitted 51.9714085160747 W after scaling and
19.119212721786546 W escaped. Sum and Beer attenuation passed relative
limits 1e−12 and 1e−9. Reopened archive after deleting staged CSV. Invalid
rows, paths, negative power and zero directions rejected. UTF-8 text up
to 128 KiB, physical powers, one homogeneous domain, exterior index 1.
NPZ and commercial formats remain open.

```sh
python -m pytest -qs experiments/p3d/test_optical.py tests/test_ray_optics.py -k ray_file
node web/qualify-optics.mjs "$(mktemp -d)/rays" rays
```

### Optical coatings

[Chromium quarter-wave coating](film.png) and 20,000-packet supervised
500 nm slab control. Bare glass entered/rear 0.9592/0.9225 W against
0.96/0.923077 W. Coated 1/0.9607 W against 1/0.96 W. Passed original
0.003 W limits and 0.002 W coated entrance limit. Editing the finish to
combined ABg reflection and transmission on matched glass gave 0.69825 W
entering against 0.7 W. Singular and excessive scatter rejected. One
exterior stack per face, up to 12 constant-index layers. Spectral films,
oblique and multilayer controls and browser ABg editing still open.

```sh
python -m pytest -qs experiments/p3d/test_optical.py tests/test_ray_optics.py tests/test_optical_tracepro.py -k 'coated_entry or ambient_exterior_with_ar or abg or finish'
node web/qualify-optics.mjs "$(mktemp -d)/film" film
```

### Spectral intervals

[Browser run](bands.png) retained 2/3 W of a flat 400–700 nm spectrum
over 450–650 nm. The last 40 nm band carried 0.1333333 W. Supervised
integration of a linear spectrum over 210–307 nm gave 0.7910119 W with
full-spectrum power and 1 W with interval power. Three bands matched
analytical integrals to 1e−12 relative and attenuation to 5e−9. Four
targeted checks and 50 Web tests passed. Shared source samples and up to
16 bands within absorption data coverage. Ray tables use discrete lines.

```sh
python -m pytest -qs experiments/p3d/test_optical.py tests/test_optical_workbench_m4.py -k 'automatic or endpoint or conventions'
node web/qualify-optics.mjs "$(mktemp -d)/bands" bands
```

### Optical index snapshots

[Glass selector](glass.png) uses built-in index data and preserves the
formula, validity and attribution. Reopened N-BK7 at 587.6 nm admitted
0.9589 W versus 0.957835 W for n = 1.5168. Blocked 250 nm extrapolation
and verified reverting to a user expression. Scattering and absorption
remain user inputs. Personal dispersion import into the solver is pending.

```sh
python -m pytest -qs experiments/p3d/test_optical.py -k glass_dispersion
node web/qualify-optics.mjs "$(mktemp -d)/glass" glass
```

### Static exposure

[Two-line exposure](dose.png) gave 3103.638 J/m² across the exit detector
after 2 s. In separate absorbing slab runs, cell energy density was
31606.02791 J/m³, voxel exposure 3160.60279 J/m² and incident or absorbed
surface energy 1839.39721 J/m², within 5e−9 relative to analytical values.
Reopened all four archives and reproduced the optical batch standard
errors. Six targeted, five contract and inventory, and 50 Web tests passed.
59 integrated optical, handoff and feature tests passed through 2001c47.
Dose currently runs during tracing with one quantity and up to 16 detector
selections. Historical recomputation and trajectory coupling remain open.

```sh
python -m pytest -qs experiments/p3d/test_optical.py tests/test_optical_dose.py -k 'static or distribution'
node web/qualify-optics.mjs "$(mktemp -d)/dose" dose
```

### Planar flow and Elmer k-epsilon

[Chromium channel](k-epsilon.png) solved with explicit wall distances,
initial k and epsilon and inlet intensity and length scale. Both native
turbulence fields were evaluated and displayed. On 1.2 and 0.6 mm meshes
the legacy log-law metric improved from about 27.5% to 9.92% (140 fine
samples), passing the original improvement and <15% gates. The original
Elmer KESolver channel and SIF controls passed. The original and restored
Poiseuille channels gave 0.00142309 m/s against 0.001425 m/s (0.13% error),
with flow ratio 1.000000. Switching from laminar requires explicit review
of turbulence inputs. One stationary 2D domain and linear triangles.
Transient planar, axisymmetric and 3D RANS remain outside this evidence.

```sh
python -m pytest -qs experiments/p3d/test_flow.py -k 'planar or switch'
python -m pytest -qs tests/test_pipeline.py -k poiseuille
python -m pytest -qs tests/test_turbulent_flow.py -k 'turbulent_channel_solve or turbulence_sif_emits_k_epsilon'
node web/qualify-authoring.mjs "$(mktemp -d)/channel" k-epsilon
```

### OpenFOAM Foundation 13

[Planar stationary laminar channel](openfoam.png) through Solver Manager, blockMesh and
foamRun. Original and supervised 4,000-cell results both reached
0.00149254 m/s at the outlet against 0.0015 m/s. Original Elmer comparison
also passed with backend-specific inlet fluxes. The archive preserves
native cell centres, connectivity, velocity, kinematic and physical
pressure in cells.npz. Nodal probes and plots use reconstructed data.
Tested live cancellation and reopened the stopped attempt. Gravity and
Gmsh job requests are rejected on this route. Linux serial only. Other
versions, MPI and Windows remain open.

```sh
python -m pytest -qs experiments/p3d/test_foam.py
python -m pytest -qs tests/test_openfoam.py -k 'poiseuille_profile_and_pressure_drop or against_elmer_and_the_closed_form'
node web/qualify-authoring.mjs "$(mktemp -d)/channel" openfoam
```

## Foundation 13 RANS on the graded planar channel

The supervised 200 × 20 runs reproduced both original controls at Re 39993.
With expansion 1.2, k–ε gave Cf 0.00473 from both pressure and wall shear,
u+ 14.922 vs 14.813 and y+ 44.3. SST gave 0.00473 and 0.00474,
u+ 14.794 vs 14.816 and y+ 44.36. Both pass Dean 0.00516 within 12%,
wall agreement within 5%, log law within 8% and wall range 30–300.
Both Chromium replays reached native turbulence statistics at r9
([SST](sst.png)). Serial Linux only. General edge controls remain pending.
Five contracts/inventory tests, 50 web tests and the production build passed.

```sh
python -m pytest -qs tests/test_openfoam_turbulence.py -k ras_channel
python -m pytest -qs experiments/p3d/test_foam.py -k rans
for case in sst foam-ke; do node web/qualify-authoring.mjs "$(mktemp -d)/channel" "$case"; done
```

## Split geometry and conforming stationary elasticity

Chromium rebuilt the 30 mm beam after partitioning at 10 mm. All three
assignments stayed inactive until confirmed. The material covered both
regions, the clamp stayed on face 1 and [LoadedEnd](split.png) moved from
face 6 (now internal) to 11. After reopening, Elmer gave 3.00000000000009e-7 m
and 999999.99999982 Pa against 3e-7 m and 1 MPa. A second control with
100 and 200 GPa regions passed the series compliance check (2e-7 m, relative
tolerance 1e-5) and both stress extrema (1 MPa, 1e-4). Eight handoff tests
passed in two batches, plus five inventory/contracts and 50 web tests.

Previews require a single previous box or exterior rectangle, common
ownership and matching measure. A further topology change clears them.
Manual picking remains available. Dynamic, nonlinear and disconnected
multi-domain solids remain outside this qualification.

```sh
python -m pytest -q experiments/p3d/test_handoff.py
out=$(mktemp -d)
python -m experiments.p3d.reassign split "$out/bar"
node web/qualify-reassign.mjs "$out/bar" "$out" split
python -m experiments.p3d.reassign solve-split "$out/bar"
```

## Axisymmetric electrical sections

The component selector supports radius X and axial position Y for single-domain
stationary Electrostatics and Electric Currents. Negative radius blocks
preflight. The 10–20 mm annulus (height 10 mm, 1 V) reproduced the
logarithmic voltage within 1.236e-6 V for both interfaces. The reopened
[capacitor](coaxial.png) preserved the native 5.109557e-13 F/rad matrix.
Full-revolution capacitance 3.210429456e-12 F vs 3.210429434e-12 F at
relative permittivity 4. Cartesian plate control remained 8.854188e-14 F.
Both Chromium cases reached potential maps. Seven electrical and plane
elasticity tests, five contract/inventory and 50 web tests passed.

```sh
python -m pytest -qs experiments/p3d/test_electrical.py experiments/p3d/test_planar.py
for case in coaxial annular-current; do node web/qualify-authoring.mjs "$(mktemp -d)/annulus" "$case"; done
```

## Axisymmetric iron-core coil

The supervised three-domain reproduction of core.examples.coil_axi used
a 2 mm mesh. Elmer reported 0.0234250267 J, the revolved current work was
0.0234174650 J and the separate body fields gave 0.0234485562 J, both within
the original 3% tolerance. The historical default mesh was about 0.022996 J.
The reopened archive supplies native scalars and per-body fields.
[Chromium](winding.png) covered an annular winding with external current
density 5 MA/m² and full-turn energy. Only stationary external currents
with default insulation are admitted here. Circuit-driven coils remain
planar. Twelve original magnetic energy tests, six supervised magnetic
tests, five contract/inventory tests and 50 web tests passed.

```sh
python -m pytest -q tests/test_magnetic_energy.py
python -m pytest -qs experiments/p3d/test_magnetic.py experiments/p3d/test_electrical.py
node web/qualify-authoring.mjs "$(mktemp -d)/winding" winding
```

## Planar and axisymmetric heat and radiative balance

An identical 300–400 K section gave a 350 K plane-wall mean and
361.19923 K for the revolved annulus vs 361.19858 K analytical.
All three dimensions reproduced the insulated 2 K/s ramp at ten outputs
after reopen. Chromium switched to 50 ms and probed 300.1 K in both new
sections ([annulus](radial-heat.png)). The existing 3D transient study
rejects an added electrical interface as requiring a stationary study.

[Surface radiation](radiation.png) with constant emissivity exposed an
incorrect one-iteration solve (366.18 K reported converged). The shared
Elmer writer now recognizes the fourth-power term. At 313.28818665 W/m²,
ε = 0.8 and ambient 300 K the 40 mm plate now gives 350.0000 K and
351.25315 K as predicted. Zero emissivity alone leaves the model unanchored.
All three new browser replays, five section tests, the radiative balance,
five contracts/inventory checks, 50 web tests and the production build passed.

```sh
python -m pytest -qs experiments/p3d/test_features.py experiments/p3d/test_transient.py
for case in radial-heat plane-heat radiation; do node web/qualify-authoring.mjs "$(mktemp -d)/thermal" "$case"; done
```

## Prescribed heat advection and ordered native coordinates

[Planar editor](advection.png) and 3D API runs used constant 1 mm/s
velocity, 300 and 400 K ends and Pe 4. Means were 323.13976 K and
323.13514 K vs 323.13426 K analytical. The two prescribed runs passed,
along with eight nodal, computed convection, expansion and OpenFOAM
checks. Prescribed and computed velocities are mutually exclusive.
The preceding radiation and thermal regression passed 11 cases.

A GUI solve initially failed on one native coordinate that crossed a
rounding bin. The largest serialization error was 4.86e-17 m. Both
readers now check the ordered arrays directly within 32 machine epsilons
times the maximum coordinate magnitude, capped at 1e-10 of the mesh extent.
Shifted, reordered, nonfinite and missing points fail. Five contracts
and inventory tests, 50 web tests and the production build passed.

```sh
python -m pytest -qs experiments/p3d/test_transient.py -k prescribed
python -m pytest -q experiments/p3d/test_nodal.py experiments/p3d/test_convection.py experiments/p3d/test_expansion.py experiments/p3d/test_foam.py -k 'not rans'
node web/qualify-authoring.mjs "$(mktemp -d)/channel" advected-heat
```

## Rotating frames and spring foundations

The original quarter-annulus test produced 25.540 MPa inner hoop stress
and 1.8401 µm outer displacement. The supervised plane-stress annulus at
10,000 rpm with orthogonal rollers produced 25.621 and 6.1344 MPa on
the free rims vs 25.718 and 6.1335 MPa analytical, and 1.84006 µm outer
displacement. Both passed the original 3% stress and 1% displacement limits.
[Chromium rotation](rotation.png) covered a rectangular section with
zero Poisson ratio, 0.83911 µm vs 0.83733 µm. [Spring](spring.png) and
the direct study reproduced a 0.5 µm response for k = E/L = 1e12 N/m³
and 1 µm prescribed travel. Stress was −0.5 MPa. The general SI input
bound still excludes higher stiffnesses. Only axis-aligned independent
roller constraints qualify here. Five contracts/inventory tests and 50
web tests passed. The previous ordered-coordinate change also passed
three native and historical busbar checks.

```sh
QT_QPA_PLATFORM=offscreen python -m pytest -qs tests/test_tutorial_postprocessing.py -k rotating_annulus_lame
python -m pytest -qs experiments/p3d/test_planar.py experiments/p3d/test_features.py -k 'spring or rotating'
for case in spring rotation; do node web/qualify-authoring.mjs "$(mktemp -d)/solid" "$case"; done
```

## Scalar PDE sections

The flat wall reached the unit Robin target. On the annulus, ModelPDE
initially returned the Cartesian prediction 0.64076282 despite the
axisymmetric SIF. Explicitly weighting the weak form by radius gave
1.00000000039 with maximum logarithmic profile error 2.80e-7. On a section
including the axis, radial diffusion and axial advection balanced prescribed
sources within 2e-14. Reaction decay matched all five times in three
dimensions at the existing tolerance. Transient convergence is still
reported as unknown. [Annulus](radial-pde.png) and plane replays verified
the unit maximum. Nine PDE tests, five contracts/inventory and 50 web
tests passed. The earlier structural and handoff suite passed all 18.

```sh
python -m pytest -qs experiments/p3d/test_pde.py
for case in radial-pde plane-pde; do node web/qualify-authoring.mjs "$(mktemp -d)/section" "$case"; done
```

### Planar and axisymmetric species

Elmer reproduced the logarithmic profile within 1.24e-6 with SUPG and Galerkin.
Unweighted Galerkin missed by 0.0861. ModelPDE now weights its weak form by
radius. SUPG already does so. Inward flux and mass transfer errors were below
8.57e-7 and 5.06e-7. Six transient and migration regressions passed.
Both browser sections solved and probed [the balanced reaction](radial-species.png).

```sh
python -m pytest -qs experiments/p3d/test_species.py experiments/p3d/test_transport_time.py tests/test_migration.py
for case in radial-species plane-species; do node web/qualify-authoring.mjs "$(mktemp -d)/section" "$case"; done
```

### Electrochemical heating

Ported the electrolyte and single-reaction activation terms from extended
physics.py and sif.py. All seven original tests passed. Supervised planar
slabs match the original analytical controls after reopening. At 2 V the
peak was 306.3633 K and volumetric heating 634238 W/m³ (rounded). At 1.5 V
with one cooled edge the peaks were 321.1895 K without activation heating
and 329.9636 K with it. Maximum normalized temperature error below 4e-13.
[Browser](electrochemical-heating.png) checks current, power density and
temperature. Coupled current control and temperature feedback remain open.

```sh
python -m pytest -qs experiments/p3d/test_ech.py experiments/p3d/test_electrodes.py
node web/qualify-authoring.mjs "$(mktemp -d)/cell" ech
```

### Electrode film resistance

All five extended test_electrode_features controls passed in the reference.
Studio reproduced the three 0.25 V film currents (8333.33333, 459.68424,
2007.44898 A/m²) after reopening. Current tolerance 1e-7, drop and effective
overpotential 1e-6. Nonpositive and dimensionally invalid resistance rejected.
[3D browser](film.png) verified 20.07449 µA and 0.0401490 V. Standalone
potential control only. Thirteen heating and electrode checks passed before
film migration. Five schema and ledger checks and 50 web tests passed.

```sh
python -m pytest -qs experiments/p3d/test_electrodes.py -k film
node web/qualify-authoring.mjs "$(mktemp -d)/cell" film
```

### Competing electrode reactions

Extended test_electrode_features uses a Butler–Volmer electrode and anodic
Tafel side reaction. After reopening, the supervised strip reproduced
2112.64354 A/m² total, 76.8293% current efficiency and 5.96858e-8 m/s metal
recession. [Browser](competing.png) verified the 3D current, efficiency and
recession rate. The reaction inherits the parent selection. Primary and
non-electrode parents are rejected. Only the main reaction removes metal.
This is a rate calculation on fixed geometry.

```sh
python -m pytest -qs experiments/p3d/test_electrodes.py -k competing
node web/qualify-authoring.mjs "$(mktemp -d)/cell" competing
```

### User-defined polarization

Both original extended polarization tests passed. Studio reproduced
1754.385965 A/m² for the five-point table and 6033.969726 A/m² for
the analytical sinh law. The longest table input line fell from 4235
characters (Elmer rejected it) to 225 using bounded MATC helpers.
Tables include zero volts, hold endpoint values outside their interval
and accept up to 32 samples. The general nested clamp syntax remains
unavailable in the bounded engineering expression grammar.

```sh
python -m pytest -qs experiments/p3d/test_electrodes.py -k polarization
node web/qualify-authoring.mjs "$(mktemp -d)/cell" polarization
```

[Browser](polarization.png) checked 60.33970 µA.

### Concentration-dependent kinetics

22 regression cases passed across electrode kinetics, heating, Faraday
coupling and migration before the user-defined law and concentration work.
The extended 0.12 V fixed strip gave 1050.414792 A/m² in Studio. A separate
3D control with cathodic c/c_ref and Faraday transport gave 248.566922 A/m²
and 102.576215 mol/m³, within 1e-8 relative for current and 1e-6 for the
concentration increase. The [browser](concentration.png) also checked the
current, extrema and probe. One species and fixed geometry only.

```sh
python -m pytest -qs experiments/p3d/test_faraday.py
node web/qualify-authoring.mjs "$(mktemp -d)/cell" concentration
```


### Average electrode current density

The original average-current control passed. Studio integrates the electrode
measure on the solved mesh and checks the achieved density again during result
collection. 400 and −250 A/m² matched analytical potentials within 1 µV.
[Browser](average-current.png) verified the 400 A/m² target and 0.1116372 V.
One controlled electrode in a stationary study. Five schema and ledger checks
and 50 web tests passed.

```sh
python -m pytest -qs experiments/p3d/test_electrodes.py -k test_current
node web/qualify-authoring.mjs "$(mktemp -d)/cell" average
```


### Deforming electrolyte domain

Extended flat-anode control passed. Studio retained the original Heun
recession and current tolerances across six frames, read in reverse after
reopen. Final depth 19.374393 µm against 19.374388 µm analytical. The archive
retains moving coordinates, reaction boundaries, solver decks and logs.
The [browser](motion.png) switched between initial and final frames.
Planar primary potential control, one domain, fixed connectivity. Up to 63
intervals, 128 requested substeps and 512 stationary solves including CFL
subdivision. No automatic remesh. Five schema and inventory checks and
50 web tests passed.

```sh
python -m pytest -qs experiments/p3d/test_motion.py
node web/qualify-authoring.mjs "$(mktemp -d)/cell" motion
```


### Moving electrodes under current control

Both extended galvanostatic tests and both new supervised studies passed.
Heun with Butler–Volmer kinetics and 1000 A/m² tracked 15 µm recession
and a final potential near 0.185564 V. [Pulsed primary current](galvanostatic.png)
at 1000 then 200 A/m² yielded 4.412650 µm after 200 s. The browser switched
between saved targets. Potentials are restored per frame. The pulse requires
explicit Euler and a switch on an interior output time. One controlled
electrode, planar fixed connectivity only.

```sh
python -m pytest -qs experiments/p3d/test_motion.py
node web/qualify-authoring.mjs "$(mktemp -d)/cell" galvanostatic
```

### Planar electric fields, Joule heating and open flow

Stationary Elmer, one domain. The 40 × 10 mm planar capacitor with relative
permittivity 4 gives 8.854188e-12 F/m of depth. Axisymmetric and 3D results
retain total F. For 1 V, conductivity 80 S/m and thermal conductivity
1 W/(m K), checked every node against T = 300 + 40 V(1 − V), with potential
in volts. Peak absolute error was below 3e-12 K for planar and 3D slabs
and 0.000261 K for the annulus (10 to 20 mm). The 3D Stokes open boundary
with symmetry sides and 1e-7 m³/s inflow gave 0.001 m/s and pressure within
2e-16 Pa of zero. No turbulent or reverse-flow qualification implied.
Browser captures [capacitor](plane-es.png), [heater](radial-joule.png)
and [outlet](open-flow.png). The preceding electrochemistry regression
passed 32 cases. Inventory and contract tests passed 5, Web tests 50.

```sh
python -m pytest -qs experiments/p3d/test_electrical.py experiments/p3d/test_flow.py::test_open_boundary experiments/p3b2/test_science.py
for case in plane-es radial-joule open-flow; do
  node web/qualify-authoring.mjs "$(mktemp -d)/case" "$case"
done
```

### Prescribed normal mesh velocity

Planar time-dependent species models can add Prescribed Normal Mesh
Velocity to use the legacy quasi-static moving mesh solver. Supports signed
constant speeds, dissolution driven by inward molar flux times molar
volume, and the opposite of the mean dissolution speed on another edge.
The average is tied to one dissolution selection. No general operator editor,
automatic remeshing or wavy-anode qualification yet.

The flat limit of tests/test_deforming.py gave recession 0, 1.42 and 2.84 µm
at 0, 10 and 20 seconds. The 50 µm layer retained its thickness and linear
concentration profile after reopening and reading frames out of order.
[Chromium result](diffusion-layer.png). Electrical and open-flow checkpoint
regression passed 25 cases. Schema, inventory and Web checks passed.

```sh
python -m pytest -qs experiments/p3d/test_motion.py::test_diffusion_layer
node web/qualify-authoring.mjs "$(mktemp -d)/case" diffusion-layer
```

### Persistent model history

Edit > Undo / Redo and Ctrl Z / Ctrl Shift Z traverse model changes through
the typed model-history command. Each step appends a revision. Reopening
preserves the redo chain and a new edit branches without erasing old
revisions. Existing undo clients retain the single compensation operation.
This covers the CAD scientific workbench. Layout and plot histories remain
independent.

The diffusion-layer browser run undid both moving edges and restored both
before meshing and solving at revision 17. The service regression checked
reopening, stale requests, retries, branching and identity. The layer and
species regression passed 11 cases, Web 50, contracts and inventory 5.

```sh
python -m pytest -q experiments/p3d/test_history.py
node web/qualify-authoring.mjs "$(mktemp -d)/case" diffusion-layer
```

### Transport-limited levelling

The extended 963fb45 benchmark and the supervised planar solve both passed
the original 1% slope and 0.2% layer-gap tolerances. The sinusoidal anode
has wavelength 200 µm, amplitude 1 µm, mean gap 50 µm, and 8 Heun output
intervals. The two meshes differ. These are independently measured results.

| Run | Recession (µm) | Gap variation (nm) | Log amplitude slope (1/m) |
| --- | ---: | ---: | ---: |
| Extended, 40 × 24 mapped | 16.0028753 | 2.39250 | −34265.0546 |
| Studio, 3 µm quadratic triangles | 16.0028756 | 2.39604 | −34253.5619 |
| Linear theory | | | −34253.7715 |

Convert to Solid now uses the middle of the CAD tolerance band for the
splitting plane. The lower bound displaced planar mesh nodes by 0.1 µm
and failed the VTU coordinate check. No field tolerance changed. The shorter
[browser run](levelling.png) constructed the spline and polygon, converted
them to a solid, edited motion, solved and selected initial and final fields.
The model/history/handoff suite passed 16 tests.

```sh
(cd /tmp/p3d-ref && python -m pytest -qs tests/test_deforming.py::test_transport_limited_levelling_with_prescribed_mesh_velocity)
python -m pytest -qs experiments/p3d/test_motion.py::test_wavy_species experiments/p3b1/test_palette.py::test_profile_conversion
node web/qualify-authoring.mjs "$(mktemp -d)/case" levelling
```

### Gmsh edge distributions

Mesh > Distribution supports explicit and named planar boundaries or 3D
edges. Each selected edge receives a whole count and geometric ratio.
Reversing direction reversed the measured spacing on a 40 mm edge,
from 2.76040 to 5.52079 mm over ten elements. Checked invalid dimensions,
counts, overlap, deletion, undo and mesh invalidation in both dimensions.
The [planar capacitor](graded-plates.png) with 20 graded elements on each
long edge retained 8.854188e-12 F/m. Gmsh checks actual counts on extraction.
Arithmetic and symmetric Gmsh grading remain open.

```sh
python -m pytest -q experiments/p3d/test_distribution.py experiments/p3b2/test_science.py::test_independent_mesh
node web/qualify-authoring.mjs "$(mktemp -d)/case" graded-plates
```

### Mapped quadrilaterals

Mesh > Mapped and Distribution now reproduce extended's 40 × 24 grid on the
wavy layer. Recession 16.0028753 µm, gap variation 2.39250 nm and log slope
−34265.0546 per metre agree with the original at the reported precision.
[Rendered moving concentration](mapped-layer.png) uses all nine samples
per native element. The quality test checks histogram population and
constant cell values on all eight display triangles, rejects mismatched
opposite counts and switches back to a triangular mesh.

One four-sided domain only. Additional mapped electrical tests passed
for the annular capacitor and conductor and both planar and radial heaters.
The radial temperature error was 1.026e-6 K or less. No mixed-mesh claim.

```sh
python -m pytest -qs experiments/p3d/test_distribution.py 'experiments/p3d/test_motion.py::test_wavy_species[True]'
python -m pytest -qs experiments/p3d/test_electrical.py -k True
node web/qualify-authoring.mjs "$(mktemp -d)/case" mapped-layer
```

Next verify prescribed charge, current density and open electrostatics.
