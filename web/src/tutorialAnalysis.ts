import type { ProfileAnalysis } from '../../experiments/p2/contracts'
import type { Dataset } from './Dataset'
import type { AnalysisDraft } from './AnalysisWorkbench'
import type { WallReport } from './WallDiagnostics'

type Template = Pick<ProfileAnalysis, 'start_m' | 'end_m' | 'history_axis' | 'phasor' | 'count' | 'arc'> & {
  title: string
  field: string
  quantity?: string
}

const templates = new Map<string, Template>([
  ['duct-pulse', { title: 'Midpoint pressure', field: 'transient_acoustic_pressure',
    history_axis: 'time', start_m: [.08, .01, 0] }],
  ['loaded-sensor-rail', { title: 'Shear along the rail', field: 'beam_shear_2',
    start_m: [0, 0, 0], end_m: [.12, 0, 0], count: 61 }],
  ['plastic-tensile-coupon', { title: 'Plastic strain at the gauge centre', field: 'equivalent_plastic_strain',
    history_axis: 'time', start_m: [.00125, .020, 0] }],
  ['induction-sleeve', { title: 'Sleeve temperature by frequency', field: 'temperature',
    history_axis: 'frequency', start_m: [.0075, .020, 0] }],
  ['pulsed-annular-heater', { title: 'Neck and terminal temperatures', field: 'temperature', history_axis: 'time',
    start_m: [.008, .014, 0] }],
  ['elastomer-bushing', { title: 'Radial bulge along the waist', field: 'displacement', quantity: 'x', count: 81,
    start_m: [.013, 0, 0], end_m: [.013, .020, 0] }],
  ['sleeve-pulse', { title: 'Axial travel at face and sensor', field: 'displacement', quantity: 'y', history_axis: 'time',
    start_m: [.015, .4, 0] }],
  ['pulse-latch', { title: 'Latch travel', field: 'displacement', quantity: 'z', history_axis: 'time',
    start_m: [.042, .001, .0011] }],
  ['sensor-carrier', { title: 'Seat and jaw temperatures', field: 'temperature', history_axis: 'time',
    start_m: [.048, 0, .006] }],
  ['clamped-thermal-joint', { title: 'Spreader temperature', field: 'temperature', count: 81,
    start_m: [0, 0, 0], end_m: [.0299, 0, 0] }],
  ['laminated-spreader', { title: 'Heater to upper tab', field: 'temperature', count: 81,
    start_m: [0, .006, 0], end_m: [.048, .006, 0] }],
  ['cyclone', { title: 'Axial velocity across barrel', field: 'velocity', quantity: 'z', count: 81,
    start_m: [-.009, 0, .004], end_m: [.009, 0, .004] }],
  ['conjugate-plate', { title: 'Through plate and coolant', field: 'temperature', count: 81,
    start_m: [.018, .003, -.002], end_m: [.018, .003, .004] }],
  ['capillary-jacket', { title: 'From bore to jacket', field: 'temperature', count: 81,
    start_m: [.004, .01, 0], end_m: [.010, .01, 0] }],
  ['buoyant-cavity', { title: 'Vertical speed across the cavity', field: 'velocity', quantity: 'y', count: 81,
    start_m: [0, .01, 0], end_m: [.02, .01, 0] }],
  ['cooled-coupon', { title: 'Through coupon and bath', field: 'temperature', count: 81,
    start_m: [.008, .0065, -.001], end_m: [.008, .0065, .004] }],
  ['sleeve-cell', { title: 'Bath along lands', field: 'temperature', count: 161,
    start_m: [.004, 0, 0], end_m: [.004, .016, 0] }],
  ['oil-heater', { title: 'Cartridge film', field: 'temperature', count: 109,
    start_m: [.006, .01, 0], end_m: [.006, .038, 0] }],
  ['pressure-adapter', { title: 'Barrel stress', field: 'stress', quantity: 'Hoop', count: 73,
    start_m: [.010, .012, 0], end_m: [.016, .012, 0] }],
  ['metering-sleeve', { title: 'Land clearance', field: 'velocity', quantity: 'y', count: 109,
    start_m: [.004, .018, 0], end_m: [.005, .018, 0] }],
  ['gas-mixer', { title: 'After the divider', field: 'concentration', count: 81,
    start_m: [.018, -.005, .002], end_m: [.018, .005, .002] }],
  ['thermal-flexure', { title: 'Hot rail deflection', field: 'displacement', quantity: 'y', count: 57,
    start_m: [0, .003, .001], end_m: [.028, .003, .001] }],
  ['cold-plate', { title: 'Outlet temperature profile', field: 'temperature', count: 81,
    start_m: [.036, -.003, .002], end_m: [.036, .003, .002] }],
  ['gapped-core', { title: 'Winding centre potential', field: 'az_phasor', quantity: 'Magnitude',
    history_axis: 'frequency', phasor: 'amplitude', start_m: [0, 0, 0] }],
  ['scalar', { title: 'Scalar potential', field: 'u', start_m: [0, .005, .005], end_m: [.04, .005, .005] }],
  ['vent-panel', { title: 'Central web deflection', field: 'deflection', count: 81,
    start_m: [.12, 0, 0], end_m: [.12, .16, 0] }],
  ['labyrinth', { title: 'Central passage', field: 'concentration', count: 97,
    start_m: [.03, -.012, 0], end_m: [.03, .012, 0] }],
  ['pot-magnet', { title: 'Air gap flux density', field: 'flux_density', count: 121,
    start_m: [0, .026, 0], end_m: [.03, .026, 0] }],
  ['comb-cell', { title: 'Central gap potential', field: 'phil', count: 73,
    start_m: [.007, .003, 0], arc: { plane: 'xy', radius_m: .0004, start_deg: 0, stop_deg: 360, plot: 'polar' } }],
  ['splitter', { title: 'Upper outlet velocity', field: 'velocity', quantity: 'x', count: 121,
    start_m: [.15, .027, 0], end_m: [.15, .033, 0] }],
  ['bushing', { title: 'Radial potential', field: 'potential', count: 61,
    start_m: [.01, 0, 0], end_m: [.04, 0, 0] }],
  ['foil-heater', { title: 'Straight run', field: 'temperature', history_axis: 'time', start_m: [.027, .013, 0] }],
  ['copper-link', { title: 'Link temperature', field: 'temperature',
    start_m: [.025, .02, 0], end_m: [.115, .02, 0] }],
  ['heat-sink', { title: 'Fin temperature', field: 'temperature',
    start_m: [.01, 0, 0], end_m: [.01, .032, 0] }],
  ['bracket', { title: 'Loaded edge displacement', field: 'displacement', quantity: 'y',
    start_m: [.12, .03, 0], end_m: [.12, .05, 0] }],
  ['vented-source-cavity', { title: 'Cavity pressure response', field: 'acoustic_phasor', quantity: 'Magnitude',
    history_axis: 'frequency', phasor: 'amplitude', start_m: [.09, 0, 0] }],
  ['silencer', { title: 'Outlet pressure response', field: 'acoustic_phasor', quantity: 'Magnitude',
    history_axis: 'frequency', phasor: 'amplitude', start_m: [.58, 0, 0] }],
  ['species-decay', { title: 'Centre concentration', field: 'concentration',
    history_axis: 'time', start_m: [.02, .005, .005] }],
  ['tracer-conversion', { title: 'Precursor along the cell', field: 'concentration', count: 61,
    start_m: [0, .005, .005], end_m: [.020, .005, .005] }],
  ['gel-cassette', { title: 'Tracer c at the observation neck', field: 'concentration',
    history_axis: 'time', start_m: [.00435, .00025, 0] }],
  ['wall', { title: 'Wall temperature', field: 'temperature',
    start_m: [0, .005, .005], end_m: [.1, .005, .005] }],
  ['nonlinear-wall', { title: 'Nonlinear wall temperature', field: 'temperature',
    start_m: [0, .005, .005], end_m: [.1, .005, .005] }],
  ['duct', { title: 'Axial pressure magnitude', field: 'acoustic_phasor', quantity: 'Magnitude',
    start_m: [0, .025, 0], end_m: [1, .025, 0] }],
  ['axial', { title: 'Axial displacement', field: 'displacement', quantity: 'x',
    start_m: [0, .005, .005], end_m: [.03, .005, .005] }],
  ...(['current', 'diffusion', 'column', 'capacitor'] as const).map((id): [string, Template] => {
    const field = { current: 'potential', diffusion: 'concentration', column: 'pressure', capacitor: 'terminal_potential' }[id]
    return [id, { title: 'Centreline ' + field, field, start_m: [0, .005, .005], end_m: [.04, .005, .005] }]
  }),
])

