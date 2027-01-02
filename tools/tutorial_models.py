"""Offline gallery and authored study recipes using the same transactions as Workbench."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tutorial:
    title: str
    physics: str
    study: str
    minutes: int
    objective: str
    expected: str
    steps: str | tuple[str, ...]
    image: str
    difficulty: str = "Introductory"
    category: str = "Verification benchmarks"


TUTORIALS = {
    "duct-pulse": Tutorial(
        "Pressure pulse and reflection in an acoustic duct", "Pressure Acoustics · Wave propagation",
        "Time Dependent · Planar", 14,
        "Compare a pressure pulse leaving an ideal matched duct with the echo from a pressure-release end.",
        "The incident peak passes the midpoint at about 0.53 ms. A pressure-release end returns an "
        "opposite-sign peak at about 1.00 ms. With plane wave radiation, the pulse leaves the duct.",
        ("Inspect the 160 × 20 mm air duct and its hard side walls. The outlet uses Plane Wave Radiation.",
         "Open the pressureBurst table. It rises smoothly to 5 Pa and returns to zero by 0.6 ms.",
         "Mesh and compute. Study saves every 0.08 ms and takes ten internal steps per output. "
         "In Results use the time slider to follow the pulse toward the outlet.",
         "Open Midpoint pressure and export the signed time history. Check the arrival against 80 mm divided by 343.2 m/s "
         "plus the 0.3 ms time of peak excitation.",
         "Remove the Radiation outlet and add Sound Soft Boundary on the same edge. Compute on the existing mesh. "
         "Compare the two saved midpoint histories around 1.00 ms and check the sign of the echo."),
        "duct-pulse", "Introductory", "Engineering tutorials",
    ),
    "vibrating-cover": Tutorial(
        "Pressure-driven vibration of an electronics cover", "Shell · Modes and Frequency Response", "Eigenfrequency · Shell surface", 17,
        "Check whether a one-edge-mounted aluminum cover flexes above or below its first resonance "
        "under a periodic pressure. Compare the motion after increasing the sheet thickness.",
        "The 1 mm cover has a first bending mode near 58 Hz. At 30 Pa the free edge moves in phase "
        "at 25 and 45 Hz and reverses phase at 90 Hz. A 1.2 mm section reduces deflection at 45 Hz.",
        ("Inspect the 120 × 48 mm mid-surface, the 1 mm Elastic Shell Section and the clamp at X = 0.",
         "Build the mapped mesh and compute Eigenfrequency. Plot the first displacement mode and show the reference outline.",
         "Switch Study to Frequency Domain. Assign Normal Pressure of 30 Pa to the cover face and enter 25, 45 and 90 Hz. Compute on the existing mesh.",
         "In Results open Signed free-edge response. Inspect the real Z displacement at the midpoint of the free edge. "
         "The change of sign across the first mode marks a reversal in phase. The model assumes zero damping.",
         "In Parameters set coverThickness to 1.2 mm and compute on the same mesh. Reopen Signed free-edge response "
         "and compare the 45 Hz displacement with the previous saved dataset."),
        "vibrating-cover", "Intermediate", "Engineering tutorials",
    ),
    "offset-sensor-arm": Tutorial(
        "Bending and twist of an offset sensor arm", "Beam · Bending and Torsion", "Stationary · 1D", 14,
        "Estimate tip motion when an instrument rests on a rectangular aluminum arm. The instrument load acts "
        "15 mm off the beam axis, so its equivalent endpoint load includes a twisting couple.",
        "The 8 N load produces a 1.92 N·m bending reaction and a 0.12 N·m torsional reaction at the clamp. "
        "The tip bends about 1.03 mm and twists about 0.90 mrad. Centering the instrument removes the torque.",
        ("Inspect the 240 mm straight beam axis and the 8 × 12 mm section. The displayed geometry is the neutral axis.",
         "Open Point Force and Moment. The downward force is −8 N in Y. The 15 mm offset along +Z produces +0.12 N·m about X.",
         "Build the line mesh and compute. Under Beam endpoints check the clamp reactions and their balance. Export the endpoint CSV.",
         "Plot Beam displacement. In Plot options apply the automatic shape with the reference outline. Plot the X component of Beam rotation for twist.",
         "Set sensorOffset to 0 mm in Parameters and compute on the same mesh. Compare the tip deflection and twist with the original result."),
        "offset-sensor-arm", "Intermediate", "Engineering tutorials",
    ),
    "loaded-sensor-rail": Tutorial(
        "Distributed loads on a sensor rail", "Beam · Section forces", "Stationary · 1D", 16,
        "Check what a pair of opposing loads transmits through a 120 mm aluminum rail. "
        "Only the first and last 40 mm carry applied line loads. The rail has a uniform 10 × 10 mm section.",
        "The clamp reacts with −0.40 N axially, −0.24 N transversely and −0.0624 N·m about Z. "
        "The unloaded span carries a constant 0.72 N in shear. The free end moves about 5.15 µm toward +Y.",
        ("Inspect the three connected segments and the rail clamp. Check that Near-end loading and Far-end loading "
         "are assigned to separate segments.",
         "Build the line mesh and compute. Open Loaded beam segments in Results and export the two submitted load vectors.",
         "Check the signs of the clamp reactions in Beam endpoints. Open Shear along the rail. "
         "Read the shear plateau from 40 to 80 mm.",
         "Set farSideLoad to 0 N/m in Parameters and recompute on the same mesh. Compare the two saved shear profiles. "
         "The plateau falls to zero and the clamp's transverse reaction becomes +0.48 N."),
        "loaded-sensor-rail", "Intermediate", "Engineering tutorials",
    ),
    "seating-shoe": Tutorial(
        "Frictionless seating of a tapered shoe", "Solid Mechanics · Frictionless Contact", "Stationary · Planar", 16,
        "Check the force transmitted through a replaceable tapered shoe in a guided fixture. "
        "The two bodies are independently held at their outside ends. Use the pressure profile to inspect "
        "how the taper and offset drive distribute load across the common edge.",
        "The closed interface carries about 2.39 kN per metre of section depth with a mean pressure of 239 kPa. "
        "Reversing the drive opens an 85 µm gap and removes the contact force.",
        ("Inspect the fixed seat and replaceable shoe. Form Assembly keeps their meshes independent.",
         "Open the derived Seat and shoe pair in Definitions. Pick each side and confirm the common 10 mm edge.",
         "Check the fixed seat, guided shoe and applied clampTravel. Build the mesh and solve for 85 µm closure.",
         "Open Frictionless contact results. Export the normal pressure profile and compare its weighted integral "
         "with the compressive force and restraint reactions. The sharp ends concentrate pressure.",
         "Set clampTravel to −85 µm and solve on the same mesh. Select Normal gap in the profile and check "
         "that the edge is open and carries zero load."),
        "seating-shoe", "Intermediate", "Engineering tutorials",
    ),
    "plastic-tensile-coupon": Tutorial(
        "Plastic extension of a shouldered tensile coupon", "Solid Mechanics · J2 Plasticity",
        "Time Dependent · Axisymmetric", 18,
        "Find the yielded region and the strain retained after unloading a round tensile coupon. "
        "Both ends remain in their grips when the prescribed travel returns to zero.",
        "The peak reaction is about −4.24 kN. Returning the grip to its starting position gives about +4.29 kN "
        "and a maximum equivalent plastic strain of 0.00648. With 18 µm travel the coupon remains elastic.",
        ("Inspect the 40 mm meridian. The reduced section sits between two tapered shoulders and has a 2.5 mm radius.",
         "Open J2 Plasticity to check the 210 MPa yield stress and 1.5 GPa hardening modulus.",
         "Solve the displacement ramp to 1 s. Compare the native support reaction at 0.5 s and at 1 s.",
         "Open the equivalent plastic strain plot at both times. Use the axial profile in the guide to locate the yielded zone.",
         "Change peakTravel from 90 to 18 µm and solve on the same mesh. Check the native element extrema at 1 s."),
        "plastic-tensile-coupon", "Intermediate", "Engineering tutorials",
    ),
    "induction-sleeve": Tutorial(
        "Induction heating of a flanged sleeve", "Magnetic Fields · Heat Transfer", "Frequency Domain · Axisymmetric", 18,
        "Compare the depth of the eddy-current loss with the steady temperature in a sleeve held between "
        "isothermal clamps. The outer potential represents an idealized magnetic drive. Material properties are illustrative.",
        "At 8 kHz the two clamps remove about 39.75 W, and the peak temperature is about 327.70 K. "
        "Halving the imposed potential gives about 9.94 W and a peak of 306.92 K.",
        ("Inspect the 32 mm meridian. The 5 mm bore runs through the flange and the thinner sleeve wall.",
         "Open Magnetic Fields and inspect the azimuthal potential on the outside wall. Heat Transfer holds both ends at 300 K.",
         "Solve at 0.5, 2 and 8 kHz. In Results select 8 kHz and compare generated and outward power in Induction heat balance.",
         "Open the guided loss profile across the wall and the full-revolution power response. Use the archived 0.5 and 8 kHz fields to compare penetration.",
         "Halve wallPotential in Definitions and solve on the same mesh. Compare the generated power and temperature rise at the same frequency."),
        "induction-sleeve", "Intermediate", "Engineering tutorials",
    ),
    "pulsed-annular-heater": Tutorial(
        "Pulse heating in a shouldered annular resistor", "Electric Currents · Heat Transfer", "Time Dependent · Axisymmetric", 18,
        "Compare the electrical power pulse with the delayed temperature response in the narrow section. "
        "The terminal faces represent ideal isothermal clamps. The conductivity is constant.",
        "The original pulse generates about 65.07 W at 0.6 s and adds about 34.98 J over the retained times. "
        "Halving the peak drive gives about 16.27 W and one quarter of the temperature rise above the clamps.",
        ("Inspect the original meridian. The bore radius is 6 mm. The narrow section lies between 9 and 20 mm along Y.",
         "Open Definitions and inspect Annular heater drive. The voltage reaches 1.8 V at 0.2 s, stays there until 0.6 s and returns to zero at 0.8 s.",
         "Solve to 1.6 s. In Results select 0.6 s and check Bulk Joule heat. Open Native Joule heat source to inspect the distribution across the shoulders.",
         "Under Integral and mean, choose Spatial integral over time with full revolution. Save the power history and read the energy over the retained output interval.",
         "Change peakVoltage from 1.8 to 0.9 V and solve on the same mesh. In Results compare the final temperature and the power at 0.6 s."),
        "pulsed-annular-heater", "Intermediate", "Engineering tutorials",
    ),
    "ring-contact-feedback": Tutorial(
        "Self-heating of a concentric electrical joint", "Electric Currents · Heat Transfer", "Stationary · Axisymmetric", 16,
        "Compare the current and the heat generated at a concentric joint under fixed terminal voltage. "
        "The resistance of the illustrative interface rises with the source-side temperature.",
        "At 1.15 V the joint reaches about 310.76 K, carries 4.05 A and dissipates 2.01 W. "
        "Using the 300 K resistance increases current to 4.77 A and reduces joint loss to 1.81 W.",
        ("Inspect the two meridians and Cylindrical contact in Definitions. The joint at radius 30 mm separates "
         "the solid from 20 to 30 mm and the solid from 30 to 45 mm. Both are 10 mm tall.",
         "Open Ring resistance. At 300 K the areal resistance is 0.00015 Ω·m². Both radial terminals are cooled to 300 K.",
         "Build the mesh and compute. In Results open Electrical contact and compare the source temperature, "
         "mean areal resistance and current. All power values cover the full revolution.",
         "Open Contact Joule heat and export the thermal balance. Compare the outward heat with electrical input power, "
         "1.15 V multiplied by the current magnitude, and identify the share generated at the joint.",
         "In Cylindrical contact set Electrical resistance to 0.00015[ohm*m^2]. Recompute on the same mesh. "
         "Compare the two datasets and explain why the larger current can coexist with a smaller joint loss."),
        "pulsed-annular-heater", "Intermediate", "Engineering tutorials",
    ),
    "graded-contact-pad": Tutorial(
        "Contact heating with a graded electrode", "Electric Currents · Heat Transfer", "Time Dependent · Planar", 17,
        "Estimate contact heating in a conductive pad with independent drive programs on its two ends. "
        "Check what happens when the average voltages agree but one electrode varies along its edge.",
        "At 2 s both table values are 1 V and the contact dissipates about 0.08369 W per metre of depth. "
        "Halving the electrode variation reduces this power to about 0.02092 W/m.",
        ("Inspect the two 10 × 20 mm pads and the identity pair. Check the electrical resistance "
         "and the 70% heat share deposited on the source side.",
         "Open Graded electrode and Uniform electrode. The first multiplies Left Bias by a transverse cosine "
         "profile. The second uses Right Bias alone. Both tables are independent.",
         "Build the mesh and compute. In Results choose 2 s and open Contact Joule heat. Export the two "
         "voltage amplitudes and the nonzero contact power. The amplitudes match at this output.",
         "Plot Electric potential at 2 s and compare the two traces along the joint. The variation changes "
         "the current along the joint even when the average potential drop is zero.",
         "Set gradeAmplitude to 0.25 in Parameters. Recompute on the same mesh, then compare the "
         "two archived 2 s readings and review Transient heat balance at 3 s.",
         "Remove Uniform electrode. In Definitions make a current-density table with 0 A/m² at 0, 2 and 4 s "
         "and −1,250 A/m² at 3 s. Assign it as Normal Current Density on the same right edge and solve on the "
         "existing mesh. At 3 s Left Bias is zero and the contact produces 46.875 W/m."),
        "busbar", "Intermediate", "Engineering tutorials",
    ),
    "pulsed-resistive-joint": Tutorial(
        "Pulse heating in a resistive contact", "Electric Currents · Heat Transfer", "Time Dependent · 3D", 16,
        "Separate the heat produced in a replaceable conductive pad from the heat produced at its contact "
        "with the return block. The blocks have separate meshes and illustrative constant material properties.",
        "At 3 V the 96 mm² contact releases about 0.216 W. The two blocks generate about 0.216 W in total. "
        "Halving the peak drive reduces each power to about 0.054 W. After switch-off the joint is still warm "
        "and its discrete storage rate is negative.",
        ("Inspect the two blocks in Geometry. In Definitions open Pad contact and read the electrical "
         "and thermal resistance per unit area.",
         "Open Contact voltage pulse in Definitions. The drive reaches 3 V at 1 s, holds until 2 s and returns to zero at 3 s.",
         "Build the mesh and solve through 4 s. In Results select 2 s and read Contact Joule heat and Bulk Joule heat.",
         "Export Contact Joule heat at 2 s and verify that the source and destination receive the assigned shares. "
         "At 3 s check that electrical power has fallen to zero while the solid is still warmer than its clamps. "
         "Open Transient heat balance. With the electrical sources off, check that the outward power equals "
         "the magnitude of the negative storage rate. Export the heat balance CSV.",
         "Set peakDrive to 1.5 V in Parameters and recompute with the same mesh. Compare contact power and "
         "temperature rise at 2 s."),
        "pulsed-resistive-joint", "Intermediate", "Engineering tutorials",
    ),
    "tank-release": Tutorial(
        "Sudden water release in a test tank", "Laminar Flow · Two Phases", "Time Dependent", 15,
        "Follow the early motion of a released water column in a closed rectangular test tank. "
        "The planar model represents a section of uniform depth. OpenFOAM Foundation 14 follows "
        "water and air under gravity with no-slip walls.",
        "After 150 ms the centre of the liquid is about 98 mm from the left wall and 33 mm above the bottom. "
        "The volume per unit depth stays close to 0.0144 m². A full-width initial fill remains horizontal "
        "and gives a pressure difference of about 490.5 Pa over 50 mm of water.",
        ("Inspect the 320 by 160 mm tank section. In Materials check the water density and viscosity.",
         "Open Study → Solver settings. Check the 120 by 120 mm initial fill, gravity of 9.81 m/s² "
         "and gas properties. The mesh uses 10 mm cells and the time step is 1 ms.",
         "Solve through 150 ms. In Results open Free-surface results. Read the final liquid centroid and "
         "export the phase history. Compare the liquid volume per unit depth with the initial value.",
         "Choose the 90 ms output. In Cell calculations evaluate alpha and rho. Map the original cell "
         "fractions and compare the integrated alpha with the volume history at the same time.",
         "Change the initial liquid width to 320 mm in Solver settings. Solve on the same mesh. "
         "At x = 160 mm, use a pressure profile from y = 25 to 75 mm to check the hydrostatic pressure change."),
        "tank-release", "Intermediate", "Engineering tutorials",
    ),
    "elastomer-bushing": Tutorial(
        "Compression of a waisted elastomer bushing", "Solid Mechanics", "Stationary · Axisymmetric", 16,
        "Estimate axial shortening and radial bulging when a uniform axial load compresses a waisted elastomer "
        "bushing. The bottom face is bonded to its seat. The illustrative elastomer uses a compressible "
        "neo-Hookean law.",
        "An 80 kPa axial traction advances in six stationary increments and gives a seat reaction of about 52.48 N. "
        "At mid-height, the radial probe travels about 114 µm. At 40 kPa the reaction is about 24.98 N "
        "and the same probe travels about 81 µm.",
        ("Inspect the bore, tapered shoulders and narrow waist in the meridional view. The bushing height is 20 mm.",
         "Open Finite Elastic Material and check the compressible neo-Hookean law. Inspect the bonded base "
         "and the axial traction on the upper face.",
         "In Study → Solver settings, open Nonlinear convergence and check the six load increments. "
         "Build the mesh and solve. In Results read the converged load fractions and the axial seat reaction.",
         "Open Radial bulge along the waist. Inspect the signed radial travel along the original meridian. "
         "Display the radial displacement on the 1× deformed shape with the reference outline.",
         "Set compressiveTraction to 40 kPa and solve again on the same mesh. Compare the seat reaction and the "
         "radial profile with the original archived result."),
        "elastomer-bushing", "Intermediate", "Engineering tutorials",
    ),
    "sleeve-pulse": Tutorial(
        "Axial pulse in a compliant sleeve", "Solid Mechanics", "Time Dependent · Axisymmetric", 14,
        "Estimate when a brief axial load reaches a sensor halfway along a compliant protective sleeve. "
        "The meridian represents a hollow circular cylinder fixed at its base. The illustrative linear material "
        "has zero Poisson ratio, so its axial wave speed is the square root of the ratio of modulus to density.",
        "The wave speed is 50 m/s. The midpoint responds about 4 ms after the loaded face. "
        "At 12 ms the face travels about 36 µm and the midpoint about 33 µm. "
        "The first reflection reaches the loaded face at 16 ms, outside this study.",
        ("Inspect the bore, wall and length in the R–Y plane. The base is held fixed. The inner and outer walls are free.",
         "Open sleeveTraction in Definitions. The axial traction reaches 300 Pa at 4 ms, holds to 6 ms and returns to zero at 10 ms.",
         "Build the mesh and solve. Open Axial travel at face and sensor. Compare the arrival at both points and the displacement at 12 ms.",
         "Select Structural velocity · y at 5 ms and plot it. Use 300 Pa divided by density times wave speed "
         "to estimate the approximately 6 mm/s velocity at the loaded face. Inspect the advancing wave in saved frames.",
         "Set peakTraction to 150 Pa and solve on the same mesh. Compare the same two probes. The travel halves and the arrival time is unchanged."),
        "sleeve-pulse", "Intermediate", "Engineering tutorials",
    ),
    "pulse-latch": Tutorial(
        "Pulse-loaded cantilever latch", "Solid Mechanics", "Time Dependent", 18,
        "Estimate the release-tab travel and ring-down of a machined spring latch after a short actuator pulse. "
        "The tapered aluminium latch has two mounting bores and an offset nose. The model treats the mounting "
        "bores as fixed and represents energy loss with illustrative Rayleigh damping.",
        "At the 0.4 ms saved frame, the tab is about 83 µm downward. The ligament moves about 19 µm and the "
        "mounting pad less than 1 µm. The tab reverses direction around the end of the pulse and is still moving after the load vanishes.",
        ("Inspect the bores, the narrow ligament and the offset load face. sheet sets the thickness.",
         "Open actuatorPulse in Definitions. The force rises to 2 N in 0.3 ms, holds to 0.5 ms and vanishes at 0.8 ms. "
         "Check that Actuator pulse uses Z total force and both bores have fixed constraints.",
         "Build the mesh and solve to 3.2 ms. Open Latch travel and choose the largest downward excursion. "
         "Compare the load tab, flexure and mounting pad at that time. Use Show selected frame and inspect the deformed shape.",
         "Open Submitted load schedules and compare the latest nonzero force with Latch travel during ring-down. "
         "The motion continues after the end of the applied load.",
         "Set pulsePeak to 1 N and solve on the same mesh. Compare each probe at the same time. "
         "The linear model gives half the original displacement."),
        "pulse-latch", "Intermediate", "Engineering tutorials",
    ),
    "vented-source-cavity": Tutorial(
        "Vent loading of an acoustic source cavity", "Pressure Acoustics", "Frequency Domain", 16,
        "Estimate how a distributed harmonic volume source drives an asymmetric air cavity with a narrow vent. "
        "The chamber has linear volume damping. A complex load at the vent exit represents the attached device.",
        "At 280 Hz the default chamber absorbs about 115 µW/m and the vent delivers about 19 µW/m. "
        "The chamber probe reads about 1.20 Pa. Doubling chamber damping reduces that pressure to about 0.83 Pa "
        "and the delivered power to about 8.8 µW/m on the same mesh.",
        ("Inspect the tapered chamber and its offset vent. The interface is shared and the solid walls are rigid.",
         "Open Chamber volume injection. Confirm its real peak rate and selection. "
         "Inspect chamberDamping in Definitions and the complex Vent load under Pressure Acoustics.",
         "Build the mesh and solve 160 to 460 Hz. In Results open Cavity pressure response and compare the two probes. "
         "Inspect the pressure field at 280 Hz.",
         "Open Acoustic power balance at 280 Hz. Compare active source work with the sum of chamber absorption and "
         "active power crossing the vent exit. Export source work and inspect the original pressure checksum.",
         "Double chamberDamping from 4 to 8 1/m and solve using the existing mesh. Compare absorbed and delivered power "
         "at the same frequency. Both saved studies retain their separate power budgets."),
        "vented-source-cavity", "Intermediate", "Engineering tutorials",
    ),
    "tracer-conversion": Tutorial(
        "Tracer conversion in a diffusion cell", "Chemical Species Transport", "Stationary", 14,
        "Estimate how much of a dissolved tracer survives in a 20 mm diffusion cell between two maintained reservoirs. "
        "The side walls are impermeable. The dissolved parent c converts to its product c2 with first-order kinetics.",
        "With the rate set to 0.8 s⁻¹, expect a centre concentration of about 0.147 mol/m³ for c "
        "and 1.353 mol/m³ for c2. Both species have the same diffusivity, so their sum falls linearly "
        "between the two fixed reservoir totals. The combined dissolved amount is 3 µmol.",
        ("Inspect the 20 × 10 × 10 mm cell. The end faces represent the fixed reservoirs and the four side walls have zero flux.",
         "Open Conversion to product in Physics. Check that it belongs to c2 and uses the conversionRate parameter. "
         "The same molar rate consumes c and produces c2 throughout the cell.",
         "Build the mesh and solve. In Results open Precursor along the cell and Product along the cell. "
         "Read both concentrations at the centre, 10 mm from the left reservoir.",
         "Open Species conversion. Check the combined dissolved amount and export the rate and both source checksums.",
         "Set conversionRate to 0.4 s⁻¹ and solve using the existing mesh. Compare the same centre probes. "
         "The centre precursor rises to about 0.332 mol/m³ and the combined dissolved amount stays close to 3 µmol."),
        "tracer-conversion", "Intermediate", "Engineering tutorials",
    ),
    "gel-cassette": Tutorial(
        "Two-tracer hydrogel cassette", "Chemical Species Transport", "Time Dependent", 18,
        "Estimate when two soluble tracers reach an observation window in a molded hydrogel cassette. "
        "Two tapered reservoirs feed an offset neck. The planar section assumes uniform depth, "
        "constant diffusivities and a stationary gel. Each tracer is introduced from its own port.",
        "The left tracer is maintained at 1 mol/m³ after 600 s. The right bath holds 0.8 mol/m³ "
        "from 1200 to 3600 s and is washed out by 5400 s. After 3 h, expect about "
        "0.224 mol/m³ of c and 0.0267 mol/m³ of c2 at the observation neck. The local c2 concentration "
        "continues to rise over the saved outputs after its bath has been cleared.",
        ("Inspect the tapered reservoirs, the offset neck and the two narrow dosing ports. "
         "neckHalf sets half the width of the observation passage.",
         "Open leftBath and rightBath in Definitions. Compare the sustained left input with the right "
         "pulse. In Physics check each tracer diffusivity and verify that the opposite port has zero flux.",
         "Build the mesh and solve through 10 800 s. Open Tracer c at the observation neck and "
         "Tracer c2 at the observation neck in Results and compare their time histories.",
         "At 3600 s select Concentration · c2 in Fields & probes and plot the field. Seek to 7200 s. "
         "Compare the field with the archived rightBath table after washout.",
         "Increase neckHalf from 0.45 to 0.65 mm. Build all and review both port assignments before "
         "remeshing. Compare both tracer histories at the same physical neck probe. "
         "The wider neck gives about 0.212 mol/m³ of c and 0.0246 mol/m³ of c2 at 3 h."),
        "gel-cassette", "Intermediate", "Engineering tutorials",
    ),
    "sensor-carrier": Tutorial(
        "Slotted thermal calibration carrier", "Heat Transfer in Solids", "Time Dependent", 18,
        "Measure how quickly a machined aluminium carrier passes a calibration cycle to its sensor seat. "
        "A slotted plate conducts around a cable clearance, while its surfaces lose heat to still air. "
        "The heated jaw is prescribed and the unloaded seat measures the temperature of the carrier.",
        "At 50 s the jaw is at 343.15 K and the seat is near 329.35 K. The seat reaches about 330.75 K at the "
        "55 s saved frame and remains near 297.95 K at 110 s. The heat rate at the jaw reverses during cooldown.",
        ("Inspect the tapered plate, rounded cable opening and raised seat. The plate thickness is "
         "3 mm. The cable opening width is twice slotHalf.",
         "Open jawCycle in Definitions. Inspect the rise to 343.15 K, the hold from 15 to 50 s, and "
         "the return to 293.15 K at 65 s. Open Controlled jaw and check that it uses this table.",
         "Build the mesh and solve. Open Seat and jaw temperatures in Results. Probe A is the seat, B is the jaw "
         "and C is on the side rail. Compare A and B at 50 s. Locate the peak at the seat and choose Show selected frame.",
         "Open Boundary heat monitors and choose Analyze Controlled jaw. Follow the sign change as the carrier "
         "returns heat to the cooling jaw. Compare the sample spacing with the saved temperature frames.",
         "Set peakJaw to 328.15 K and solve on the same mesh. The peak seat temperature rise above "
         "ambient scales with the prescribed temperature rise for these constant material and film properties. "
         "Expect a peak near 319.47 K."),
        "sensor-carrier", "Intermediate", "Engineering tutorials",
    ),
    "lined-silencer": Tutorial(
        "Tapered lined silencer", "Pressure Acoustics", "Axisymmetric frequency domain", 15,
        "Estimate power absorbed by a cylindrical liner inside a reducer–expander silencer. "
        "The model resolves the flared entry, lined chamber and tapered exit in an axisymmetric air domain. "
        "The liner uses an illustrative locally reacting impedance at zero mean flow.",
        "At 560 Hz the liner absorbs about 156 nW and the outlet transmits 5.84 nW. "
        "The drive supplies about 162 nW. The nearly rigid comparison transmits about 46.7 nW "
        "and absorbs 0.270 nW with the same pressure drive.",
        ("Open Air passage in Geometry. X is radius and Y is axial position. Identify the two tapered "
         "transitions and the cylindrical liner between them. Check chamberRadius and linerResistance.",
         "Check the 1 Pa drive, matched outlet load and passive liner. Build the mesh and solve the "
         "five frequencies from 280 to 840 Hz. Choose the 560 Hz result in Fields & probes.",
         "Evaluate Axial pressure. Use Show field, then compare the pressure along the centreline "
         "through both transitions. Pressure amplitude on its own does not measure transmitted power.",
         "Open Liner absorbed power and Outlet transmitted power. Select the same 560 Hz sample. "
         "The powers are in watts for the full revolution. Use Integral and mean on Active acoustic "
         "intensity to select the axial inlet bound and check the signed power balance.",
         "Change linerResistance to 1e6 Pa·s/m and reuse the mesh to solve again. Compare both "
         "archives. The nearly rigid liner absorbs much less power. The prescribed pressure can "
         "draw different input powers in the two cases."),
        "lined-silencer", "Intermediate", "Engineering tutorials",
    ),
    "instrument-fork": Tutorial(
        "Forked instrument mount", "Solid Mechanics", "Frequency Domain", 18,
        "Find the first bending resonance of a machined aluminium instrument mount. Two slotted arms "
        "connect the clamped feet to the instrument pad. A shaker applies a transverse harmonic traction "
        "at the end face. The pad is modelled as part of the aluminium monolith.",
        "At the sampled resonance near 485 Hz, expect about 80 µm peak Z displacement and 739 m/s² "
        "peak Z acceleration at the pad probe. The near-foot rail probe reaches about 7.6 MPa "
        "peak elastic von Mises stress. The Z phase rotates rapidly across resonance.",
        ("Inspect the paired arms, chamfered transitions and instrument pad in Geometry. Edit armSpan "
         "to change the rail length. Check the two clamped feet and the 1.2 kPa transverse end traction.",
         "Build the mesh and solve the committed nine frequencies. Open Pad acceleration. Evaluate the "
         "Z response and select Polar amplitude and phase. Move the cursor between 380, 485 and 620 Hz.",
         "Open Pad displacement on the same archive. Multiply the Z displacement peak by (2πf)² and "
         "check it against Pad acceleration. Compare the phase change across the same frequencies.",
         "Open Rail surface stress at the resonance frame and choose Show field. Use Series range for "
         "a shared scale across frequencies. Compare the near-foot stress with the farther section.",
         "Increase alphaR to 200 s⁻¹ and solve on the same mesh. Compare the two pad responses and "
         "check that the 485 Hz acceleration drops to about 418 m/s²."),
        "instrument-fork", "Intermediate", "Engineering tutorials",
    ),
    "foil-heater": Tutorial(
        "Serpentine foil heater", "Joule heating", "Time Dependent", 20,
        "Trace the first two seconds after switching on a patterned resistive foil. Five parallel runs "
        "form one series path. Tapered pads connect to cooled clamps. Use constant alloy properties and "
        "an insulated foil surface to isolate current crowding and in-plane heat spreading.",
        "At 0.2 s the inside of the first turn is warmer than the middle run. At 2 s the order reverses. "
        "The broad pad remains close to the clamp temperature. Integrated heating is about 0.86 W for 50 µm foil.",
        ("Follow the current from the upper right supply to the lower left return. Each 1.6 mm strip "
         "is tangent to two circular edges. Inspect halfTrack and the two 300 K end constraints.",
         "Generate the mesh and compute ten outputs at 0.2 s intervals. The voltage is held at 1.5 V "
         "throughout. Select Temperature in Results.",
         "Expand Temperature monitor in Results. Find the area mean and peak at 2 s, about 321.2 K "
         "and 325.7 K. The monitor samples every 0.1 s. The spatial fields are saved every other step.",
         "Open Compare warm-up. A samples the middle run, B the inside bend and C the return pad. "
         "Move to 0.2 s and choose Show selected frame. Change Inspect to locate each point.",
         "Inspect B and turn on Difference from A. At 0.2 s the bend is about 0.29 K warmer. "
         "At 2 s it is about 0.34 K cooler. Turn off the difference and inspect C. The pad reaches only 302.71 K.",
         "Open Loss across bend and choose Show field. From inner to outer radius the loss density drops "
         "from about 92 to 29 MW/m³. Heat spreads across the bend even while the electrical load is steady.",
         "Evaluate Foil power. Multiply 17.19 kW/m by the thickness in metres. Compare with the straight "
         "run estimate σ E² divided by ρ Cp, about 12.83 K/s for a field of 7.16 V/m.",
         "Change bias to 0.75 V and solve again. Check that both the power and the temperature rise above "
         "300 K fall by a factor of four. What assumptions make this scaling possible?"),
        "foil-heater", "Intermediate", "Engineering tutorials",
    ),
    "cooled-coupon": Tutorial(
        "Cooled electrochemical coupon", "Current Distribution and Heat Transfer", "Stationary", 18,
        "Estimate electrical losses and the temperature rise of a solid coupon below a wider electrolyte chamber. "
        "The current spreads at the contact edge. The two terminals are temperature controlled. "
        "Conductivities are illustrative constants and the bath is motionless.",
        "At 220 mV expect about 18.46 mA and 4.061 mW of heat. The cooling clamps remove the input power. "
        "At 160 mV expect about 11.94 mA and 1.910 mW. Compare the bulk and activation heat and locate "
        "the warmest region on the centreline and a section.",
        ("Inspect the shared coupon face and the insulating ledge around it.",
         "Check the two terminal voltages and the Butler–Volmer law. Open Electrochemical Heating and inspect the full stack option.",
         "Build the tetrahedral mesh and solve. Open the electrochemical heat budget and the prescribed-temperature reaction.",
         "Open Through coupon and bath. Compare the temperature profile with a vertical slice through the coupon edge.",
         "Reduce the bias to 160 mV and reuse the mesh. Compare the interface and bulk heat and explain why the heating changes."),
        "cooled-coupon", "Intermediate", "Engineering tutorials",
    ),
    "vacuum-capsule": Tutorial(
        "Vacuum capsule and cooled shield", "Heat Transfer in Solids", "Stationary radiation enclosure", 22,
        "Estimate the surface temperature of a powered capsule inside a cooled spherical vessel. "
        "The vacuum gap exchanges heat by diffuse-gray radiation. The two bodies conduct heat internally. "
        "The model excludes supports, wiring and residual gas.",
        "The 10 W nominal input brings the capsule coating to about 318 K. The inside of the vessel stays near "
        "300.04 K. Read the removed power from the external temperature reaction. The mesh approximates the "
        "capsule surface and volume, so compare with the power integrated on the solved mesh.",
        ("Inspect the three concentric surfaces. The gap between capsuleRadius and shieldRadius contains no mesh.",
         "Check the capsule and shield emissivities, 0.7 and 0.8, and the 300 K exterior clamp.",
         "Build the linear tetrahedral mesh and solve. Open a centre cut of Temperature and locate both sides of the gap.",
         "Open Radiation enclosure and Prescribed-temperature heat reaction. Compare the two surface temperatures "
         "with the radiative resistance for concentric spheres and check the outward heat rate.",
         "Reduce the shield emissivity to 0.3 and solve on the same mesh. The capsule warms while the heat "
         "removed at the external clamp stays fixed by the heater input."),
        "vacuum-capsule", "Intermediate", "Engineering tutorials",
    ),
    "ceramic-heater": Tutorial(
        "Layered ceramic heater", "Electric Currents and Heat Transfer", "Stationary", 12,
        "Size a two-layer resistive ceramic stack between isothermal electrodes. "
        "The 10 mm square layers are 10 and 20 mm long with illustrative constant material properties. "
        "Assume perfect electrical and thermal contact and insulated side walls.",
        "At 1 V the terminal current is 1 A. Each layer dissipates 0.5 W, and the two clamps remove 1 W. "
        "The interface reaches 325 K even though the two materials have different potential slopes.",
        ("Inspect both ceramic domains, the heat-sunk electrodes and the Joule heating coupling. "
         "Compare the electrical and thermal conductivities of the two layers.",
         "Build the mesh and solve. Open Current balance. Select Shared boundaries only and compare both signs. "
         "Switch between Domain 1 and Domain 2 to verify that each dissipates 0.5 W.",
         "Open Prescribed-temperature heat reaction. Compare the 1 W removed by the clamps with the total ohmic power.",
         "Select Temperature and use Line profile along the centre from (0, 5, 5) to (30, 5, 5) mm. "
         "Check the 325 K peak at the interface, then select Electric potential and compare its slopes.",
         "Set driveVoltage to 0.5 V and solve on the same mesh. Expect 0.5 A, 0.25 W and a peak near 306.25 K.",
         "To model the transition, keep 0.5 V and switch to Time Dependent. In Time stepping use the original "
         "1 V solution as Initial temperature. Solve on the same mesh and watch the centre cool toward the 0.5 V result."),
        "ceramic-heater", "Intermediate", "Engineering tutorials",
    ),
    "sleeve-cell": Tutorial(
        "Twin-land electrode jacket", "Electrochemical Heating", "Stationary", 20,
        "Does the region with the highest Joule heating also have the hottest anode surface? "
        "A turned electrode has two raised rings called lands, separated by a recessed waist. "
        "Only the stagnant electrolyte is meshed. The sleeve is an ideal cooled reference. "
        "Conductivity and kinetic temperature are fixed. Heat leaves through the sleeve.",
        "At 0.70 V expect 0.637 A. At radius 4 mm the bath reaches 299.83 K opposite each land. "
        "The anode surface at the waist is slightly warmer than at the land centre, 300.07 vs 300.02 K. "
        "The waist has a longer conduction path to the sleeve. Without activation heat the land surface "
        "falls to about 299.19 K, with unchanged current.",
        ("Find the two lands at Y = 4 and 12 mm. Compare the 1.2 mm gap there with 2.6 mm at Y = 8 mm. "
         "X is radius. The empty centre of the mirrored section is outside the electrolyte.",
         "Inspect Twin-land anode and Cooled jacket. Note the Butler–Volmer law, the applied 0.70 V "
         "and the 298.15 K sleeve. Predict which surface will be warmer.",
         "Generate the mesh and solve. Check the full electrode current. Mirror the temperature field. "
         "Evaluate Tutorial plot · Bath along lands at X = 4 mm. Locate the two peaks.",
         "Evaluate Ohmic losses along the same line. Compare 1.08 MW/m³ at Y = 4 mm with 0.19 MW/m³ "
         "at Y = 8 mm. These values exclude surface heat.",
         "Open Across land and Across waist. Compare the first samples at the anode and the last "
         "samples on the cooled sleeve. Why do the two surface temperatures differ so little?",
         "Open Tutorial analysis · Sleeve power. Select Radius max, leave revolution enabled and evaluate. "
         "Compare the net outward rate (446 mW) with 0.70 V times the electrode current. Repeat with Sleeve current.",
         "Save Across land. In Electrochemical Heating choose Electrolyte only and solve on the same mesh. "
         "Compare with the saved profile. Check that sleeve power falls to 326 mW. Explain the unchanged current, "
         "then restore electrode activation."),
        "sleeve-cell", "Intermediate", "Engineering tutorials",
    ),
    "ion-throat": Tutorial(
        "Hourglass migration cell", "Current Distribution and Transport of Diluted Species", "Stationary", 18,
        "Can an anion travel toward a higher concentration? Two buffered reservoirs communicate through "
        "a precision aperture with tapered entries. Follow a dilute tracer in a stationary, isothermal "
        "supporting electrolyte. Conductivity is fixed. Flow, double layers and electrode reactions are excluded.",
        "Diffusion acts toward the dilute reservoir. Electrical drift wins at 50 mV. "
        "At the throat centre the Y flux is +2.64 µmol/(m²·s), about 11 times the value on axis at the entrance. "
        "Below about 17.8 mV the flux reverses. At 10 mV expect −0.70 µmol/(m²·s).",
        ("Inspect the meridian. X is radius, Y runs from the dilute reservoir to the concentrated reservoir. "
         "Locate the two tapers and the 140 µm throat radius in Parameters.",
         "Check the paired potential and concentration edges. They impose 0 and 50 mV, 1 and 2 mol/m³. "
         "Check charge −1 and temperature 298.15 K in Transport Properties.",
         "Mesh and solve. Mirror the section about the axis. Evaluate Tutorial plot · Reservoir transition. "
         "Find the steepest rise and check the concentration at Y = 1.2 mm, about 1.27 mol/m³.",
         "Open Tutorial plot · Axial ion flux. Evaluate and compare the sign at both ends and at the throat. "
         "Use the signed Y component. Magnitude hides direction.",
         "Compare Tutorial plot · Diffusion and Electrical drift on the same axis. At the midpoint add "
         "−1.40 and +4.04 µmol/(m²·s). Confirm the sum against Axial ion flux.",
         "Predict the sign at 10 mV. Change the bias in Parameters and solve again. Compare the signed fluxes, "
         "then restore 50 mV. For zero net flux the bias equals RT ln(2)/F."),
        "ion-throat", "Intermediate", "Engineering tutorials",
    ),
    "oil-heater": Tutorial(
        "Ribbed oil preheater", "Heat Transfer in Fluids", "Axisymmetric forced convection", 35,
        "Size the heat input to a cartridge inside an oil conditioning jacket. Three tapered annular "
        "ribs narrow the flow. Resolve both the warm film on the cartridge and the cooler bypass near "
        "the casing. Only the oil is meshed. Start with constant properties, then compare an illustrative viscosity curve. Viscous heating is excluded.",
        "At 8 Pa expect about 3.91 mL/min and 302.47 K at the return. The film reaches about 303.5 K "
        "before the heated band ends. The 28 mm band supplies 0.264 W. A simple throughflow estimate "
        "gives a rise of 2.45 K. It neglects axial conduction at the inlet and spatial discretization error. "
        "With the illustrative viscosity table, the refined model gives about 4.10 mL/min and 302.35 K. "
        "At 10 s, the startup probes read about 301.19 K beside the heated cartridge and 300.03 K near the return.",
        ("Open Jacket ribs and cartridge shoulders. X is radius. Follow the oil from Y = 0 to 48 mm "
         "through the 1.3 mm clearances. Find Heated band on the cartridge at radius 6 mm.",
         "Check the 300 K supply and 250 W/m² inward heating. Generate the mesh and solve. "
         "Add streamlines on the temperature field. Where does the fluid accelerate?",
         "Open Boundary flow and pressure. Select mL/min and compare the two ports. Read the "
         "temperature rise. The port total already includes a full revolution.",
         "Evaluate Tutorial plot · Cartridge film. Locate the hottest point. Evaluate Return profile "
         "across the outlet and compare its range with the flow-weighted temperature.",
         "At Y = 24 mm open Radial gradient, then Parcel heating. The hot wall has the steepest slope, "
         "but the fluid is stationary there. Halfway across the gap the oil warms at about 0.17 K/s.",
         "Read Advected power (about 0.264 W). Check the heat input as 2π × 0.006 × 0.028 × wallFlux. "
         "Divide by 870 × 1900 × Q using "
         "outlet flow Q in m³/s. Compare with the calculated rise.",
         "Set the maximum and minimum mesh sizes to 0.15 and 0.06 mm. Solve again. Compare the power "
         "estimate and the film peak before changing the clearance.",
         "Open oilViscosity in Global Definitions. In Materials, change Dynamic viscosity to oilViscosity(T). "
         "Solve on the same mesh. Compare the oil return flow at the same pressure and plot Dynamic viscosity. "
         "Read the material table range in Results and check that the warmer film has lower viscosity.",
         "Under Study, switch to Time Dependent. Start with oil at 300 K and keep the refined mesh. "
         "Save six outputs at 10 s intervals using four substeps per output. Solve and open Startup temperatures. "
         "Compare Probe A beside the heated cartridge with Probe B near the return. "
         "Switch back to Stationary to compare with the original solved film."),
        "oil-heater", "Intermediate", "Engineering tutorials",
    ),
    "pressure-adapter": Tutorial(
        "Shouldered hydraulic adapter", "Solid Mechanics", "Axisymmetric elasticity", 20,
        "Find where an open-ended coupling expands under bore pressure. A tapered shoulder, mounting collar, "
        "seal groove and outlet lip interrupt the straight barrel. The model omits seals, threads, fastening "
        "loads and pressure thrust from end caps.",
        "In a long straight barrel a 10 mm bore radius, 16 mm outer radius and 6 MPa pressure give "
        "13.69 MPa hoop tension at the bore and 7.69 MPa at the outside. Expect small differences at "
        "Y = 12 mm. At 6 MPa the bore expands about 0.78 µm there and 0.58 µm at Y = 42 mm under "
        "the collar. Peaks at sharp corners depend on "
        "mesh size. Do not use those peaks as a strength rating.",
        ("Inspect the turned profile. X is radius. Follow the outside from the 6 mm barrel wall to the collar "
         "and the recessed seal seat. The bore is continuous.",
         "Check the steel properties, internal pressure and axial datum. The bottom can slide radially. "
         "Build the quadratic mesh and compute.",
         "In Results choose Stress, then Hoop and Plot field. Use Mirror about axis to inspect both sides. "
         "Hoop tension acts around the bore.",
         "Turn off mirroring. In Plot options choose Shape, Auto and Reference outline. Apply shape. "
         "The scale is exaggerated. Read the radial displacement in metres from Displacement, x.",
         "Evaluate Tutorial plot · Barrel stress. Compare the two ends of the radial profile with the long "
         "cylinder prediction. Evaluate Bore expansion to see how the collar stiffens the coupling.",
         "Evaluate Barrel hoop strain. At Y = 12 mm compare 78 microstrain at the bore and 39 at the outside. "
         "Multiply the bore value by its 10 mm radius to recover the radial expansion.",
         "Change borePressure to 3 MPa, solve and compare the saved profiles. In linear elasticity the "
         "stress and displacement halve. Open Barrel hoop strain, Edit inputs and Compare with the 6 MPa "
         "solution. Evaluate and switch between Show field A and Show field B at the same sample."),
        "pressure-adapter", "Intermediate", "Engineering tutorials",
    ),
    "metering-sleeve": Tutorial(
        "Annular metering sleeve", "Creeping Flow", "Axisymmetric Stokes", 18,
        "Estimate leakage through the clearance between a tapered spool and a sleeve. The two relief grooves "
        "and both shoulders are included. Only the oil passage is modelled. The spool is fixed and concentric.",
        "At 12 Pa expect about 3.03 × 10⁻⁸ m³/s (1.82 mL/min). Peak axial speed across the land is "
        "about 1.6 mm/s. The wall-to-wall gap is 1 mm. A fully developed annulus using the whole 12 Pa "
        "over the 12 mm land alone predicts 2.36 mL/min. Only about 9.3 Pa is spent along the land. "
        "The remaining pressure drop occurs in the shoulders and the wider passages.",
        ("Inspect Oil passage with relief grooves. X is radius and Y is axial position. The region begins "
         "at a positive radius, so there is no boundary on the axis.",
         "Check the supply pressure drive, the zero-pressure return and the 0.06 Pa·s viscosity. "
         "Mesh and solve. In Results open Boundary flow and pressure. Choose mL/min and compare inlet and outlet.",
         "Select Velocity, plot the field and choose Mirror about axis. View both sides of the oil film. "
         "The flow totals already include the full revolution.",
         "Switch Flow unit to mg/s. At 870 kg/m³, 1.82 mL/min is about 26.4 mg/s. Check the outlet sign.",
         "Under Fields & probes choose Tutorial plot · Land clearance. Check the no-slip "
         "ends and the peak at about 0.5 mm across the gap.",
         "Open Dynamic pressure across land. Use the centre velocity to check ρ|u|²/2, about 1.1 mPa. "
         "This is small compared with the static pressure drop.",
         "Evaluate Pressure along sleeve. Read the pressure at 12 and 24 mm along the profile. "
         "Explain why treating the central land as the entire resistance overestimates leakage.",
         "Plot Azimuthal vorticity without mirroring. Choose Streamlines and seed at axial Y = 50%. "
         "The curl changes sign near peak speed. Zoom into the shoulders to see the turning flow.",
         "Refine the maximum and minimum mesh sizes to 0.12 and 0.06 mm. Repeat the flow check. "
         "For a separate sensitivity test halve drive and check the linear response of the Stokes model.",
         "For startup, restore the 12 Pa drive and switch Study to Time Dependent. Keep the zero initial "
         "velocity, set BDF order 2 and save four outputs at 2 ms intervals with four substeps. Solve "
         "on the refined mesh. In Boundary flow and pressure, compare about 1.06 and 1.77 mL/min at 2 "
         "and 8 ms. Open Tutorial plot · Land centre startup to follow axial velocity in the clearance."),
        "metering-sleeve", "Intermediate", "Engineering tutorials",
    ),
    "solar-trough": Tutorial(
        "Faceted light concentrator", "Ray Optics and Surface Photochemistry", "Ray tracing", 25,
        "Concentrate a parallel two-colour beam onto a coated strip. Sixteen mirror facets trace a parabola "
        "with a 22 mm focal length. A 10 × 20 mm receiver shadows the centre. Only the underside is active. "
        "The air volume excludes the solid strip. The model omits mounting hardware and thermal feedback.",
        "The 80 × 20 mm aperture admits 1.60 W. About 1.09 W reaches the active face, or 5.43 times the input "
        "irradiance. The upper face intercepts another 0.20 W directly. The illustrative reaction gives "
        "about 4.74 µmol after 10 s. Its calibration is synthetic.",
        ("Inspect the XY section. Find the slot representing the receiver. Rotate the view to see the 20 mm depth. "
         "In Ray Optics, locate the incident detector on the underside and the 94% reflective facets.",
         "Solve the two lines at 450 and 630 nm. Compare the detector power with the incident 1.60 W. "
         "Divide by 0.0002 m² to find the mean irradiance on the active strip.",
         "In Surface & rays choose Absorbed flux and All bands. Open Power by boundary. "
         "Inspect the face with about 1.09 W. The opposite face receives only 0.20 W.",
         "Return to Spectrum & volume. Open Tutorial analysis · Receiver coating. Check the detector boundary "
         "and the synthetic assumptions. A yield of 0.2 applies to half the absorbed power on each line. "
         "Confirm the spectrum is unweighted and evaluate for 10 s.",
         "Rotate the amount map and inspect the optical standard error. Save the analysis. The fixed-field model "
         "assumes no depletion. The small triangles may need more packets for local estimates.",
         "Change receiverHeight to 25 mm and rebuild. In Physics open each flagged assignment, preview the "
         "boundary IDs and inspect them before applying. The mirror and source stay fixed. The receiver and "
         "detector move up 3 mm. Check that the detector faces the mirror. Solve again. "
         "The active power should fall to about 0.78 W as the beam spreads beyond the strip."),
        "solar-trough", "Intermediate", "Engineering tutorials",
    ),
    "gas-mixer": Tutorial(
        "Y-junction gas mixer", "Laminar Flow and Transport of Diluted Species", "Stationary", 20,
        "Can two streams reach the desired average concentration while remaining poorly mixed? "
        "Two square ducts feed a short mixing chamber and a contraction. A dilute passive tracer enters "
        "through the upper branch. The carrier is incompressible and tracer concentration does not affect flow.",
        "At the outlet expect about 0.050 mol/m³ by flow but 0.016 to 0.084 mol/m³ along the mid-depth traverse. "
        "Its standard deviation falls from about 0.045 to 0.026 mol/m³ between sections. "
        "The two streams still occupy distinct parts of the outlet.",
        ("Inspect the XY work plane. Locate the divider tip and the change in passage width from 10 to 8 mm.",
         "Check both inlets at 0.06 Pa and the outlet at zero gauge pressure. The +Y feed carries "
         "0.1 mol/m³ of tracer. Check that transport uses computed velocity and a diffusivity of 10⁻⁵ m²/s.",
         "Mesh and solve. In Results inspect the concentration cut at mid-depth. Trace the widening "
         "transition downstream from the divider. Small excursions beyond the inlet range near the "
         "junction are numerical. Check them on a finer mesh.",
         "Choose In-plane velocity → Streamlines. Set 12 seeds along the line at U = 10%. "
         "Follow the two streams into the contraction. The concentration transition widens across "
         "the projected flow lines as tracer diffuses. Compare with Arrows.",
         "Evaluate Tutorial plot · After the divider at X = 18 mm. Record the standard deviation. "
         "Compare with Tutorial plot · Outlet traverse at X = 40 mm. Each line spans its local width.",
         "Open Cross-stream diffusion. The negative Y flux points toward the lean stream. "
         "At X = 18 mm expect a line mean near −0.10 mmol/(m²·s). Add the mean from Cross-stream advection "
         "and compare with Net cross-stream flux, about −0.31 mmol/(m²·s).",
         "Open Tutorial analysis · Tracer flow. Select X max and evaluate. Expect about 1.03 × 10⁻⁷ mol/s. "
         "Select X min to include both feeds and check the opposite sign. This measures advection only.",
         "Reduce mesh limits to 1.15 and 0.575 mm. Compare outlet flow and profile spread. "
         "Then increase diffusivity and predict which measure will change more."),
        "gas-mixer", "Intermediate", "Engineering tutorials",
    ),
    "thermal-flexure": Tutorial(
        "Differential thermal flexure", "Heat Transfer and Solid Mechanics", "Stationary", 20,
        "Study the drift of a slotted aluminium positioning finger between a heated rail and a cold rail. "
        "The shoulders and tapered nose connect the rails. Temperature is prescribed on the two outer lands. "
        "Other faces are insulated. The clamp fixes the rear face. Linear elasticity and small strains apply.",
        "At (34, 0, 1) mm expect 313.15 K, about +16.0 µm along X and −65.3 µm along Y. "
        "The hot rail expands more, bending the nose toward negative Y. Local peak stresses at sharp corners "
        "depend on mesh size. Use displacement to check refinement.",
        ("Inspect the cutout and the two lands. Check rail temperature and plate thickness in Parameters.",
         "Check the fixed rear face, the two prescribed temperatures and the strain-free temperature in Thermal Expansion.",
         "Build the mesh and solve. Choose the XY view in Results. Colours show temperature. The shape "
         "magnifies displacement by 60×. Compare the original outline and the tip position.",
         "Evaluate Tutorial plot · Hot rail deflection along the upper rail. Switch the Y coordinates of "
         "both endpoints to −0.003 m and evaluate again for the lower rail.",
         "Evaluate Hot rail strain at X = 14 mm. Expect about 930 microstrain for the largest principal "
         "value. Total strain includes thermal expansion. It cannot by itself establish the stress.",
         "Open Tutorial plot · Rail expansion and evaluate. The path starts on the hot rail, crosses "
         "the bridge and returns along the cold rail. Use Jump to vertex to compare Via 1 and Via 3 at X = 27 mm. "
         "Compare axial displacement, about 23 and 2.6 µm respectively. Why does the tip move toward the cold rail?",
         "Evaluate Tutorial plot · Nose drift at (34, 0, 1) mm. The probe returns physical Y displacement "
         "on the reference mesh. Choose X in the editor to check axial expansion.",
         "Reduce maximum mesh size to 0.95 mm and minimum to 0.475 mm. Compare nose drift. The two "
         "reference meshes differed by about 0.1%. Keep the same temperature difference."),
        "thermal-flexure", "Intermediate", "Engineering tutorials",
    ),
    "cold-plate": Tutorial(
        "Twin-fin liquid cold plate", "Nonisothermal Flow", "Stationary", 25,
        "Trace water through three parallel passages around two heated fins. The inlet and outlet plenums "
        "connect 6 mm ports to a 4 mm deep cavity. The fin walls supply a uniform heat flux. "
        "Only the water volume is modelled. Solid conduction, contact resistance and buoyancy are excluded.",
        "Expect a mixed outlet temperature near 293.79 K and a flow of 4.52 × 10⁻⁸ m³/s. "
        "The water gains about 0.120 W. Use the integrated flow for this check. The inlet speed meets no-slip "
        "walls at the port edges. Small local reversals and undershoots near 0.012 K can occur there.",
        ("Inspect the coolant volume. The two fin openings have a perimeter of 30 mm each. "
         "Verify the heat flux on all twelve side faces. The heated area is 2 × 30 × 4 mm².",
         "In Physics check the inlet at 293.15 K, waterSpeed and Nonisothermal Flow. Build the mesh and solve.",
         "In Results inspect the mid-depth temperature cut. Follow the two warm wakes as the streams merge. "
         "Evaluate Tutorial plot · Outlet temperature profile across the 6 mm return port.",
         "Select Isosurface. Set Level (K) to 293.6 and apply. Rotate the view to see how the warm regions "
         "join behind the fins. Record the area before changing the mesh.",
         "Open Tutorial analysis · Mixed outlet temperature. Choose X max under Select coplanar end faces and evaluate. "
         "Compare the area mean and flow-weighted temperature. Use X min to check the opposite flow rate.",
         "Multiply the outlet flow in m³/s by 998.2 kg/m³, 4182 J/(kg K) and the mixed temperature rise. "
         "Compare with finFlux times the heated area in m². Repeat with 1.2 mm maximum and 0.6 mm minimum "
         "mesh sizes. Expect a rise near 0.63 K and a smaller inlet undershoot.",
         "Recreate the 293.6 K isosurface. Its displayed area changed from 316 to 321 mm² on the two reference "
         "meshes. Consider how both the solution and the linear subdivision affect its shape."),
        "cold-plate", "Intermediate", "Engineering tutorials",
    ),
    "twin-driver": Tutorial(
        "Twin-driver loudspeaker", "Pressure Acoustics and Exterior Radiation", "Frequency domain", 20,
        "Explore beam narrowing in a compact loudspeaker. Two 72 mm pistons accelerate in phase at 1 m/s² "
        "on a rigid chamfered cabinet. The air sphere truncates the model at 240 mm. "
        "The exterior calculation samples a circle at 2 m. Cabinet vibration and diaphragm breakup are excluded.",
        "At +90° the level relative to the forward axis is about −3.1 dB at 400 Hz, −8.9 dB at 700 Hz "
        "and −17.6 dB at 1 kHz. The two sides should match within 0.05 dB. These are finite-distance "
        "pressure ratios for this model, not a sound power rating.",
        ("In Geometry toggle the radiation boundary to see the air sphere and then the cabinet. The hidden sphere remains in the calculation. Use XY to look at the baffle from +Z. "
         "Check the 144 mm pitch and the common acceleration on the two front faces.",
         "Generate the mesh and solve the three frequencies. In Results open Beam map and select Evaluate. "
         "The ZX plane starts at +Z, facing the listener. +90° points along +X.",
         "Set Angle to 90° and move Frequency from 400 to 1000 Hz. Compare with −90°. "
         "Observe how the side level falls as the spacing grows relative to the wavelength.",
         "In Results select 1000 Hz. Open Horizontal pattern and evaluate. Compare the front and rear amplitudes. "
         "For a mesh check change the maximum and minimum sizes to 44 and 22 mm and repeat."),
        "twin-driver", "Advanced", "Engineering tutorials",
    ),
    "offset-bend": Tutorial(
        "Particle impaction in an offset duct", "Laminar Flow and Particle Tracking", "Stationary", 20,
        "Trace a line of particles through a 6 mm square air duct with two opposing turns. "
        "Isolate linear drag in a zero-gravity experiment. Wall contact ends a trajectory. "
        "There is no rebound, feedback to the gas or particle interaction.",
        "Seven of nine inertial particles hit the outer wall. Particles 8 and 9 reach the outlet in about "
        "2.46 and 2.27 s. All nine passive tracers exit. The release line samples the midplane only. "
        "Its outlet fraction is not a separator efficiency.",
        ("Inspect offsetY and the 10 mm/s inlet. In Study locate the nine releases 4 mm downstream. "
         "The initial slip is zero and the response time is 0.35 s.",
         "Mesh and solve. In Results open Tutorial plot · Release velocity and choose Evaluate. "
         "The line extends to both walls. At its centre the air moves at about 17.7 mm/s. "
         "The uniform inlet speed sets the cross-sectional mean of 10 mm/s.",
         "Evaluate Signed vorticity along the same line. The z component changes sign near the centre. "
         "Compare values 1.5 mm on either side. Return to Results and choose Compare passive tracers.",
         "Open Cumulative outlet recovery. Compare the two curves. A ends at 2/9 near 2.46 s and B reaches "
         "9/9 near 2.84 s. Select Show arrival 8 at the last step of A to locate its outlet position.",
         "Select trajectory 5. Show it in graphics and choose XY in the view toolbar. "
         "Follow the Y velocity to wall contact at about 0.88 s. The dashed path continues to the outlet.",
         "Inspect trajectory 9 and export the comparison. Check the terminal status before comparing times.",
         "In Compare particle motion set τ to 0.1 s and choose Trace on saved flow. All nine particles should "
         "now exit. Move the cursor to compare the circle and square at the same time.",
         "In Fields & probes open Release particles on saved flow. Choose a passive line from "
         "(4, −1.5, 3) mm to (4, 1.5, 3) mm. Enter the coordinates in metres. Use three evenly distributed particles, "
         "one pulse, a tracking duration of 4 s and a maximum step of 0.022 s. All three reach the outlet in about 1.9–2.2 s. "
         "Save the analysis to compare this release with the nine-particle study release.",
         "For a mesh check reduce the maximum element size from 1.5 to 1.2 mm, rebuild and solve. "
         "Compare the contact locations and the number of exits."),
        "offset-bend", "Advanced", "Engineering tutorials",
    ),
    "conjugate-plate": Tutorial(
        "Conjugate cooling of a finned plate", "Fluid flow and conjugate heat transfer", "Stationary", 25,
        "Move heat from an aluminium mounting plate into coolant. The passage expands over two tapered "
        "fins, with clearance above them and through-holes for fasteners outside the water envelope.",
        "The velocity field ends at the fluid wall. Temperature is continuous through the wetted interface. "
        "Expect a mixed outlet near 300.9 K, with about 0.65 W carried out by the water and 0.75 W leaving "
        "through the inlet temperature constraint. Local temperature undershoots at the inlet edge are mesh-sensitive.",
        ("Inspect the fin height and coolant depth. Open Nonisothermal Flow and identify the fluid domain. "
         "Heat transfer spans both the alloy and the water.",
         "Inspect the aluminium and water assignments. The underside receives a uniform heat flux. "
         "The inlet water enters at 300 K and the outlet sets zero gauge pressure.",
         "Build the mesh and solve. In Results open Through plate and coolant. Inspect the temperature "
         "below and above the fin top. The temperature is continuous across the material surfaces.",
         "Open Mixed port temperature. Choose the inlet and evaluate. Repeat for the outlet. Record the "
         "signed flow and mixed temperature. Use the fluid heat capacity and density to estimate advected heat.",
         "Compare the advected heat with the 1.39 W input and the prescribed-temperature reaction. "
         "Refine the maximum mesh size from 2 to 1.65 mm and compare the mixed outlet temperature and heat balance.",
         "For a startup comparison, switch the study to Time Dependent. Set the initial temperature to 300 K, "
         "save two outputs at 0.5 s intervals with two substeps, then solve on the same mesh. Compare mean "
         "temperature at 0.5 and 1 s. Open Prescribed-temperature heat reaction and choose Plot heat reaction "
         "history. Evaluate Outward heat rate, then Cumulative outward heat. The refined lesson mesh gives "
         "about 48 mJ through the inlet constraint between the two saved times."),
        "conjugate-plate", "Advanced", "Engineering tutorials",
    ),
    "capillary-jacket": Tutorial(
        "Annular cooling jacket for a capillary", "Fluid flow and conjugate heat transfer", "Stationary", 16,
        "Estimate how a pressure-driven coolant removes heat from a capillary sleeve. "
        "The model uses a no-swirl axisymmetric section and illustrative constant thermal properties.",
        "With a 0.2 Pa driving pressure, the return carries about 0.272 mL/s at 300.42 K. "
        "About 0.482 W leaves by advection and 0.024 W through the prescribed inlet temperature. "
        "The bore receives 0.503 W over the full revolution.",
        ("Inspect the sleeve and coolant annulus in the R–Y plane. Open Nonisothermal Flow and confirm that "
         "only the annulus solves for velocity. The sleeve and coolant share the same interface temperature.",
         "Inspect drivePressure and boreHeatFlux in Definitions. Check the inlet temperature, outlet pressure "
         "and specified heat flux on the inside of the sleeve.",
         "Build the mesh and solve. Open From bore to jacket and read the temperature across the interface at R = 6 mm.",
         "In Boundary flow and pressure, compare the signed port flows and mixed temperatures. Multiply the "
         "outlet volume flow and temperature rise by coolant density and heat capacity. Add the prescribed-temperature "
         "reaction and compare with 2π × bore radius × sleeve length × bore heat flux.",
         "Set drivePressure to 0.4 Pa in Definitions and solve on the same mesh. Compare the outlet "
         "flow and mixed temperature with the first run. The flow doubles and the coolant warms less."),
        "capillary-jacket", "Intermediate", "Engineering tutorials",
    ),
    "pin-insert": Tutorial(
        "Staggered-pin coolant insert", "Single-Phase Flow", "Stationary · OpenFOAM Foundation 14", 18,
        "Estimate the hydraulic loss of a machined cooling insert. Water enters a tapered passage, "
        "splits between five staggered pins and converges into the outlet. Inspect the local wall friction "
        "and the hydraulic balance. The study assumes constant properties and does not include heating.",
        "At a 6 mm/s inlet speed the flow is 12.96 mL/min. Expect about 0.21 Pa pressure drop at a "
        "1.05 mm target cell size. The 1.55 mm mesh gives about 0.19 Pa. The centre pin's mean skin-friction "
        "magnitude rises from about 0.21 to 0.25 on refinement with the same reference speed.",
        ("Inspect the tapered entry, staggered pins and return in the XY plane. The pin radius and "
         "pitch are parameters. Predict where the fluid will accelerate.",
         "In Study select OpenFOAM Foundation 14, confirm a maximum mesh size of 0.00105 m and compute. "
         "Read the inlet and outlet fluxes and their signed balance in Results.",
         "Open Pin passage · speed and pressure. The middle-depth XY section uses original cell values. "
         "Compare the acceleration beside the pins with the slower flow between rows.",
         "Open Centre pin friction. Inspect its original boundary triangles and locate the maximum. "
         "The reference speed is 6 mm/s. This compares shear using the inlet dynamic pressure.",
         "Set Maximum mesh size to 0.00155 m and compute again. Compare the pressure drop and centre pin "
         "mean against the finer archive. The mass balance alone does not demonstrate spatial convergence."),
        "pin-insert", "Intermediate", "Engineering tutorials",
    ),
    "square-duct-rans": Tutorial(
        "Turbulent loss in a square duct", "Single-Phase Flow · RANS k–ε", "Stationary · OpenFOAM Foundation 14", 20,
        "Estimate the developed pressure loss of a smooth 10 mm square cooling duct. Compare the pressure gradient "
        "with original wall tractions over the same downstream reach and check the wall-function resolution.",
        "At 4 m/s the volume flow is 0.4 L/s and the hydraulic Reynolds number is 40,000. "
        "Expect a Darcy friction factor near 0.02 in the developed section. The square-duct DNS gives 0.02228. "
        "Use the RANS result for mean drag. Corner secondary motions require a model that resolves stress anisotropy.",
        ("Inspect the one-metre duct and the 10 mm square section. Compute the hydraulic diameter as four times the "
         "area divided by the wetted perimeter. Check the 4 m/s inlet and zero-gauge pressure outlet.",
         "In Physics check RANS k–ε, 5% inlet intensity and hydraulic length. Foundation uses 7% of the hydraulic "
         "diameter as the turbulence length. In Study check the 160 × 20 × 20 cells and run the solver.",
         "Check the signed port flow balance. Open Developed pressure trace and divide its pressure drop by "
         "the 0.25 m section length. The port pressure drop includes the inlet development region.",
         "Open Developed wall friction. Inspect its range and use the 4 m/s reference speed. Multiply the "
         "weighted skin-friction mean by four to obtain Darcy friction. Set Quantity to Wall y⁺ and evaluate again.",
         "Compare the same coordinate range on the other three walls. Export the report with the native face IDs. "
         "Compare the Darcy value with 0.02228 for the equivalent smooth square-duct DNS."),
        "square-duct-rans", "Intermediate", "Engineering tutorials",
    ),
    "cyclone": Tutorial(
        "Swirl and impaction in a cyclone", "Laminar Flow and Particle Tracking", "Stationary", 25,
        "Follow air through a tangential feed, a tapered chamber and a recessed axial outlet. "
        "The inlet speed target gives a hydraulic Reynolds number of 80. "
        "The sealed lower pot represents a closed collection chamber. "
        "A one-way particle model isolates linear drag and first wall contact.",
        "At 4 mm above the cone, the inner flow rises and part of the outer flow descends. "
        "Circulation on the 6 mm ring is about −0.00184 m²/s, clockwise viewed from +Z. "
        "The nine inertial releases strike a wall. Passive tracers take longer and can still be inside "
        "at the observation limit. The small release line and first-contact model do not predict collection efficiency.",
        ("Inspect the CAD sequence. The bore reserves space for the outlet wall. "
         "The final union adds the inner outlet passage and leaves one connected air domain.",
         "Check the air properties, 0.25 m/s feed and zero outlet gauge pressure. Build the mesh and solve. "
         "The study uses an iterative linear solver for this quadratic mesh.",
         "In Results open Axial velocity across barrel. Near the centre it is about +58 mm/s. "
         "On the positive-X side flow can descend at about −47 mm/s.",
         "Open Circulation at 6 mm. Angle increases from +X towards +Y. "
         "Negative tangential velocity gives negative circulation. Open the 4 mm ring to compare radii.",
         "Open Signed port flow. Select the rectangular inlet and evaluate. Repeat for the round outlet. "
         "The inlet is about −4.8 mL/s and the outlet about +4.8 mL/s. The mesh resolves inlet speeds "
         "from zero at the wall to the prescribed 0.25 m/s. The mean is about 0.20 m/s.",
         "In the trajectory results choose Compare passive tracers and inspect the terminal states. "
         "A trajectory that reaches the time limit contributes no outlet arrival. Compare a wall contact "
         "with an outlet arrival and follow both paths in the graphics.",
         "Repeat with a 2.1 mm maximum size and 0.38 curvature factor. Compare the signed flux and circulation "
         "before interpreting differences in particle paths."),
        "cyclone", "Advanced", "Engineering tutorials",
    ),
    "settling-duct": Tutorial(
        "Gravitational settling in a sampling duct", "Laminar Flow and Particle Tracking", "Stationary · OpenFOAM 14", 15,
        "Compare two drag laws for a spherical 250 µm water droplet on one saved laminar air flow. "
        "Air flows along +X and gravity acts along −Z. The short tracking interval keeps the droplet inside the duct.",
        "After 35 ms the droplet settles about 5.654 mm with Stokes drag and 5.560 mm with Schiller–Naumann drag. "
        "The second calculation reaches a particle Reynolds number near 5.07. The particle diameter is fixed throughout each trace.",
        ("Check the 80 × 10 × 10 mm air duct, the 1 mm/s inlet and the zero-pressure outlet. Compute with OpenFOAM Foundation 14.",
         "In Results open Droplet settling with Stokes drag. The release starts at X = 60 mm, Y = 5 mm and Z = 8 mm with zero slip.",
         "Return to the same Results dataset and open Droplet settling with Schiller–Naumann drag. Compare the last Z coordinate and peak particle Reynolds number.",
         "Save both analyses or export their tables. In Edit release, set the diameter to 25 µm, the duration to 0.2 s and the maximum step to 0.005 s. "
         "Compare the two predictions again. The smaller sphere stays within the low-Reynolds-number range of Stokes drag."),
        "column", "Intermediate", "Engineering tutorials",
    ),
    "gapped-core": Tutorial(
        "Gapped magnetic core", "Magnetic Fields and Electrical Circuit", "Frequency domain", 20,
        "Estimate how a 2 mm gap affects the impedance of a 60-turn winding in a split yoke. A 1 V "
        "harmonic source drives the winding and a 2 Ω ballast resistor. The 2D model represents a 1 m active "
        "length. The core has constant relative permeability 250 and zero conductivity. End turns, external "
        "return flux, hysteresis and saturation are excluded.",
        "At 100 Hz the original loop has 2.246 Ω resistance, 16.97 Ω reactance and about 58.4 mA current "
        "amplitude. A 4 mm gap reduces the reactance to about 11.27 Ω and increases the current to 87.0 mA. "
        "Compare these changes with the sensitivity to mesh size.",
        ("Inspect the two pole faces. The full air gap is twice halfGap. Check the coil selection and series resistor.",
         "Build the mesh and solve seven frequencies. In Results open Circuit response. Compare current and reactance "
         "for the source from 10 to 800 Hz. Calculate the inductance from X divided by 2πf.",
         "Select the winding branch. Its resistance should remain near 0.246 Ω. At 100 Hz choose Show field.",
         "Evaluate Tutorial plot · Winding centre potential. Switch Point response to Phase and evaluate again. "
         "Compare the phase of Az with the current lag. Az is the out-of-plane magnetic vector potential.",
         "At 100 Hz evaluate Pole face field at X = 1 mm, Y = 18 mm. Compare the two element values of Hx "
         "on the air and core sides. The interpolated nodal result smooths this jump. The probe stays at its original coordinates.",
         "Set halfGap to 2 mm. Rebuild the geometry and check domain assignments. Mesh and solve again. "
         "Compare the loop current at 100 Hz with the earlier dataset."),
        "gapped-core", "Advanced", "Engineering tutorials",
    ),
    "drive-shaft": Tutorial(
        "Six-lobe drive shaft", "Coefficient PDE", "Stationary", 20,
        "Estimate the torsion constant of a solid drive shaft using the Prandtl stress function. "
        "The section has six drive teeth with chamfered tips and relieved roots. "
        "Assume uniform twist away from the ends in an isotropic linear elastic material.",
        "The integral is about 6.83 × 10⁻⁵ m². With refL = 10 mm this gives J ≈ 13 655 mm⁴. "
        "A round core of radius 9 mm gives 10 306 mm⁴. The teeth add about 32% to the torsional rigidity "
        "at fixed shear modulus. The model excludes contact loads and local stresses in the drive teeth.",
        ("Inspect the root and tip radii. Follow the rotated teeth into the union. All 54 exterior edges have u = 0.",
         "The stress function divided by shear modulus and twist per length is refL² u. "
         "Set −∇²u = 2/refL² by using c = coef and f = 2 coef/refL². Inspect these expressions in Coefficient Form PDE.",
         "Build the mesh and solve. Choose 11 contour levels in Results. Look for sixfold symmetry and a maximum near 0.456.",
         "Open Tutorial analysis · Section integral. Evaluate over all domains. Multiply the integral by 2 refL² "
         "to obtain J in m⁴. Multiply by 10¹² for mm⁴ and compare with π rootR⁴ / 2 for the round core.",
         "Evaluate Tutorial plot · Sixfold symmetry. On the 8.5 mm circle compare 0°, 30° and 60°. "
         "The first and last point face teeth. The lower value at 30° faces the gap.",
         "Reduce maximum mesh size from 0.4 to 0.25 mm and minimum to 0.125 mm. Rebuild and solve. "
         "Compare both integrals and check that J changes by less than 1%."),
        "drive-shaft", "Advanced", "Engineering tutorials",
    ),
    "vent-panel": Tutorial(
        "Vented enclosure panel", "Plate bending", "Stationary", 15,
        "Estimate the transverse deflection of a 240 × 160 mm aluminium panel under a sustained 3g acceleration. "
        "The 1.5 mm sheet has eight punched slots, a central web and corner reliefs. The perimeter is bonded "
        "to a rigid frame. Air slots remain free. The load is the sheet mass per area times acceleration.",
        "The original sheet carries 119.19 Pa over the remaining metal. The central web deflects about "
        "8.65 µm at midspan. The peak is about 8.70 µm. Refining the mesh from 3 to 2 mm changes the central "
        "value by less than 1%. This linear plate model excludes local fastener loads and dynamic resonance.",
        ("Inspect the slot chamfers and sheet gauge. Check that the outer eight edges are clamped and slot edges are free.",
         "Check the load expression. Build the mesh and solve the stationary study.",
         "In Results open Plot options. Set Shape to Auto, enable Reference outline and apply the shape. "
         "Compare with Physical at 1×. Only the displayed height is magnified.",
         "Evaluate the Central web deflection tutorial plot. Compare 40 and 120 mm along the line to check symmetry.",
         "Open Web moment. Find the sign change between a clamp and the centre. Compare Top stress and Bottom stress. "
         "At 80 mm the top is in tension (about 0.33 MPa) and the bottom in compression.",
         "Read Bending energy (about 4 µJ, excluding transverse shear). Set the maximum mesh size to 2 mm. "
         "Rebuild and solve. Compare energy and the central moment (about −0.12 N·m/m). Avoid slot corner peaks."),
        "vent-panel", "Intermediate", "Engineering tutorials",
    ),
    "flow-cell": Tutorial(
        "UV flow cell", "Flow, particles and ray optics", "OpenFOAM 14 and spectral tracing", 35,
        "Estimate radiant exposure in a water-filled flow cell. A central support splits the flow under a UV "
        "window. Compare residence times and the contribution of each wavelength. The optical coefficients "
        "are illustrative. This exercise makes no prediction of chemical or biological response.",
        "In the reference run 15 of 16 particles reached the outlet. One stagnated. The recovered mean was "
        "27.3 s. The lower detector collected 86 mW. At full power the mean outlet exposure was about "
        "5.01 kJ/m², including 2.94 at 254 nm and 2.08 at 280 nm. A small sample illustrates the workflow. "
        "Check mesh and release convergence before drawing design conclusions. With the same tracks, the lower "
        "window gives 4.97 kJ/m² and the 20 s transition gives 4.99 kJ/m². Particle 11 in the plot (ID 10 in CSV) "
        "changes from 7.22 to 6.57 kJ/m² between the two stationary cases.",
        ("Inspect the paired passages and 6 mm depth. In Study check the 16 flux-weighted inlet releases.",
         "Solve with OpenFOAM Foundation 14. In Results inspect the particle paths and outlet recovery.",
         "In Fields & probes open Tutorial plot · Twin passages. The slice at Z = 3 mm cuts through "
         "both water passages. The blank centre is the solid support. Locate maximum moves the plane to "
         "the fastest cell. Return to 50% of span before comparing the passages.",
         "Choose curl_z and Blue–red · zero. Compare the signs on opposite sides of each passage. "
         "Use Cell edges to check the resolution near the support. Save analysis to revisit the map.",
         "In Results expand Particle radiant exposure. Select the flow and Apply tutorial illumination. Undo restores the flow setup.",
         "Check the normal source on the roof and the detector on the floor. Solve the editable two-line optical study.",
         "Return to Particle radiant exposure. Select the flow and optical results and Calculate exposure.",
         "With All bands, open Outlet distributions and choose Cumulative exposure. Enter 5000 J/m². "
         "In the reference run 9 of 15 arrivals lie below this example threshold (60% by weight). "
         "Switch to 254 nm and check the same threshold. The stopped particle is outside both denominators.",
         "Compare outlet distributions. Select 254 nm and open a particle history. Compare the two curves, then inspect Interval fluence rate. Check the stopped particle separately.",
         "Keep both archives. Set Source power to Time schedule and use 50% at every time. Recalculate exposure "
         "and check that both bands halve while travel times stay fixed.",
         "Use Undo to restore the flow setup. In Particle radiant exposure select the saved trajectories, choose Lower window "
         "and apply tutorial illumination. Solve the second ray study on the same geometry and optical mesh.",
         "Select Upper UV window at 0 s, switch Source power to Interpolate archived optical states, and choose Lower UV window at 20 s. "
         "Calculate exposure and compare both stationary runs with the transition at identical particle IDs. "
         "The residence-time distribution remains the same. The two windows illuminate opposite sides of each path."),
        "flow-cell", "Advanced", "Engineering tutorials",
    ),
    "labyrinth": Tutorial(
        "Labyrinth diffusion seal", "Chemical Species Transport", "Stationary", 15,
        "Estimate tracer leakage through a vent with four alternating baffles and tapered ports. "
        "The gas is stagnant. Reservoirs maintain 1 and 0 mol/m³. Impermeable walls isolate the path. "
        "This planar model ignores end effects and pressure-driven flow.",
        "A half turn interchanges the reservoirs. Opposite concentrations along the central passage "
        "sum to 1 mol/m³ and the midpoint is at 0.5 mol/m³. At 4 and 20 mm along the profile expect 0.551 and "
        "0.449 mol/m³. Outward transfer per metre of depth rises from about 0.550 to 0.701 µmol/(m·s) "
        "when the clearance increases from 4 to 6 mm.",
        ("Inspect clearance and the four chamfered baffle tips. Check the concentration at each port.",
         "Mesh and solve. In Results choose Contours → 19 levels. Trace the path from the rich reservoir.",
         "For Concentration, choose Locate extrema · check port rates. Check the outlet rate and net outward transfer.",
         "Evaluate Tutorial plot · Central passage. Compare concentrations at 4 and 20 mm along the line.",
         "Increase clearance from 4 to 6 mm. Build all (F8).",
         "Reassign Concentration 1 to the left port (1 mol/m³) and Concentration 2 to the right (0 mol/m³). "
         "Remesh and solve. "
         "Compare the two profiles. Which feature at the midpoint survives the change?"),
        "labyrinth", "Intermediate", "Engineering tutorials",
    ),
    "pot-magnet": Tutorial(
        "Cup electromagnet and armature", "Magnetic Fields", "Stationary", 20,
        "Trace the magnetic circuit from a stepped central pole across the air gap to the armature "
        "and back through the outer rim. The section revolves about the vertical axis. "
        "A distributed winding drives a fixed armature with linear magnetic materials.",
        "At mid-gap, expect about 98 mT at radius 4 mm, 4 mT at 17 mm and 26 mT at 23 mm. "
        "At 1.2 A/mm² the 166 mm² winding carries 199.2 ampere-turns. The stored energy is about 5 mJ. "
        "Halving the current density halves the field and gives about 1.25 mJ.",
        ("Locate gap, windingJ, the chamfered winding and both pole faces in the meridional section.",
         "Mesh and solve. In Results select Mirror about axis. Trace the flux through both pole faces. Use positive radii for probes.",
         "Evaluate Tutorial plot · Air gap flux density. Compare the centre pole, winding and outer rim.",
         "Open Tutorial analysis · Armature magnetic force. Select the stepped armature, Domain 3 on the lesson mesh. "
         "The air-side stress integral gives about −1.26 N along Y, towards the cup.",
         "Change windingJ to 0.6[A/mm^2] and Build all (F8). Check the winding selection, mesh, solve and compare energy and force. "
         "Both are about one quarter of the original values for these linear materials and the same gap."),
        "pot-magnet", "Intermediate", "Engineering tutorials",
    ),
    "heat-sink": Tutorial(
        "Power module heat sink", "Heat Transfer", "Stationary", 15,
        "Size the fins of an extruded aluminium heat sink for a power module. The 2D section assumes "
        "uniform heating along the extrusion and a prescribed air-side film coefficient.",
        "The base admits 480 W per metre of extrusion. With 0.300 m of cooled perimeter and "
        "40 W/(m²·K), the perimeter-mean surface temperature should be 333.15 K. "
        "The default mesh gives about 331.6 K at the coolest tip and 334.9 K near the base.",
        ("Inspect finHeight in Parameters, the base heat flux and the air-side convection.",
         "Build the mesh and solve. Display Temperature and inspect the hottest part of the base.",
         "In Results, open Tutorial plot · Fin temperature. Evaluate the line along the first fin.",
         "Increase finHeight to 32 mm, rebuild and check boundary selections. Compare base temperatures."),
        "heat-sink", "Intermediate", "Engineering tutorials",
    ),
    "laminated-spreader": Tutorial(
        "Laminated heat spreader", "Heat Transfer", "Stationary → Time Dependent", 23,
        "Spread heat from a power module to two cooling tabs separated by a connector relief. "
        "The planar model uses illustrative effective laminate conductivities aligned with the component axes. "
        "The broad faces are insulated.",
        "The heater supplies 24 W per metre. The two tabs have a combined length of 12 mm and an "
        "80 W/(m²·K) film coefficient. Their length-weighted mean is 318.15 K. "
        "The peak rises from about 320.9 K to 330.6 K when the low-conductivity axis points toward the tabs. "
        "After switching off the heater, the rotated spreader's mean drops from 324.85 K to 324.15 K in 40 s.",
        ("Inspect connectorClearance, the two cooling tabs and the material’s X and Y conductivities.",
         "Build the mesh and solve. View Temperature and open Tutorial plot · Heater to upper tab. "
         "Check that the line stays above the connector relief.",
         "In Materials open Material axes and set the rotation about component Z to 90°. Keep the two "
         "conductivities, the film coefficient and the heater flux fixed. "
         "Apply the material and solve on the same mesh.",
         "Compare the two solutions along Heater to upper tab. Then choose the original Temperature dataset "
         "in Fields & probes, open Field difference and choose the rotated solution as B. The map peaks "
         "near the heater at about 9.8 K and shows a slight decrease near part of the cooling tabs.",
         "Set the Power module contact heat flux to 0 W/m² and switch to Time Dependent. "
         "In Time stepping choose the rotated stationary result as Initial temperature. Keep Cooling tabs, "
         "reuse the mesh and solve five outputs at 8 s intervals. Compare the first and last temperature fields "
         "and follow the falling mean in Temperature monitor."),
        "laminated-spreader", "Intermediate", "Engineering tutorials",
    ),
    "clamped-thermal-joint": Tutorial(
        "Clamped cold rail joint", "Heat Transfer", "Stationary", 17,
        "Compare heat flow across the joint between a drilled aluminium module spreader and a copper adapter. "
        "The adapter forks around a connector relief and contacts an isothermal cold rail at two pads. "
        "The planar section assumes uniform extrusion depth.",
        "At the initial resistance the joint carries about 803 W per metre of extrusion with a 20.08 K mean "
        "temperature jump. Halving the resistance gives about 1,073 W/m and a 13.41 K jump.",
        ("Inspect the drilled spreader and the forked copper adapter. Form Assembly keeps their meshes separate. "
         "Under Definitions open Identity Boundary Pair 1 to inspect the two sides and the joint resistance.",
         "Build the mesh and solve. Display Temperature and open Thermal contact in the result properties. "
         "Check both mean interface temperatures and the heat rate.",
         "Open Tutorial plot · Spreader temperature. Evaluate the centreline from the heater to just before the joint.",
         "Halve jointResistance in Parameters, or enter 0.0001[m^2*K/W] in the contact editor. Solve on the same mesh "
         "and compare the heat rate and jump against the first archived result."),
        "clamped-thermal-joint", "Intermediate", "Engineering tutorials",
    ),
    "bracket": Tutorial(
        "Lightened support bracket", "Solid Mechanics", "Stationary", 18,
        "Estimate deflection of a tapered steel side plate with two clamped mounting holes and a relief bore. "
        "Plane stress models a thin plate under an in-plane load.",
        "The loaded end deflects downwards by about 2.10 µm on the default mesh. The applied traction gives 10 kN per metre of thickness, "
        "or 50 N for a 5 mm plate. Local stresses depend on the idealized constraints at the holes.",
        ("Inspect reliefRadius, the two fixed bores and the downward traction on the right edge.",
         "Mesh and solve. Display displacement, then use the deformed shape and inspect the vertical component.",
         "Evaluate Tutorial plot · Loaded edge displacement. Refine the mesh and compare the tip deflection.",
         "Evaluate Loaded edge strain. The maximum in-plane principal strain at the edge midpoint is about "
         "3.35 microstrain. Compare this with the field around the relief bore. Exclude sharp constraint corners.",
         "Open Edge force and moment. Select X max and evaluate. Expect about −9980 N/m along Y and "
         "−1199 N·m/m about Z. Multiply by 0.005 m for a 5 mm plate. Compare with −50 N and −6 N·m. "
         "Shift the moment origin to (120, 40) mm. Why is the remaining moment small?",
         "Change reliefRadius and rebuild. Check both fixed bores before comparing solutions."),
        "bracket", "Intermediate", "Engineering tutorials",
    ),
    "silencer": Tutorial(
        "Expansion chamber silencer", "Pressure Acoustics", "Frequency domain", 15,
        "Explore a planar duct with a threefold sudden expansion and a matched outlet. "
        "Rigid walls and quiescent air isolate the effect of reflections.",
        "Outlet pressure magnitude is about 0.45 Pa at 286 Hz and 1 Pa at 572 Hz. A quarter wavelength in the 0.30 m chamber "
        "corresponds to about 286 Hz. The prescribed inlet pressure includes reflected waves, "
        "so the outlet pressure alone does not measure transmission loss.",
        ("Inspect chamberHalfHeight, the 1 Pa inlet and the plane-wave radiation boundary.",
         "Mesh and solve the frequency study. Display acoustic pressure magnitude.",
         "Evaluate Tutorial plot · Outlet pressure response. Select 286 Hz and show the saved frame.",
         "Evaluate Outlet active intensity. Compare the x component at 286 Hz (0.243 mW/m²) and 572 Hz (1.21 mW/m²).",
         "Show 572 Hz. Choose Integral and mean for active intensity x. Select Boundaries and click the outlet edge. "
         "Expect 48.4 µW/m of depth. Compare with the inlet using the same x direction.",
         "In Study choose Run all cases. The 40 mm chamber case requires a selection review. Open Repair selections, "
         "then assign Air to the duct, Pressure to the left edge and Plane Wave Radiation to the right edge. "
         "Save case assignments and run that case again.",
         "In Results compare the nodal pressure-amplitude minima at 286 Hz. They show the standing-wave lows "
         "across the whole duct. Open Compare at a point, choose Acoustic pressure amplitude and enter "
         "X = 580 mm, Y = 0 to compare the outlet amplitudes across the cases."),
        "silencer", "Intermediate", "Engineering tutorials",
    ),
    "copper-link": Tutorial(
        "Bolted copper link", "Electric Currents and Heat Transfer", "Stationary", 18,
        "Investigate current crowding and Joule heating in a reduced copper section between two drilled pads. "
        "The 2D model assumes constant properties, uniform thickness and cooled end contacts. "
        "The bores and other edges are electrically and thermally insulated.",
        "For 20 mV across the link and both contacts at 300 K, the hottest section approaches 307.25 K. "
        "At potential V the exact temperature rise is σ V (0.020 V − V) / (2 k), with V in volts. "
        "Narrowing the link changes the current and the temperature profile. The fixed voltage sets the peak rise.",
        ("Inspect neckHalfWidth, the contact voltage and both temperature constraints.",
         "Mesh and solve. Display electric potential, then temperature. Locate the 10 mV contour.",
         "Evaluate Tutorial plot · Link temperature. Check the midpoint against the analytical peak.",
         "Open Signed current density. The centre carries about −13 MA/m² along X. Check the direction "
         "against increasing potential. Evaluate Resistive losses, about 3.13 kW per metre of thickness. "
         "For a 2 mm link multiply the integral by 0.002 m.",
         "In Study, expand Parametric sweep and run all four cases. Open a sweep dataset in Results.",
         "Compare sweep cases. Choose Temperature · Nodal maximum. Doubling contactBias from 10 to 20 mV "
         "quadruples the peak rise above 300 K. Compare 301.81 K and 307.25 K.",
         "Open linkSigma under Definitions. Inspect the deliberately linear teaching model. Its slope is "
         "−0.4% of the 300 K conductivity per kelvin. This approximation is limited to 290–350 K.",
         "In Materials choose Use linkSigma(T) and Apply input. Solve the single 20 mV case again. "
         "Compare with the saved constant-property result. Expect about 307.15 K. Why does the power "
         "decrease with hotter copper at fixed voltage?",
         "Reduce neckHalfWidth from 6 mm to 4 mm. Rebuild, check selections and compare the profiles."),
        "copper-link", "Intermediate", "Engineering tutorials",
    ),
    "bushing": Tutorial(
        "Shielded high-voltage bushing", "Electrostatics", "Stationary", 15,
        "Study a solid dielectric sleeve around a 10 kV conductor. The grounded shield flares out at both "
        "ends. The axisymmetric section assumes a homogeneous insulator and zero normal flux on the end planes. "
        "This simplified model excludes external air, leakage and breakdown.",
        "At midspan, the 10 mm conductor and 40 mm shield approximate a long coaxial capacitor. "
        "The potential at radius 20 mm should be close to 5 kV. At the same radius 85 mm along the axis, the default model gives about 5.53 kV.",
        ("Inspect shieldRadius and the 10 kV inner boundary. The horizontal axis measures radius.",
         "Mesh and solve. In Results select Mirror about axis. Inspect the potential contours near both flares.",
         "Evaluate Tutorial plot · Radial potential. At distance 10 mm from the conductor compare with 5000 V.",
         "Set Y to 0.085 m at both endpoints to move the line along the axis. Compare against the midspan curve.",
         "Evaluate Radial field. In the middle section compare Eᵣ with 10 kV divided by r ln(4). "
         "Use radius, not distance from the conductor. Expect about 720 kV/m near the inner wall.",
         "Turn off mirroring. Plot Electric field, choose Vectors and inspect the arrows near the flares. "
         "Open Stored energy to integrate over the full revolution, about 1.40 mJ."),
        "bushing", "Intermediate", "Engineering tutorials",
    ),
    "comb-cell": Tutorial(
        "Interdigitated electrode cell", "Current Distribution", "Stationary", 15,
        "Inspect ionic conduction between two opposing comb electrodes. Six tapered tips interleave in a "
        "14 × 6 mm planar electrolyte cross-section. The metal surfaces are equipotential at 0.10 V and 0 V. "
        "Each uses symmetric Butler–Volmer kinetics at 298.15 K. Conductivity is constant. "
        "This secondary current distribution model omits species depletion and end effects.",
        "The electrolyte potential at the centre should be 50 mV by rotational symmetry. "
        "Opposite points on a circle centred there should sum to 100 mV. The electrodes carry about "
        "±1.514 A per metre of depth. The model does not specify a physical cell depth.",
        ("Inspect the two electrode surfaces and the insulated ends of the electrolyte. The finger cutouts represent metal.",
         "Mesh and solve. Check equal and opposite currents. Inspect the potential between the fingers.",
         "Open Tutorial plot · Central gap potential and evaluate the 0.4 mm circle in the central gap.",
         "Compare 0° and 180° (about 28.8 and 71.2 mV). Switch to Value vs angle to check the other pairs."),
        "comb-cell", "Intermediate", "Engineering tutorials",
    ),
    "led-condenser": Tutorial(
        "Cylindrical LED condenser", "Ray Optics", "Ray tracing", 20,
        "Focus a two-colour line source through a plano-convex N-BK7 cylindrical lens in a baffled housing. "
        "The 1 W collimated source represents a pre-collimated LED at 450 and 630 nm. The circular lens surface "
        "focuses across the slit while retaining the line length.",
        "The slit receives about 0.823 W on the lesson mesh and 0.843 W on the finer mesh. "
        "The 450 and 630 nm lines contribute about 0.489 and 0.334 W on the lesson mesh. "
        "Index matching reduces collected power to about 0.25 W. Bulk attenuation is set to zero.",
        ("Inspect the Background Optical Medium and the N-BK7 assignment to the lens. Review the lens radius and receiver position in Parameters.",
         "Run Ray Tracing. In Results, inspect Receiver slit in Detector spectrum. Open Domain optical properties and compare the glass index at 450 and 630 nm.",
         "Select Lens entrance · net +X. It measures net crossing power on the flat entrance face, including returning rays. "
         "Use Show detector map to inspect the spatial flux at the entrance. Compare the integrated power with the receiver slit.",
         "Open Optical volume and use an XY section halfway through the housing depth. Compare the two bands through the convex face and at the slit.",
         "Open Surface & rays and select Ray 1. Use Next interaction to move through the two refractions. "
         "Switch Distance axis to Optical path. The glass contributes its refractive index times the distance through it. "
         "On the lesson mesh the recorded optical path at the first ray's exit is about 46.66 mm.",
         "Open Ranked optical paths. The first two sequences leave through the receiver and carry "
         "about 0.412 and 0.411 W. Select 630 nm to compare the two transmitted branches in that band.",
         "As a reference, choose Vacuum in the lens material library and rerun with the same source and aperture. "
         "Compare the detected fractions and return to the original archived result."),
        "led-condenser", "Intermediate", "Engineering tutorials",
    ),
    "turbidity-monitor": Tutorial(
        "Dual-channel optical turbidity monitor", "Ray Optics", "Ray tracing", 18,
        "Compare transmission and side-scatter signals from a process liquid. The model uses tapered launch and receiver ports, "
        "a chamfered sample chamber and black baffles. An index-matched, three-line beam isolates volume scattering and absorption. "
        "The optical coefficients are synthetic and the detector channels are ideal collecting apertures.",
        "At 450, 550 and 650 nm, the inline detector receives about 103, 142 and 194 mW. "
        "The side detector collects about 21, 18 and 12 mW. Shorter wavelengths scatter more strongly. "
        "The inline aperture receives the unscattered beam plus some forward-scattered light.",
        ("Inspect the tapered ports and the 32 mm open path through the sample. Open Sample liquid and check the "
         "scattering spectrum and the constant absorption of 2 m⁻¹.",
         "Run Ray Tracing. Compare Inline detector and Side-scatter detector under Detector spectrum. "
         "The source launches one third of a watt at each wavelength.",
         "Open Domain optical properties on the sample. At 550 nm, scattering contributes 25 m⁻¹ of 27 m⁻¹ total extinction. "
         "Read single-scattering albedo from the same row.",
         "Estimate unscattered transmission using exp(−μₜ L), with L = 0.032 m. At 550 nm the direct fraction is about "
         "0.4215. Compare it with the detected fraction. Use an XY fluence slice halfway through the chamber to inspect the beam.",
         "Set the sample scattering coefficient to Constant μₛ with a value of zero and trace again. "
         "The side detector goes dark and sample absorption still reduces transmission. Return to the original archived report "
         "to compare the two configurations."),
        "turbidity-monitor", "Intermediate", "Engineering tutorials",
    ),
    "light-guide": Tutorial(
        "Offset LED light guide", "Ray Optics", "Ray tracing", 20,
        "Route a two-colour LED around an obstruction with an air-filled reflective duct. "
        "A 6 × 8 mm aperture emits 1 W into a 45° Lambertian cone. The folded section uses a 20 mm offset parameter "
        "and expands to a 12 × 8 mm output. Each wall reflection loses 6% of the incident power.",
        "About 0.622 W reaches the output, split into 0.373 W at 450 nm and 0.249 W at 630 nm. "
        "Both bands transmit about 62% because the walls are spectrally neutral. The balance is absorbed at surfaces. "
        "The source is an idealized LED, without a lens or package.",
        ("Inspect the emitting aperture, the two bends and the detector at the wide end.",
         "Run Ray Tracing. Open the optical report and inspect the fluence rate through both bends.",
         "Compare the detected fractions at 450 and 630 nm. The input powers are 0.60 W and 0.40 W.",
         "In Surface & rays, choose Escaping flux and All bands. Compare the integral with the detector. "
         "Choose Ray 1 and XY. From the start, click Next turn. Check that the packet retains 94% of its power.",
         "Predict the effect of reducing wallReflectance to 0.85. Apply in Parameters, use Build all (F8) "
         "and trace again. Compare the new detector reading with the original 0.622 W. "
         "Repeated reflections reduce the output to about 0.311 W.",
         "Can the same duct deliver 0.50 W? In Study → Configure solver, enable Optimize detector power. "
         "Select Reach target, enter 0.50 W and vary wallReflectance between 0.80 and 0.98. "
         "Apply ray settings and solve.",
         "In Results inspect the trial history and final trace. Expect a reflectance near 0.912. "
         "The search keeps your starting value in Parameters. Turn optimization off, apply the best value "
         "in Parameters and check the detector again with a different random seed."),
        "light-guide", "Intermediate", "Engineering tutorials",
    ),
    "splitter": Tutorial(
        "Twin outlet flow distributor", "Single-Phase Flow", "Stationary", 20,
        "Balance two branches of a planar flow distributor. A 12 mm feed divides into two 6 mm channels "
        "around a tapered splitter. The liquid is Newtonian with viscosity 0.04 Pa·s and density 1000 kg/m³. "
        "The 2D model neglects sidewall drag across the depth.",
        "A 30 Pa pressure difference drives equal flow through both branches by symmetry. "
        "At 150 mm each branch carries about 9.65 × 10⁻⁵ m²/s per unit depth. The centre speed approaches 1.5 times the section mean.",
        ("Inspect branchOffset, the pressure inlet and the two equal outlet pressures.",
         "Mesh and solve. On the pressure plot select Velocity → Streamlines. Start at X = 10% and compare both branches.",
         "Move the seed line to X = 83%, then switch to Arrows. Line count does not measure flow. Plot axial velocity.",
         "Evaluate Tutorial plot · Upper outlet velocity. The profile integral is flow per unit depth.",
         "Open Tutorial plot · Lower outlet velocity. Evaluate and compare both integrals at the same X station."),
        "splitter", "Intermediate", "Engineering tutorials",
    ),
    "busbar": Tutorial(
        "Busbar heating", "Electric Currents and Heat Transfer", "Stationary", 15,
        "Inspect an electrical conductor with convective cooling and Joule heating.",
        "Compare the leg voltages and the copper temperature rise in the benchmark results.",
        "Review Materials and Physics. Run Solve. Open Temperature in Results. "
        "Use Editable copy in Projects to change the benchmark geometry.",
        "busbar",
    ),
    "wall": Tutorial(
        "Conducting wall", "Heat Transfer", "Stationary", 5,
        "Resolve the temperature between the two 310 K and 290 K end faces.",
        "Temperature is linear in X. The midpoint and volume mean are 300 K.",
        "Inspect both Temperature boundaries. Generate the mesh, Solve and open Temperature in Results. "
        "Probe the midpoint. Retain temperature boundaries on both ends for the linear comparison.",
        "wall",
    ),
    "nonlinear-wall": Tutorial(
        "Wall with temperature-dependent conductivity", "Heat Transfer", "Stationary", 12,
        "Predict the steady temperature in a 100 mm wall using a tabulated material law and insulated side faces.",
        "For the tutorial table and 310 K and 290 K end faces, the centre temperature is 302.36 K "
        "and the volume mean is 301.67 K.",
        "Open wallK under Definitions. Inspect the temperature and conductivity units. Open the material "
        "and verify that conductivity calls wallK(T). Build the mesh, solve and probe the centre. "
        "Keep the calculated temperatures inside the table range and allow nonlinear solver iterations.",
        "wall", "Intermediate",
    ),
    "capacitor": Tutorial(
        "Rectangular capacitor", "Electrostatics", "Stationary", 8,
        "Calculate voltage and capacitance with 1 V between two plates across a uniform dielectric.",
        "With a 40 mm gap, 100 mm² plate area and relative permittivity 4, "
        "the capacitance is approximately 0.08854 pF.",
        ("Inspect the terminal and ground. Generate the mesh and solve. Compare capacitance with εA/d.",
         "Open Axial field in Results. Check that the field magnitude is 25 V/m in the 1 V solution.",
         "Evaluate Stored energy. At 1 V confirm ½CV² gives about 44.27 fJ."),
        "capacitor",
    ),
    "axial": Tutorial(
        "Axial traction", "Solid Mechanics", "Stationary", 8,
        "Apply 1 MPa traction along +X to a 100 mm² face of a 30 mm bar.",
        "The load is 100 N. With a 100 GPa modulus and zero Poisson ratio, "
        "expect 0.3 µm maximum displacement and 1 MPa axial stress.",
        "Inspect Fixed Support and Boundary Load. Change the traction to preview it, then Cancel. "
        "Generate the mesh and Solve. Open displacement and stress in Results.",
        "axial",
    ),
    "diffusion": Tutorial(
        "Species diffusion", "Chemical Species Transport", "Stationary", 8,
        "Diffuse a single species between faces held at 100 and 200 mol/m³.",
        "The midpoint concentration is 150 mol/m³. With D = 10⁻⁹ m²/s, area 100 mm² and length 40 mm, "
        "the outward rate at the lower concentration is 2.5 × 10⁻¹⁰ mol/s.",
        "Inspect the two Concentration boundaries and the Transport Properties. Generate the mesh, "
        "Solve and probe Concentration. Choose Locate extrema · check port rates. Compare both rates.",
        "diffusion",
    ),
    "species-decay": Tutorial(
        "Species decay over time", "Chemical Species Transport", "Time dependent", 10,
        "Track first-order decay in a closed, initially uniform sample.",
        "With a decay rate of 1 s⁻¹ and an initial concentration of 1 mol/m³, "
        "c(t) = exp(−t) mol/m³ when t is in seconds. At 0.5 s expect about 0.6065 mol/m³. "
        "Concentration stays uniform because every point has the same initial value and reaction rate, "
        "with zero flow and no flux through the boundaries.",
        ("Review the initial concentration and Reaction. Check the five saved times in Study. Mesh and Solve.",
         "In Results, choose Concentration, click Locate extrema, then Plot point history.",
         "Enter the centre (0.02, 0.005, 0.005) m. Evaluate and compare the chart with the decay law.",
         "Select a table row to inspect its saved frame and export the numerical history."),
        "species-decay", "Intermediate",
    ),
    "current": Tutorial(
        "Conduction in a bar", "Electric Currents", "Stationary", 8,
        "Drive a 1 V difference across a 40 mm bar with 1000 S/m conductivity.",
        "Potential is linear. The current density is 25,000 A/m² and the end current is 2.5 A.",
        ("Inspect Electric Potential and Ground. Generate the mesh, solve and open Electric Potential in Results.",
         "Predict the sign of the X component using the electrode positions. Check Signed current density.",
         "Evaluate Resistive losses. Compare the result with current times voltage, 2.5 W."),
        "current",
    ),
    "buoyant-cavity": Tutorial(
        "Natural convection in a sealed square cavity", "Fluid flow and heat transfer", "Stationary", 15,
        "Verify buoyancy-driven circulation in a closed square air cavity. The vertical walls hold different "
        "temperatures and the horizontal walls are insulated. The reference is the de Vahl Davis benchmark at Ra = 1000.",
        "The mean Nusselt number is about 1.118. The maximum nondimensional vertical speed on the horizontal centreline "
        "is 3.697. A single zero-pressure reference sets the gauge for the closed fluid.",
        ("Open the Rayleigh number, heat capacity and viscosity in Definitions. The lesson derives the wall "
         "temperature difference for Pr = 0.71.",
         "Check that Nonisothermal Flow uses Boussinesq buoyancy along −Y. The walls are stationary and no slip. "
         "Both horizontal walls use default thermal insulation.",
         "Build the mesh and solve. In Results open Boundary flow and pressure to check the gauge and zero exterior flow. "
         "Export Conductive heat balance. Divide the inward heat rate at the hot wall by conductivity times the temperature difference.",
         "Open Vertical speed across the cavity. The flow rises near the hot wall. Divide the peak by the thermal diffusivity "
         "over the cavity side length and compare with 3.697."),
        "buoyant-cavity", "Intermediate",
    ),
    "column": Tutorial(
        "Hydrostatic column", "Single-Phase Flow", "Stationary", 8,
        "Balance gravity against pressure in a stationary 40 mm column.",
        "Pressure rises by 392.4 Pa from the outlet towards the closed end.",
        "Inspect Gravity and the outlet pressure reference. Build mesh, Solve and compare Pressure extrema.",
        "column",
    ),
    "duct": Tutorial(
        "Acoustic duct", "Pressure Acoustics", "Frequency domain", 10,
        "Drive a rigid-walled 1 m duct at 100 Hz with a 1 Pa inlet and a pressure-release outlet.",
        "Pressure magnitude reaches 1 Pa at the driven edge and falls to 0 Pa at the open end.",
        "Inspect Pressure and Sound Soft Boundary. Build mesh, Solve and open Acoustic Pressure.",
        "duct",
    ),
    "plate": Tutorial(
        "Clamped plate", "Plate Mechanics", "Stationary", 10,
        "Load a 1 m square aluminum plate with 1 kPa across its 10 mm thickness.",
        "Peak displacement is approximately 0.197 mm, with zero displacement at the clamped edges.",
        "Inspect Plate Thickness and Distributed Load. Build mesh, Solve and open Deflection.",
        "plate",
    ),
    "scalar": Tutorial(
        "Scalar diffusion", "Coefficient Form PDE", "Stationary", 8,
        "Combine diffusion with a zero value at one end and a Robin flux at the other.",
        "The dimensionless field increases from zero to one along the 40 mm slab.",
        "Check the diffusion coefficient and both boundary conditions. Build mesh, Solve and open the scalar field.",
        "scalar",
    ),
    "electrolyte": Tutorial(
        "Electrolyte conduction", "Current Distribution", "Stationary", 8,
        "Apply 50 mV across a 1 mm electrolyte with 1 S/m conductivity.",
        "The electrolyte potential is linear and the current density magnitude is 50 A/m².",
        "Inspect the two electrolyte potentials and material conductivity. Build mesh, Solve and compare potential extrema.",
        "electrolyte",
    ),
    "coil": Tutorial(
        "Stranded coil", "Magnetic Fields", "Stationary", 10,
        "Excite a 100-turn winding with 5 A through a 1 cm² effective cross-section.",
        "The winding current density is 5 MA/m² and the stored magnetic energy is positive.",
        "Inspect the Coil assignment. Build mesh, Solve and open Magnetic Flux Density in Results.",
        "coil",
    ),
    "circuit": Tutorial(
        "Voltage-driven winding", "Electrical Circuit and Magnetic Fields", "Stationary", 12,
        "Drive a magnetic winding with a 1 V source and a 10 Ω series resistor.",
        "The loop current is approximately 96 mA. The winding and resistor drops sum to 1 V.",
        "Inspect the source, winding and resistor. Build mesh, Solve and review the circuit branch values.",
        "circuit",
    ),
    "spectrum": Tutorial(
        "Absorbing optical slab", "Ray Optics", "Ray tracing", 10,
        "Trace 450 and 650 nm light through a 100 mm slab with absorption at 450 nm.",
        "The detector collects approximately 0.621 W and the slab absorbs approximately 0.379 W.",
        "Inspect the light source, detector and spectral weights. Solve and compare the detector spectrum and energy balance.",
        "spectrum",
    ),
}


# The linked benchmark exercises one constituent mechanism. It is not a
# numerical reference for the full engineering geometry.
BENCHMARK = {
    "vibrating-cover": "plate", "offset-sensor-arm": "axial", "loaded-sensor-rail": "axial", "tank-release": "column",
    "instrument-fork": "axial", "pulse-latch": "axial", "sleeve-pulse": "axial", "elastomer-bushing": "axial",
    "heat-sink": "wall", "vent-panel": "plate", "bracket": "axial", "pressure-adapter": "axial",
    "silencer": "duct", "lined-silencer": "duct", "twin-driver": "duct", "duct-pulse": "duct", "light-guide": "spectrum", "solar-trough": "spectrum",
    "led-condenser": "spectrum", "turbidity-monitor": "spectrum",
    "flow-cell": "spectrum", "copper-link": "busbar", "bushing": "capacitor", "drive-shaft": "scalar",
    "gapped-core": "circuit", "pot-magnet": "coil", "offset-bend": "column", "metering-sleeve": "column",
    "splitter": "column", "cyclone": "column", "settling-duct": "column", "square-duct-rans": "column",
    "sleeve-cell": "electrolyte", "ion-throat": "diffusion", "comb-cell": "electrolyte",
    "labyrinth": "diffusion", "thermal-flexure": "wall", "cold-plate": "wall", "gas-mixer": "diffusion",
    "cooled-coupon": "electrolyte", "vacuum-capsule": "nonlinear-wall", "oil-heater": "column", "foil-heater": "busbar", "ceramic-heater": "busbar", "conjugate-plate": "wall", "pin-insert": "column",
    "laminated-spreader": "wall", "clamped-thermal-joint": "wall", "sensor-carrier": "wall", "gel-cassette": "diffusion",
    "capillary-jacket": "wall", "tracer-conversion": "species-decay", "vented-source-cavity": "duct",
    "pulsed-annular-heater": "busbar", "pulsed-resistive-joint": "busbar", "graded-contact-pad": "busbar",
    "ring-contact-feedback": "busbar",
    "induction-sleeve": "coil",
    "plastic-tensile-coupon": "axial", "seating-shoe": "axial",
}

TOPICS = {
    "Heat transfer": ("wall", "nonlinear-wall", "busbar", "buoyant-cavity", "heat-sink", "oil-heater", "cold-plate", "thermal-flexure",
                      "sleeve-cell", "copper-link", "foil-heater", "conjugate-plate", "laminated-spreader",
                      "clamped-thermal-joint", "sensor-carrier", "ceramic-heater", "vacuum-capsule", "cooled-coupon", "capillary-jacket",
                      "pulsed-annular-heater", "pulsed-resistive-joint", "graded-contact-pad", "induction-sleeve",
                      "ring-contact-feedback"),
    "Mechanics": ("axial", "plate", "bracket", "pressure-adapter", "thermal-flexure", "vent-panel", "instrument-fork", "pulse-latch",
                  "sleeve-pulse", "elastomer-bushing", "plastic-tensile-coupon", "seating-shoe", "offset-sensor-arm",
                  "loaded-sensor-rail", "vibrating-cover"),
    "Fluid flow": ("column", "buoyant-cavity", "offset-bend", "metering-sleeve", "splitter", "oil-heater", "gas-mixer", "cold-plate",
                   "flow-cell", "cyclone", "settling-duct", "conjugate-plate", "pin-insert", "square-duct-rans", "capillary-jacket", "tank-release"),
    "Particles": ("offset-bend", "flow-cell", "cyclone", "settling-duct"),
    "Optics": ("spectrum", "solar-trough", "light-guide", "led-condenser", "turbidity-monitor", "flow-cell"),
    "Acoustics": ("duct", "duct-pulse", "silencer", "twin-driver", "lined-silencer", "vented-source-cavity"),
    "Electric fields": ("busbar", "current", "capacitor", "copper-link", "foil-heater", "bushing", "ceramic-heater",
                        "pulsed-annular-heater", "pulsed-resistive-joint", "graded-contact-pad", "ring-contact-feedback"),
    "Magnetics": ("coil", "circuit", "pot-magnet", "gapped-core", "induction-sleeve"),
    "Circuits": ("circuit", "gapped-core"),
    "Electrochemistry": ("electrolyte", "comb-cell", "ion-throat", "sleeve-cell", "cooled-coupon"),
    "Species transport": ("diffusion", "species-decay", "gas-mixer", "labyrinth", "ion-throat", "gel-cassette", "tracer-conversion"),
    "Coefficient PDE": ("scalar", "drive-shaft"),
    "Coupled physics": ("busbar", "circuit", "copper-link", "foil-heater", "thermal-flexure", "gas-mixer", "cold-plate",
                        "oil-heater", "ion-throat", "sleeve-cell", "gapped-core", "flow-cell", "offset-bend", "cyclone",
                        "conjugate-plate", "ceramic-heater", "cooled-coupon", "capillary-jacket", "buoyant-cavity",
                        "pulsed-annular-heater", "pulsed-resistive-joint", "graded-contact-pad", "induction-sleeve",
                        "ring-contact-feedback"),
}


def lesson_list(category, query="", topic="All physics", level="All levels", duration="Any duration"):
    words = query.casefold().split()
    limit = {"≤ 10 min": 10, "≤ 15 min": 15, "≤ 20 min": 20}.get(duration)
    matches = []
    for key, lesson in TUTORIALS.items():
        if (lesson.category != category or topic in TOPICS and key not in TOPICS[topic]
                or level not in ("All levels", lesson.difficulty) or limit and lesson.minutes > limit):
            continue
        topics = " ".join(name for name, members in TOPICS.items() if key in members)
        steps = lesson.steps if isinstance(lesson.steps, str) else " ".join(lesson.steps)
        text = " ".join((lesson.title, lesson.physics, lesson.study, lesson.difficulty, f"{lesson.minutes} min",
                         topics, lesson.objective, steps, lesson.expected)).casefold()
        if all(word in text for word in words):
            matches.append(key)
    # Begin with short exercises, keeping the benchmark collection separate.
    return sorted(matches, key=lambda k: (TUTORIALS[k].minutes, TUTORIALS[k].title.casefold()))


def author(service, key):
    """Populate an independent editable study and check its preflight."""
    from studio.engineering.contracts import require, uid

    def call(op, **fields):
        return service.execute(dict(version=1, project=service.project, op=op, **fields))

    def edit(op, **fields):
        base = call("snapshot")["revision"]
        request = dict(base=base, change=dict(op=op, **fields))
        preview = call("model-preview", **request)
        return call("model-commit", key=uid(), plan=preview["plan"], **request)["focus"]

    recipes = {
        "vibrating-cover": ("shell", .120, .048, None),
        "offset-sensor-arm": ("beam", .240, .008, None),
        "loaded-sensor-rail": ("beam", .120, .010, None),
        "tank-release": ("spf", .320, .160, None),
        "pulse-latch": ("solid", .044, .018, .0022),
        "sleeve-pulse": ("solid", .400, .010, None),
        "elastomer-bushing": ("solid", .020, .016, None),
        "pulsed-annular-heater": ("ht", .036, .015, None),
        "pulsed-resistive-joint": ("ht", .024, .012, .008),
        "ring-contact-feedback": ("ht", .025, .010, None),
        "graded-contact-pad": ("ht", .020, .020, None),
        "induction-sleeve": ("mf", .032, .014, None),
        "plastic-tensile-coupon": ("solid", .040, .0045, None),
        "seating-shoe": ("solid", .042, .016, None),
        "gel-cassette": ("tds", .009, .0026, None),
        "tracer-conversion": ("tds", .020, .010, .010),
        "vented-source-cavity": ("acpr", .235, .097, None),
        "lined-silencer": ("acpr", .38, .052, None),
        "sensor-carrier": ("ht", .056, .024, .003),
        "instrument-fork": ("solid", .053, .028, .0024),
        "foil-heater": ("ht", .054, .026, None),
        "ceramic-heater": ("ht", .030, .010, .010),
        "vacuum-capsule": ("ht", .5, .5, .5),
        "cooled-coupon": ("cd", .016, .013, .004),
        "sleeve-cell": ("cd", .016, .005, None),
        "ion-throat": ("cd", .0024, .00048, None),
        "oil-heater": ("spf", .048, .0085, None),
        "pressure-adapter": ("solid", .072, .024, None),
        "metering-sleeve": ("spf", .036, .006, None),
        "solar-trough": ("optics", .08, .032, .020),
        "gas-mixer": ("spf", .04, .016, .004),
        "thermal-flexure": ("ht", .036, .012, .002),
        "cold-plate": ("spf", .036, .018, .004),
        "conjugate-plate": ("spf", .036, .022, .004),
        "capillary-jacket": ("spf", .020, .010, None),
        "pin-insert": ("spf", .044, .014, .006),
        "square-duct-rans": ("spf", 1., .010, .010),
        "twin-driver": ("acpr", .48, .48, .48),
        "offset-bend": ("spf", .036, .016, .006),
        "cyclone": ("spf", .044, .020, .052),
        "settling-duct": ("spf", .080, .010, .010),
        "gapped-core": ("mf", .1, .1, None),
        "drive-shaft": ("pde", .024, .024, None),
        "flow-cell": ("spf", .04, .02, .006),
        "labyrinth": ("tds", .06, .024, None),
        "pot-magnet": ("mf", .064, .098, None),
        "splitter": ("spf", .18, .066, None),
        "bushing": ("es", .04, .18, None),
        "copper-link": ("ht", .14, .04, None),
        "heat-sink": ("ht", .08, .032, None),
        "laminated-spreader": ("ht", .048, .024, None),
        "clamped-thermal-joint": ("ht", .06, .024, None),
        "bracket": ("solid", .12, .08, None),
        "silencer": ("acpr", .6, .12, None),
        "wall": ("ht", .1, .01, .01),
        "nonlinear-wall": ("ht", .1, .01, .01),
        "capacitor": ("es", .04, .01, .01),
        "axial": ("solid", .03, .01, .01),
        "diffusion": ("tds", .04, .01, .01),
        "species-decay": ("tds", .04, .01, .01),
        "current": ("ec", .04, .01, .01),
        "column": ("spf", .04, .01, .01),
        "buoyant-cavity": ("spf", .02, .02, None),
        "duct": ("acpr", 1., .05, None),
        "duct-pulse": ("acpr", .16, .02, None),
        "vent-panel": ("plate", .24, .16, None),
        "plate": ("plate", 1., 1., None),
        "scalar": ("pde", .04, .01, .01),
        "electrolyte": ("cd", .001, .00004, .00004),
        "coil": ("mf", .1, .05, None),
        "circuit": ("mf", .2, .2, None),
        "comb-cell": ("cd", .014, .006, None),
        "light-guide": ("optics", .08, .033, .008),
        "led-condenser": ("optics", .044, .018, .006),
        "turbidity-monitor": ("optics", .056, .016, .010),
        "spectrum": ("optics", .1, .02, .02),
    }
    interface, length, width, depth = recipes[key]
    geom = edit("component", dimension="2Dsurf" if interface == "shell" else "1D" if interface == "beam"
                else "2Daxi" if key in ("bushing", "pot-magnet", "metering-sleeve", "pressure-adapter", "oil-heater",
                "ion-throat", "sleeve-cell", "lined-silencer", "capillary-jacket", "sleeve-pulse",
                "elastomer-bushing", "pulsed-annular-heater", "induction-sleeve", "plastic-tensile-coupon",
                "ring-contact-feedback")
                else "3D" if depth else "2D")

    def named(node, title):
        edit("rename", node=node, label=title)
        return node

    def outline(points, parent=geom, title=None):
        def coordinates(axis):
            return " ".join(v if isinstance(v, str) else f"{v}[mm]" for v in (p[axis] for p in points))
        node = edit("insert", parent=parent, kind="geom.polygon",
                    fields=dict(ptype="solid", xs=coordinates(0), ys=coordinates(1)))
        return named(node, title) if title else node

    if key == "offset-sensor-arm":
        edit("parameters", rows=[
            dict(name="armLength", expr="240[mm]"),
            dict(name="sensorLoad", expr="8[N]"),
            dict(name="sensorOffset", expr="15[mm]"),
        ])
        named(edit("insert", parent=geom, kind="geom.line", fields=dict(x1="armLength")), "Sensor arm axis")
    elif key == "loaded-sensor-rail":
        edit("parameters", rows=[dict(name="farSideLoad", expr="18[N/m]")])
        for label, start, end in (("Near-end span", 0, 40), ("Clear span", 40, 80), ("Far-end span", 80, 120)):
            named(edit("insert", parent=geom, kind="geom.line",
                       fields=dict(x0=f"{start}[mm]", x1=f"{end}[mm]")), label)
    elif key == "buoyant-cavity":
        edit("parameters", rows=[
            dict(name="cavitySide", expr="20[mm]"), dict(name="referenceT", expr="300[K]"),
            dict(name="rayleigh", expr="1000"), dict(name="prandtl", expr="0.71"),
            dict(name="airDensity", expr="1[kg/m^3]"), dict(name="airViscosity", expr="1.5e-5[Pa*s]"),
            dict(name="airCapacity", expr="1000[J/(kg*K)]"), dict(name="airExpansion", expr="1/referenceT"),
            dict(name="airConductivity", expr="airViscosity*airCapacity/prandtl"),
            dict(name="cavityVolume", expr="cavitySide*cavitySide*cavitySide"),
            dict(name="deltaT", expr="rayleigh*airConductivity*airViscosity/(g_const*airExpansion*cavityVolume*airDensity*airDensity*airCapacity)"),
        ])
        named(edit("insert", parent=geom, kind="geom.rectangle", fields=dict(w="cavitySide", h="cavitySide")), "Air cavity")
    elif key in ("graded-contact-pad", "ring-contact-feedback"):
        if key == "ring-contact-feedback":
            sections = (("Inner ring", 20, 10, 10), ("Outer ring", 30, 15, 10))
        else:
            edit("parameters", rows=[dict(name="gradeAmplitude", expr="0.5")])
            sections = (("Graded drive pad", 0, 10, 20), ("Uniform drive pad", 10, 10, 20))
        for title, x, span, height in sections:
            named(edit("insert", parent=geom, kind="geom.rectangle",
                       fields=dict(x=f"{x}[mm]", w=f"{span}[mm]", h=f"{height}[mm]")), title)
        finalizer = next(node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "geom.finalize")
        edit("configure", node=finalizer, fields=dict(action="none"))
    elif key == "pulsed-resistive-joint":
        edit("parameters", rows=[
            dict(name="peakDrive", expr="3[V]"), dict(name="clampT", expr="300[K]"),
            dict(name="contactResistance", expr="0.001[ohm*m^2]"),
            dict(name="contactThermalResistance", expr="0.0015[m^2*K/W]"),
        ])
        for title, x, span in (("Replaceable pad", 0, 8), ("Return block", 8, 16)):
            named(edit("insert", parent=geom, kind="geom.block",
                       fields=dict(x=f"{x}[mm]", w=f"{span}[mm]", d=f"{width}[m]", h=f"{depth}[m]")), title)
        finalizer = next(node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "geom.finalize")
        edit("configure", node=finalizer, fields=dict(action="none"))
    elif key == "pulsed-annular-heater":
        edit("parameters", rows=[dict(name="resistorLength", expr="36[mm]"), dict(name="boreRadius", expr="6[mm]"),
                                 dict(name="neckRadius", expr="10[mm]"), dict(name="peakVoltage", expr="1.8[V]")])
        outline([("boreRadius", 0), (13, 0), (13, 5), ("neckRadius", 9), ("neckRadius", 20),
                 (11.5, 24), (15, 28), (15, "resistorLength"), ("boreRadius", "resistorLength")],
                title="Shouldered resistor meridian")
    elif key == "induction-sleeve":
        edit("parameters", rows=[dict(name="sleeveLength", expr="32[mm]"), dict(name="boreRadius", expr="5[mm]"),
                                 dict(name="wallPotential", expr="50e-6[Wb/m]")])
        outline([("boreRadius", 0), (14, 0), (14, 5), (10, 8), (10, "sleeveLength"),
                 ("boreRadius", "sleeveLength")], title="Flanged sleeve meridian")
    elif key == "seating-shoe":
        edit("parameters", rows=[dict(name="jointHalf", expr="5[mm]"), dict(name="clampTravel", expr="85[um]")])
        outline([(0,-8), (9,-8), (16,-6), (20,"-jointHalf"), (20,"jointHalf"), (16,6), (9,8), (0,8)],
                title="Fixed seat profile")
        outline([(20,"-jointHalf"), (26,-6), (32,-4), (42,-4), (42,6), (32,6), (26,7), (20,"jointHalf")],
                title="Tapered shoe profile")
        finalizer = next(node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "geom.finalize")
        edit("configure", node=finalizer, fields=dict(action="none"))
    elif key == "plastic-tensile-coupon":
        edit("parameters", rows=[dict(name="gaugeRadius", expr="2.5[mm]"), dict(name="gripRadius", expr="4.5[mm]"),
                                 dict(name="peakTravel", expr="90[um]")])
        outline([(0, 0), ("gripRadius", 0), ("gripRadius", 6), ("gaugeRadius", 11), ("gaugeRadius", 29),
                 ("gripRadius", 34), ("gripRadius", 40), (0, 40)], title="Round tensile coupon meridian")
    elif key == "elastomer-bushing":
        edit("parameters", rows=[dict(name="bushingHeight", expr="20[mm]"), dict(name="boreRadius", expr="8[mm]"),
                                 dict(name="flangeRadius", expr="16[mm]"), dict(name="waistRadius", expr="14.5[mm]"),
                                 dict(name="compressiveTraction", expr="80[kPa]")])
        outline([("boreRadius", 0), ("flangeRadius", 0), ("flangeRadius", ".2*bushingHeight"),
                 ("waistRadius", ".4*bushingHeight"), ("waistRadius", ".6*bushingHeight"),
                 ("flangeRadius", ".8*bushingHeight"), ("flangeRadius", "bushingHeight"),
                 ("boreRadius", "bushingHeight")], title="Waisted bushing meridian")
    elif key == "sleeve-pulse":
        edit("parameters", rows=[dict(name="sleeveLength", expr=f"{length}[m]"), dict(name="boreRadius", expr="10[mm]"),
                                 dict(name="wall", expr=f"{width}[m]"), dict(name="peakTraction", expr="300[Pa]")])
        named(edit("insert", parent=geom, kind="geom.rectangle",
                   fields=dict(x="boreRadius", w="wall", h="sleeveLength")), "Sleeve meridian")
    elif key == "pulse-latch":
        edit("parameters", rows=[dict(name="sheet", expr=f"{depth}[m]"), dict(name="boreR", expr="1.7[mm]"),
                                 dict(name="pulsePeak", expr="2[N]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Latch blank profile")
        blank = outline([(0,-9),(10,-9),(15,-4),(25,-4),(31,-1),(37,-1),(40,-3),(44,-3),
                         (44,3),(40,6),(33,6),(27,3),(15,3),(10,9),(0,9)], plane, "Pad, ligament and offset latch tab")
        holes = [named(edit("insert", parent=plane, kind="geom.circle",
                            fields=dict(x="5[mm]", y=f"{y}[mm]", r="boreR")), label)
                 for y, label in ((-5.25, "Lower mounting bore"), (5.25, "Upper mounting bore"))]
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[blank], tools=holes)), "Drilled blank")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="sheet")), "Cantilever latch")
    elif key == "gel-cassette":
        edit("configure", node=geom, fields={"unit": "mm"})
        edit("parameters", rows=[dict(name="neckHalf", expr="0.45[mm]"),
                                 dict(name="neckLo", expr="0.25[mm]-neckHalf"),
                                 dict(name="neckHi", expr="0.25[mm]+neckHalf"),
                                 dict(name="fastD", expr="8e-10[m^2/s]"),
                                 dict(name="slowD", expr="3e-10[m^2/s]")])
        lower, upper = "neckLo", "neckHi"
        points = [(0, -.45), (.75, -.45), (1.36, -1.25), (2.75, -1.25), (3.35, -.8),
                  (3.8, lower), (4.9, lower), (5.65, -1.15), (7.2, -1.15), (8.05, -.70),
                  (8.4, -.45), (9, -.45), (9, .45), (8.4, .45), (8.05, .78),
                  (7.2, 1.23), (5.65, 1.23), (4.9, upper), (3.8, upper), (3.35, .95),
                  (2.75, 1.35), (1.36, 1.35), (.75, .45), (0, .45)]
        outline([(str(x), str(y)) for x, y in points], title="Gel cavity and tapered dosing ports")
    elif key == "sleeve-cell":
        edit("parameters", rows=[dict(name="gap", expr="1.2[mm]"), dict(name="landR", expr="5[mm]-gap"),
                                 dict(name="bevelR", expr="landR-0.2[mm]"), dict(name="rootR", expr="2.4[mm]"),
                                 dict(name="drive", expr="0.7[V]"), dict(name="jacketT", expr="298.15[K]")])
        flank = [("rootR",0), ("rootR",1.6), (2.65,2), ("bevelR",2.6), ("landR",3),
                 ("landR",5), ("bevelR",5.4), (2.65,6), ("rootR",6.4)]
        outline([(5,0), (5,16), *((x, 16-y) for x,y in flank), *reversed(flank)],
                title="Electrolyte between twin lands and jacket")
    elif key == "ion-throat":
        edit("parameters", rows=[dict(name="throatR", expr="140[um]"), dict(name="bias", expr="50[mV]"),
                                 dict(name="diffusivity", expr="1.5e-9[m^2/s]"), dict(name="bathT", expr="298.15[K]")])
        taper = [(.48,0),(.48,.32),(.45,.40),(.32,.52),(.32,.65),(.30,.71),
                 ("throatR+40[um]",.89), ("throatR",1.01)]
        contour = [(0,0), *taper, *((r, 2.4-y) for r,y in reversed(taper)), (0,2.4)]
        def microns(value):
            return value if isinstance(value, str) else f"{round(value*1000)}[um]"
        outline([(microns(x), microns(y)) for x, y in contour], title="Reservoirs, seats and metering aperture")
    elif key == "oil-heater":
        edit("parameters", rows=[dict(name="clearance", expr="1.3[mm]"),
                                 dict(name="tipR", expr="6[mm]+clearance"),
                                 dict(name="drive", expr="8[Pa]"), dict(name="wallFlux", expr="250[W/m^2]")])
        ribs = [(r, y+offset) for y in (12, 24, 36)
                for r, offset in ((8.5,-3), ("tipR",-1), ("tipR",1), (8.5,3))]
        outline([(5,0),(8.5,0), *ribs, (8.5,48),(5,48),(5,42),(6,38),(6,10),(5,6)],
                title="Jacket ribs and cartridge shoulders")
    elif key == "pressure-adapter":
        edit("parameters", rows=[dict(name="borePressure", expr="6[MPa]"), dict(name="wall", expr="6[mm]"),
                                 dict(name="barrelR", expr="10[mm]+wall"), dict(name="collarR", expr="24[mm]")])
        outline([(10,0),("barrelR",0),("barrelR",30),(20,36),(20,38),(23,38),("collarR",39),
                 ("collarR",46),(23,47),(19,47),(17,49),(17,55),(15,56),(15,60),(17,61),
                 (17,69),(14,72),(10,72)], title="Turned body and seal seat")
    elif key == "metering-sleeve":
        edit("parameters", rows=[dict(name="gap", expr="1[mm]"), dict(name="landR", expr="5[mm]-gap"),
                                 dict(name="drive", expr="12[Pa]")])
        outline([(2.5,0),(5,0),(5,2),(6,3),(6,6),(5,7),(5,29),(6,30),(6,33),(5,34),
                 (5,36),(2.5,36),(2.5,28),("landR",24),("landR",12),(2.5,8)],
                title="Oil passage with relief grooves")
    elif key == "solar-trough":
        edit("parameters", rows=[dict(name="receiverHeight", expr="22[mm]"),
                                 dict(name="halfStrip", expr="5[mm]"), dict(name="mirrorR", expr="0.94"), dict(name="sag", expr="25[mm]/88")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Trough profile")
        # Chords of y=x²/(4f) in mm. The aperture is above the entire receiver.
        bowl = outline([(x, f"{(x//5)**2}*sag") for x in range(-40, 41, 5)] + [(40,32), (-40,32)],
                       plane, "Sixteen mirror facets")
        strip = outline([("-halfStrip", "receiverHeight"), ("halfStrip", "receiverHeight"),
                         ("halfStrip", "receiverHeight+1[mm]"), ("-halfStrip", "receiverHeight+1[mm]")],
                        plane, "Receiver strip")
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[bowl], tools=[strip])),
              "Optical cavity")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="20[mm]")),
              "Trough air space")
    elif key == "gas-mixer":
        edit("parameters", rows=[dict(name="depth", expr="4[mm]"), dict(name="feedPressure", expr="0.06[Pa]"),
                                 dict(name="tracer", expr="0.1[mol/m^3]"), dict(name="diffusivity", expr="1e-5[m^2/s]"),
                                 dict(name="divider", expr="14[mm]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Feed manifold")
        outline([(0,-8), (6,-8), (14,-5), (21,-5), (24,-4), (40,-4), (40,4),
                 (24,4), (21,5), (14,5), (6,8), (0,8), (0,4), (5,4),
                 ("divider",0), (5,-4), (0,-4)], plane, "Two branches and contraction")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="depth")),
              "Gas passage")
    elif key == "instrument-fork":
        edit("parameters", rows=[dict(name=name, expr=expression) for name, expression in (
            ("armSpan", "20[mm]"), ("thickness", "2.4[mm]"), ("load", "1.2[kPa]"),
            ("alphaR", "100[1/s]"), ("betaR", "3e-6[s]"),
            ("shoulder", "armSpan+18[mm]"), ("rootEnd", "armSpan+13[mm]"),
            ("tipBevel", "armSpan+31[mm]"), ("tipX", "armSpan+33[mm]"),
            ("slotEnd", "armSpan+15[mm]"), ("slotBevel", "armSpan+12[mm]"))])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Fork profile")
        body = outline([(0,-14),(7,-14),(12,-10.5),("rootEnd",-10.5),("shoulder",-12.5),
                        ("tipBevel",-12.5),("tipX",-10.5),("tipX",10.5),("tipBevel",12.5),
                        ("shoulder",12.5),("rootEnd",10.5),(12,10.5),(7,14),(0,14)], plane, "Feet and instrument pad")
        slot = outline([(-1,-6),(10,-6),(13,-7),("slotBevel",-7),("slotEnd",-5),("slotEnd",5),
                        ("slotBevel",7),(13,7),(10,6),(-1,6)], plane, "Chamfered relief slot")
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[body], tools=[slot])),
              "Paired fork arms")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="thickness")),
              "Machined instrument mount")
    elif key == "thermal-flexure":
        edit("parameters", rows=[dict(name="mountT", expr="293.15[K]"), dict(name="railT", expr="333.15[K]"), dict(name="plateDepth", expr="2[mm]"),
                                 dict(name="halfSlot", expr="2[mm]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Flexure profile")
        body = outline([(0,-6),(4,-6),(6,-4),(28,-4),(31,-2),(35,-2),(36,-1),
                        (36,1),(35,2),(31,2),(28,4),(6,4),(4,6),(0,6)], plane, "Mount and tapered nose")
        slot = outline([(5,-1),(6,"-halfSlot"),(27,"-halfSlot"),(28,-1),
                        (28,1),(27,"halfSlot"),(6,"halfSlot"),(5,1)], plane, "Thermal isolation slot")
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[body], tools=[slot])),
              "Paired rails")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="plateDepth")),
              "Machined finger")
    elif key == "pin-insert":
        edit("parameters", rows=[dict(name=name, expr=expr) for name, expr in (
            ("portHalf", "3[mm]"), ("chamberHalf", "7[mm]"), ("waterDepth", "6[mm]"),
            ("pinRadius", "1.25[mm]"), ("pinOffset", "2.8[mm]"), ("inflow", "6[mm/s]"))])

        def feature(kind, label, **fields):
            return named(edit("insert", parent=geom, kind="geom."+kind, fields=fields), label)

        plane = feature("workplane", "Manifold sketch", plane="xy")
        outline([(0,"-portHalf"), (6,"-portHalf"), (11,"-chamberHalf"), (33,"-chamberHalf"),
                 (38,"-portHalf"), (44,"-portHalf"), (44,"portHalf"), (38,"portHalf"),
                 (33,"chamberHalf"), (11,"chamberHalf"), (6,"portHalf"), (0,"portHalf")],
                plane, "Tapered coolant passage")
        passage = feature("extrude", "Passage blank", input=[plane], dist="waterDepth")
        pins = [feature("cylinder", label, x=f"{x}[mm]", y=y, z="-1[mm]",
                        h="waterDepth+2[mm]", r="pinRadius") for label,x,y in (
            ("Upstream pin A", 13, "-pinOffset"), ("Upstream pin B", 13, "pinOffset"), ("Centre pin", 21, "0[mm]"),
            ("Downstream pin A", 29, "-pinOffset"), ("Downstream pin B", 29, "pinOffset"))]
        feature("difference", "Coolant volume around pins", input=[passage], tools=pins)
    elif key == "capillary-jacket":
        edit("parameters", rows=[dict(name="boreRadius", expr="4[mm]"), dict(name="wallRadius", expr="6[mm]"),
                                 dict(name="jacketRadius", expr="10[mm]"), dict(name="sleeveLength", expr="20[mm]"),
                                 dict(name="drivePressure", expr="0.2[Pa]"), dict(name="boreHeatFlux", expr="1000[W/m^2]")])
        sleeve = named(edit("insert", parent=geom, kind="geom.rectangle",
                            fields=dict(x="boreRadius", w="wallRadius-boreRadius", h="sleeveLength")), "Capillary sleeve")
        coolant = named(edit("insert", parent=geom, kind="geom.rectangle",
                             fields=dict(x="wallRadius", w="jacketRadius-wallRadius", h="sleeveLength")), "Coolant jacket")
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[sleeve, coolant], interior=True)),
              "Conforming sleeve and jacket")
    elif key == "conjugate-plate":
        edit("parameters", rows=[dict(name="waterDepth", expr="4[mm]"), dict(name="finH", expr="2.6[mm]"),
                                 dict(name="flowSpeed", expr="8[mm/s]"), dict(name="bottomFlux", expr="1800[W/m^2]")])

        def feature(kind, label, **fields):
            return named(edit("insert", parent=geom, kind="geom."+kind, fields=fields), label)

        base = feature("block", "Aluminium mounting plate", y="-11[mm]", z="-2[mm]", w="36[mm]", d="22[mm]", h="2[mm]")
        bores = [feature("cylinder", f"Mounting bore {i+1}", x=f"{x}[mm]", y=f"{y}[mm]", z="-3[mm]",
                         r="1.2[mm]", h="4[mm]") for i, (x,y) in enumerate(((6,-9),(30,-9),(6,9),(30,9)))]
        plate = feature("difference", "Drilled mounting plate", input=[base], tools=bores)
        water = feature("workplane", "Coolant manifold sketch", plane="xy")
        outline([(0,-3),(6,-3),(10,-7.5),(26,-7.5),(30,-3),(36,-3),
                 (36,3),(30,3),(26,7.5),(10,7.5),(6,3),(0,3)], water, "Expanded coolant passage")
        passage = feature("extrude", "Coolant volume", input=[water], dist="waterDepth")
        ribs = feature("workplane", "Tapered fin sketch", plane="xy")
        for centre in (-3,3):
            outline([(11,centre),(14,centre-1),(23,centre-1),(25,centre),
                     (23,centre+1),(14,centre+1)], ribs, "Tapered fin")
        fins = feature("extrude", "Two fins", input=[ribs], dist="finH")
        feature("union", "Conforming fluid and solid bodies", input=[passage, plate, fins], interior=True)
    elif key == "cold-plate":
        edit("parameters", rows=[dict(name="depth", expr="4[mm]"), dict(name="halfPitch", expr="3.5[mm]"),
                                 dict(name="waterSpeed", expr="2[mm/s]"), dict(name="finFlux", expr="500[W/m^2]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Manifold plan")
        plenum = outline([(0,-3),(5,-3),(10,-9),(26,-9),(31,-3),(36,-3),
                          (36,3),(31,3),(26,9),(10,9),(5,3),(0,3)], plane, "Supply and return")
        fins = []
        for sign, title in (("-", "Lower fin"), ("", "Upper fin")):
            centre = sign + "halfPitch"
            fins.append(outline([(11, centre), (13, centre+"-1.5[mm]"), (23, centre+"-1.5[mm]"),
                                 (25, centre), (23, centre+"+1.5[mm]"), (13, centre+"+1.5[mm]")], plane, title))
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[plenum], tools=fins)),
              "Three passages")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="depth")), "Coolant")
    elif key == "twin-driver":
        edit("parameters", rows=[dict(name="pitch", expr="144[mm]"), dict(name="driverR", expr="36[mm]"),
                                 dict(name="accel", expr="1[m/s^2]")])
        air = named(edit("insert", parent=geom, kind="geom.sphere", fields=dict(r="240[mm]")), "Radiation surface")
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Cabinet section")
        outline([(-126,-38), (-112,-54), (112,-54), (126,-38), (126,38), (112,54),
                 (-112,54), (-126,38)], plane, "Chamfered baffle")
        cabinet = named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="70[mm]")),
                        "Rigid enclosure")
        cones = [named(edit("insert", parent=geom, kind="geom.cylinder",
                            fields=dict(x=x, y="0", z="70[mm]", r="driverR", h="12[mm]")), label)
                 for x, label in (("-pitch/2", "Left piston"), ("pitch/2", "Right piston"))]
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[air], tools=[cabinet,*cones])),
              "Acoustic air volume")
    elif key == "cyclone":
        edit("parameters", rows=[dict(name="barrelR", expr="10[mm]"), dict(name="dip", expr="8[mm]"),
                                 dict(name="inflow", expr="0.25[m/s]")])

        def feature(kind, label, **fields):
            return named(edit("insert", parent=geom, kind="geom."+kind, fields=fields), label)

        barrel = feature("cylinder", "Barrel", r="barrelR", h="18[mm]")
        cone = feature("cone", "Conical chamber", r="2.5[mm]", rtop="barrelR", z="-22[mm]", h="22[mm]")
        pot = feature("cylinder", "Closed collection pot", r="2.5[mm]", z="-26[mm]", h="4[mm]")
        feed = feature("block", "Tangential feed", x="-22[mm]", y="barrelR-5[mm]",
                       z="10[mm]", w="22[mm]", d="4[mm]", h="6[mm]")
        shell = feature("union", "Chamber and feed", input=[barrel, cone, pot, feed], interior=False)
        bore = feature("cylinder", "Outlet wall envelope", r="4[mm]", z="18[mm]-dip", h="dip+1[mm]")
        chamber = feature("difference", "Recess for the outlet wall", input=[shell], tools=[bore])
        outlet = feature("cylinder", "Outlet passage", r="3[mm]", z="18[mm]-dip", h="dip+8[mm]")
        feature("union", "Continuous air domain", input=[chamber, outlet], interior=False)
    elif key == "offset-bend":
        edit("parameters", rows=[dict(name="offsetY", expr="10[mm]"), dict(name="depth", expr="6[mm]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Duct plan")
        outline([(0, -3), (12, -3), (15, -2), (23, "offsetY-4[mm]"), (26, "offsetY-3[mm]"),
                 (36, "offsetY-3[mm]"), (36, "offsetY+3[mm]"), (24, "offsetY+3[mm]"),
                 (21, "offsetY+2[mm]"), (13, 4), (10, 3), (0, 3)], plane, "Offset with chamfered turns")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="depth")), "Air passage")
    elif key == "gapped-core":
        edit("parameters", rows=[dict(name="halfGap", expr="1[mm]"), dict(name="turns", expr="60"),
                                 dict(name="ballast", expr="2[ohm]")])
        air = named(edit("insert", parent=geom, kind="geom.circle", fields=dict(r="50[mm]")), "Air enclosure")
        core = outline([("halfGap", 24), (18, 24), (23, 19), (23, -19), (18, -24),
                        (-18, -24), (-23, -19), (-23, 19), (-18, 24), ("-halfGap", 24),
                        ("-halfGap", 13), (-9, 13), (-12, 10), (-12, -10), (-9, -13),
                        (9, -13), (12, -10), (12, 10), (9, 13), ("halfGap", 13)], title="Split magnetic yoke")
        winding = outline([(-5, 9), (5, 9), (7, 7), (7, -7), (5, -9), (-5, -9), (-7, -7), (-7, 7)],
                          title="Stranded winding")
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[air, core, winding])),
              "Winding and magnetic path")
    elif key == "drive-shaft":
        edit("parameters", rows=[dict(name="rootR", expr="9[mm]"), dict(name="tipR", expr="12[mm]"),
                                 dict(name="refL", expr="10[mm]"), dict(name="coef", expr="1e-4[m^2/s]")])
        hub = named(edit("insert", parent=geom, kind="geom.circle", fields=dict(r="rootR")), "Solid core")
        tooth = [("rootR-1[mm]", -3.2), ("rootR+0.1[mm]", -2.5), ("tipR-0.6[mm]", -2.3),
                 ("tipR-0.2[mm]", -1.8), ("tipR", 0), ("tipR-0.2[mm]", 1.8),
                 ("tipR-0.6[mm]", 2.3), ("rootR+0.1[mm]", 2.5), ("rootR-1[mm]", 3.2)]
        teeth = []
        for i in range(6):
            part = outline(tooth, title=f"Tooth {i+1}")
            if i:
                part = edit("insert", parent=geom, kind="geom.rotate", fields=dict(input=[part], angle=str(60*i)))
            teeth.append(part)
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[hub, *teeth], interior=False)),
              "Drive section")
    elif key == "vent-panel":
        edit("parameters", rows=[dict(name="gauge", expr="1.5[mm]"), dict(name="cut", expr="4[mm]"),
                                 dict(name="sheetDensity", expr="2700[kg/m^3]")])
        panel = outline([(0, 12), (12, 0), (228, 0), (240, 12), (240, 148),
                         (228, 160), (12, 160), (0, 148)], title="Corner reliefs")
        slots = []
        for i, (x, y) in enumerate((x, y) for x in (25, 139) for y in (31, 59, 87, 115)):
            points = [(x, f"{y}[mm]+cut"), (f"{x}[mm]+cut", y), (f"{x+76}[mm]-cut", y),
                      (x+76, f"{y}[mm]+cut"), (x+76, f"{y+14}[mm]-cut"),
                      (f"{x+76}[mm]-cut", y+14), (f"{x}[mm]+cut", y+14), (x, f"{y+14}[mm]-cut")]
            slots.append(outline(points, title=f"Air slot {i+1}"))
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[panel], tools=slots)),
              "Perforated sheet")
    elif key == "flow-cell":
        edit("parameters", rows=[dict(name="depth", expr="6[mm]"), dict(name="rib", expr="3[mm]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Flow cell plan")
        cell = outline([(0, -4), (5, -4), (13, -10), (27, -10), (35, -4), (40, -4),
                        (40, 4), (35, 4), (27, 10), (13, 10), (5, 4), (0, 4)], plane, "Diffuser and collector")
        rib = outline([(12, 0), (17, "-rib"), (22, "-rib"), (28, 0), (22, "rib"), (17, "rib")],
                      plane, "Window support")
        named(edit("insert", parent=plane, kind="geom.difference", fields=dict(input=[cell], tools=[rib])),
              "Twin passages")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="depth")), "Water volume")
    elif key == "labyrinth":
        edit("parameters", rows=[dict(name="clearance", expr="4[mm]"), dict(name="tipY", expr="12[mm]-clearance"),
                                 dict(name="shoulderY", expr="tipY-1[mm]")])
        vent = outline([(0, -4), (4, -4), (8, -12), (52, -12), (56, -4), (60, -4),
                        (60, 4), (56, 4), (52, 12), (8, 12), (4, 4), (0, 4)], title="Tapered vent")
        baffles = []
        for i, x in enumerate((12, 24, 36, 48)):
            base, shoulder, tip = (13, "-shoulderY", "-tipY") if i % 2 else (-13, "shoulderY", "tipY")
            baffles.append(outline([(x-2, base), (x-2, shoulder), (x-1, tip), (x+1, tip),
                                    (x+2, shoulder), (x+2, base)], title=f"Baffle {i+1}"))
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[vent], tools=baffles)),
              "Connected gas passage")
    elif key == "pot-magnet":
        edit("parameters", rows=[dict(name="gap", expr="2[mm]"), dict(name="poleZ", expr="25[mm]+gap"),
                                 dict(name="windingJ", expr="1.2[A/mm^2]")])
        air = edit("insert", parent=geom, kind="geom.rectangle",
                   fields=dict(w="64[mm]", h="98[mm]", y="-36[mm]"))
        cup = outline([(0, -7), (24, -7), (26, -5), (26, 25), (21, 25), (21, 1), (20, 0),
                       (10, 0), (9, 1), (9, 24), (8, 25), (0, 25)])
        winding = outline([(12, 2), (18, 2), (19, 3), (19, 22), (18, 23), (12, 23), (11, 22), (11, 3)])
        armature = outline([(0, "poleZ"), (26, "poleZ"), (26, "poleZ+4[mm]"), (24, "poleZ+6[mm]"),
                            (8, "poleZ+6[mm]"), (6, "poleZ+8[mm]"), (6, "poleZ+11[mm]"), (0, "poleZ+11[mm]")])
        for node, title in ((air, "Air enclosure"), (cup, "Cup and centre pole"), (winding, "Winding pack"),
                            (armature, "Stepped armature")):
            named(node, title)
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[air, cup, winding, armature])),
              "Magnetic assembly")
    elif key == "comb-cell":
        edit("parameters", rows=[dict(name="bias", expr="0.1[V]"), dict(name="fingerHeight", expr="4.7[mm]")])
        chamber = edit("insert", parent=geom, kind="geom.rectangle", fields=dict(w="14[mm]", h="6[mm]"))
        named(chamber, "Cell envelope")
        fingers = []
        for x in (2, 6, 10):
            lower, upper = [], []
            for dx, y, reflected in ((-.55, -1, 7), (-.55, "fingerHeight-0.2[mm]", "6.2[mm]-fingerHeight"),
                                     (-.35, "fingerHeight", "6[mm]-fingerHeight"),
                                     (.35, "fingerHeight", "6[mm]-fingerHeight"),
                                     (.55, "fingerHeight-0.2[mm]", "6.2[mm]-fingerHeight"), (.55, -1, 7)):
                lower.append((round(x + dx, 2), y))
                upper.append((round(14 - x - dx, 2), reflected))
            fingers.extend([outline(lower, title=f"Lower tooth at {x} mm"),
                            outline(upper, title=f"Upper tooth at {14-x} mm")])
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[chamber], tools=fingers)), "Electrolyte")
    elif key == "led-condenser":
        edit("parameters", rows=[dict(name="lensRadius", expr="12[mm]"), dict(name="lensVertex", expr="20[mm]"),
                                 dict(name="receiverX", expr="44[mm]"), dict(name="slitHalf", expr="1.25[mm]"),
                                 dict(name="depth", expr="6[mm]")])
        housing_plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Housing plan")
        outline([(0,-5),(8,-5),(12,-9),(30,-9),("receiverX-5[mm]",-6),("receiverX","-slitHalf"),
                 ("receiverX","slitHalf"),("receiverX-5[mm]",6),(30,9),(12,9),(8,5),(0,5)],
                housing_plane, "Baffled light path")
        housing = named(edit("insert", parent=geom, kind="geom.extrude",
                             fields=dict(input=[housing_plane], dist="depth")), "Housing air")
        lens_plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Lens section")
        circle = named(edit("insert", parent=lens_plane, kind="geom.circle",
                            fields=dict(r="lensRadius", x="lensVertex-lensRadius", y="0")), "Optical radius")
        blank = outline([(15,-8), (25,-8), (25,8), (15,8)], lens_plane, "Lens blank and mounting flats")
        named(edit("insert", parent=lens_plane, kind="geom.intersection", fields=dict(input=[circle, blank])),
              "Plano-convex cylindrical profile")
        lens = named(edit("insert", parent=geom, kind="geom.extrude",
                          fields=dict(input=[lens_plane], dist="depth")), "Optical glass")
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[housing, lens], interior=True)),
              "Conforming air and glass")
    elif key == "turbidity-monitor":
        edit("parameters", rows=[dict(name=name, expr=value) for name, value in (
            ("sampleLength", "32[mm]"), ("depth", "10[mm]"), ("portHalf", "2.5[mm]"), ("sideHalf", "8[mm]"))])

        def section(title, points):
            plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), title+" plan")
            outline(points, plane, title+" profile")
            return named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="depth")), title)

        launch = section("Tapered launch port", [(0,"-portHalf"), (8,"-portHalf"), (12,-4),
                         (12,4), (8,"portHalf"), (0,"portHalf")])
        sample_end = "sampleLength+12[mm]"
        sample = section("Chamfered sample chamber", [(12,-4), (16,"-sideHalf"), ("sampleLength+8[mm]","-sideHalf"),
                         (sample_end,-4), (sample_end,4), ("sampleLength+8[mm]","sideHalf"), (16,"sideHalf"), (12,4)])
        receiver = section("Tapered receiver port", [(sample_end,-4), ("sampleLength+18[mm]","-portHalf"),
                           ("sampleLength+24[mm]","-portHalf"), ("sampleLength+24[mm]","portHalf"),
                           ("sampleLength+18[mm]","portHalf"), (sample_end,4)])
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[launch, sample, receiver], interior=True)),
              "Conforming sample and ports")
    elif key == "light-guide":
        edit("parameters", rows=[dict(name="rise", expr="20[mm]"),
                                 dict(name="wallReflectance", expr="0.94")])
        plane = edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy"))
        named(plane, "Duct section")
        outline([(0, 0), (12, 0), (20, 1), (48, "rise"), (58, "rise+1[mm]"), (80, "rise+1[mm]"),
                 (80, "rise+13[mm]"), (55, "rise+13[mm]"), (44, "rise+11[mm]"),
                 (17, 9), (10, 6), (0, 6)], plane, "Offset walls")
        named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="8[mm]")), "Guide volume")
    elif key == "splitter":
        edit("parameters", rows=[dict(name="branchOffset", expr="30[mm]"),
                                 dict(name="outerY", expr="branchOffset+3[mm]"),
                                 dict(name="innerY", expr="branchOffset-3[mm]"),
                                 dict(name="bendY", expr="branchOffset-6[mm]")])
        outline([(0, -6), (40, -6), (50, -8), (90, "-branchOffset"), (101, "-outerY"),
                 (180, "-outerY"), (180, "-innerY"), (101, "-innerY"), (92, "-bendY"),
                 (53, -2), (51, 0), (53, 2), (92, "bendY"), (101, "innerY"),
                 (180, "innerY"), (180, "outerY"), (101, "outerY"), (90, "branchOffset"), (50, 8),
                 (40, 6), (0, 6)], title="Twin outlet fluid region")
    elif key == "bushing":
        edit("parameters", rows=[dict(name="shieldRadius", expr="40[mm]"),
                                 dict(name="flareRadius", expr="shieldRadius+14[mm]")])
        outline([(10, -90), ("flareRadius", -90), ("flareRadius", -80), ("shieldRadius", -60),
                 ("shieldRadius", 60), ("flareRadius", 80), ("flareRadius", 90), (10, 90)], title="Insulator section")
    elif key == "cooled-coupon":
        edit("parameters", rows=[dict(name="bias", expr="220[mV]"), dict(name="clampT", expr="293.15[K]"),
                                 dict(name="couponThickness", expr="1[mm]"), dict(name="bathHeight", expr="4[mm]")])
        block_size = dict(w="12[mm]", d="9[mm]", x="2[mm]", y="2[mm]")
        named(edit("insert", parent=geom, kind="geom.block",
                   fields=dict(block_size, z="-couponThickness", h="couponThickness")), "Powered coupon")
        named(edit("insert", parent=geom, kind="geom.block",
                   fields=dict(w="16[mm]", d="13[mm]", h="bathHeight")), "Electrolyte chamber")
    elif key == "vacuum-capsule":
        edit("parameters", rows=[dict(name="capsuleRadius", expr="100[mm]"), dict(name="shieldRadius", expr="200[mm]"),
                                 dict(name="outerRadius", expr="250[mm]"), dict(name="heaterPower", expr="10[W]")])
        shell = edit("insert", parent=geom, kind="geom.sphere", fields=dict(r="outerRadius"))
        gap = edit("insert", parent=geom, kind="geom.sphere", fields=dict(r="shieldRadius"))
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[shell], tools=[gap])), "Cooled vessel")
        named(edit("insert", parent=geom, kind="geom.sphere", fields=dict(r="capsuleRadius")), "Powered capsule")
    elif key == "ceramic-heater":
        edit("parameters", rows=[dict(name="driveVoltage", expr="1[V]")])
        for title, origin, thickness in (("Ceramic A", 0, 10), ("Ceramic B", 10, 20)):
            named(edit("insert", parent=geom, kind="geom.block",
                       fields=dict(x=f"{origin}[mm]", w=f"{thickness}[mm]", d=f"{width}[m]", h=f"{depth}[m]")), title)
    elif key == "foil-heater":
        edit("parameters", rows=[dict(name="bias", expr="1.5[V]"), dict(name="halfTrack", expr="0.8[mm]"),
                                 dict(name="clampT", expr="300[K]"), dict(name="sampling", expr="0.2[s]")])
        pieces = []
        for i in range(5):
            y = 3 + 5*i
            pieces.append(edit("insert", parent=geom, kind="geom.rectangle",
                               fields=dict(x="10[mm]", y=f"{y}[mm]-halfTrack", w="34[mm]", h="2*halfTrack")))
            if i == 4:
                break
            centre = dict(x="10[mm]" if i%2 else "44[mm]", y=f"{y+2.5}[mm]")
            outer = edit("insert", parent=geom, kind="geom.circle",
                         fields=dict(**centre, sector="180", rot="90" if i%2 else "-90", r="2.5[mm]+halfTrack"))
            inner = edit("insert", parent=geom, kind="geom.circle", fields=dict(**centre, r="2.5[mm]-halfTrack"))
            pieces.append(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[outer], tools=[inner])))
        pieces.append(outline([(0,.6), (5,.6), (10,"3[mm]-halfTrack"), (10,"3[mm]+halfTrack"), (5,5.4), (0,5.4)],
                              title="Tapered return pad"))
        pieces.append(outline([(54,20.6), (54,25.4), (49,25.4), (44,"23[mm]+halfTrack"),
                               (44,"23[mm]-halfTrack"), (49,20.6)], title="Tapered supply pad"))
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=pieces, interior=False)),
              "Five-pass foil with circular returns")
    elif key == "copper-link":
        edit("parameters", rows=[dict(name="contactBias", expr="20[mV]"),
                                 dict(name="neckHalfWidth", expr="6[mm]"),
                                 dict(name="bottom", expr="20[mm]-neckHalfWidth"),
                                 dict(name="top", expr="20[mm]+neckHalfWidth")])
        bar = outline([(0, 0), (28, 0), (46, "bottom"), (94, "bottom"), (112, 0), (140, 0),
                       (140, 40), (112, 40), (94, "top"), (46, "top"), (28, 40), (0, 40)], title="Tapered conductor")
        holes = [edit("insert", parent=geom, kind="geom.circle", fields=dict(x=f"{x}[mm]", y="20[mm]", r="5[mm]"))
                 for x in (14, 126)]
        for node, label in zip(holes, ("Ground pad bore", "Live pad bore"), strict=True):
            named(node, label)
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[bar], tools=holes)), "Drilled copper link")
    elif key == "heat-sink":
        edit("parameters", rows=[dict(name="finHeight", expr="26[mm]"), dict(name="tip", expr="6[mm]+finHeight")])
        points = [(0, 0), (80, 0), (80, 6)]
        for x in range(70, 0, -20):
            points.extend([(x+1, 6), (x+1, "tip"), (x-1, "tip"), (x-1, 6)])
        outline([*points, (0, 6)], title="Base and cooling fins")
    elif key == "laminated-spreader":
        edit("parameters", rows=[
            dict(name="connectorClearance", expr="8[mm]"),
            dict(name="slotHalf", expr="connectorClearance/2"),
            dict(name="railLength", expr="48[mm]"),
            dict(name="heaterFlux", expr="1500[W/m^2]"),
            dict(name="tabFilm", expr="80[W/(m^2*K)]"),
        ])
        outline([(0, -8), (8, -8), (12, -12), (40, -12), ("railLength", -10),
                 ("railLength", "-slotHalf"), (35, "-slotHalf"), (33, 0), (35, "slotHalf"),
                 ("railLength", "slotHalf"), ("railLength", 10), (40, 12), (12, 12), (8, 8), (0, 8)],
                title="Tabbed laminate with connector relief")
    elif key == "sensor-carrier":
        edit("parameters", rows=[dict(name="slotHalf", expr="3[mm]"),
                                 dict(name="plateThickness", expr="3[mm]"),
                                 dict(name="ambient", expr="293.15[K]"),
                                 dict(name="peakJaw", expr="343.15[K]")])
        plane = named(edit("insert", parent=geom, kind="geom.workplane", fields=dict(plane="xy")), "Carrier plan")
        outline([(0,-6), (8,-6), (14,-12), (40,-12), (51,-8), (56,-4), (56,4), (51,8),
                 (40,12), (14,12), (8,6), (0,6)], plane, "Tapered plate profile")
        plate = named(edit("insert", parent=geom, kind="geom.extrude", fields=dict(input=[plane], dist="plateThickness")),
                      "Carrier plate")
        web = edit("insert", parent=geom, kind="geom.block", fields=dict(x="18[mm]", y="-slotHalf", z="-1[mm]",
                   w="19[mm]", d="2*slotHalf", h="plateThickness+2[mm]"))
        caps = [edit("insert", parent=geom, kind="geom.cylinder",
                     fields=dict(x=f"{x}[mm]", z="-1[mm]", r="slotHalf", h="plateThickness+2[mm]")) for x in (18,37)]
        tool = named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[web, *caps], interior=False)),
                     "Rounded cable opening tool")
        slotted = named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[plate], tools=[tool])),
                        "Slotted carrier")
        seat = named(edit("insert", parent=geom, kind="geom.cylinder",
                          fields=dict(x="48[mm]", z="plateThickness", r="4[mm]", h="4[mm]")), "Sensor seat")
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[slotted, seat], interior=False)),
              "Machined carrier")
    elif key == "clamped-thermal-joint":
        edit("parameters", rows=[dict(name="jointHalf", expr="4[mm]"),
                                 dict(name="jointResistance", expr="0.0002[m^2*K/W]")])
        spreader = outline([(0,-2.5), (5,-2.5), (8,-9), (18,-9), (24,-6), (30,"-jointHalf"),
                            (30,"jointHalf"), (24,6), (18,9), (8,9), (5,2.5), (0,2.5)], title="Module spreader profile")
        holes = [edit("insert", parent=geom, kind="geom.circle", fields=dict(x="14[mm]", y=f"{y}[mm]", r="1.75[mm]"))
                 for y in (-4.5, 4.5)]
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[spreader], tools=holes)),
              "Drilled aluminium spreader")
        outline([(30,"-jointHalf"), (36,-7), (53,-12), (60,-12), (60,-5), (53,-5), (50,-2.5),
                 (50,2.5), (53,5), (60,5), (60,12), (53,12), (36,7), (30,"jointHalf")],
                title="Forked copper cold rail adapter")
        finalizer = next(node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "geom.finalize")
        edit("configure", node=finalizer, fields=dict(action="none"))
    elif key == "bracket":
        edit("parameters", rows=[dict(name="reliefRadius", expr="12[mm]")])
        plate = outline([(0, 0), (24, 0), (102, 30), (120, 30), (120, 50), (102, 50), (24, 80), (0, 80)], title="Tapered side plate")
        holes = [edit("insert", parent=geom, kind="geom.circle",
                      fields=dict(x=f"{x}[mm]", y=f"{y}[mm]", r=r))
                 for x, y, r in ((12, 15, "5[mm]"), (12, 65, "5[mm]"), (49, 40, "reliefRadius"))]
        for node, label in zip(holes, ("Lower fixing", "Upper fixing", "Relief bore"), strict=True):
            named(node, label)
        named(edit("insert", parent=geom, kind="geom.difference", fields=dict(input=[plate], tools=holes)), "Drilled bracket")
    elif key == "vented-source-cavity":
        edit("parameters", rows=[dict(name="chamberDamping", expr="4[1/m]"),
                                 dict(name="volumeInjection", expr="0.02[1/s]")])
        chamber = outline([(0,-42), (130,-42), (160,-28), (180,-28), (180,35),
                           (152,55), (25,55), (0,32)], title="Tapered chamber")
        vent = outline([(180,14), (202,14), (218,16), (235,16), (235,30),
                        (218,30), (202,32), (180,32)], title="Offset vent")
        named(edit("insert", parent=geom, kind="geom.union", fields=dict(input=[chamber, vent], interior=True)),
              "Chamber and vent with shared section")
    elif key == "lined-silencer":
        edit("parameters", rows=[dict(name="pipeRadius", expr="18[mm]"),
                                 dict(name="chamberRadius", expr="52[mm]"),
                                 dict(name="linerResistance", expr="700[Pa*s/m]")])
        outline([(0, 0), ("pipeRadius", 0), ("pipeRadius", 55), ("chamberRadius", 100),
                 ("chamberRadius", 245), ("pipeRadius", 295), ("pipeRadius", 380), (0, 380)], title="Air passage")
    elif key == "silencer":
        edit("parameters", rows=[dict(name="chamberHalfHeight", expr="60[mm]")])
        outline([(0, -20), (150, -20), (150, "-chamberHalfHeight"), (450, "-chamberHalfHeight"),
                 (450, -20), (600, -20), (600, 20), (450, 20), (450, "chamberHalfHeight"),
                 (150, "chamberHalfHeight"), (150, 20), (0, 20)], title="Duct and expansion chamber")
    elif depth:
        edit("insert", parent=geom, kind="geom.block",
             fields={"w": f"{length}[m]", "d": f"{width}[m]", "h": f"{depth}[m]"})
    else:
        rectangle = edit("insert", parent=geom, kind="geom.rectangle",
                         fields={"w": f"{length}[m]", "h": f"{width}[m]"})
        if key == "circuit":
            conductor = edit("insert", parent=geom, kind="geom.rectangle",
                             fields={"x": "90[mm]", "y": "90[mm]", "w": "20[mm]", "h": "20[mm]"})
            edit("insert", parent=geom, kind="geom.union", fields={"input": [rectangle, conductor]})
    build = call("construct", target=geom, base=call("snapshot")["revision"], attempt=uid())
    edit("prepare", build=build["build"])
    edit("interface", kind=interface)
    if key in ("gel-cassette", "tracer-conversion"):
        edit("interface", kind="tds", second_species=True)
    if key in ("sleeve-cell", "cooled-coupon"):
        edit("interface", kind="ht")
        edit("interface", kind="mp.ech")
    if key in ("gas-mixer", "ion-throat"):
        edit("interface", kind="tds")
    if key == "thermal-flexure":
        edit("interface", kind="solid")
        edit("interface", kind="mp.te")
    if key in ("cold-plate", "oil-heater", "conjugate-plate", "capillary-jacket", "buoyant-cavity"):
        edit("interface", kind="ht")
        edit("interface", kind="mp.nitf")
    if key in ("copper-link", "foil-heater", "ceramic-heater", "pulsed-annular-heater", "pulsed-resistive-joint",
               "graded-contact-pad", "ring-contact-feedback"):
        edit("interface", kind="ec")
        edit("interface", kind="mp.jh")
    if key in ("circuit", "gapped-core"):
        edit("interface", kind="cir")
    if key == "induction-sleeve":
        edit("interface", kind="ht")
        edit("interface", kind="mp.ih")
    edit("interface", kind={"vibrating-cover": "eigen", "solar-trough": "raytrace", "twin-driver": "freq", "gapped-core": "freq",
                            "instrument-fork": "freq", "spectrum": "raytrace", "light-guide": "raytrace",
                            "led-condenser": "raytrace", "turbidity-monitor": "raytrace", "duct": "freq", "duct-pulse": "time", "silencer": "freq",
                            "lined-silencer": "freq", "vented-source-cavity": "freq", "gel-cassette": "time", "pulse-latch": "time",
                            "foil-heater": "time", "pulsed-annular-heater": "time", "pulsed-resistive-joint": "time",
                            "graded-contact-pad": "time", "species-decay": "time", "sensor-carrier": "time",
                            "sleeve-pulse": "time", "tank-release": "time", "induction-sleeve": "freq",
                            "plastic-tensile-coupon": "time"}.get(key, "stationary"))
    study = call("science", base=call("snapshot")["revision"])["study"]

    def ends(x):
        return [item["number"] for item in build["entities"]["boundary"]
                if max(abs(item["bounds"][i] - x) for i in (0, 3)) < 1e-9]

    if key in ("sleeve-pulse", "elastomer-bushing", "pulsed-annular-heater", "induction-sleeve", "plastic-tensile-coupon"):
        edges = build["entities"]["boundary"]
        left, right = [[edge["number"] for edge in edges if
                        max(abs(edge["bounds"][i]-position) for i in (1, 4)) < 1e-9] for position in (0., length)]
        require(len(left) == len(right) == 1, "tutorial-topology")
    elif key == "ring-contact-feedback":
        left, right = ends(.020), ends(.045)
        require(len(left) == len(right) == 1 and len(build["entities"]["domain"]) == 2, "tutorial-topology")
    elif key == "gel-cassette":
        left, right = ends(0), ends(length*1000)
        require(len(left) == len(right) == len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key == "capillary-jacket":
        edit("configure-flow", formulation="stokes")
        domains = build["entities"]["domain"]
        coolant = [d["number"] for d in domains if abs(d["bounds"][3]-width) < 1e-9]
        sleeve = [d["number"] for d in domains if d["number"] not in coolant]
        faces = build["entities"]["boundary"]
        feed, drain = [[face["number"] for face in faces if face["up"] == coolant and
                        max(abs(face["bounds"][i]-position) for i in (1, 4)) < 1e-9] for position in (0., length)]
        bore = ends(.004)
        require(len(coolant) == len(sleeve) == len(feed) == len(drain) == len(bore) == 1, "tutorial-topology")
    elif key == "conjugate-plate":
        domains = build["entities"]["domain"]
        water = [d["number"] for d in domains if d["bounds"][5] > .0039]
        solid = [d["number"] for d in domains if d["number"] not in water]
        require(len(water) == 1 and len(solid) >= 1, "tutorial-topology")
        faces = build["entities"]["boundary"]
        left = [n for n in ends(0) if faces[n-1]["up"] == water]
        right = [n for n in ends(length) if faces[n-1]["up"] == water]
        underside = [face["number"] for face in faces if max(abs(face["bounds"][i]+.002) for i in (2,5)) < 1e-9]
        require(len(left) == len(right) == len(underside) == 1, "tutorial-topology")
    elif key == "cyclone":
        left = ends(-.022)
        right = [face["number"] for face in build["entities"]["boundary"]
                 if max(abs(face["bounds"][i] - .026) for i in (2, 5)) < 1e-9]
        require(len(left) == len(right) == len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key == "sleeve-cell":
        jacket = ends(.005)
        anode = [e["number"] for e in build["entities"]["boundary"] if e["bounds"][3] < .00499]
        require(len(anode) == 2*len(flank)-1 and len(jacket) == len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key == "pressure-adapter":
        bore = ends(.01)
        datum = [e["number"] for e in build["entities"]["boundary"]
                 if max(abs(e["bounds"][i]) for i in (1,4)) < 1e-9]
        require(len(bore) == len(datum) == 1 and len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key in ("metering-sleeve", "oil-heater", "ion-throat"):
        if key != "ion-throat":
            edit("configure-flow", formulation="stokes")
        def ports(y):
            return [e["number"] for e in build["entities"]["boundary"]
                    if max(abs(e["bounds"][i]-y) for i in (1,4)) < 1e-9]
        feed, drain = ports(0), ports(length)
        require(len(feed) == len(drain) == 1 and len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key == "solar-trough":
        walls = [f for f in build["entities"]["boundary"] if f["bounds"][5] - f["bounds"][2] > .01999]
        facets = [f["number"] for f in walls if f["bounds"][4] < .019]
        aperture = [f["number"] for f in walls if f["bounds"][1] > .03199]
        strip = [f["number"] for f in walls if f["bounds"][1] > .02199 and f["bounds"][4] < .02301]
        active = [f["number"] for f in walls if f["number"] in strip and f["bounds"][4] < .02201]
        require(len(facets) == 16 and len(strip) == 4 and len(aperture) == len(active) == 1,
                "tutorial-topology")
    elif key == "gas-mixer":
        left, right = ends(0), ends(length)
        require(len(left) == 2 and len(right) == 1, "tutorial-topology")
        upper = [f["number"] for f in build["entities"]["boundary"] if f["number"] in left and f["bounds"][1] > 0]
        require(len(upper) == 1, "tutorial-topology")
    elif key == "instrument-fork":
        left, right = ends(0), ends(length)
        require(len(left) == 2 and len(right) == len(build["entities"]["domain"]) == 1, "tutorial-topology")
    elif key == "twin-driver":
        faces = build["entities"]["boundary"]
        pistons = [f["number"] for f in faces if max(abs(f["bounds"][i]-.082) for i in (2,5)) < 1e-8]
        sphere = [f["number"] for f in faces if f["bounds"][3]-f["bounds"][0] > .45]
        require(len(build["entities"]["domain"]) == 1 and len(pistons) == 2 and len(sphere) == 1, "tutorial-topology")
    elif key == "gapped-core":
        require(len(build["entities"]["domain"]) == 3, "tutorial-topology")
    elif key == "drive-shaft":
        require(len(build["entities"]["domain"]) == 1 and len(build["entities"]["boundary"]) == 54, "tutorial-topology")
    elif key == "pot-magnet":
        require(len(build["entities"]["domain"]) == 4, "tutorial-topology")
    elif key == "bushing":
        left = ends(.01)
        right = [edge["number"] for edge in build["entities"]["boundary"] if edge["bounds"][0] > .0399]
        require(len(left) == 1 and len(right) == 5, "tutorial-topology")
    elif key == "cooled-coupon":
        faces = build["entities"]["boundary"]
        terminals = [[face for face in faces if max(abs(face["bounds"][i]-z) for i in (2, 5)) < 1e-9]
                     for z in (-.001, .004)]
        shared = [face["number"] for face in faces if len(face["up"]) == 2]
        require(all(len(side) == 1 for side in terminals) and len(shared) == 1
                and len(build["entities"]["domain"]) == 2, "tutorial-topology")
        (coupon,), (bath,) = terminals
    elif key == "vacuum-capsule":
        require(len(build["entities"]["domain"]) == 2 and len(build["entities"]["boundary"]) == 3,
                "tutorial-topology")
    elif key == "lined-silencer":
        edges = build["entities"]["boundary"]
        left = [edge["number"] for edge in edges if max(abs(edge["bounds"][i]) for i in (1, 4)) < 1e-9]
        right = [edge["number"] for edge in edges if max(abs(edge["bounds"][i]-length) for i in (1, 4)) < 1e-9]
        lined = [edge["number"] for edge in edges if edge["bounds"][0] > .0519]
        require(len(left) == len(right) == len(lined) == 1, "tutorial-topology")
    else:
        left, right = ends(0), ends(length)
        require(len(left) == 1 and len(right) == (2 if key in ("splitter", "laminated-spreader", "clamped-thermal-joint") else 1),
                "tutorial-topology")

    def assign(kind, numbers, variant=None, library=None, **fields):
        return edit("assign", kind=kind, build=build["build"], numbers=numbers,
                    fields=fields, variant=variant, library=library)

    if key == "vibrating-cover":
        edit("parameters", rows=[dict(name="coverThickness", expr="1[mm]")])
        named(assign("material", [1], E="70[GPa]", nu=".33", rho="2700[kg/m^3]"), "Aluminum sheet")
        assign("shell.section", [], h="coverThickness")
        named(assign("shell.clamped", left), "Mounting flange clamp")
        edit("configure-eigen", study=study, modes=4, analysis="modal", shift="0[Hz]")
    elif key == "offset-sensor-arm":
        named(assign("material", [1], E="70[GPa]", nu=".33", rho="2700[kg/m^3]"), "Aluminum arm")
        assign("beam.section", [], A="96[mm^2]", I2="1152[mm^4]", I3="512[mm^4]", J="1210[mm^4]",
               kappa="5/6", nx="0", ny="1", nz="0")
        named(assign("beam.fixed", left), "Instrument panel clamp")
        named(assign("beam.tip", right, Fx="0", Fy="-sensorLoad", Fz="0", Mx="sensorLoad*sensorOffset", My="0", Mz="0"),
              "Equivalent sensor load")
    elif key == "loaded-sensor-rail":
        rail = [d["number"] for d in sorted(build["entities"]["domain"], key=lambda d: d["bounds"][0])]
        named(assign("material", rail, E="70[GPa]", nu=".27", rho="2700[kg/m^3]"), "Aluminum rail")
        assign("beam.section", [], A="100[mm^2]", I2="833[mm^4]", I3="833[mm^4]", J="1406[mm^4]",
               kappa="5/6", nx="0", ny="1", nz="0")
        named(assign("beam.fixed", left), "Rail clamp")
        named(assign("beam.line_load", rail[:1], qx="30[N/m]", qy="-12[N/m]", qz="0"), "Near-end loading")
        named(assign("beam.line_load", rail[2:], qx="-20[N/m]", qy="farSideLoad", qz="0"), "Far-end loading")
    elif key == "cooled-coupon":
        for terminal, conductivity, label in ((coupon, "2[S/m]", "Coupon material"),
                                               (bath, "20[S/m]", "Electrolyte material")):
            named(assign("material", terminal["up"], sigma=conductivity, k="1[W/(m*K)]",
                         rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]"), label)
        assign("cd.electrode", coupon["up"])
        named(assign("cd.epot", [coupon["number"]], phis0="bias"), "Coupon terminal")
        named(assign("cd.pot", [bath["number"]], phil0="0[V]"), "Electrolyte reference")
        named(assign("cd.ies", shared, "bv", Eeq="0[V]", i0="20[A/m^2]", aa=".5", ac=".5", T="298.15[K]"),
              "Coupon activation")
        named(assign("ht.temperature", [coupon["number"], bath["number"]], T0="clampT"), "Cooling clamps")
        assign("mp.ech", [], "stack")
        edit("configure-solver", study=study, interface="cd", nonlinear=1e-11)
    elif key == "sleeve-cell":
        named(assign("material", [1], sigma="5[S/m]", k="0.6[W/(m*K)]", rho="1000[kg/m^3]",
                     Cp="4180[J/(kg*K)]"), "Constant-property electrolyte")
        named(assign("cd.pot", jacket, phil0="0[V]"), "Reference sleeve")
        named(assign("cd.es", anode, "bv", phis="drive", Eeq="0[V]", i0="50[A/m^2]", aa=".5", ac=".5",
                     T="298.15[K]"), "Twin-land anode")
        named(assign("ht.temperature", jacket, T0="jacketT"), "Cooled jacket")
    elif key == "ion-throat":
        named(assign("material", [1], sigma="5[S/m]"), "Supporting electrolyte")
        named(assign("cd.pot", feed, phil0="0[V]"), "Reservoir reference")
        named(assign("cd.pot", drain, phil0="bias"), "Applied bias")
        named(assign("tds.conc", feed, c0="1[mol/m^3]"), "Dilute reservoir")
        named(assign("tds.conc", drain, c0="2[mol/m^3]"), "Concentrated reservoir")
        assign("tds.tp", [], "migration", D="diffusivity", z="-1", Tm="bathT")
    elif key == "pressure-adapter":
        named(assign("material", [1], E="200[GPa]", nu=".3", rho="7850[kg/m^3]"), "Steel")
        named(assign("solid.disp", datum, "y", uy="0"), "Axial datum")
        named(assign("solid.bload", bore, "pressure", p="borePressure"), "Bore pressure")
    elif key == "oil-heater":
        band = ends(.006)
        require(len(band) == 1, "tutorial-topology")
        edit("define", kind="func.interp", name="oilViscosity", argument="temperature",
             argument_unit="K", output_unit="Pa*s",
             table=[dict(x="295[K]", y=".075[Pa*s]"), dict(x="300[K]", y=".065[Pa*s]"),
                    dict(x="310[K]", y=".045[Pa*s]"), dict(x="320[K]", y=".033[Pa*s]")])
        named(assign("material", [1], rho="870", mu=".065", k=".135", Cp="1900"), "Oil at inlet conditions")
        named(assign("spf.inlet", feed, "pressure", p0="drive"), "Oil supply")
        named(assign("spf.outlet", drain, "normal", p0="0[Pa]"), "Oil return")
        named(assign("ht.temperature", feed, T0="300[K]"), "Incoming oil")
        named(assign("ht.init", [], T0="300[K]"), "Oil initially at 300 K")
        named(assign("ht.heatflux", band, "general", q0="wallFlux"), "Heated band")
    elif key == "metering-sleeve":
        assign("material", [1], rho="870[kg/m^3]", mu="0.06[Pa*s]")
        named(assign("spf.inlet", feed, "pressure", p0="drive"), "Supply")
        named(assign("spf.outlet", drain, "normal", p0="0[Pa]"), "Return")
    elif key == "solar-trough":
        assign("optics.medium", [], n="1", scattering="0[1/m]", g="0")
        named(assign("optics.surfsrc", aperture, power="1.6[W]"), "Parallel illumination")
        named(assign("optics.finish", facets, "mirror", R="mirrorR"), "Faceted mirror")
        named(assign("optics.finish", strip, "absorber"), "Black receiver")
        named(assign("optics.detector", active, "incident"), "Active underside")
        edit("configure-optics", study=study, packets=48000, batches=12, seed=1, threads=2,
             mesh_size=4, grid=[100, 40, 4], lines=[
                 dict(wavelength_nm=450, weight=.6, absorption_per_m=0),
                 dict(wavelength_nm=630, weight=.4, absorption_per_m=0),
             ])
    elif key == "gas-mixer":
        assign("material", [1], rho="1.2", mu="1.8e-5[Pa*s]")
        assign("spf.inlet", left, "pressure", p0="feedPressure")
        assign("spf.outlet", right, p0="0[Pa]")
        assign("tds.tp", [], "flow_supg", D="diffusivity")
        assign("tds.conc", upper, c0="tracer")
        assign("tds.conc", [n for n in left if n not in upper], c0="0")
        assign("tds.outflow", right)
    elif key == "tank-release":
        named(assign("material", [1], rho="1000[kg/m^3]", mu="0.001[Pa*s]"), "Water")
        edit("flow-backend", study=study, backend="openfoam", version="14", processes=1, cell_size_m=.010,
             numerics=dict(linear_tolerance=1e-9, linear_iterations=500, pressure_correctors=3),
             free_surface=dict(liquid_width=.120, liquid_height=.120, gas_density=1.2,
                               gas_viscosity=1.8e-5, surface_tension=.072, gravity=9.81))
        edit("configure-time", study=study, interval="30[ms]", outputs=5, substeps=30, bdf="1")
    elif key == "ring-contact-feedback":
        pair, = (node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "pair.identity")
        table = edit("define", kind="func.interp", name="ringResistance", argument="temperature", argument_unit="K",
                     output_unit="ohm*m^2", table=[dict(x="295[K]", y="0.0001125[ohm*m^2]"),
                                                  dict(x="345[K]", y="0.0004875[ohm*m^2]")])
        named(table, "Ring resistance")
        edit("configure", node=pair, fields=dict(electrical_resistance="ringResistance(T)"))
        named(pair, "Cylindrical contact")
        domains = [item["number"] for item in build["entities"]["domain"]]
        named(assign("material", domains, sigma="80[S/m]", k="1[W/(m*K)]",
                     rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]"), "Illustrative conductive rings")
        named(assign("ec.ground", left), "Inner terminal")
        named(assign("ec.pot", right, V0="1.15[V]"), "Outer terminal")
        named(assign("ht.init", [], T0="300[K]"), "Initial ring temperature")
        named(assign("ht.temperature", left+right, T0="300[K]"), "Radial temperature clamps")
    elif key == "graded-contact-pad":
        domains = build["entities"]["domain"]
        require(len(domains) == 2, "tutorial-topology")
        pair, = (node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "pair.identity")
        edit("configure", node=pair, fields=dict(electrical_resistance="0.0015[ohm*m^2]",
                                                rth="0.002[m^2*K/W]", source_heat_fraction="0.7"))
        named(pair, "Resistive pad contact")
        named(assign("material", [item["number"] for item in domains], sigma="10[S/m]", k="8[W/(m*K)]",
                     rho="2000[kg/m^3]", Cp="800[J/(kg*K)]"), "Illustrative conductive pad")
        for table, label, points in (("leftBias", "Left Bias", ((0, 0), (1, 2), (2, 1), (4, -1))),
                                     ("rightBias", "Right Bias", ((0, 0), (1, -1), (3, 3), (4, 0)))):
            node = edit("define", kind="func.interp", name=table, argument="time", argument_unit="s",
                        output_unit="V", table=[dict(x=f"{t}[s]", y=f"{v}[V]") for t, v in points])
            named(node, label)
        named(assign("ec.pot", left, V0="leftBias(t)*(1+gradeAmplitude*cos(pi*y/20[mm]))"), "Graded electrode")
        named(assign("ec.pot", right, V0="rightBias(t)"), "Uniform electrode")
        named(assign("ht.init", [], T0="300[K]"), "Initial pad temperature")
        named(assign("ht.temperature", left+right, T0="300[K]"), "Isothermal electrode clamps")
        edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
    elif key == "pulsed-resistive-joint":
        pad, return_block = sorted(build["entities"]["domain"], key=lambda d: d["bounds"][0])
        require(len(left) == len(right) == 1, "tutorial-topology")
        pair, = (node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "pair.identity")
        edit("configure", node=pair, fields=dict(electrical_resistance="contactResistance",
                                                rth="contactThermalResistance",
                                                source_heat_fraction="0.65"))
        named(pair, "Pad contact")
        named(assign("material", [pad["number"]], sigma="16[S/m]", k="2[W/(m*K)]",
                     rho="1600[kg/m^3]", Cp="1000[J/(kg*K)]"), "Illustrative conductive pad")
        named(assign("material", [return_block["number"]], sigma="32[S/m]", k="5[W/(m*K)]",
                     rho="2000[kg/m^3]", Cp="800[J/(kg*K)]"), "Illustrative return block material")
        edit("define", kind="func.interp", name="contactPulse", argument="time", argument_unit="s", output_unit="V",
             table=[dict(x=f"{time}[s]", y=value) for time, value in (
                 (0, "0[V]"), (1, "peakDrive"), (2, "peakDrive"), (3, "0[V]"), (4, "0[V]"))])
        table = next(row["node"] for row in call("snapshot")["nodes"] if row["kind"] == "func.interp")
        named(table, "Contact voltage pulse")
        named(assign("ec.pot", left, V0="contactPulse(t)"), "Pulsed terminal")
        named(assign("ec.ground", right), "Return terminal")
        named(assign("ht.init", [], T0="clampT"), "Initial solid temperature")
        named(assign("ht.temperature", left+right, T0="clampT"), "Isothermal clamps")
        edit("configure-time", study=study, interval="1[s]", outputs=4, substeps=1, bdf="2")
    elif key == "pulsed-annular-heater":
        named(assign("material", [1], sigma="2500[S/m]", k="14[W/(m*K)]", rho="3800[kg/m^3]",
                     Cp="750[J/(kg*K)]"), "Illustrative conductive ceramic")
        edit("define", kind="func.interp", name="heaterVoltage", argument="time", argument_unit="s", output_unit="V",
             table=[dict(x=f"{time}[s]", y=value) for time, value in (
                 (0, "0[V]"), (.2, "peakVoltage"), (.6, "peakVoltage"), (.8, "0[V]"), (1.6, "0[V]"))])
        table = next(row["node"] for row in call("snapshot")["nodes"] if row["kind"] == "func.interp")
        named(table, "Annular heater drive")
        named(assign("ec.pot", left, V0="heaterVoltage(t)"), "Pulsed terminal")
        named(assign("ec.ground", right), "Return terminal")
        named(assign("ht.init", [], T0="295.15[K]"), "Initial ceramic temperature")
        named(assign("ht.temperature", left + right, T0="295.15[K]"), "Isothermal terminal clamps")
        edit("configure-time", study=study, interval=".1[s]", outputs=16, substeps=2, bdf="2")
    elif key == "induction-sleeve":
        named(assign("material", [1], mur="1", sigma="4e6[S/m]", k="18[W/(m*K)]",
                     rho="7700[kg/m^3]", Cp="460[J/(kg*K)]"), "Illustrative nonmagnetic alloy")
        outer_wall = [edge["number"] for edge in edges if edge["bounds"][0] >= .009999]
        require(len(outer_wall) == 3 and len(build["entities"]["domain"]) == 1, "tutorial-topology")
        named(assign("mf.pot", outer_wall, A0="wallPotential"), "Driven outer wall")
        named(assign("mf.pmc", left + right), "Magnetically natural end edges")
        named(assign("ht.temperature", left + right, T0="300[K]"), "Isothermal clamps")
        edit("configure-frequency", study=study, frequencies=[".5[kHz]", "2[kHz]", "8[kHz]"])
    elif key == "seating-shoe":
        pair, = [node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "pair.identity"]
        named(pair, "Seat and shoe pair")
        seat, shoe = sorted(build["entities"]["domain"], key=lambda row: row["bounds"][0])
        named(assign("material", [seat["number"]], E="180[MPa]", nu=".25", rho="1250[kg/m^3]"), "Seat polymer")
        named(assign("material", [shoe["number"]], E="70[MPa]", nu=".27", rho="1050[kg/m^3]"), "Replaceable shoe polymer")
        named(assign("solid.fixed", left), "Fixed seat")
        named(assign("solid.disp", right, "xy", ux="-clampTravel", uy="0[m]"), "Guided shoe travel")
    elif key == "plastic-tensile-coupon":
        named(assign("material", [1], E="190[GPa]", nu=".3", rho="7900[kg/m^3]"), "Illustrative ductile steel")
        assign("solid.plastic", [1], yield_stress="210[MPa]", hardening="1.5[GPa]", end_plastic_strain=".02")
        axis = ends(0)
        require(len(axis) == 1, "tutorial-topology")
        named(assign("solid.disp", axis, "x", ux="0[m]"), "Radial regularity")
        named(assign("solid.fixed", left), "Fixed grip")
        edit("define", kind="func.interp", name="couponTravel", argument="time", argument_unit="s", output_unit="m",
             table=[dict(x="0[s]", y="0[m]"), dict(x=".5[s]", y="peakTravel"), dict(x="1[s]", y="0[m]")])
        named(assign("solid.disp", right, "y", uy="couponTravel(t)"), "Moving grip")
        edit("configure-dynamics", study=study, interval=".125[s]", outputs=8, substeps=2)
        edit("configure-solver", study=study, interface="solid", nonlinear=1e-7, limit=55)
    elif key == "elastomer-bushing":
        named(assign("material", [1], E="1.2[MPa]", nu=".34", rho="1100[kg/m^3]"), "Illustrative compressible elastomer")
        edit("configure-solid", kinematics="finite-axisymmetric", finite_material="neo-hookean")
        edit("configure-solver", study=study, interface="solid", load_increments=6)
        named(assign("solid.fixed", left), "Bonded mounting seat")
        named(assign("solid.bload", right, "force", Fx="0[Pa]", Fy="-compressiveTraction"), "Uniform axial compression")
    elif key == "sleeve-pulse":
        named(assign("material", [1], E="2.5[MPa]", nu="0", rho="1000[kg/m^3]"), "Illustrative compliant sleeve")
        named(assign("solid.fixed", left), "Fixed sleeve base")
        edit("define", kind="func.interp", name="sleeveTraction", argument="time", argument_unit="s", output_unit="Pa",
             table=[dict(x=f"{time}[ms]", y=value) for time, value in (
                 (0, "0[Pa]"), (4, "peakTraction"), (6, "peakTraction"), (10, "0[Pa]"), (12, "0[Pa]"))])
        named(assign("solid.bload", right, "force", Fx="0[Pa]", Fy="sleeveTraction(t)"), "Axial traction pulse")
        edit("configure-dynamics", study=study, interval="1[ms]", outputs=12, substeps=3)
    elif key == "pulse-latch":
        bores = [face["number"] for face in build["entities"]["boundary"]
                 if .0032 <= face["bounds"][0] and face["bounds"][3] <= .0068
                 and max(abs(face["bounds"][1]), abs(face["bounds"][4])) <= .007
                 and face["bounds"][5] - face["bounds"][2] > .002]
        require(len(bores) == 8 and len(build["entities"]["domain"]) == 1, "tutorial-topology")
        named(assign("material", [1], E="70[GPa]", nu=".33", rho="2700[kg/m^3]"), "Isotropic aluminium")
        named(assign("solid.fixed", bores), "Fixed mounting bores")
        named(assign("solid.damp", [1], alpha="180[1/s]", beta="2e-6[s]"), "Rayleigh damping")
        edit("define", kind="func.interp", name="actuatorPulse", argument="time", argument_unit="s", output_unit="N",
             table=[dict(x=f"{time}[ms]", y=value) for time, value in (
                 (0, "0[N]"), (.3, "-pulsePeak"), (.5, "-pulsePeak"), (.8, "0[N]"), (3.2, "0[N]"))])
        named(assign("solid.bload", right, "total", Ftx="0", Fty="0", Ftz="actuatorPulse(t)"), "Actuator pulse")
        edit("configure-dynamics", study=study, interval="0.2[ms]", outputs=16, substeps=4)
    elif key == "instrument-fork":
        named(assign("material", [1], E="70[GPa]", nu=".33", rho="2700[kg/m^3]"), "Isotropic aluminium")
        named(assign("solid.fixed", left), "Clamped feet")
        named(assign("solid.bload", right, "force", Fx="0", Fy="0", Fz="load"), "Shaker traction")
        named(assign("solid.damp", [1], alpha="alphaR", beta="betaR"), "Rayleigh damping")
        edit("configure-frequency", study=study,
             frequencies=[f"{f}[Hz]" for f in (250, 380, 450, 475, 485, 495, 510, 550, 620)])
    elif key == "thermal-flexure":
        def rail(y):
            faces = [face["number"] for face in build["entities"]["boundary"]
                     if max(abs(face["bounds"][i]-y) for i in (1, 4)) < 1e-9]
            require(len(faces) == 1, "tutorial-topology")
            return faces
        assign("material", [1], E="70[GPa]", nu="0.33", alpha="23e-6[1/K]", k="205", rho="2700", Cp="900")
        assign("solid.fixed", left)
        assign("ht.temperature", rail(.004), T0="railT")
        assign("ht.temperature", rail(-.004), T0="mountT")
        assign("mp.te", [], Tref="mountT")
    elif key == "cold-plate":
        heated = [f["number"] for f in build["entities"]["boundary"]
                  if f["bounds"][0] > .0105 and f["bounds"][3] < .0255]
        require(len(heated) == 12, "tutorial-topology")
        assign("material", [1], library="Water, liquid")
        assign("spf.inlet", left, U0="waterSpeed")
        assign("spf.outlet", right, p0="0[Pa]")
        assign("ht.temperature", left, T0="293.15[K]")
        assign("ht.heatflux", heated, variant="general", q0="finFlux")
    elif key == "twin-driver":
        assign("material", [1], library="Air")
        assign("acpr.nacc", pistons, an="accel")
        assign("acpr.swr", sphere, x0="0", y0="0", z0="0")
        assign("acpr.efc", sphere, px="0", py="0", pz="2[m]")
        edit("configure-frequency", study=study, frequencies=[f"{f}[Hz]" for f in (400, 700, 1000)])
    elif key == "pin-insert":
        centre = [face["number"] for face in build["entities"]["boundary"]
                  if abs((face["bounds"][0]+face["bounds"][3])/2-.021) < 1e-9
                  and abs(face["bounds"][1]+face["bounds"][4]) < 1e-9
                  and face["bounds"][5]-face["bounds"][2] > .0059]
        require(len(centre) == 1, "tutorial-topology")
        named(assign("material", [1], library="Water, liquid"), "Coolant")
        named(assign("spf.inlet", left, U0="inflow"), "Supply port")
        named(assign("spf.outlet", right, p0="0[Pa]"), "Return port")
        named(assign("spf.wall", centre, "noslip"), "Centre pin")
        edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=.00105)
    elif key == "square-duct-rans":
        named(assign("material", [1], rho="1000[kg/m^3]", mu="0.001[Pa*s]"), "Coolant at constant properties")
        named(assign("spf.inlet", left, U0="4[m/s]"), "Supply port")
        named(assign("spf.outlet", right, p0="0[Pa]"), "Return port")
        edit("configure-flow", formulation="rans", turbulence=dict(closure="k_epsilon", intensity=.05, length_rule="hydraulic"))
        edit("flow-backend", study=study, backend="openfoam", version="14", processes=2,
             distribution=dict(nx=160, ny=20, nz=20, expansion_y=1.05, expansion_z=1.05),
             numerics=dict(iterations=1200, residual_tolerance=1e-6, relaxation=.7))
    elif key == "capillary-jacket":
        named(assign("mp.nitf", coolant, "conjugate"), "Heat transfer through sleeve and coolant")
        named(assign("material", coolant, rho="1000[kg/m^3]", mu=".01[Pa*s]", k=".6[W/(m*K)]",
                     Cp="4200[J/(kg*K)]"), "Coolant")
        named(assign("material", sleeve, rho="2700[kg/m^3]", k="1.2[W/(m*K)]", Cp="900[J/(kg*K)]"), "Sleeve")
        named(assign("spf.inlet", feed, "pressure", p0="drivePressure"), "Coolant feed")
        named(assign("spf.outlet", drain, p0="0[Pa]"), "Coolant return")
        named(assign("ht.temperature", feed, T0="300[K]"), "Feed temperature")
        named(assign("ht.heatflux", bore, "general", q0="boreHeatFlux"), "Heat entering the bore")
    elif key == "conjugate-plate":
        assign("mp.nitf", water, "conjugate")
        named(assign("material", water, library="Water, liquid"), "Coolant")
        named(assign("material", solid, k="200[W/(m*K)]", rho="2700[kg/m^3]", Cp="900[J/(kg*K)]"),
              "Aluminium plate and fins")
        named(assign("spf.inlet", left, U0="flowSpeed"), "Coolant inlet")
        named(assign("spf.outlet", right, p0="0[Pa]"), "Coolant outlet")
        named(assign("ht.temperature", left, T0="300[K]"), "Supply temperature")
        named(assign("ht.heatflux", underside, "general", q0="bottomFlux"), "Heat input on underside")
        edit("configure-solver", study=study, interface="spf", linear="iterative", method="BiCGStabl")
    elif key == "cyclone":
        named(assign("material", [1], rho="1.2[kg/m^3]", mu="1.8e-5[Pa*s]"), "Air at constant density")
        named(assign("spf.inlet", left, U0="inflow"), "Tangential inlet")
        named(assign("spf.outlet", right, p0="0[Pa]"), "Axial outlet")
        edit("configure-solver", study=study, interface="spf", linear="iterative", method="BiCGStabl")
        edit("configure-trace", release=dict(mode="line", first=[-.018, .0055, .013], last=[-.018, .0085, .013],
                                             count=9, distribution="uniform", pulses=1, seed=0, period=1,
                                             duration=3, step=.004,
                                             inertia=dict(relaxation_s=.01, initial_slip_m_s=[0., 0., 0.])))
    elif key == "settling-duct":
        named(assign("material", [1], rho="1.2[kg/m^3]", mu="1.8e-5[Pa*s]"), "Air at constant density")
        named(assign("spf.inlet", left, U0="1[mm/s]"), "Duct inlet")
        named(assign("spf.outlet", right, p0="0[Pa]"), "Duct outlet")
        edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=.0025)
    elif key == "offset-bend":
        assign("material", [1], rho="1.2", mu="1.8e-5[Pa*s]")
        assign("spf.inlet", left, U0="10[mm/s]")
        assign("spf.outlet", right, p0="0[Pa]")
        edit("configure-trace", release=dict(mode="line", first=[.004, -.002, .003], last=[.004, .002, .003],
                                             count=9, distribution="uniform", pulses=1, seed=0, period=1,
                                             duration=8, step=.02,
                                             inertia=dict(relaxation_s=.35, initial_slip_m_s=[0., 0., 0.])))
    elif key == "flow-cell":
        assign("material", [1], library="Water, liquid")
        assign("spf.inlet", left, U0="2[mm/s]")
        assign("spf.outlet", right, p0="0[Pa]")
        edit("configure-trace", release=dict(mode="inlet", count=16, distribution="flux", pulses=1,
                                              period=1, seed=17, duration=120, step=.4))
        edit("flow-backend", study=study, backend="openfoam", version="14", cell_size_m=.0015)
    elif key == "pot-magnet":
        domains = build["entities"]["domain"]
        winding = [d["number"] for d in domains if abs(d["bounds"][0]-.011) < 1e-9]
        outside = [d["number"] for d in domains if d["bounds"][3] > .06]
        require(len(winding) == len(outside) == 1 and outside != winding, "tutorial-topology")
        iron = [d["number"] for d in domains if d["number"] not in winding + outside]
        assign("material", iron, library="Iron (soft magnetic)")
        assign("material", winding, library="Copper")
        assign("material", outside, library="Air")
        assign("mf.ecd", winding, Jz="windingJ")
    elif key == "comb-cell":
        edges = [e for e in build["entities"]["boundary"] if e["number"] not in left + right]
        electrodes = [[], []]
        for edge in edges:
            x0, y0, _, x1, y1, _ = edge["bounds"]
            lower = y1 < 1e-9 or y0 < .005999 and any(abs((x0+x1)/2 - centre) < .0006 for centre in (.002, .006, .010))
            electrodes[0 if lower else 1].append(edge["number"])
        require(all(len(group) == 19 for group in electrodes), "tutorial-topology")
        assign("material", [1], sigma="1[S/m]")
        for group, voltage in zip(electrodes, ("bias", "0[V]"), strict=True):
            assign("cd.es", group, "bv", phis=voltage, Eeq="0", i0="50[A/m^2]", aa=".5", ac=".5", T="298.15[K]")
    elif key == "splitter":
        assign("material", [1], rho="1000", mu="0.04[Pa*s]")
        assign("spf.inlet", left, "pressure", p0="31[Pa]")
        assign("spf.outlet", right, "traction", p0="1[Pa]")
    elif key == "bushing":
        assign("material", [1], epsr="4")
        assign("es.pot", left, V0="10000[V]")
        assign("es.ground", right)
    elif key == "vacuum-capsule":
        balls = sorted(build["entities"]["domain"], key=lambda row: row["bounds"][3])
        require(len(balls) == 2, "tutorial-topology")
        capsule, vessel = (row["number"] for row in balls)
        faces = sorted(build["entities"]["boundary"], key=lambda row: row["bounds"][3])
        require(len(faces) == 3, "tutorial-topology")
        hot, cavity, cold = ([row["number"]] for row in faces)
        named(assign("material", [capsule, vessel], k="20[W/(m*K)]", rho="1000[kg/m^3]", Cp="1000[J/(kg*K)]"),
              "Solid conductors")
        named(assign("ht.source", [capsule], Q0="heaterPower/((4/3)*pi*capsuleRadius*capsuleRadius*capsuleRadius)"), "Capsule power")
        assign("ht.init", [], T0="305[K]")
        named(assign("ht.enclosure", hot, eps=".7"), "Capsule coating")
        named(assign("ht.enclosure", cavity, eps=".8"), "Shield coating")
        named(assign("ht.temperature", cold, T0="300[K]"), "External cooling")
    elif key == "ceramic-heater":
        ceramics = sorted(build["entities"]["domain"], key=lambda d: d["bounds"][0])
        for region, title, k, sigma, rho in zip(ceramics, ("A", "B"), (1, 2), (200, 400), (2000, 1000), strict=True):
            named(assign("material", [region["number"]], k=f"{k}[W/(m*K)]", sigma=f"{sigma}[S/m]",
                         rho=f"{rho}[kg/m^3]", Cp="1000[J/(kg*K)]"), "Resistive ceramic " + title)
        named(assign("ec.pot", left, V0="driveVoltage"), "Powered electrode")
        named(assign("ec.ground", right), "Return electrode")
        named(assign("ht.temperature", left + right, T0="300[K]"), "Heat-sunk clamps")
    elif key == "foil-heater":
        named(assign("material", [1], k="16[W/(m*K)]", rho="8000", Cp="500", sigma="1e6[S/m]"),
              "Resistive alloy · constant properties")
        named(assign("ec.ground", left), "Return contact")
        named(assign("ec.pot", right, V0="bias"), "DC supply")
        assign("ht.init", [], T0="clampT")
        named(assign("ht.temperature", left + right, T0="clampT"), "Isothermal clamps")
        edit("configure-time", study=study, interval="sampling", outputs=10, substeps=2, bdf="2")
    elif key == "copper-link":
        edit("define", kind="func.interp", name="linkSigma", argument="temperature", argument_unit="K",
             output_unit="S/m", table=[dict(x=f"{t}[K]", y=f"{58000000-232000*(t-300)}[S/m]")
                                       for t in (290, 300, 310, 325, 350)])
        assign("material", [1], k="400[W/(m*K)]", rho="8960", Cp="385", sigma="58e6[S/m]")
        assign("ec.ground", left)
        assign("ec.pot", right, V0="contactBias")
        edit("configure-sweep", study=study, mode="paired", axes=[
            dict(name="contactBias", values=["5[mV]", "10[mV]", "15[mV]", "20[mV]"])])
        assign("ht.temperature", left + right, T0="300[K]")
    elif key == "heat-sink":
        edges = build["entities"]["boundary"]
        base = [edge["number"] for edge in edges if max(abs(edge["bounds"][i]) for i in (1, 4)) < 1e-9]
        require(len(base) == 1, "tutorial-topology")
        assign("material", [1], k="205[W/(m*K)]", rho="2700", Cp="900")
        assign("ht.heatflux", base, "general", q0="6000[W/m^2]")
        assign("ht.heatflux", [e["number"] for e in edges if e["number"] not in base],
               "convective", h="40[W/(m^2*K)]", Text="293.15[K]")
    elif key == "laminated-spreader":
        named(edit("assign", kind="material", build=build["build"], numbers=[1], conductivity_mode="directional",
                   fields=dict(kxx="25[W/(m*K)]", kyy="5[W/(m*K)]", rho="1700[kg/m^3]", Cp="850[J/(kg*K)]")),
              "Illustrative conductive laminate")
        named(assign("ht.heatflux", left, "general", q0="heaterFlux"), "Power module contact")
        named(assign("ht.heatflux", right, "convective", h="tabFilm", Text="293.15[K]"), "Cooling tabs")
    elif key == "sensor-carrier":
        assign("material", [1], k="167[W/(m*K)]", rho="2700[kg/m^3]", Cp="896[J/(kg*K)]")
        assign("ht.init", [], T0="ambient")
        edit("define", kind="func.interp", name="jawCycle", argument="time", argument_unit="s", output_unit="K",
             table=[dict(x=f"{time}[s]", y=value) for time, value in (
                 (0,"ambient"), (15,"peakJaw"), (50,"peakJaw"), (65,"ambient"), (110,"ambient"))])
        jaw = named(assign("ht.temperature", left, T0="jawCycle(t)"), "Controlled jaw")
        exposed = [face["number"] for face in build["entities"]["boundary"] if face["number"] not in left]
        named(assign("ht.heatflux", exposed, "convective", h="12[W/(m^2*K)]", Text="ambient"), "Still-air film")
        edit("configure-time", study=study, interval="5[s]", outputs=22, substeps=3, bdf="2", heat_monitors=[jaw])
    elif key == "clamped-thermal-joint":
        pair = next(node["node"] for node in call("snapshot")["nodes"] if node["kind"] == "pair.identity")
        edit("configure", node=pair, fields=dict(rth="jointResistance"))
        warm, cold = sorted(build["entities"]["domain"], key=lambda d: d["bounds"][0])
        named(assign("material", [warm["number"]], k="170[W/(m*K)]", rho="2700", Cp="900"), "Aluminium spreader")
        named(assign("material", [cold["number"]], k="390[W/(m*K)]", rho="8960", Cp="385"), "Copper adapter")
        named(assign("ht.temperature", left, T0="333.15[K]"), "Module face")
        named(assign("ht.temperature", right, T0="293.15[K]"), "Cold rail pads")
    elif key == "bracket":
        edit("configure-solid", kinematics="plane-stress")
        fixed = [edge["number"] for edge in build["entities"]["boundary"]
                 if 0.0069 < edge["bounds"][0] and edge["bounds"][3] < .0171]
        require(len(fixed) == 8, "tutorial-topology")
        assign("material", [1], library="Structural steel")
        assign("solid.fixed", fixed)
        assign("solid.bload", right, "force", Fx="0", Fy="-0.5[MPa]")
    elif key == "vented-source-cavity":
        domains = sorted(build["entities"]["domain"], key=lambda domain: domain["bounds"][0])
        require(len(domains) == 2 and any(len(edge["up"]) == 2 for edge in build["entities"]["boundary"]),
                "tutorial-topology")
        chamber, vent = (item["number"] for item in domains)
        named(assign("material", [chamber], library="Air", sound_damping="chamberDamping"), "Damped chamber air")
        named(assign("material", [vent], library="Air"), "Vent air")
        named(assign("acpr.src", [chamber], source_real="volumeInjection", source_imag="0[1/s]"),
              "Chamber volume injection")
        named(assign("acpr.imp", right, Z="500[Pa*s/m]", Zimag="120[Pa*s/m]"), "Vent load")
        edit("configure-frequency", study=study, frequencies=[f"{f}[Hz]" for f in (160, 220, 280, 360, 460)])
    elif key == "lined-silencer":
        assign("material", [1], library="Air")
        named(assign("acpr.pressure", left, p0="1[Pa]"), "Pressure drive")
        named(assign("acpr.imp", right, Z="413.2128[Pa*s/m]", Zimag="0[Pa*s/m]"), "Outlet load")
        named(assign("acpr.imp", lined, Z="linerResistance", Zimag="150[Pa*s/m]"), "Liner")
        edit("configure-frequency", study=study, frequencies=[f"{f}[Hz]" for f in (280, 420, 560, 700, 840)])
    elif key == "silencer":
        assign("material", [1], library="Air")
        assign("acpr.pressure", left, p0="1[Pa]")
        assign("acpr.pwr", right)
        edit("configure-frequency", study=study,
             frequencies=[f"{f}[Hz]" for f in (100, 200, 286, 350, 450, 572, 650)])
        edit("configure-sweep", study=study, mode="cartesian",
             axes=[dict(name="chamberHalfHeight", values=["60[mm]", "40[mm]"])])
    elif key in ("wall", "nonlinear-wall"):
        if key == "nonlinear-wall":
            edit("define", kind="func.interp", name="wallK", argument="temperature", argument_unit="K",
                 output_unit="W/(m*K)", table=[dict(x="285[K]", y="0.5[W/(m*K)]"),
                                                  dict(x="315[K]", y="3.5[W/(m*K)]")])
        assign("material", [1], k="wallK(T)" if key == "nonlinear-wall" else "10", rho="1000", Cp="800")
        assign("ht.temperature", left, T0="310[K]")
        assign("ht.temperature", right, T0="290[K]")
    elif key == "capacitor":
        assign("material", [1], epsr="4")
        assign("es.terminal", left, V0="1[V]")
        assign("es.ground", right)
    elif key == "axial":
        assign("material", [1], E="100[GPa]", nu="0", rho="7800")
        assign("solid.fixed", left)
        assign("solid.bload", right, "force", Fx="1[MPa]", Fy="0", Fz="0")
    elif key == "tracer-conversion":
        edit("parameters", rows=[dict(name="conversionRate", expr="0.8[1/s]"),
                                 dict(name="molarDiffusivity", expr="1e-5[m^2/s]")])
        species = call("science", base=call("snapshot")["revision"])["species"]
        for item, start, end in zip(species, (2., .4), (.5, .1), strict=True):
            owner = item["node"]
            edit("assign", kind="tds.tp", build=build["build"], species_interface=owner,
                 variant="supg", fields=dict(D="molarDiffusivity", ux="0", uy="0", uz="0"))
            for port, concentration, label in ((left, start, "Left reservoir"), (right, end, "Right reservoir")):
                named(edit("assign", kind="tds.conc", build=build["build"], species_interface=owner,
                           numbers=port, fields=dict(c0=f"{concentration}[mol/m^3]")), label+" · "+item["symbol"])
        named(edit("assign", kind="tds.reac", build=build["build"], species_interface=species[1]["node"],
                   numbers=[1], variant="conversion", fields=dict(k="conversionRate")), "Conversion to product")
    elif key == "gel-cassette":
        species = call("science", base=call("snapshot")["revision"])["species"]
        for item, port, diffusivity, bath, table in zip(species, (left, right), ("fastD", "slowD"),
                ("leftBath", "rightBath"), (((0, 0), (600, 1), (10800, 1)),
                                           ((0, 0), (1200, .8), (3600, .8), (5400, 0), (10800, 0))),
                strict=True):
            owner = item["node"]
            edit("define", kind="func.interp", name=bath, argument="time", argument_unit="s", output_unit="mol/m^3",
                 table=[dict(x=f"{time}[s]", y=f"{value}[mol/m^3]") for time, value in table])
            for kind, numbers, fields in (
                    ("tds.tp", [], dict(D=diffusivity, ux="0", uy="0")),
                    ("tds.init", [], dict(c0="0[mol/m^3]")),
                    ("tds.conc", port, dict(c0=f"{bath}(t)"))):
                node = edit("assign", kind=kind, build=build["build"], species_interface=owner,
                            numbers=numbers, fields=fields)
                if kind == "tds.conc":
                    named(node, "Left tracer bath" if bath == "leftBath" else "Right tracer bath")
        edit("configure-time", study=study, interval="1800[s]", outputs=6, substeps=15, bdf="2")
    elif key == "labyrinth":
        assign("tds.tp", [], "galerkin", D="1e-5[m^2/s]", ux="0", uy="0")
        assign("tds.conc", left, c0="1[mol/m^3]")
        assign("tds.conc", right, c0="0[mol/m^3]")
    elif key == "diffusion":
        assign("tds.tp", [], D="1e-9[m^2/s]", ux="0", uy="0", uz="0")
        assign("tds.conc", left, c0="100[mol/m^3]")
        assign("tds.conc", right, c0="200[mol/m^3]")
    elif key == "species-decay":
        assign("tds.tp", [], "galerkin", D="1e-6[m^2/s]", ux="0", uy="0", uz="0")
        assign("tds.init", [], c0="1[mol/m^3]")
        assign("tds.reac", [1], k="1[1/s]", R0="0")
        edit("configure-time", study=study, interval="0.1[s]", outputs=5, substeps=5, bdf="2")
    elif key == "current":
        assign("material", [1], sigma="1000[S/m]")
        assign("ec.pot", left, V0="1[V]")
        assign("ec.ground", right)
    elif key == "buoyant-cavity":
        require(len(left) == len(right) == 1, "tutorial-topology")
        assign("mp.nitf", [], "boussinesq", Tref="referenceT")
        named(assign("material", [1], rho="airDensity", mu="airViscosity", Cp="airCapacity",
                     k="airConductivity", alpha="airExpansion"), "Air at reference temperature")
        named(assign("ht.temperature", left, T0="referenceT+deltaT/2"), "Hot wall")
        named(assign("ht.temperature", right, T0="referenceT-deltaT/2"), "Cold wall")
        assign("ht.init", [], T0="referenceT")
    elif key == "column":
        edit("configure-flow", formulation="stokes")
        assign("material", [1], rho="1000", mu="0.01")
        assign("spf.outlet", right, p0="1[Pa]")
        assign("spf.gravity", [1], gx="-9.81[m/s^2]", gy="0", gz="0")
    elif key == "duct-pulse":
        import math

        require(len(left) == len(right) == len(build["entities"]["domain"]) == 1, "tutorial-topology")
        named(assign("material", [1], library="Air"), "Lossless air")
        edit("parameters", rows=[dict(name="peakPressure", expr="5[Pa]")])
        pulse = [dict(x=f"{.02*i:.4g}[ms]", y=f"{math.sin(math.pi*i/30)**2:.12g}*peakPressure")
                 for i in range(31)]
        pulse[0]["y"] = pulse[-1]["y"] = "0[Pa]"
        pulse.append(dict(x="1.28[ms]", y="0[Pa]"))
        edit("define", kind="func.interp", name="pressureBurst", argument="time", argument_unit="s",
             output_unit="Pa", table=pulse)
        named(assign("acpr.pressure", left, p0="pressureBurst(t)"), "Incident pressure")
        named(assign("acpr.pwr", right), "Radiation outlet")
        edit("configure-time", study=study, interval="0.08[ms]", outputs=16, substeps=10, bdf="2")
    elif key == "duct":
        assign("material", [1], library="Air")
        assign("acpr.pressure", left, p0="1[Pa]")
        assign("acpr.soft", right)
        edit("configure-frequency", study=study, frequencies=["100[Hz]"])
    elif key == "vent-panel":
        edges = [e["number"] for e in build["entities"]["boundary"]
                 if e["bounds"][0] < .02 or e["bounds"][1] < .02
                 or e["bounds"][3] > .22 or e["bounds"][4] > .14]
        require(len(edges) == 8 and len(build["entities"]["boundary"]) == 72, "tutorial-topology")
        assign("material", [1], E="70[GPa]", nu="0.3", rho="sheetDensity")
        assign("plate.lemm", [], h="gauge")
        assign("plate.clamped", edges)
        assign("plate.load", [1], q="sheetDensity*gauge*29.43[m/s^2]")
    elif key == "plate":
        assign("material", [1], E="70[GPa]", nu="0.3", rho="2700")
        assign("plate.lemm", [], h="10[mm]")
        assign("plate.clamped", [edge["number"] for edge in build["entities"]["boundary"]])
        assign("plate.load", [1], q="1[kPa]")
    elif key == "drive-shaft":
        assign("pde.cfeq", [], c="coef", a="0", f="2*coef/(refL*refL)", da="1", bx="0", by="0")
        assign("pde.dir", [item["number"] for item in build["entities"]["boundary"]], r="0")
    elif key == "scalar":
        assign("pde.cfeq", [], c="1e-3[m^2/s]", a="0", f="0", da="1", bx="0", by="0", bz="0")
        assign("pde.dir", left, r="0")
        assign("pde.flux", right, g="0.035[m/s]", q="0.01[m/s]")
    elif key == "electrolyte":
        assign("material", [1], sigma="1[S/m]")
        assign("cd.pot", left, phil0="0")
        assign("cd.pot", right, phil0="0.05[V]")
    elif key == "coil":
        assign("material", [1], library="Copper")
        assign("mf.coil", [1], N="100", I="5[A]", cross_section="1[cm^2]")
    elif key == "gapped-core":
        winding, core, air = sorted(build["entities"]["domain"], key=lambda d: d["measure"])
        require(abs(winding["measure"] - .000244) < 1e-10, "tutorial-topology")
        target = [winding["number"]]
        assign("material", target, library="Copper")
        assign("material", [air["number"]], library="Air")
        assign("material", [core["number"]], mur="250", sigma="0")
        assign("mf.coil", target, N="turns", cross_section="244[mm^2]")
        assign("cir.resistor", [], R="ballast")
        assign("cir.vsource", target, V0="1[V]")
        edit("configure-frequency", study=study,
             frequencies=[f"{f}[Hz]" for f in (10, 25, 50, 100, 200, 400, 800)])
    elif key == "circuit":
        inner, outer = sorted(build["entities"]["domain"], key=lambda domain: domain["measure"])
        target = [inner["number"]]
        assign("material", target, library="Copper")
        assign("material", [outer["number"]], library="Air")
        assign("mf.coil", target, N="100", cross_section="4[cm^2]")
        assign("cir.resistor", [], R="10[ohm]")
        assign("cir.vsource", target, V0="1[V]")
    elif key == "led-condenser":
        domains = build["entities"]["domain"]
        lens = [item["number"] for item in domains if item["bounds"][0] > .0149 and item["bounds"][3] < .0201]
        walls = [face["number"] for face in build["entities"]["boundary"]
                 if len(face["up"]) == 1 and face["number"] not in right]
        require(len(lens) == 1 and len(domains) == 2 and walls, "tutorial-topology")
        entrance = [face["number"] for face in build["entities"]["boundary"]
                    if len(face["up"]) == 2 and lens[0] in face["up"]
                    and max(abs(face["bounds"][i]-.015) for i in (0, 3)) < 1e-9]
        require(len(entrance) == 1, "tutorial-topology")
        named(assign("optics.medium", [], n="1", scattering="0[1/m]", g="0"), "Housing air · background")
        named(assign("optics.medium", lens, "domain_override", library="N-BK7", absorption="0[1/m]",
                     scattering="0[1/m]", g="0"), "N-BK7 condenser")
        named(assign("optics.surfsrc", left, power="1[W]"), "Collimated LED aperture")
        named(assign("optics.finish", walls, "absorber"), "Black housing")
        named(assign("optics.detector", right), "Receiver slit")
        named(assign("optics.detector", entrance, "net", axis_x="1", axis_y="0", axis_z="0"), "Lens entrance · net +X")
        edit("configure-optics", study=study, packets=36000, batches=12, seed=3, threads=2,
             mesh_size=2, grid=[88, 36, 6], lines=[
                 dict(wavelength_nm=450, weight=.6, absorption_per_m=0),
                 dict(wavelength_nm=630, weight=.4, absorption_per_m=0),
             ])
    elif key == "turbidity-monitor":
        sample = [d["number"] for d in build["entities"]["domain"] if abs(d["bounds"][0]-.012) < 1e-9]
        exterior = [face for face in build["entities"]["boundary"] if len(face["up"]) == 1]
        side = [face["number"] for face in exterior if face["up"] == sample
                and max(abs(face["bounds"][i]-.008) for i in (1, 4)) < 1e-9]
        require(len(sample) == len(side) == 1 and len(build["entities"]["domain"]) == 3, "tutorial-topology")
        walls = [face["number"] for face in exterior if face["number"] not in right + side]
        named(assign("optics.medium", [], n="1", scattering="0", g="0"), "Index-matched ports")
        named(edit("assign", kind="optics.medium", build=build["build"], variant="domain_override", numbers=sample,
                   fields=dict(n="1", scattering="0", absorption="2[1/m]", g="0"),
                   medium_scattering=dict(citation="Synthetic model for a turbid process liquid",
                                          samples_nm=[[450, 35], [650, 15]])), "Sample liquid")
        named(assign("optics.surfsrc", left, power="1[W]"), "Collimated reference source")
        named(assign("optics.finish", walls, "absorber"), "Black baffles")
        named(assign("optics.detector", right), "Inline detector")
        named(assign("optics.detector", side), "Side-scatter detector")
        edit("configure-optics", study=study, packets=24000, batches=8, seed=29, threads=2,
             mesh_size=4, grid=[56, 32, 6], lines=[
                 dict(wavelength_nm=wl, weight=1, absorption_per_m=0) for wl in (450, 550, 650)
             ])
    elif key == "light-guide":
        walls = [f["number"] for f in build["entities"]["boundary"] if f["number"] not in left + right]
        require(len(walls) == 12, "tutorial-topology")
        assign("optics.medium", [], n="1", scattering="0[1/m]", g="0")
        assign("optics.surfsrc", left, variant="Lambertian", power="1[W]", cone_deg="45")
        assign("optics.finish", walls, variant="mirror", R="wallReflectance")
        assign("optics.detector", right)
        edit("configure-optics", study=study, packets=48000, batches=12, seed=1, threads=2,
             mesh_size=2, grid=[80, 33, 8], lines=[
                 dict(wavelength_nm=450, weight=.6, absorption_per_m=0),
                 dict(wavelength_nm=630, weight=.4, absorption_per_m=0),
             ])
    elif key == "spectrum":
        assign("optics.medium", [], n="1", scattering="0[1/m]", g="0")
        assign("optics.surfsrc", left, power="1[W]")
        assign("optics.detector", right)
        edit("configure-optics", study=study, packets=8000, batches=8, seed=1, threads=2,
             mesh_size=5, grid=[10, 1, 1], lines=[
                 dict(wavelength_nm=450, weight=.6, absorption_per_m=10),
                 dict(wavelength_nm=650, weight=.4, absorption_per_m=0),
             ])
    if key == "vibrating-cover":
        assign("mesh.size", [], hmax="3[mm]", hmin="1.5[mm]", hcurve="0.2")
    elif key == "offset-sensor-arm":
        assign("mesh.size", [], hmax="5[mm]", hmin="2.5[mm]", hcurve="0.2")
    elif key == "loaded-sensor-rail":
        assign("mesh.size", [], hmax="1[mm]", hmin=".5[mm]", hcurve="0.2")
    elif key == "capillary-jacket":
        assign("mesh.size", [], hmax=".55[mm]", hmin=".275[mm]", hcurve="0.2")
    elif key == "pulsed-annular-heater":
        assign("mesh.size", [], hmax="1.0[mm]", hmin=".5[mm]", hcurve="0.2")
    elif key == "pulsed-resistive-joint":
        assign("mesh.size", [], hmax="2[mm]", hmin="1[mm]", hcurve="0.2")
    elif key == "graded-contact-pad":
        assign("mesh.size", [], hmax=".75[mm]", hmin=".375[mm]", hcurve="0.2")
    elif key == "ring-contact-feedback":
        assign("mesh.size", [], hmax=".45[mm]", hmin=".225[mm]", hcurve="0.2")
    elif key == "induction-sleeve":
        assign("mesh.size", [], hmax=".8[mm]", hmin=".4[mm]", hcurve="0.2")
    elif key == "seating-shoe":
        assign("mesh.size", [], hmax="1.0[mm]", hmin=".5[mm]", hcurve="0.2")
    elif key == "plastic-tensile-coupon":
        assign("mesh.size", [], hmax=".85[mm]", hmin=".425[mm]", hcurve="0.2")
    elif key == "elastomer-bushing":
        assign("mesh.size", [], hmax="1.1[mm]", hmin=".55[mm]", hcurve="0.2")
    elif key == "sleeve-pulse":
        assign("mesh.size", [], hmax="12[mm]", hmin="6[mm]", hcurve="0.2")
    elif key == "buoyant-cavity":
        assign("mesh.size", [], hmax=".45[mm]", hmin=".225[mm]", hcurve="0.2")
    elif key == "conjugate-plate":
        assign("mesh.size", [], hmax="2[mm]", hmin="0.65[mm]", hcurve="0.45")
    elif key == "cyclone":
        assign("mesh.size", [], hmax="2.4[mm]", hmin="0.8[mm]", hcurve="0.4")
    elif key == "pulse-latch":
        assign("mesh.size", [], hmax="2.8[mm]", hmin="1.4[mm]", hcurve="0.35")
    elif key == "instrument-fork":
        assign("mesh.size", [], hmax="1.55[mm]", hmin="0.775[mm]", hcurve="0.2")
    elif key == "gel-cassette":
        assign("mesh.size", [], hmax="0.25[mm]", hmin="0.125[mm]", hcurve="0.2")
    elif interface != "optics" and key not in ("flow-cell", "pin-insert", "square-duct-rans", "tank-release", "settling-duct"):
        mesh = {"foil-heater": .00056, "sleeve-cell": .00016, "ion-throat": .000026, "oil-heater": .00022, "pressure-adapter": .001, "metering-sleeve": .00018, "gas-mixer": .0015, "thermal-flexure": .0013, "cold-plate": .0016, "twin-driver": .055, "offset-bend": .0015, "gapped-core": .0015, "drive-shaft": .0004, "vent-panel": .003, "labyrinth": .0005, "pot-magnet": .0008, "comb-cell": .00016, "splitter": .0006, "bushing": .002, "duct": .03, "plate": .025, "electrolyte": 16e-6, "coil": .005, "circuit": .005,
                "species-decay": .005, "tracer-conversion": .0015, "heat-sink": .001, "laminated-spreader": .0015, "clamped-thermal-joint": .0016, "bracket": .002,
                "silencer": .009, "lined-silencer": .005, "vented-source-cavity": .006, "duct-pulse": .006, "copper-link": .0015, "ceramic-heater": .002, "sensor-carrier": .003, "vacuum-capsule": .044, "cooled-coupon": .0024}.get(key, .004)
        assign("mesh.size", [], hmax=f"{mesh}[m]", hmin=f"{mesh/2}[m]", hcurve="0.2")
    info = call("science", base=call("snapshot")["revision"])
    diagnostics = [message for i, message in enumerate(info["diagnostics"])
                   if not (key == "plastic-tensile-coupon" and
                           info["issue_refs"].get(str(i), {}).get("code") == "plastic-umat-unavailable")]
    require(not diagnostics, "tutorial-preflight", diagnostics=diagnostics)
