type Description = [string, string, string?]

type ArchiveField = {
  name: string
  hash: string
  mesh: string
  frame: number
  unit: string
}

type PlotSource = {
  run: string
  revision: number
  artifact: string
  mesh_hash: string
  quantity: { field: string; frame: number; unit: string }
  evaluation?: { field: string; checksum: string; name: string }
}

const nativeField = new Map<string, [field: string, quantity: string]>([
  ['T', ['temperature', 'temperature']],
  ['shell_displacement_norm', ['shell_displacement', 'Magnitude']],
  ['shell_displacement_amplitude', ['shell_displacement_phasor', 'Magnitude']],
  ['beam_displacement_norm', ['beam_displacement', 'Magnitude']],
  ['beam_displacement_amplitude', ['beam_displacement_phasor', 'Magnitude']],
  ['displacement_norm', ['displacement', 'Magnitude']],
  ['displacement_amplitude', ['displacement_phasor', 'Magnitude']],
  ['pressure_amplitude', ['acoustic_phasor', 'Magnitude']],
  ['az_amplitude', ['az_phasor', 'Magnitude']],
  ['mode_norm', ['mode_shape', 'Magnitude']],
  ['beam_mode_norm', ['beam_mode', 'Magnitude']],
  ['shell_mode_norm', ['shell_mode', 'Magnitude']],
])

// A native plot may have no postprocessing evaluation. Resolve its catalogue
// selection without manufacturing a plot address or changing archive evidence.
export function plottedField(plot: PlotSource | undefined | null, dataset: PlotSource | undefined,
                              fields: readonly ArchiveField[] | undefined) {
  if (!plot || !dataset || plot.run !== dataset.run || plot.artifact !== dataset.artifact ||
      plot.revision !== dataset.revision || plot.mesh_hash !== dataset.mesh_hash ||
      plot.quantity.frame !== dataset.quantity.frame) return
  const quantity = plot.quantity.field
  const [field, name] = plot.evaluation
    ? [plot.evaluation.field, plot.evaluation.name]
    : nativeField.get(quantity) ?? [quantity, quantity]
  const record = fields?.find(item => item.name === field && item.mesh === plot.mesh_hash &&
    item.frame === plot.quantity.frame && item.unit === plot.quantity.unit &&
    (!plot.evaluation || plot.evaluation.checksum === item.hash))
  if (record) return { field, name, checksum: record.hash }
}