// The lesson provides editable coordinates only. Source identity, component
// availability and checksums always come from the selected archived dataset.
export function tutorialAnalysis(id: string, data: Dataset & {
  foam?: { cell_hash?: string; wall?: WallReport; rho?: number; nu?: number; tank?: unknown }
}, run: string, artifact: string,
  revision: number, historyAxis?: 'time' | 'frequency'): AnalysisDraft | undefined {
  if (id === 'settling-duct' && !historyAxis) {
    const foam = data.foam
    const velocity = data.fields?.find(field => field.name === 'velocity' && field.association === 'point' &&
      field.dimension === 3 && field.unit === 'm/s' && !field.axes)
    if (!foam?.rho || !foam.nu || foam.tank || !velocity) return
    return {
      title: 'Droplet settling with Stokes drag',
      spec: { kind: 'particle-trace', source: { run, artifact, revision },
        release: { x: .060, y: .005, z: .008, duration: .035, step: .00025 },
        stokes: { diameter_m: .00025, density_kg_m3: 1000, gravity_m_s2: [0, 0, -9.81],
          initial_slip_m_s: [0, 0, 0] } },
    }
  }
  if (id === 'vibrating-cover' && historyAxis === 'frequency') {
    const field = data.fields?.find(f => f.name === 'shell_displacement_phasor' && f.association === 'point' &&
      f.dimension === 2 && f.unit === 'm' && f.axes?.frequency_Hz && f.components.includes('Re z'))
    if (!field) return
    return {
      title: 'Signed free-edge response',
      spec: { kind: 'profile', start_m: [.120, .024, 0], history_axis: 'frequency',
        phasor: 'real', phasor_axis: 'z',
        source: { run, artifact, revision, field: field.name, name: 'Re z',
          mesh: field.mesh, checksum: field.hash, frame: field.frame, derived: false } },
    }
  }
  if (id === 'lined-silencer' && historyAxis === 'frequency') {
    const field = data.fields?.find(f => f.name === 'acoustic_phasor' && f.association === 'point' &&
      f.dimension === 2 && f.unit === 'Pa' && f.axes?.frequency_Hz !== undefined)
    if (!field) return
    return {
      title: 'Axial pressure',
      spec: { kind: 'profile', start_m: [0, 0, 0], end_m: [0, .38, 0], count: 193,
        source: { run, artifact, revision, field: field.name, name: 'Magnitude',
          mesh: field.mesh, checksum: field.hash, frame: field.frame, derived: true } },
    }
  }
  if (id === 'instrument-fork' && historyAxis === 'frequency') {
    const field = data.fields?.find(f => f.name === 'solid_acceleration_phasor' && f.association === 'point' &&
      f.dimension === 3 && f.unit === 'm/s^2' && f.axes?.frequency_Hz && f.components.includes('Im z'))
    if (!field) return
    return {
      title: 'Pad acceleration',
      spec: { kind: 'profile', start_m: [.050, 0, .0012], history_axis: 'frequency',
        phasor: 'amplitude', phasor_axis: 'z', phasor_view: 'polar',
        source: { run, artifact, revision, field: field.name, name: 'z amplitude',
          mesh: field.mesh, checksum: field.hash, frame: field.frame, derived: true } },
    }
  }
  if (id === 'ion-throat' && !historyAxis) {
    const c = data.fields?.find(f => f.name === 'concentration' && f.dimension === 2 &&
      f.association === 'point' && f.unit === 'mol/m^3' && !f.axes)
    if (!c) return
    return {
      title: 'Reservoir transition',
      spec: { kind: 'profile', count: 121, start_m: [0, 0, 0], end_m: [0, .0024, 0],
        source: { run, artifact, revision, field: c.name, name: c.name, mesh: c.mesh, checksum: c.hash, derived: false } },
    }
  }
  if ((id === 'flow-cell' || id === 'pin-insert' || id === 'square-duct-rans') && !historyAxis && data.foam?.cell_hash &&
      data.fields?.some(f => f.name === 'velocity' && f.unit === 'm/s' && f.dimension === 3)) {
    const insert = id === 'pin-insert'
    const duct = id === 'square-duct-rans'
    return {
      title: duct ? 'Developed duct · speed and pressure' : insert ? 'Pin passage · speed and pressure' : 'Twin passages',
      spec: { kind: 'cells', source: { run, artifact, revision },
        expressions: duct ? ['speed', 'p'] : insert ? ['speed', 'p', 'shear_rate'] : ['speed', 'curl_z', 'shear_rate', 'p'],
        view: { index: 0, normal: 2, percent: 50, palette: 'Viridis', edges: false } },
    }
  }
  if (id === 'offset-bend' && !historyAxis) {
    const axial = data.fields?.find(f => f.name === 'velocity' && f.association === 'point' &&
      f.dimension === 3 && f.unit === 'm/s' && f.components.includes('x') && !f.axes)
    if (!axial) return
    return {
      title: 'Release velocity',
      spec: { kind: 'profile', start_m: [.004, -.003, .003], end_m: [.004, .003, .003], count: 81,
        source: { run, artifact, revision, mesh: axial.mesh, field: axial.name, name: 'x', derived: false,
          checksum: axial.hash } },
    }
  }
  if (id === 'twin-driver') {
    const receiver = data.exterior?.[0]
    const pressure = data.fields?.find(item => item.name === 'acoustic_phasor' && item.dimension === 3 &&
      item.unit === 'Pa' && item.association === 'point' && item.axes?.frequency_Hz !== undefined)
    if (!receiver || !pressure) return
    return {
      title: 'Horizontal pattern',
      spec: {
        kind: 'profile', exterior_tag: receiver.tag, start_m: [0,0,0], count: 73,
        arc: { plane: 'zx', radius_m: 2, start_deg: -180, stop_deg: 180, plot: 'polar' },
        source: { run, artifact, revision, mesh: pressure.mesh, checksum: pressure.hash,
          field: pressure.name, name: 'Magnitude', frame: pressure.frame, derived: true },
      },
    }
  }
  if (id === 'drive-shaft' && !historyAxis) {
    const u = data.fields?.find(item => item.name === 'u' && item.dimension === 2 &&
      item.association === 'point' && item.unit === '1' && !item.axes)
    if (!u) return
    return {
      title: 'Section integral',
      spec: {
        kind: 'integral', level: 'domain', entities: [], revolved: false,
        source: { run, artifact, revision, field: u.name, mesh: u.mesh, checksum: u.hash, name: u.name, derived: false },
      },
    }
  }
  let template = templates.get(id)
  if (historyAxis === 'time') {
    if (id === 'metering-sleeve') template = {
      title: 'Land centre startup', field: 'velocity', quantity: 'y', history_axis: 'time', start_m: [.0045, .018, 0],
    }
    if (id === 'oil-heater') template = {
      title: 'Startup temperatures', field: 'temperature', history_axis: 'time', start_m: [.00615, .024, 0],
    }
  }
  if (!template || template.history_axis !== historyAxis) return
  const { title, field, quantity, ...location } = template
  const native = data.fields?.find((item) => item.name === field && item.association === 'point')
  if (!native || (quantity && quantity !== 'Magnitude' && !native.components.includes(quantity))) return
  if (id === 'loaded-sensor-rail' && (native.dimension !== 1 || native.unit !== 'N' || native.axes)) return
  if (id === 'vented-source-cavity' && (native.dimension !== 2 || native.unit !== 'Pa' ||
      native.axes?.frequency_Hz === undefined)) return
  if (id === 'vent-panel' && (native.dimension !== 2 || native.unit !== 'm' || native.axes)) return
  if (id === 'duct-pulse' && (native.dimension !== 2 || native.unit !== 'Pa' || native.axes?.time_s == null)) return
  if (id === 'pulse-latch' && (native.dimension !== 3 || native.unit !== 'm' || native.axes?.time_s == null)) return
  if (id === 'sleeve-pulse' && (native.dimension !== 2 || native.unit !== 'm' || native.axes?.time_s == null)) return
  if (['foil-heater', 'pulsed-annular-heater'].includes(id) &&
      (native.dimension !== 2 || native.unit !== 'K' || native.axes?.time_s == null)) return
  if (id === 'induction-sleeve' &&
      (native.dimension !== 2 || native.unit !== 'K' || native.axes?.frequency_Hz == null)) return
  if (id === 'plastic-tensile-coupon' &&
      (native.dimension !== 2 || native.unit !== '1' || native.axes?.time_s == null)) return
  if (id === 'sensor-carrier' && (native.dimension !== 3 || native.unit !== 'K' || native.axes?.time_s == null)) return
  if (id === 'gel-cassette' && (native.dimension !== 2 || native.unit !== 'mol/m^3' || native.axes?.time_s == null)) return
  if (id === 'sleeve-cell' && (native.dimension !== 2 || native.unit !== 'K' || native.axes)) return
  if (id === 'oil-heater' && historyAxis === 'time' &&
      (native.dimension !== 2 || native.unit !== 'K' || native.axes?.time_s == null)) return
  if (id === 'cyclone' && (native.dimension !== 3 || native.unit !== 'm/s' || native.axes)) return
  return {
    title,
    spec: {
      kind: 'profile', count: 65, ...location,
      source: { run, artifact, revision, field, mesh: native.mesh, checksum: native.hash,
        name: quantity ?? field, derived: quantity === 'Magnitude' || id === 'plastic-tensile-coupon',
        frame: native.axes ? native.frame : undefined },
    },
  }
}

export function tutorialAnalyses(...args: Parameters<typeof tutorialAnalysis>): AnalysisDraft[] {
  const main = tutorialAnalysis(...args)
  if (!main) return []
  const { spec } = main
  if (args[0] === 'settling-duct' && spec.kind === 'particle-trace' && spec.stokes) {
    return [main, { title: 'Droplet settling with Schiller–Naumann drag',
      spec: { ...spec, stokes: { ...spec.stokes, drag_model: 'schiller-naumann' } } }]
  }
  if (args[0] === 'lined-silencer' && spec.kind === 'profile' && args[5] === 'frequency') {
    const data = args[1]
    const field = data.fields?.find(f => f.name === 'active_intensity' && f.unit === 'W/m^2' &&
      f.dimension === 2 && f.layout?.endsWith('no azimuthal velocity') &&
      f.mesh === spec.source.mesh && f.frame === spec.source.frame)
    if (!field) return [main]
    const source = { ...spec.source, field: field.name, name: 'Magnitude', checksum: field.hash, derived: true }
    const analyses: AnalysisDraft[] = [main]
    for (const [label, title] of [['Liner', 'Liner absorbed power'], ['Outlet load', 'Outlet transmitted power']]) {
      const conditions = data.boundary_impedance?.filter(condition => condition.label === label)
      if (conditions?.length !== 1 || conditions[0].boundaries.length !== 1) continue
      analyses.push({ title, spec: { kind: 'integral', source, level: 'boundary', entities: conditions[0].boundaries,
        revolved: true, history_axis: 'frequency', reduction: 'outward' } })
    }
    return analyses
  }
  if (args[0] === 'pot-magnet' && spec.kind === 'profile') {
    return [main, {title: 'Armature magnetic force', spec: {
      kind: 'integral', source: spec.source, level: 'domain', entities: [], revolved: true, magnetic_force: true,
    }}]
  }
  if (args[0] === 'instrument-fork' && spec.kind === 'profile') {
    const source = spec.source
    const fields = args[1].fields?.filter(f => f.dimension === 3 && f.association === 'point' &&
      f.mesh === source.mesh && f.frame === source.frame && f.axes?.frequency_Hz)
    const displacement = fields?.find(f => f.name === 'displacement_phasor' && f.unit === 'm')
    const stress = fields?.find(f => f.name === 'elastic_stress_phasor' && f.unit === 'Pa')
    const lessons = [main]
    if (displacement) lessons.push({
      title: 'Pad displacement',
      spec: { ...spec, phasor_view: undefined,
        source: { ...source, field: displacement.name, checksum: displacement.hash } },
    })
    if (stress) lessons.push({
      title: 'Rail surface stress',
      spec: { kind: 'profile', start_m: [.0115, .0085, .0024], end_m: [.032, .0085, .0024], count: 65,
        source: { ...source, field: stress.name, name: 'Peak elastic von Mises stress', checksum: stress.hash } },
    })
    return lessons
  }
  if (args[0] === 'square-duct-rans' && spec.kind === 'cells') {
    const analyses = [main]
    const { fields, foam } = args[1]
    const pressure = fields?.find(f => f.name === 'pressure' && f.unit === 'Pa' && f.association === 'point')
    if (pressure) analyses.push({ title: 'Developed pressure trace',
      spec: { kind: 'profile', count: 81, start_m: [.68, .005, .005], end_m: [.93, .005, .005],
        source: { ...spec.source, field: pressure.name, name: pressure.name, mesh: pressure.mesh,
          checksum: pressure.hash, derived: false } },
    })
    const wall = foam?.wall
    if (wall?.status === 'available' && wall.measure_unit === 'm^2' && wall.boundaries.length) analyses.push({
      title: 'Developed wall friction',
      spec: { kind: 'wall', source: spec.source, boundary: wall.boundaries[0].boundary,
        quantity: 'skin_friction', reference_speed_m_s: 4, band: { axis: 'x', lower_m: .68, upper_m: .93 } },
    })
    return analyses
  }
  if (args[0] === 'pin-insert' && spec.kind === 'cells') {
    const wall = args[1].foam?.wall
    const candidates = wall?.status === 'available' && wall.measure_unit === 'm^2' ? wall.boundaries.filter(boundary => {
      const [x,y,z] = boundary.shear_Pa.maximum_at_m
      const radius = Math.hypot(x-.021, y)
      return radius >= .0008 && radius <= .0017 && z > 0 && z < .006
        && boundary.measure > .00003 && boundary.measure < .00007
    }) : []
    return candidates.length === 1 ? [main, {
      title: 'Centre pin friction',
      spec: { kind: 'wall', source: spec.source, boundary: candidates[0].boundary,
        quantity: 'skin_friction', reference_speed_m_s: .006 },
    }] : [main]
  }
  if (args[0] === 'cyclone' && spec.kind === 'profile') {
    const source = spec.source
    return [main, ...[6, 4].map((radius): AnalysisDraft => ({
      title: 'Circulation at ' + radius + ' mm',
      spec: { kind: 'profile', source, start_m: [0, 0, .004], count: 129,
        arc: { plane: 'xy', radius_m: radius / 1000, start_deg: 0, stop_deg: 360, tangential: true, plot: 'angle' } },
    })), { title: 'Signed port flow',
      spec: { kind: 'integral', level: 'boundary', entities: [], revolved: false, source } }]
  }
  if (args[0] === 'foil-heater' && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [{ title: 'Compare warm-up',
      spec: { ...spec, probe_index: 1, probes_m: [[.046, .0055, 0], [.003, .003, 0]] } }, main,
      { title: 'Inner bend', spec: { ...spec, start_m: [.046, .0055, 0] } }]
    const loss = args[1].fields?.find(f => f.name === 'ohmic_loss' && f.unit === 'W/m^3' &&
      f.dimension === 2 && f.association === 'point' && f.mesh === spec.source.mesh &&
      f.frame === spec.source.frame && f.axes?.time_s != null)
    if (loss) {
      const source = { ...spec.source, field: loss.name, name: loss.name, derived: true, checksum: loss.hash }
      list.push({ title: 'Loss across bend', spec: { kind: 'profile', source, count: 65,
        start_m: [.0458, .0055, 0], end_m: [.0472, .0055, 0] } },
        { title: 'Foil power', spec: { kind: 'integral', source, level: 'domain', entities: [], revolved: false } })
    }
    return list
  }
  if (args[0] === 'sensor-carrier' && spec.kind === 'profile') {
    return [{ ...main, spec: { ...spec, probes_m: [[0, 0, .0015], [.028, .008, .0015]] } }]
  }
  if (args[0] === 'pulsed-annular-heater' && spec.kind === 'profile') {
    const temperature: AnalysisDraft = { ...main, spec: { ...spec, probes_m: [[.010, .031, 0]] } }
    const heat = args[1].fields?.find(f => f.name === 'native_joule_heat' && f.unit === 'W/m^3' &&
      f.dimension === 2 && f.association === 'point' && f.mesh === spec.source.mesh &&
      f.frame === spec.source.frame && f.axes?.time_s != null)
    if (!heat) return [temperature]
    const source = { ...spec.source, field: heat.name, name: heat.name, checksum: heat.hash, derived: false }
    return [temperature, { title: 'Pulse power and energy', spec: { kind: 'integral', source,
      level: 'domain', entities: [], revolved: true, history_axis: 'time', reduction: 'integral' } }]
  }
  if (args[0] === 'induction-sleeve' && spec.kind === 'profile') {
    const loss = args[1].fields?.find(f => f.name === 'eddy_loss' && f.unit === 'W/m^3' &&
      f.dimension === 2 && f.association === 'point' && f.mesh === spec.source.mesh &&
      f.frame === spec.source.frame && f.axes?.frequency_Hz != null)
    if (!loss) return [main]
    const source = { ...spec.source, field: loss.name, name: loss.name, checksum: loss.hash, derived: false }
    return [main, { title: 'Eddy loss across the sleeve wall',
      spec: { kind: 'profile', source, start_m: [.005, .020, 0], end_m: [.010, .020, 0], count: 65 } },
    { title: 'Induction power by frequency', spec: { kind: 'integral', source, level: 'domain',
      entities: [], revolved: true, history_axis: 'frequency', reduction: 'integral' } }]
  }
  if (args[0] === 'plastic-tensile-coupon' && spec.kind === 'profile') {
    return [main, { title: 'Plastic strain through the reduced section',
      spec: { kind: 'profile', source: spec.source, start_m: [.00125, 0, 0],
        end_m: [.00125, .040, 0], count: 81 } }]
  }
  if (args[0] === 'pulse-latch' && spec.kind === 'profile') {
    return [{ ...main, spec: { ...spec, probes_m: [[.023, -.0005, .0011], [.008, 0, .0011]] } }]
  }
  if (args[0] === 'sleeve-pulse' && spec.kind === 'profile') {
    return [{ ...main, spec: { ...spec, probes_m: [[.015, .2, 0]] } }]
  }
  if (args[0] === 'vented-source-cavity' && spec.kind === 'profile') {
    return [{ ...main, spec: { ...spec, probes_m: [[.217, .023, 0]] } }]
  }
  if (args[0] === 'tracer-conversion' && spec.kind === 'profile') {
    const product = args[1].fields?.find(field => field.name === 'concentration_c2' && field.unit === 'mol/m^3' &&
      field.dimension === 3 && field.association === 'point' && field.mesh === spec.source.mesh && !field.axes)
    if (product) return [main, { title: 'Product along the cell',
      spec: { ...spec, source: { ...spec.source, field: product.name, name: product.name, checksum: product.hash } } }]
  }
  if (args[0] === 'gel-cassette' && spec.kind === 'profile') {
    const second = args[1].fields?.find(f => f.name === 'concentration_c2' && f.unit === 'mol/m^3' &&
      f.dimension === 2 && f.association === 'point' && f.mesh === spec.source.mesh &&
      f.frame === spec.source.frame && f.axes?.time_s != null)
    const first = { ...main, spec: { ...spec, probes_m: [[.002, 0, 0], [.007, 0, 0]] as typeof spec.probes_m } }
    if (!second) return [first]
    return [first, {
      title: 'Tracer c2 at the observation neck',
      spec: { ...first.spec, source: { ...spec.source, field: second.name, name: second.name, checksum: second.hash } },
    }]
  }
  if (args[0] === 'vent-panel' && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [main]
    for (const [field, unit, title, name] of [
      ['plate_moment', 'N', 'Web moment', 'yy'],
      ['plate_top', 'Pa', 'Top stress', 'yy'],
      ['plate_bottom', 'Pa', 'Bottom stress', 'yy'],
      ['plate_bending_energy', 'J/m^2', 'Bending energy', ''],
    ]) {
      const f = args[1].fields?.find(item => item.name === field && item.unit === unit && item.association === 'point' &&
        item.dimension === 2 && item.mesh === spec.source.mesh && !item.axes && (!name || item.components.includes(name)))
      if (!f) continue
      const source = { ...spec.source, field, name: name || field, derived: true, checksum: f.hash }
      list.push({ title, spec: name ? { ...spec, source } :
        { kind: 'integral', level: 'domain', entities: [], revolved: false, source } })
    }
    return list
  }
  if (['bushing', 'capacitor', 'copper-link', 'current'].includes(args[0]) && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [main]
    const dielectric = args[0] === 'bushing' || args[0] === 'capacitor'
    const radial = args[0] === 'bushing'
    for (const [name, unit, title, quantity] of [
      ['electric_field', 'V/m', radial ? 'Radial field' : 'Axial field', 'x'],
      dielectric ? ['electric_displacement', 'C/m^2', 'Electric displacement', 'x']
                 : ['conduction_current', 'A/m^2', 'Signed current density', 'x'],
      dielectric ? ['electric_energy', 'J/m^3', 'Stored energy', '']
                 : ['ohmic_loss', 'W/m^3', 'Resistive losses', ''],
    ]) {
      const f = args[1].fields?.find(item => item.name === name && item.unit === unit && item.association === 'point' &&
        item.mesh === spec.source.mesh && !item.axes && (!quantity || item.components.includes(quantity)))
      if (!f) continue
      const source = { ...spec.source, field: name, name: quantity || name, derived: true, checksum: f.hash }
      list.push({ title, spec: quantity ? { ...spec, source } :
        { kind: 'integral', level: 'domain', entities: [], revolved: radial, source } })
    }
    return list
  }
  if (args[0] === 'sleeve-cell' && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [main,
      { title: 'Across land', spec: { ...spec, count: 81, start_m: [.0038, .004, 0], end_m: [.005, .004, 0] } },
      { title: 'Across waist', spec: { ...spec, count: 81, start_m: [.0024, .008, 0], end_m: [.005, .008, 0] } },
    ]
    const q = args[1].fields?.find(f => f.name === 'electrolyte_heat' && f.association === 'point' &&
      f.unit === 'W/m^3' && f.dimension === 2 && f.mesh === spec.source.mesh && !f.axes)
    if (q) list.push({ title: 'Ohmic losses', spec: { ...spec,
      source: { ...spec.source, field: q.name, name: q.name, derived: true, checksum: q.hash } } })
    for (const [field, unit, title] of [['heat_flux', 'W/m^2', 'Sleeve power'], ['electrolyte_current', 'A/m^2', 'Sleeve current']]) {
      const f = args[1].fields?.find(item => item.name === field && item.unit === unit && item.association === 'point' &&
        item.dimension === 2 && item.mesh === spec.source.mesh && !item.axes && item.components.includes('x'))
      if (f) list.push({ title, spec: { kind: 'integral', level: 'boundary', entities: [], revolved: true,
        source: { ...spec.source, field, name: 'x', derived: false, checksum: f.hash } } })
    }
    return list
  }
  if (args[0] === 'ion-throat' && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [main]
    for (const [name, title] of [['ion_flux', 'Axial ion flux'], ['diffusive_flux', 'Diffusion'], ['migration_flux', 'Electrical drift']]) {
      const f = args[1].fields?.find(f => f.name === name && f.dimension === 2 && !f.axes &&
        f.mesh === spec.source.mesh && f.association === 'point' && f.unit === 'mol/(m^2*s)' && f.components.includes('y'))
      if (f) list.push({ title, spec: { ...spec, source: { ...spec.source, field: f.name, name: 'y', derived: true, checksum: f.hash } } })
    }
    return list
  }
  if (args[0] === 'oil-heater' && spec.kind === 'profile') {
    if (spec.history_axis === 'time') return [{ ...main, spec: { ...spec, probes_m: [[.007, .046, 0]] } }]
    const list: AnalysisDraft[] = [main, {
      title: 'Return profile',
      spec: { ...spec, start_m: [.005, .048, 0], end_m: [.0085, .048, 0] },
    }]
    for (const [field, unit, title] of [
      ['temperature_gradient', 'K/m', 'Radial gradient'], ['advective_rate', 'K/s', 'Parcel heating'],
      ['heat_advection', 'W/m^3', 'Advected power'],
    ]) {
      const f = args[1].fields?.find(item => item.name === field && item.unit === unit && item.association === 'point' &&
        item.dimension === 2 && !item.axes && item.mesh === spec.source.mesh && item.layout?.includes('meridional'))
      if (!f) continue
      const source = { ...spec.source, field, name: field === 'temperature_gradient' ? 'x' : field,
        checksum: f.hash, derived: true }
      list.push({ title, spec: field === 'heat_advection'
        ? { kind: 'integral', source, level: 'domain', entities: [], revolved: true }
        : { ...spec, source, count: 65, start_m: [.006, .024, 0], end_m: [.0073, .024, 0] } })
    }
    return list
  }
  if (['pressure-adapter', 'bracket', 'thermal-flexure'].includes(args[0]) && spec.kind === 'profile') {
    const list: AnalysisDraft[] = [main]
    const adapter = args[0] === 'pressure-adapter'
    const bracket = args[0] === 'bracket'
    const strain = args[1].fields?.find(f => f.name === 'small_strain' && f.association === 'point' &&
      f.unit === '1' && !f.axes && f.mesh === spec.source.mesh &&
      (adapter ? f.components.includes('Hoop') : f.components.length === (bracket ? 3 : 6)))
    if (strain) {
      const name = adapter ? 'Hoop' : bracket ? 'Maximum in-plane principal' : 'Maximum principal'
      list.push({ title: adapter ? 'Barrel hoop strain' : bracket ? 'Loaded edge strain' : 'Hot rail strain',
        spec: { ...spec, source: { ...spec.source, field: strain.name, name, checksum: strain.hash, derived: true } } })
    }
    if (args[0] === 'thermal-flexure' && spec.kind === 'profile') {
      const nose = { title: 'Nose drift', spec: { kind: 'profile' as const, source: spec.source, start_m: [.034, 0, .001] as [number, number, number] } }
      if (!args[1].fields?.some(f => f.name === spec.source.field && f.hash === spec.source.checksum && f.components.includes('x'))) return [...list, nose]
      return [...list, {
        title: 'Rail expansion',
        spec: { ...spec, source: { ...spec.source, name: 'x' }, count: 157,
          via_m: [[.027, .003, .001], [.030, 0, .001], [.027, -.003, .001]], end_m: [0, -.003, .001] },
      }, nose]
    }
    if (bracket) {
      const stress = args[1].fields?.find(f => f.name === 'stress' && f.association === 'point' &&
        f.unit === 'Pa' && !f.axes && f.dimension === 2 && f.mesh === spec.source.mesh && f.components.includes('xy'))
      if (stress) list.push({ title: 'Edge force and moment', spec: {
        kind: 'integral', level: 'boundary', entities: [], revolved: false,
        source: { ...spec.source, field: stress.name, name: 'xy', checksum: stress.hash, derived: false },
      } })
    }
    if (!adapter) return list
    const radial = args[1].fields?.find(f => f.name === 'displacement' && f.association === 'point' &&
      f.unit === 'm' && f.dimension === 2 && f.mesh === spec.source.mesh && !f.axes && f.components.includes('x'))
    if (radial) return [...list, {
      title: 'Bore expansion',
      spec: { ...spec, start_m: [.01, 0, 0], end_m: [.01, .072, 0],
        source: { ...spec.source, field: radial.name, name: 'x', checksum: radial.hash } },
    }]
    return list
  }
  if (args[0] === 'metering-sleeve' && spec.kind === 'profile' && !spec.history_axis) {
    const pressure = args[1].fields?.find(f => f.name === 'pressure' && f.association === 'point' &&
      f.unit === 'Pa' && f.dimension === 2 && f.mesh === spec.source.mesh && !f.axes)
    const dynamic = args[1].fields?.find(f => f.name === 'dynamic_pressure' && f.unit === 'Pa' && !f.axes &&
      f.association === 'point' && f.mesh === spec.source.mesh)
    const list = [main]
    if (dynamic) list.push({ title: 'Dynamic pressure across land',
      spec: { ...spec, source: { ...spec.source, field: dynamic.name, name: dynamic.name, checksum: dynamic.hash, derived: true } } })
    if (pressure) return [...list, {
      title: 'Pressure along sleeve',
      spec: { ...spec, start_m: [.0045, 0, 0], end_m: [.0045, .036, 0],
        source: { ...spec.source, field: pressure.name, name: pressure.name, checksum: pressure.hash } },
    }]
  }
  if (args[0] === 'offset-bend' && spec.kind === 'profile') {
    const curl = args[1].fields?.find(f => f.name === 'vorticity' && f.unit === '1/s' && f.dimension === 3 &&
      f.mesh === spec.source.mesh && f.association === 'point' && !f.axes && f.components.includes('z'))
    if (curl) return [main, {
      title: 'Signed vorticity',
      spec: { ...spec, source: { ...spec.source, field: curl.name, checksum: curl.hash, name: 'z', derived: true } },
    }]
  }
  if (args[0] === 'gas-mixer' && spec.kind === 'profile' &&
      args[1].fields?.some(field => field.name === 'velocity' && field.mesh === spec.source.mesh)) {
    const list: AnalysisDraft[] = [main, {
      title: 'Outlet traverse',
      spec: { ...spec, start_m: [.04, -.004, .002], end_m: [.04, .004, .002] },
    }, {
      title: 'Tracer flow',
      spec: { kind: 'integral', level: 'boundary', entities: [], revolved: false, source: spec.source },
    }]
    for (const [name, title] of [['diffusive_flux', 'Cross-stream diffusion'], ['convective_flux', 'Cross-stream advection'],
      ['species_flux', 'Net cross-stream flux']]) {
      const f = args[1].fields?.find(f => f.name === name && f.dimension === 3 && !f.axes &&
        f.mesh === spec.source.mesh && f.association === 'point' && f.unit === 'mol/(m^2*s)' && f.components.includes('y'))
      if (f) list.push({ title, spec: { ...spec, source: { ...spec.source, field: f.name, name: 'y', derived: true, checksum: f.hash } } })
    }
    return list
  }
  if (['cold-plate', 'conjugate-plate'].includes(args[0] ?? '') && spec.kind === 'profile' &&
      args[1].fields?.some(field => field.name === 'velocity' && field.mesh === spec.source.mesh)) {
    return [main, {
      title: 'Mixed outlet temperature',
      spec: { kind: 'integral', level: 'boundary', entities: [], revolved: false, source: spec.source },
    }]
  }
  if (args[0] === 'twin-driver' && spec.kind === 'profile' && args[5] === 'frequency') {
    return [{
      title: 'Beam map',
      spec: { ...spec, directivity: { normalization: 'axis', axis_deg: 0, log_frequency: false } },
    }, main]
  }
  if (args[0] === 'drive-shaft' && spec.kind === 'integral') {
    return [main, {
      title: 'Sixfold symmetry',
      spec: {
        kind: 'profile', source: spec.source, start_m: [0, 0, 0], count: 121,
        arc: { plane: 'xy', radius_m: .0085, start_deg: 0, stop_deg: 360, plot: 'polar' },
      },
    }]
  }
  if (args[0] === 'silencer' && spec.kind === 'profile') {
    const intensity = args[1].fields?.find(item => item.name === 'active_intensity' && item.unit === 'W/m^2'
      && item.association === 'point' && item.mesh === spec.source.mesh && item.frame === spec.source.frame)
    if (intensity) return [main, {
      title: 'Outlet active intensity',
      spec: {
        kind: 'profile', start_m: [.58, 0, 0], count: 65, history_axis: 'frequency',
        source: { ...spec.source, field: intensity.name, name: 'x', checksum: intensity.hash, derived: true },
      },
    }]
  }
  if (args[0] === 'gapped-core' && spec.kind === 'profile') {
    const h = args[1].fields?.find(item => item.name === 'magnetic_field_phasor' &&
      item.unit === 'A/m' && item.association === 'point' && item.axes?.frequency_Hz !== undefined)
    if (h && h.mesh === spec.source.mesh && h.frame === spec.source.frame) {
      return [main, {
        title: 'Pole face field',
        spec: {
          kind: 'profile', start_m: [.001, .018, 0], count: 65,
          source: { ...spec.source, field: h.name, name: 'x amplitude', checksum: h.hash, derived: true },
        },
      }]
    }
  }
  if (args[0] === 'splitter' && spec.kind === 'profile') {
    return [main, {
      title: 'Lower outlet velocity',
      spec: { ...spec, start_m: [.15, -.033, 0], end_m: [.15, -.027, 0] },
    }]
  }
  return [main]
}