// Aliases aid discovery only. The archive determines units and available components.
const catalogue = new Map<string, Description>([
  ['electric_field', ['Electric field', 'E', 'electric potential gradient electrostatics']],
  ['electric_displacement', ['Electric displacement', 'D', 'dielectric flux density']],
  ['electric_energy', ['Electrostatic energy density', 'wₑ', 'dielectric stored energy']],
  ['conduction_current', ['Conduction current density', 'J', 'electric conductivity volume current']],
  ['ohmic_loss', ['Joule loss density', 'Qⱼ', 'resistive electric power density']],
  ['native_joule_heat', ['Native Joule heat source', 'ec.Qrh', 'volumetric resistive heating power density']],
  ['species_flux', ['Total species flux', 'tds.Ntot', 'molar transport diffusion advection']],
  ['convective_flux', ['Advective flux', 'tds.Nc', 'species molar velocity convection transport']],
  ['ion_flux', ['Total ion flux', 'tds.N', 'Nernst–Planck molar diffusion migration transport']],
  ['migration_flux', ['Migration flux', 'tds.Nm', 'ion molar electrical drift transport']],
  ['diffusive_flux', ['Diffusive flux', 'tds.Nd', 'ion molar concentration gradient Fick']],
  ['temperature', ['Temperature', 'T', 'thermal heat']],
  ['T', ['Temperature', 'T', 'thermal heat']],
  ['pressure', ['Static pressure', 'p', 'flow']],
  ['vorticity', ['Vorticity', 'spf.omega', 'curl rotation ω velocity gradient']],
  ['vorticity_theta', ['Azimuthal vorticity', 'spf.omega_theta', 'curl θ swirl rotation velocity gradient']],
  ['vorticity_z', ['Vorticity · z', 'spf.omega_z', 'curl rotation ω velocity gradient']],
  ['velocity_divergence', ['Velocity divergence', 'spf.div', 'div continuity velocity gradient']],
  ['strain_rate', ['Shear rate', 'spf.shear', 'strain rate deformation velocity gradient']],
  ['rotation_q', ['Q criterion', 'spf.Q', 'vortex rotation strain velocity gradient']],
  ['dynamic_pressure', ['Dynamic pressure', 'q', 'incompressible kinetic pressure head density speed']],
  ['total_pressure', ['Total pressure', 'pₜ', 'incompressible stagnation pressure static dynamic']],
  ['velocity', ['Velocity', 'spf.u_vec', 'U speed magnitude flow']],
  ['potential', ['Electric potential', 'V', 'voltage']],
  ['terminal_potential', ['Terminal potential', 'V', 'constraint mode']],
  ['concentration', ['Concentration', 'c', 'species solute']],
  ['concentration_c2', ['Concentration · c2', 'c2', 'second dissolved species solute']],
  ['small_strain', ['Infinitesimal strain', 'ε', 'small linear total strain principal hoop shear deformation']],
  ['green_strain', ['Green–Lagrange strain', 'E', 'finite total strain principal hoop shear deformation']],
  ['volume_ratio', ['Local volume ratio', 'det(F)', 'jacobian volumetric compression expansion dilatation finite deformation']],
  ['stress', ['Stress', 'solid.sx', 'σ von Mises equivalent principal Tresca normal shear']],
  ['displacement', ['Displacement', 'solid.u_vec', 'u magnitude deformation']],
  ['shell_displacement', ['Shell displacement', 'u', 'shell translation magnitude']],
  ['shell_mode', ['Shell mode displacement', 'u', 'eigenmode flexural translation']],
  ['shell_director_mode', ['Shell mode director', 'dnu', 'eigenmode normal rotation']],
  ['shell_radial_mode', ['Shell radial mode', 'uᵣ', 'signed radial projection of the eigenmode']],
  ['shell_displacement_phasor', ['Shell displacement phasor', 'u', 'shell frequency response bending']],
  ['shell_director_phasor', ['Shell director phasor', 'dnu', 'shell frequency response normal rotation']],
  ['shell_membrane_force', ['Shell membrane force per width', 'N', 'in-plane shell resultant']],
  ['shell_bending_moment', ['Shell bending moment per width', 'M', 'flexural twisting shell resultant']],
  ['shell_top', ['Shell top face stress', 'σ⁺', 'stress at +h/2 tension compression']],
  ['shell_bottom', ['Shell bottom face stress', 'σ⁻', 'stress at −h/2 tension compression']],
  ['shell_radial_displacement', ['Shell radial displacement', 'uᵣ', 'cylindrical shell radial expansion']],
  ['shell_normal_displacement', ['Shell normal displacement', 'u_z', 'transverse planar shell bending']],
  ['shell_director_change', ['Change in shell director', 'Δn', 'shell normal change']],
  ['beam_displacement', ['Beam displacement', 'u', 'beam deflection translation magnitude']],
  ['beam_mode', ['Beam mode displacement', 'u', 'eigenmode bending translation']],
  ['beam_displacement_phasor', ['Beam displacement phasor', 'u', 'beam frequency response bending deflection']],
  ['beam_rotation_phasor', ['Beam rotation phasor', 'θ', 'beam frequency response twist torsion']],
  ['beam_axial_force', ['Beam axial force', 'beam.N', 'section resultant tension compression']],
  ['beam_shear_2', ['Beam shear force · axis 2', 'beam.V2', 'section resultant transverse']],
  ['beam_shear_3', ['Beam shear force · axis 3', 'beam.V3', 'section resultant transverse']],
  ['beam_torque', ['Beam torque', 'beam.M1', 'section torsional moment resultant']],
  ['beam_bending_2', ['Beam bending moment · axis 2', 'beam.M2', 'section bending flexural resultant']],
  ['beam_bending_3', ['Beam bending moment · axis 3', 'beam.M3', 'section bending flexural resultant']],
  ['beam_rotation_mode', ['Beam mode rotation', 'theta', 'eigenmode torsion twist']],
  ['beam_rotation', ['Beam rotation', 'θ', 'beam slope rotation']],
  ['mode_shape', ['Mode shape', 'solid.u_vec', 'eigenmode']],
  ['flux_density', ['Magnetic flux density', 'mf.normB', 'B']],
  ['magnetic_potential', ['Magnetic vector potential', 'mf.Az', 'A_phi']],
  ['current_density', ['Current density', 'mf.normJ', 'J']],
  ['incident_phasor', ['Incident pressure phasor', 'acpr.p_i', 'acoustic plane wave background phase']],
  ['scattered_phasor', ['Scattered pressure phasor', 'acpr.p_s', 'acoustic scattering amplitude phase']],
  ['scattered_level', ['Scattered sound pressure level', 'acpr.Lp_s', 'acoustic scattering SPL decibels']],
  ['acoustic_velocity', ['Acoustic particle velocity', 'acpr.v', 'harmonic phasor amplitude phase sound']],
  ['active_intensity', ['Active acoustic intensity', 'acpr.I', 'sound energy flux time averaged']],
  ['reactive_intensity', ['Reactive acoustic intensity', 'acpr.Q', 'sound energy flux quadrature']],
  ['acoustic_mode', ['Acoustic pressure mode', 'acpr.mode', 'acoustic cavity modal frequency eigenmode']],
  ['acoustic_pressure_rate', ['Acoustic pressure rate', 'acpr.dpdt', 'time derivative of acoustic pressure']],
  ['transient_acoustic_pressure', ['Instantaneous acoustic pressure', 'acpr.p', 'transient wave pulse pressure history']],
  ['sound_level', ['Sound pressure level', 'acpr.Lp', 'SPL decibels']],
  ['flux_density_phasor', ['Magnetic flux density phasor', 'mf.B', 'complex harmonic induction Bx By Bz']],
  ['magnetic_field_phasor', ['Magnetic field strength phasor', 'mf.H', 'complex harmonic Hx Hy Hz']],
  ['current_density_phasor', ['Current density phasor', 'mf.J', 'complex harmonic Jx Jy Jz']],
  ['az_phasor', ['Magnetic vector potential phasor', 'mf.Az', 'complex harmonic magnitude']],
  ['equivalent_plastic_strain', ['Equivalent plastic strain', 'solid.ep_eq', 'J2 accumulated UMAT state']],
  ['umat_von_mises', ['UMAT von Mises stress', 'solid.umat_mises', 'J2 equivalent stress']],
  ['electrode_current', ['Solid electrode current density', 'cd.Is', 'electronic current vector phis flux']],
  ['electrolyte_current', ['Electrolyte current density', 'cd.Il', 'ionic current vector phil flux']],
  ['temperature_gradient', ['Temperature gradient', '∇T', 'thermal spatial derivative gradT']],
  ['advective_rate', ['Advective temperature rate', 'u·∇T', 'steady parcel heating rate advection']],
  ['local_temperature_rate', ['Local temperature rate', '∂T/∂t', 'time derivative fixed point transient heating']],
  ['material_temperature_rate', ['Parcel temperature rate', 'DT/Dt', 'material derivative heating rate convection']],
  ['heat_advection', ['Heat advection', 'ρCₚ u·∇T', 'sensible energy transport power density convection']],
  ['dynamic_viscosity', ['Dynamic viscosity', 'μ(T)', 'temperature material viscosity constitutive']],
  ['heat_flux', ['Conductive heat flux', 'ht.tflux', 'thermal flux density temperature flux']],
  ['electrolyte_heat', ['Electrolyte Joule heating', 'cd.Qjh']],
  ['eddy_loss', ['Cycle-averaged eddy loss density', 'mf.Q_loss', 'Joule heating']],
  [
    'acoustic_phasor',
    ['Acoustic pressure phasor', 'acpr.absp', 'pressure wave harmonic complex amplitude phase RMS'],
  ],
  ['displacement_phasor', ['Displacement phasor', 'solid.dispAmp', 'harmonic complex amplitude phase RMS']],
  ['liquid_fraction', ['Liquid volume fraction', 'α', 'alpha liquid free surface two phase vof']],
  ['solid_velocity', ['Structural velocity', 'solid.v', 'time motion velocity displacement derivative']],
  ['solid_acceleration', ['Structural acceleration', 'solid.a', 'time vibration acceleration displacement derivative']],
  ['solid_velocity_phasor', ['Structural velocity phasor', 'solid.v', 'harmonic vibration speed complex peak phase RMS']],
  ['solid_acceleration_phasor', ['Structural acceleration phasor', 'solid.a', 'harmonic vibration complex peak phase RMS']],
  ['elastic_stress_phasor', ['Elastic stress phasor', 'solid.sigma', 'harmonic tensor von Mises complex peak phase RMS']],
  ['kinetic_energy', ['Turbulent kinetic energy', 'spf.k', 'k turbulence']],
  ['dissipation_rate', ['Turbulent dissipation rate', 'spf.ep', 'epsilon ε turbulence']],
  ['phis', ['Electrode potential', 'cd.phis', 'voltage']],
  ['phil', ['Electrolyte potential', 'cd.phil', 'voltage']],
  ['plate_curvature', ['Plate curvature', 'κ', 'rotation gradient bending twist']],
  ['plate_moment', ['Bending moment per width', 'M', 'plate twisting bending resultant']],
  ['plate_top', ['Top surface stress', 'σ⁺', 'plate bending tension compression von mises']],
  ['plate_bottom', ['Bottom surface stress', 'σ⁻', 'plate bending tension compression von mises']],
  ['plate_bending_energy', ['Bending energy per area', 'Wᵦ', 'plate strain energy']],
  ['deflection', ['Plate deflection', 'plate.w']],
  ['rotation_x', ['Plate rotation X', 'plate.thx']],
  ['rotation_y', ['Plate rotation Y', 'plate.thy']],
  ['plate_mode', ['Plate mode', 'plate.w', 'eigenmode']],
  ['u', ['Scalar field', 'pde.u']],
])

export const fieldLabel = (name: string) => catalogue.get(name)?.[0] ?? name
export const fieldSymbol = (name: string) => catalogue.get(name)?.[1]
const normalize = (s: string) => s.normalize('NFKC').replaceAll('^', '').toLowerCase()

export function matchesField(
  query: string,
  field: {
    name: string
    unit: string
    components: string[]
    layout?: string
    association: string
  },
  associationName: string,
  quantities: readonly string[] = [],
) {
  const terms = normalize(query).trim().split(/\s+/)
  const text = normalize(
    [
      field.name,
      ...(catalogue.get(field.name) ?? []),
      field.unit,
      associationName,
      field.association,
      field.layout,
      ...field.components,
      ...quantities,
    ].join(' '),
  )
  const words = text.split(/[\s._]+/)
  return terms.every((term) => (term.length === 1 ? words.includes(term) : text.includes(term)))
}

// Keep archive expressions and machine-readable exports in their native syntax.
export const displayUnit = (unit: string) =>
  unit === 'mol/(m^2*s)' ? 'mol/(m²·s)' : unit.replace(/\^([23])(?![\d.])/g, (_, power) => power === '2' ? '²' : '³')

// One shared scale per chart. Stored limits, samples and exports stay in SI.
export function chartScale(unit: string, peak: number, field?: string): [string, number] {
  if (field === 'section_port' && unit === 'm^3/s' && peak > 0 && peak < .001) return ['mL/s', 1e6]
  if ((field === 'native_flow' || field === 'section_port') && unit === 'm^2/s' && peak > 0 && peak < .001) return ['mm²/s', 1e6]
  if (unit === 's' && peak > 0 && peak < .1) return peak < .001 ? ['µs', 1e6] : ['ms', 1e3]
  if (unit === '1' && (field === 'small_strain' || field === 'green_strain') && peak > 0 && peak < .01)
    return ['µε', 1e6]
  if (unit === 'K/m' && peak >= 1000) return ['K/mm', .001]
  if (['K/s', 'W/m^3', 'W/m^2', 'A/m^2', 'V/m', 'J/m^3', 'J/m^2', 'C/m^2'].includes(unit)
      || (field === 'acoustic_power' && (unit === 'W' || unit === 'W/m'))
      || (field === 'thermal_reaction' && (unit === 'W' || unit === 'J'))) {
    const label = displayUnit(unit)
    if (peak >= 1e9) return ['G' + label, 1e-9]
    if (peak >= 1e6) return ['M' + label, 1e-6]
    if (peak >= 1e3) return ['k' + label, 1e-3]
    if (peak > 0 && peak < 1e-9) return ['p' + label, 1e12]
    if (peak > 0 && peak < 1e-6) return ['n' + label, 1e9]
    if (peak > 0 && peak < .001) return ['µ' + label, 1e6]
    if (peak > 0 && peak < 1) return ['m' + label, 1e3]
  }
  if (unit === 'Pa') {
    if (peak > 0 && peak < .1) return ['mPa', 1e3]
    if (peak >= 1e9) return ['GPa', 1e-9]
    if (peak >= 1e6) return ['MPa', 1e-6]
    if (peak >= 1e3) return ['kPa', 1e-3]
  }
  if (peak > 0 && peak < 1) {
    if (unit === "mol/(m^2*s)") {
      if (peak < 1e-6) return ["nmol/(m²·s)", 1e9]
      if (peak < .001) return ["µmol/(m²·s)", 1e6]
      return ["mmol/(m²·s)", 1e3]
    }
    if (unit === 'm/s') return ['mm/s', 1000]
  }
  if (unit === 'V' && peak > 0 && peak < .1) return ['mV', 1e3]
  if (unit === 'm' && peak > 0) {
    if (peak < 1e-6) return ['nm', 1e9]
    if (peak < .001) return ['µm', 1e6]
    if (peak < 1) return ['mm', 1000]
  }
  return [displayUnit(unit), 1]
}

export const magneticVector = (field: string) =>
  ['flux_density_phasor', 'magnetic_field_phasor', 'current_density_phasor'].includes(field)

// A shortcut names a quantity, never an old run or its numerical data.
type FieldIdentity = {
  name: string; association: string; unit: string; dimension?: number; layout?: string; regions?: number[]
}
export const fieldIdentity = (f: FieldIdentity) =>
  JSON.stringify([f.name, f.association, f.unit, f.dimension, f.layout, f.regions])

export type FieldChoice = { field: string; name: string }
export type FieldPreferences = { pinned: FieldChoice[]; recent: FieldChoice[] }
export type FieldPreferencesControls = { fieldPreferences: FieldPreferences; saveFieldPreferences: (fieldPreferences: FieldPreferences) => void }

export const sameChoice = (a: FieldChoice, b: FieldChoice) => a.field === b.field && a.name === b.name

export function readFieldPreferences(raw?: FieldPreferences): FieldPreferences {
  function choices(items: FieldChoice[], limit: number) {
    if (!Array.isArray(items)) return []
    const result: FieldChoice[] = []
    for (const item of items) {
      if (!item || typeof item.field !== 'string' ||
        typeof item.name !== 'string' || !item.name || item.name.length > 120) continue
      if (!result.some(x => sameChoice(x, item))) result.push({ field: item.field, name: item.name })
      if (result.length === limit) break
    }
    return result
  }
  return { pinned: choices(raw?.pinned ?? [], Infinity), recent: choices(raw?.recent ?? [], 6) }
}

export function recordChoice(fieldPreferences: FieldPreferences, item: FieldChoice, pin = false): FieldPreferences {
  if (!pin) return { ...fieldPreferences, recent: [item, ...fieldPreferences.recent.filter(x => !sameChoice(x, item))].slice(0, 6) }
  const pinned = fieldPreferences.pinned.filter(x => !sameChoice(x, item))
  return { ...fieldPreferences, pinned: pinned.length === fieldPreferences.pinned.length ? [...pinned, item] : pinned }
}
