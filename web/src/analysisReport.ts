import { loadReadings, type StressResultant, transportReadings, type BoundaryTransport } from './transport'
import type { AcousticPowerAnalysis, AnalysisRun, CartesianGridAnalysis, IntegralAnalysis, DistributionAnalysis, DifferenceAnalysis, CellAnalysis, ProfileAnalysis, DetectorAnalysis, ParticleAnalysis, PdeDiffusionAnalysis, PhotochemicalAnalysis, StreamlineAnalysis, SupportReactionAnalysis, TemporalFieldAnalysis, TemporalWindow, WallAnalysis, FoamDomainFlowAnalysis, FoamFlowAnalysis, ThermalReactionAnalysis, SectionPortAnalysis } from '../../experiments/p2/contracts'
import { download } from './api'
import { fieldTitle, type FieldSource } from './scene'
import type { ProfileSample } from './ScientificChart'
import { wallQuantity, type WallAnalysisReport } from './WallAnalysis'
import type { Tracking } from './ParticleResults'

export type AnalysisSpec = PdeDiffusionAnalysis | AcousticPowerAnalysis | SectionPortAnalysis | IntegralAnalysis | DistributionAnalysis | CellAnalysis | ProfileAnalysis | DetectorAnalysis |
  ParticleAnalysis | PhotochemicalAnalysis | WallAnalysis | FoamDomainFlowAnalysis | FoamFlowAnalysis | ThermalReactionAnalysis | SupportReactionAnalysis | DifferenceAnalysis | StreamlineAnalysis | TemporalFieldAnalysis | CartesianGridAnalysis
export type SavedAnalysis = { analysis: string; version: number; title: string; spec: AnalysisSpec; modified: number }
export function sectionIntegralUnit(rate: string) {
  if (rate === 'W' || rate === 'W/m') return rate.replace('W', 'J')
  return rate.replace('/s', '').replace('/(m·s)', '/m')
}

export type SweepCase = { index: number; parameters: Record<string,string>; si?: Record<string,number> }
export function caseTitle(trial: SweepCase) {
  return ['Case ' + (trial.index + 1), ...Object.entries(trial.parameters).map(([k,v]) => k + ' = ' + v)].join(' · ')
}
type ExteriorSource = Omit<FieldSource, 'quantity'> & {
  quantity: { field: 'exterior_pressure_amplitude' | 'scattered_pressure_amplitude'; unit: 'Pa'; selection: string; frequency_Hz: number; frame: number }
}
export type Profile = {
  drop?: { label: string; initial: number }
  elements?: {cell: number; domain: number; value: number}[]
  curve?: ProfileAnalysis['curve']
  vertices?: number[]
  case?: SweepCase
  arc?: ProfileAnalysis['arc']
  source: FieldSource | ExteriorSource
  samples: ProfileSample[]
  method: string
  coordinates: string
  line_statistics?: LineStatistics
  sampled_coverage?: SampledCoverage
}
export function profileQuantity({ source, drop, arc }: Profile) {
  if (arc?.tangential) return 'Tangential velocity'
  const q = source.quantity
  const name = drop?.label ?? (q.field === 'scattered_pressure_amplitude' ? 'Scattered pressure amplitude' :
    q.field === 'exterior_pressure_amplitude' ? 'Exterior pressure amplitude' :
    fieldTitle(source as FieldSource))
  return name.replaceAll('_', ' ')
}
export function profileLabel(profile: Profile) {
  const { source } = profile
  const q = source.quantity
  const axis = 'frequency_Hz' in q && q.frequency_Hz != null ? q.frequency_Hz + ' Hz' :
    'time_s' in q ? q.time_s + ' s' : ''
  return [profileQuantity(profile), 'mode' in q ? 'Mode ' + q.mode : '', axis, 'r' + source.revision].filter(Boolean).join(' · ')
}
type SampledCoverage = {
  length_m: number
  sampled_m: number
  fraction: number
  ranges_m: [number, number][]
}
type LineStatistics = {
  length_m: number
  mean_absolute?: number
  max_absolute?: number
  max_absolute_index?: number
  max_absolute_m?: number
  integral: number
  mean: number
  rms: number
  standard_deviation: number
  method: string
}
export type ComparedSample = Pick<ProfileSample, 'distance_m' | 'xyz_m'> & {
  a: number | null
  b: number | null
  difference: number | null
  relative_percent: number | null
}
export type CellRow = {
  expression: string
  error?: string
  unit?: string
  weighted_mean?: number
  weighted_rms?: number
  weighted_standard_deviation?: number
  integral?: number
  integral_unit?: string
  minimum?: { value: number; cell: number; xyz_m: number[] }
  maximum?: { value: number; cell: number; xyz_m: number[] }
}
export type CellReport = {
  planar?: boolean
  count: number
  measure: number
  measure_unit: 'm^2' | 'm^3'
  distribution?: {
    index: number; edges: number[]; intervals: number[]; values_sha256: string;
    threshold?: number | null; below?: number; equal?: number; above?: number
  }
  section?: {
    axes: [number, number]
    planar: boolean
    index: number
    bounds: [number[], number[]]
    offset: number | null
    polygons: number[][]
    rectangles?: number[][]
  }
  source: FieldSource
  method: string
  association: string
  selection: string
  cell_hash: string
  time_directory: string
  archived_frames?: { frame: number; time_s: number }[]
  window?: {
    statistic: TemporalWindow['statistic']; start_s: number; end_s: number; values_sha256: string; inputs_sha256: string
    inputs: { frame: number; time_s: number; time_directory: string; cell_hash: string }[]
  }
  rows: CellRow[]
}
export function cellWindowProvenance(window?: CellReport['window']) {
  return window ? {
    headers: ['statistic', 'start_time_s', 'end_time_s', 'statistic_sha256', 'native_frames_sha256'],
    values: [window.statistic, window.start_s, window.end_s, window.values_sha256, window.inputs_sha256],
  } : { headers: [], values: [] }
}
type NodalExpression = { text: string; unit: string; inputs: Record<string, string>; value_hash: string }
type NodalExpressionReading = { expression: NodalExpression; integral: number; integral_unit: string; mean: number }
type NamedIntegralResult = { named_selection?: NonNullable<IntegralAnalysis['selection']> }

export type ParticleAnalysisReport = {
  kind: 'particle-trace'
  source: FieldSource
  tracking: Tracking
  method: string
  convergence?: string
  stokes_supported?: boolean
  velocity_frames: { frame: number; hash: string; time_s?: number }[]
}

export type DifferenceReport = {
  kind: 'field-difference'; source: FieldSource; reference: FieldSource; method: string
  difference_hash: string; count: number
  minimum: DifferenceExtreme; maximum: DifferenceExtreme
}

export type TemporalFieldReport = {
  kind: 'temporal-field'; source: FieldSource; window: TemporalWindow; duration_s: number; count: number; method: string
  frames: { frame: number; time_s: number; field_sha256: string }[]
  minimum: { node: number; xyz_m: number[]; value: number }
  maximum: { node: number; xyz_m: number[]; value: number }
}
type DifferenceExtreme = { value: number; a: number; b: number; node: number; xyz_m: number[] }

export type SeriesReport = NamedIntegralResult & {
  kind: 'series'
  probes?: (Pick<SeriesReport, 'xyz_m' | 'samples' | 'time_statistics'> & {
    difference?: Pick<SeriesReport, 'samples' | 'time_statistics'>
  })[]
  source: FieldSource
  axis: 'time' | 'frequency'
  axis_unit: 's' | 'Hz'
  xyz_m?: number[]
  expression?: NodalExpression
  expression_group?: { text: string; unit: string }[]
  native_flow?: { label: string; unit: string; domains?: [number, number]; boundaries: number[]; labels: (string | null)[]; checksum: string }
  native_wall?: { label: string; unit: string; boundary: number; boundary_label: string | null;
    measure: number; measure_unit: string; utility_hash: string; reference_speed_m_s?: number; band?: WallAnalysisReport['band'] }
  section_port?: { label: string; unit: 'm^2/s' | 'm^3/s' | 'Pa' | 'K' | 'mol/m^3' | 'mol/s' | 'mol/(m·s)' | 'W' | 'W/m'; boundary: number;
    boundary_label: string | null; thermal: boolean; species?: ('c' | 'c2')[]; heat_available?: boolean;
    reference_temperature_K?: number }
  acoustic_power?: { label: string; unit: 'W' | 'W/m'; domain: number | null; boundary: number | null }
  pde_diffusion?: { label: string; unit: 'm^2/s' | 'm^3/s'; domain: number; boundary: number | null;
    diffusivity_m2_s: number; revolved: boolean }
  thermal_reaction?: { label: string; unit: 'W' | 'J' | 'W/m' | 'J/m'; boundaries: number[] }
  support_reaction?: { tag: string; label: string; unit: 'N' | 'N/m'; axis: 'x' | 'y' | 'z'; boundaries: number[]; revolved: boolean }
  heat_monitor?: { checksum: string; rate_unit: 'W' | 'W/m' }
  method: string
  integration?: { level: 'domain' | 'boundary'; entities: number[]; measure: number; measure_unit: string;
    reduction: 'mean' | 'integral' | 'outward'; unit: string; revolved: boolean }
  phasor?: ProfileAnalysis['phasor']
  phasor_axis?: ProfileAnalysis['phasor_axis'] | null
  samples: { frame: number; coordinate: number; value: number | null; issue: string | null; source?: FieldSource
    step?: number
    pressure_hash?: string
    section_inputs?: Record<string, string>
    section_properties?: { density_kg_m3: number; heat_capacity_J_kg_K: number }
    outward_rate?: number
    expression?: NodalExpression
    expression_results?: NodalExpressionReading[]
    native_time?: string
    native_inputs?: { p: string; phi: string }
    native_wall?: { face_hash: string; stress_hash: string; y_plus_hash?: string }
    heat_reaction?: { outward_W?: number; outward_W_per_m?: number; checksum: string }
    support_checksum?: string
    complex?: {real: number; imaginary: number; amplitude: number; rms: number; phase: number | null} }[]
  time_statistics?: { integral: number; mean: number; rms: number; standard_deviation: number; start_s: number; end_s: number; method: string }
}
export type DistributionReport = {
  kind: 'distribution'; source: FieldSource; method: string; minimum: number; maximum: number
  mean: number; rms: number | null; deviation: number; quantiles: number[]
  edges: number[]; threshold?: number
} & (
  { spatial?: undefined; counts: number[]; count: number; below?: number; equal?: number; above?: number }
  | { spatial: { measure: number; measure_unit: 'm^2' | 'm^3'; domains: number[]; simplices: number;
        intervals: number[]; revolved?: true; below?: number; equal?: number; above?: number } }
)

export function distributionIntervals(report: DistributionReport) {
  if (report.spatial) {
    const {intervals, measure, measure_unit, below, equal, above} = report.spatial
    return {intervals, total: measure, unit: measure_unit.replace('^2', '²').replace('^3', '³'), below, equal, above}
  }
  return {intervals: report.counts, total: report.count, unit: 'nodes', below: report.below, equal: report.equal, above: report.above}
}

export function distributionRows(report: DistributionReport): [string, string | number][] {
  const q = report.source.quantity
  const suffix = ' (' + q.unit.replace('^2', '²').replace('^3', '³') + ')'
  const basis = distributionIntervals(report)
  const rows: [string, string | number][] = report.spatial ? [['Measure (' + basis.unit + ')', basis.total],
    ['Domains', report.spatial.domains.join(' ')], ['Linear cells', report.spatial.simplices]] : [['Nodes', basis.total]]
  if (report.spatial?.revolved) rows.push(['Measure basis', 'Full revolution with 2πr'])
  if (q.study === 'freq') rows.push(['Frequency (Hz)', q.frequency_Hz])
  if (q.study === 'time') rows.push(['Time (s)', q.time_s])
  if (q.study === 'eigen') rows.push(['Mode', q.mode])
  rows.push(['Minimum' + suffix, report.minimum], ['Maximum' + suffix, report.maximum],
    ['Mean' + suffix, report.mean], ['Standard deviation' + suffix, report.deviation])
  if (report.rms != null) rows.push(['RMS' + suffix, report.rms])
  for (const [i, label] of ['P5', 'P50', 'P95'].entries()) rows.push([label + suffix, report.quantiles[i]])
  if (report.threshold != null) {
    rows.push(['Threshold' + suffix, report.threshold])
    for (const [name, n] of [['Below', basis.below!], ['Equal', basis.equal!], ['Above', basis.above!]] as const)
      rows.push([name + ' (%)', 100 * n / basis.total], [name + ' (' + basis.unit + ')', n])
  }
  return rows
}

export type DirectivityReport = {
  kind: 'directivity'; source: FieldSource; method: string
  settings: NonNullable<ProfileAnalysis['directivity']>
  angles_deg: number[]; xyz_m: number[][]
  spectra: { frame: number; frequency_Hz: number; checksum: string; pressure_Pa: number[]
    reference_Pa: number | null; relative_dB: (number | null)[] }[]
}

export type AnalysisReport =
  | DirectivityReport
  | DistributionReport
  | DifferenceReport
  | TemporalFieldReport
  | CartesianGridReport
  | StreamlineReport
  | WallAnalysisReport
  | ParticleAnalysisReport
  | ProfileOverlayReport
  | (NamedIntegralResult & { kind: 'magnetic-force'; source: FieldSource; method: string; domains: number[]; air_domains: number[];
      axial_force_N: number; surface_m2: number; side_archive_hash: string; sample_hash: string })
  | (NamedIntegralResult & { kind: 'integral'; source: FieldSource; method: string; level: string; entities: number[]; integral: number;
      integral_unit: string; measure: number; measure_unit: string; mean: number; expression?: NodalExpression
      expression_results?: NodalExpressionReading[]
      resultant?: StressResultant; port?: BoundaryTransport; outward?: { value: number; unit: string; mass?: number; mass_unit?: string; density_kg_m3?: number } })
  | { kind: 'detector'; source: AnalysisRun; detector: number; label: string; measurement: string; method: string;
      wavelengths_nm: number[]; edges_nm: number[] | null; raw_W: number[]; factors: number[]; contributions: number[];
      unit: 'W' | 'A'; total: number; standard_error: number; profile_hash: string }
  | { kind: 'photochemistry'; volume?: import('./opticalGrid').ChemicalVolume; surface?: import('./ChemicalSurface').SurfaceAmount; source: AnalysisRun; method: string; assumption: string; uncertainty: string;
      evaluation: string; mean_mol_m3?: number; mean_mol_m2?: number; total_mol: number; se_mol: number; yield_hash: string;
      share_hash: string; wavelengths_nm: number[]; yields: number[]; shares: number[]; band_mol: number[] }
  | { kind: 'cells'; cells: CellReport }
  | SeriesReport
  | { kind: 'profile'; primary: Profile; reference?: Profile; comparison?: ComparedSample[];
      coverage?: number; relative_l2_percent?: number; comparison_method?: string; difference_statistics?: LineStatistics;
      difference_sampled_coverage?: SampledCoverage }

type TimeProfile = Omit<Profile, 'source'> & { source: FieldSource & { quantity: Extract<FieldSource['quantity'], { study: 'time' }> } }
export type ProfileOverlayReport = { kind: 'profile-overlay'; source: TimeProfile['source']; curves: TimeProfile[]; method: string }

export type CartesianGridReport = {
  kind: 'cartesian-grid'; source: FieldSource; method: string; sample_hash: string
  axes_m: [number[], number[], number[]]; values: (number | null)[]; inside: number
  minimum: number | null; maximum: number | null
}

export type StreamlineReport = {
  kind: 'streamlines'; source: FieldSource; method: string; streamline_hash: string
  lines: { seed: number; samples: { distance_m: number; xyz_m: number[]; speed_m_s: number }[]
    stops: { direction: 'backward' | 'forward'; status: string; boundary: number | null }[] }[]
}

type Value = string | number | null | undefined
export type AnalysisFigure = { png: string; label: string; legend: { label: string; colour: string; pattern: string }[] }
export function lineSummary(report: AnalysisReport) {
  if (report.kind !== 'profile' || report.primary.samples.length < 2) return
  const unit = report.primary.source.quantity.unit
  const curves = [{
    name: report.reference ? 'A' : 'Profile', stats: report.primary.line_statistics, coverage: report.primary.sampled_coverage,
  }]
  if (report.reference) curves.push(
    { name: 'B', stats: report.reference.line_statistics, coverage: report.reference.sampled_coverage },
    { name: 'B − A', stats: report.difference_statistics, coverage: report.difference_sampled_coverage },
  )
  const stats = curves.find(curve => curve.stats)?.stats
  const partialCoverage = curves.some(curve => curve.coverage && curve.coverage.fraction < 1)
  const missing = report.primary.samples.some(s => s.value === null) ||
    report.reference?.samples.some(s => s.value === null) || partialCoverage
  if (!stats && !missing) return
  const norm = report.relative_l2_percent
  const note = [stats?.method,
    partialCoverage && 'Sampled length counts intervals with a value at both endpoints. Refine spacing near boundaries and narrow gaps.',
    norm != null && 'Relative L² difference ‖B − A‖ / ‖A‖ = ' +
    Number(norm.toPrecision(7)) + '%.', missing && 'Missing samples prevent totals for the affected curves.']
    .filter(Boolean).join(' ')
  const integrated = unit === '1' ? 'm' : unit.includes('/') ? '(' + unit + ')·m' : unit + '·m'
  const arc = report.primary.arc
  const integral = arc?.tangential
    ? (arc.stop_deg - arc.start_deg === 360 ? 'Circulation (m²/s)' : 'Tangential integral (m²/s)')
    : 'Integral (' + integrated + ')'
  const showStatistics = !!stats || !partialCoverage
  const labels = [...(partialCoverage ? ['Requested length (m)', 'Sampled length (m)', 'Sampled coverage (%)'] : []),
    ...(showStatistics ? [
    'Length (m)', integral,
    'Mean (' + unit + ')', 'RMS (' + unit + ')', 'Std. dev. (' + unit + ')',
    'Mean absolute (' + unit + ')', 'Max absolute (' + unit + ')', 'Distance at max absolute (m)',
  ] : [])]
  const rows = curves.map(({name, stats: v, coverage}) => ({
    name, values: [
      ...(partialCoverage ? [coverage?.length_m, coverage?.sampled_m, coverage && 100*coverage.fraction] : []),
      ...(showStatistics ? [v?.length_m, v?.integral, v?.mean, v?.rms, v?.standard_deviation,
        v?.mean_absolute, v?.max_absolute, v?.max_absolute_m] : []),
    ],
  }))
  return { note, labels, rows }
}

const formulaHeadings = ['Expression', 'Input checksums', 'Expression value checksum']
function formulaCells(expression?: NodalExpression) {
  return [expression?.text, expression && JSON.stringify(expression.inputs), expression?.value_hash]
}

export function resultTable(report: AnalysisReport): { headings: string[]; rows: Value[][] } {
  if (report.kind === 'profile-overlay') return {
    headings: ['Time (s)', 'Arc length (m)', 'X (m)', 'Y (m)', 'Z (m)', `Value (${report.source.quantity.unit})`,
      'Status', 'Archived field SHA-256'],
    rows: report.curves.flatMap(({ source, samples }) => samples.map(sample => [
      source.quantity.time_s, sample.distance_m, ...sample.xyz_m, sample.value,
      sample.value === null ? 'Outside field' : 'Sampled', source.evaluation?.checksum,
    ])),
  }
  if (report.kind === 'cartesian-grid') {
    const [x, y, z] = report.axes_m
    return { headings: ['X (m)', 'Y (m)', 'Z (m)', `Value (${report.source.quantity.unit})`, 'Status'],
      rows: x.flatMap((a, i) => y.flatMap((b, j) => z.map((c, k) => {
        const value = report.values[(i * y.length + j) * z.length + k]
        return [a, b, c, value, value === null ? 'Outside field' : 'Sampled']
      }))) }
  }
  if (report.kind === 'streamlines') return {
    headings: ['Seed', 'Signed arc length (m)', 'X (m)', 'Y (m)', 'Z (m)', 'Speed (m/s)'],
    rows: report.lines.flatMap(line => line.samples.map(point => [
      line.seed, point.distance_m, ...point.xyz_m, point.speed_m_s,
    ])),
  }
  if (report.kind === 'field-difference') {
    const unit = report.source.quantity.unit
    return { headings: ['Extremum', 'Node', 'X (m)', 'Y (m)', 'Z (m)', `A (${unit})`, `B (${unit})`, `B − A (${unit})`],
      rows: ['minimum', 'maximum'].map(end => {
        const point = end === 'minimum' ? report.minimum : report.maximum
        return [end, point.node, ...point.xyz_m, point.a, point.b, point.value]
      }) }
  }
  if (report.kind === 'temporal-field') return {
    headings: ['Extremum', 'Node', 'X (m)', 'Y (m)', 'Z (m)', `Value (${report.source.quantity.unit})`],
    rows: (['minimum', 'maximum'] as const).map(end => {
      const hit = report[end]
      return [end, hit.node, ...hit.xyz_m, hit.value]
    }),
  }
  if (report.kind === 'particle-trace') {
    const { tracking } = report
    const tracks = 'tracks' in tracking ? tracking.tracks : [tracking]
    return {
      headings: ['Particle', 'Statistical weight', 'Time (s)', 'X (m)', 'Y (m)', 'Z (m)',
        'Vx (m/s)', 'Vy (m/s)', 'Vz (m/s)', 'Integrated pressure (Pa·s)',
        'Termination', 'Boundary'],
      rows: tracks.flatMap((track, particle) => track.time_s.map((time, point) => [
        particle + 1, track.summary.statistical_weight, time, ...track.position_m[point],
        ...(track.velocity_m_s?.[point] ?? [null, null, null]), track.pressure_integral_Pa_s?.[point],
        track.summary.termination_status, track.summary.termination_boundary,
      ])),
    }
  }
  if (report.kind === 'wall') {
    const data = report.faces
    const title = report.quantity === 'shear' ? 'Shear magnitude (Pa)' : report.quantity === 'y_plus' ? 'Wall y+' :
      wallQuantity[report.quantity] + (report.unit === '1' ? '' : ' ('+report.unit+')')
    if (!data) return {
      headings: ['Boundary', 'Statistic', title],
      rows: Object.entries(report.statistics).map(([key, value]) => [report.boundary, key, value]),
    }
    return {
      headings: ['Native face', 'Boundary', 'Centre X (m)', 'Centre Y (m)', 'Centre Z (m)',
        'Measure (' + report.measure_unit + ')', title, 'Traction X (Pa)', 'Traction Y (Pa)', 'Traction Z (Pa)'],
      rows: data.native_face.map((id, index) => [id, report.boundary, ...data.centre_m[index],
        data.measure[index], data.values[index], ...data.traction_Pa[index]]),
    }
  }
  if (report.kind === 'directivity') return {
    headings: ['Angle (°)', 'Frequency (Hz)', 'Frame', 'X (m)', 'Y (m)', 'Z (m)', 'Amplitude (Pa)',
      'Reference (Pa)', 'Relative (dB)', 'Phasor SHA-256'],
    rows: report.spectra.flatMap(s => report.angles_deg.map((angle,i) => [
      angle, s.frequency_Hz, s.frame, ...report.xyz_m[i], s.pressure_Pa[i], s.reference_Pa, s.relative_dB[i], s.checksum,
    ])),
  }
  if (report.kind === 'distribution') {
    const {intervals, total, unit} = distributionIntervals(report)
    return {
      headings: ['Interval', 'Lower (' + report.source.quantity.unit + ')', 'Upper (' + report.source.quantity.unit + ')',
        report.spatial ? 'Measure (' + unit + ')' : 'Nodes', 'Share (%)'],
      rows: intervals.map((n, i) => [i + 1, report.edges[i], report.edges[i + 1], n, 100 * n / total]),
    }
  }
  if (report.kind === 'magnetic-force') return {
    headings: ['Domains', 'Air domains', 'Axial force along +Y (N)', 'Revolved surface (m²)', 'Native side field SHA-256', 'Sample SHA-256'],
    rows: [[report.domains.join(' '), report.air_domains.join(' '), report.axial_force_N, report.surface_m2,
      report.side_archive_hash, report.sample_hash]],
  }
  if (report.kind === 'integral' && report.expression_results) return {
    headings: ['Selection', 'Entity IDs', 'Measure', 'Measure unit', 'Integral', 'Integral unit', 'Weighted mean',
      ...formulaHeadings],
    rows: report.expression_results.map(row => [report.level, report.entities.join(' '), report.measure, report.measure_unit,
      row.integral, row.integral_unit, row.mean, ...formulaCells(row.expression)]),
  }
  if (report.kind === 'integral') return {
    headings: ['Field', 'Quantity', 'Selection', 'Entity IDs', `Measure (${report.measure_unit})`,
      `Integral (${report.integral_unit})`, `Mean (${report.expression?.unit ?? report.source.quantity.unit})`,
      ...(report.expression ? formulaHeadings : []),
      ...(report.resultant?.stress_domain !== undefined ? ['Outward domain'] : []),
      ...(report.resultant ? loadReadings(report.resultant).map(([label,,unit]) => label + ' (' + unit + ')') : []),
      ...(report.resultant ? ['Stress SHA-256', 'Mesh SHA-256', 'Solution SHA-256'] : []),
      ...(report.outward?.mass != null ? ['Net outward mass flow (' + report.outward.mass_unit + ')', 'Density (kg/m³)'] : []),
      ...(report.outward ? ['Net outward rate (' + report.outward.unit + ')'] : []),
      ...(report.port ? ['Outward normal', ...transportReadings(report.port).map(([label,,unit]) => label + ' (' + unit + ')'),
        'Bidirectional flow detected', 'Velocity SHA-256'] : [])],
    rows: [[report.source.evaluation?.field, report.source.evaluation?.name, report.level, report.entities.join(' '),
      report.measure, report.integral, report.mean, ...(report.expression ? formulaCells(report.expression) : []),
      ...(report.resultant?.stress_domain !== undefined ? [report.resultant.stress_domain] : []),
      ...(report.resultant ? loadReadings(report.resultant).map(([,value]) => value) : []),
      ...(report.resultant ? [report.source.evaluation?.checksum, report.source.mesh_hash, report.source.artifact] : []),
      ...(report.outward?.mass != null ? [report.outward.mass, report.outward.density_kg_m3] : []),
      ...(report.outward ? [report.outward.value] : []),
      ...(report.port ? [report.port.normal,
        ...transportReadings(report.port).map(([,value]) => value), report.port.bidirectional ? 'yes' : 'no', report.port.velocity_hash] : [])]],
  }
  if (report.kind === 'detector') return {
    headings: ['Wavelength (nm)', ...(report.edges_nm ? ['Lower (nm)', 'Upper (nm)'] : []),
      'Unweighted (W)', report.unit === 'W' ? 'Transmission' : 'Response (A/W)', 'Signal (' + report.unit + ')'],
    rows: report.wavelengths_nm.map((w, i) => [w, ...(report.edges_nm ? [report.edges_nm[i], report.edges_nm[i+1]] : []),
      report.raw_W[i], report.factors[i], report.contributions[i]]),
  }
  if (report.kind === 'photochemistry') return {
    headings: ['Wavelength (nm)', 'Yield (mol/mol photons)', 'Share', 'Amount (mol)'],
    rows: report.wavelengths_nm.map((w,i) => [w, report.yields[i], report.shares[i], report.band_mol[i]]),
  }
  if (report.kind === 'series' && report.expression_group && report.integration) {
    const scope = report.integration
    const group = report.expression_group
    return {
      headings: [report.axis === 'time' ? 'Time (s)' : 'Frequency (Hz)', 'Frame', 'Selection', 'Entity IDs', 'Measure',
        'Measure unit', 'Integral', 'Integral unit', 'Weighted mean', 'Mean unit', ...formulaHeadings,
        'Native field checksum', 'Mesh SHA-256', 'Status'],
      rows: report.samples.flatMap(sample => group.map(({ text }, index) => {
        const row = sample.expression_results?.[index]
        return [sample.coordinate, sample.frame, scope.level, scope.entities.join(' '), scope.measure, scope.measure_unit,
          row?.integral, row?.integral_unit, row?.mean, row?.expression.unit,
          ...(row ? formulaCells(row.expression) : [text, null, null]),
          sample.source?.evaluation?.checksum, sample.source?.mesh_hash, sample.issue]
      })),
    }
  }
  if (report.kind === 'series') {
    const axis = report.axis === 'time' ? 'Time' : 'Frequency'
    const wall = report.native_wall
    const section = report.section_port
    const diffusion = report.pde_diffusion
    const support = report.support_reaction
    const species = section?.species ?? []
    const heat = section?.reference_temperature_K !== undefined
    const unit = section?.unit ?? diffusion?.unit ?? report.acoustic_power?.unit ?? wall?.unit ?? report.thermal_reaction?.unit ?? support?.unit ?? report.native_flow?.unit ?? report.integration?.unit ?? report.source.quantity.unit
    const label = section?.label ?? diffusion?.label ?? report.acoustic_power?.label ?? wall?.label ?? report.thermal_reaction?.label ?? support?.label ?? report.native_flow?.label ??
      (report.integration?.reduction === 'outward' ? 'Outward power' : report.integration?.reduction || report.phasor || 'Value')
    const timeIntegralUnit = support ? (support.unit === 'N/m' ? 'N·s/m' : 'N·s') :
      section || diffusion || report.native_flow?.domains || unit === 'W' || unit === 'W/m' ? sectionIntegralUnit(unit) :
        report.thermal_reaction ? unit.replace('W', 'J') : unit + '·s'
    const probes = [report, ...(report.probes ?? [])]
    const stats = probes.some(p => !!p.time_statistics)
    return {
      headings: [...(report.probes ? ['Probe'] : []), `${axis} (${report.axis_unit})`, 'Frame', ...(report.heat_monitor ? ['Solver step'] : []),
        `${label} (${report.phasor==='phase'?'°':unit})`,
        ...(section ? ['Boundary', 'Boundary label', 'Velocity SHA-256', 'Pressure SHA-256', 'Temperature SHA-256',
          ...species.map(key => `${key} concentration SHA-256`), 'Mesh SHA-256',
          ...(heat ? ['Heat reference temperature (K)', 'Density (kg/m^3)', 'Heat capacity (J/(kg·K))'] : [])]
          : report.acoustic_power ? [...(report.acoustic_power.domain === null ? [] : ['Domain']),
            ...(report.acoustic_power.boundary === null ? [] : ['Boundary']), 'Pressure SHA-256']
          : diffusion ? ['Domain', ...(diffusion.boundary === null ? [] : ['Boundary']), 'Diffusivity (m^2/s)', 'Full revolution']
          : support ? ['Support', 'Boundary IDs', 'Force component', 'Native reaction SHA-256']
          : report.integration ? ['Selection level', 'Entities', 'Measure', 'Measure unit', 'Revolved', 'Native field checksum', 'Mesh SHA-256']
          : report.native_flow?.domains ? ['Domain A', 'Domain B', 'Native time directory', 'phi SHA-256', 'History SHA-256']
          : report.native_flow ? ['Boundary IDs', 'Boundary labels', 'Native time directory', 'p SHA-256', 'phi SHA-256', 'History SHA-256']
            : wall ? ['Wall boundary', 'Wall label', 'Wall measure', 'Measure unit', 'Reference speed (m/s)',
              ...(wall.band ? ['Face range axis', 'Lower bound (m)', 'Upper bound (m)'] : []),
              'Native time directory', 'Wall faces SHA-256', 'wallShearStress SHA-256', 'yPlus SHA-256', 'foamPostProcess SHA-256']
            : report.heat_monitor ? ['Boundary IDs', `Solver reaction (${report.heat_monitor.rate_unit})`, 'History SHA-256']
              : report.thermal_reaction ? ['Boundary IDs', `Solver reaction (${unit.endsWith('/m') ? 'W/m' : 'W'})`, 'Nodal reaction SHA-256']
                : ['X (m)', 'Y (m)', 'Z (m)']),
        'Issue', 'Frame field hash',
        ...(report.expression ? formulaHeadings : []),
        ...(report.probes && report.axis === 'time' ? [`Difference from A (${unit})`, 'Difference issue'] : []),
        ...(report.phasor ? ['Component', `Real (${unit})`, `Imaginary (${unit})`, `Amplitude (${unit})`,
          `RMS (${unit})`, 'Phase (°)', 'Native field checksum'] : []),
        ...(stats ? [`Time integral (${timeIntegralUnit})`, `Time mean (${unit})`, `Time RMS (${unit})`,
          `Time standard deviation (${unit})`, 'Start (s)', 'End (s)', 'Time reduction method'] : [])],
      rows: probes.flatMap(({ samples, xyz_m, time_statistics: summary }, i) => samples.map(sample => [
        ...(report.probes ? ['ABCD'[i]] : []), sample.coordinate, sample.frame < 0 ? null : sample.frame,
        ...(report.heat_monitor ? [sample.step] : []), sample.value,
        ...(section ? [section.boundary, section.boundary_label, sample.section_inputs?.velocity_sha256,
          sample.section_inputs?.pressure_sha256, sample.section_inputs?.temperature_sha256,
          ...species.map(key => sample.section_inputs?.[key === 'c' ? 'concentration_sha256' : 'concentration_c2_sha256']),
          sample.section_inputs?.mesh_sha256,
          ...(heat ? [section.reference_temperature_K, sample.section_properties?.density_kg_m3,
            sample.section_properties?.heat_capacity_J_kg_K] : [])]
          : report.acoustic_power ? [...(report.acoustic_power.domain === null ? [] : [report.acoustic_power.domain]),
            ...(report.acoustic_power.boundary === null ? [] : [report.acoustic_power.boundary]), sample.pressure_hash]
          : diffusion ? [diffusion.domain, ...(diffusion.boundary === null ? [] : [diffusion.boundary]),
            diffusion.diffusivity_m2_s, diffusion.revolved ? 'Yes' : 'No']
          : support ? [support.tag, support.boundaries.join(' '), support.axis, sample.support_checksum]
          : report.integration ? [report.integration.level, report.integration.entities.join(' '),
          report.integration.measure, report.integration.measure_unit, report.integration.revolved ? 'Yes' : 'No',
          sample.source?.evaluation?.checksum, sample.source?.mesh_hash] : report.native_flow?.domains ? [
            ...report.native_flow.domains, sample.native_time, sample.native_inputs?.phi, report.native_flow.checksum]
          : report.native_flow ? [report.native_flow.boundaries.join(' '),
            report.native_flow.labels.join(' · '), sample.native_time, sample.native_inputs?.p, sample.native_inputs?.phi,
            report.native_flow.checksum] : wall ? [wall.boundary, wall.boundary_label, wall.measure, wall.measure_unit,
              wall.reference_speed_m_s, ...(wall.band ? [wall.band.axis, wall.band.lower_m, wall.band.upper_m] : []),
              sample.native_time, sample.native_wall?.face_hash, sample.native_wall?.stress_hash,
              sample.native_wall?.y_plus_hash, wall.utility_hash] : report.heat_monitor ? [report.thermal_reaction?.boundaries.join(' '),
                sample.outward_rate, report.heat_monitor.checksum] : report.thermal_reaction ? [report.thermal_reaction.boundaries.join(' '),
              sample.heat_reaction?.outward_W ?? sample.heat_reaction?.outward_W_per_m, sample.heat_reaction?.checksum] : xyz_m ?? []),
        sample.issue, sample.source?.field_hash,
        ...(report.expression ? formulaCells(sample.expression) : []),
        ...(report.probes && report.axis === 'time' ? [
          report.probes[i-1]?.difference?.samples[sample.frame].value,
          report.probes[i-1]?.difference?.samples[sample.frame].issue] : []),
        ...(report.phasor ? [report.phasor_axis, sample.complex?.real, sample.complex?.imaginary,
          sample.complex?.amplitude, sample.complex?.rms, sample.complex?.phase, sample.source?.evaluation?.checksum] : []),
        ...(stats ? [summary?.integral, summary?.mean, summary?.rms, summary?.standard_deviation, summary?.start_s,
          summary?.end_s, summary?.method] : [])])),
    }
  }
  if (report.kind === 'cells') {
    return {
      headings: ['Expression', 'Unit', 'Weighted mean', 'Weighted RMS', 'Standard deviation', 'Integral',
        'Integral unit', 'Min', 'Min cell', 'Min X (m)', 'Min Y (m)', 'Min Z (m)',
        'Max', 'Max cell', 'Max X (m)', 'Max Y (m)', 'Max Z (m)', 'Issue'],
      rows: report.cells.rows.map((r) => [
        r.expression, r.unit, r.weighted_mean, r.weighted_rms, r.weighted_standard_deviation,
        r.integral, r.integral_unit,
        r.minimum?.value, r.minimum?.cell, ...(r.minimum?.xyz_m || [null, null, null]),
        r.maximum?.value, r.maximum?.cell, ...(r.maximum?.xyz_m || [null, null, null]), r.error,
      ]),
    }
  }
  const unit = report.primary.source.quantity.unit
  const arc = report.primary.arc
  const vertices = report.primary.vertices
  const vertex = (index: number) => index < 0 ? '' : index === 0 ? 'Start' :
    index === vertices!.length - 1 ? 'End' : 'Via ' + index
  const coordinates = [...(report.primary.curve ? ['Parameter s'] : []), ...(vertices ? ['Vertex'] : []), ...(arc ? ['Angle (°)'] : []), 'Distance (m)', 'X (m)', 'Y (m)', 'Z (m)']
  const location = (r: { distance_m: number; xyz_m: number[] }, i: number) =>
    [...(report.primary.curve ? [report.primary.samples[i].parameter] : []), ...(vertices ? [vertex(vertices.indexOf(i))] : []), ...(arc ? [report.primary.samples[i].angle_deg] : []), r.distance_m, ...r.xyz_m]
  const prefix = report.primary.drop ? report.primary.drop.label + ' ' : ''
  if (report.comparison) return {
    headings: [...coordinates, `${prefix}A (${unit})`, `${prefix}B (${unit})`, `B − A (${unit})`, 'Relative change (%)'],
    rows: report.comparison.map((r, i) => [...location(r, i), r.a, r.b, r.difference, r.relative_percent]),
  }
  if (report.primary.elements?.length) {
    const point = report.primary.samples[0]
    return {
      headings: [...coordinates, `Nodal (${unit})`, 'Domain', 'VTU cell (0-based)', `Element (${unit})`],
      rows: report.primary.elements.map(el => [...location(point, 0), point.value, el.domain, el.cell, el.value]),
    }
  }
  return {
    headings: [...coordinates, `${arc?.tangential ? 'Tangential velocity' : 'Value'} (${unit})`],
    rows: report.primary.samples.map((r, i) => [...location(r, i), r.value]),
  }
}

function sources(report: AnalysisReport) {
  if (report.kind === 'field-difference') return [report.source, report.reference]
  if (report.kind === 'photochemistry' || report.kind === 'detector' || report.kind === 'wall') return []
  if (report.kind === 'directivity' || report.kind === 'distribution' || report.kind === 'series' || report.kind === 'integral' ||
      report.kind === 'magnetic-force' || report.kind === 'particle-trace' || report.kind === 'streamlines' ||
      report.kind === 'temporal-field' || report.kind === 'cartesian-grid' || report.kind === 'profile-overlay') return [report.source]
  return report.kind === 'cells' ? [report.cells.source] : [report.primary.source, report.reference?.source]
}

function method(report: AnalysisReport) {
  if (report.kind === 'field-difference' || report.kind === 'temporal-field') return report.method + ' ' + report.count + ' nodes.'
  if (report.kind === 'detector') return report.label + ' · ' + report.measurement + '. Total ' +
    report.total + ' ' + report.unit + '. Optical standard error ' + report.standard_error + ' ' + report.unit + '. ' + report.method
  if (report.kind === 'photochemistry') return [report.method, report.evaluation, report.assumption,
    report.uncertainty, 'Integrated amount ' + report.total_mol + ' mol. Optical standard error ' + report.se_mol +
    ' mol.', report.surface ? 'Surface mean ' + report.mean_mol_m2 + ' mol/m² over ' + report.surface.area_m2 +
    ' m².' : 'Grid mean ' + report.mean_mol_m3 + ' mol/m³.'].join(' ')
  if (report.kind === 'directivity' || report.kind === 'distribution' || report.kind === 'series' ||
      report.kind === 'integral' || report.kind === 'wall' || report.kind === 'magnetic-force' ||
      report.kind === 'particle-trace' || report.kind === 'streamlines' || report.kind === 'cartesian-grid' ||
      report.kind === 'profile-overlay') return report.method
  return report.kind === 'cells' ? report.cells.method : [report.primary.method, report.comparison_method].filter(Boolean).join(' · ')
}

export function csvCell(value: Value | boolean) {
  const content = typeof value === 'string' && /^[\s]*[=+@-]/.test(value) ? "'" + value : String(value ?? '')
  return '"' + content.replaceAll('"', '""') + '"'
}

const escape = (value: Value) => String(value ?? '—').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!
))

function htmlTable(label: string, headings: string[], rows: Value[][], rowHeadings = false) {
  const header = headings.map(value => `<th scope="col">${escape(value)}</th>`).join('')
  const data = rows.map(row => '<tr>' + row.map((value, index) => rowHeadings && index === 0
    ? `<th scope="row">${escape(value)}</th>` : `<td>${escape(value)}</td>`).join('') + '</tr>').join('')
  return `<div class="report-table" role="region" aria-label="${escape(label)}" tabindex="0">` +
    `<table><thead><tr>${header}</tr></thead><tbody>${data}</tbody></table></div>`
}

function htmlAnalysis(spec: AnalysisSpec, report: AnalysisReport, graphics: AnalysisFigure[] = [], subheading = false,
                      attachment?: { stem: string; title: string }) {
  const data = resultTable(report)
  const { headings, rows } = data
  const [a, b] = sources(report)
  const lines = lineSummary(report)
  const cases = report.kind === 'profile' ? [report.primary.case, report.reference?.case] : []
  const profiles = report.kind === 'profile' ? [report.primary, report.reference] : []
  const provenance = report.kind === 'detector'
    ? `<li>Run ${escape(report.source.run)} · Revision ${report.source.revision}<br>Artifact <code>${escape(report.source.artifact)}</code><br>` +
      `Calibration SHA-256 <code>${escape(report.profile_hash)}</code></li>`
    : report.kind === 'photochemistry'
    ? `<li>Run ${escape(report.source.run)} · Revision ${report.source.revision}<br>Artifact <code>${escape(report.source.artifact)}</code><br>` +
      `Yield SHA-256 <code>${escape(report.yield_hash)}</code><br>Share SHA-256 <code>${escape(report.share_hash)}</code></li>`
    : report.kind === 'wall'
    ? `<li>Run ${escape(report.source.run)} · Revision ${report.source.revision} · Output ${escape(report.time_directory)}<br>` +
      `Artifact <code>${escape(report.source.artifact)}</code><br>Wall faces SHA-256 <code>${escape(report.face_hash)}</code><br>` +
      (report.stress_hash ? `wallShearStress SHA-256 <code>${escape(report.stress_hash)}</code><br>` : '') +
      (report.y_plus_hash ? `yPlus SHA-256 <code>${escape(report.y_plus_hash)}</code><br>` : '') +
      `foamPostProcess SHA-256 <code>${escape(report.utility_hash)}</code></li>`
    : report.kind === 'cells'
    ? `<li>Run ${escape(report.cells.source.run)} · Revision ${report.cells.source.revision}<br>Artifact <code>${escape(report.cells.source.artifact)}</code><br>` +
      `Mesh SHA-256 <code>${escape(report.cells.source.mesh_hash)}</code><br>` +
      (report.cells.window ? `Window ${report.cells.window.start_s}–${report.cells.window.end_s} s<br>Statistic SHA-256 <code>${escape(report.cells.window.values_sha256)}</code>` :
        `Output ${escape(report.cells.time_directory)}<br>` + (report.cells.source.quantity.study === 'time' ? `Saved time ${report.cells.source.quantity.time_s} s<br>` : '') +
        `Native cells SHA-256 <code>${escape(report.cells.cell_hash)}</code>`) + '</li>'
    : report.kind === 'particle-trace'
    ? `<li>Run ${escape(report.source.run)} · Revision ${report.source.revision}<br>Artifact <code>${escape(report.source.artifact)}</code></li>` +
      report.velocity_frames.map(frame =>
        `<li>Velocity frame ${frame.frame + 1}${frame.time_s == null ? '' : ` · ${frame.time_s} s`} SHA-256 <code>${escape(frame.hash)}</code></li>`).join('') +
      (report.tracking.stokes ? '<li>' +
        (report.tracking.stokes.drag_model === 'schiller-naumann' ? 'Schiller–Naumann' : 'Stokes') +
        ' sphere, carrier properties and diagnostics <pre>' +
        escape(JSON.stringify(report.tracking.stokes, null, 2)) + '</pre></li>' : '')
    : [a, b].filter((s) => s !== undefined).map((s, i) =>
    `<li>${profiles[i] ? escape(profileLabel(profiles[i])) + '<br>' : ''}${cases[i] ? escape(caseTitle(cases[i]!)) + '<br>' : ''}Run ${escape(s.run)} · Revision ${s.revision} · Frame ${s.quantity.frame}<br>` +
    `Artifact <code>${escape(s.artifact)}</code><br>Mesh <code>${escape(s.mesh_hash)}</code><br>` +
    `Field <code>${escape(s.field_hash)}</code></li>`).join('')
  const summary = report.kind === 'photochemistry' && report.surface ?
    '<h2>Surface totals</h2>' + htmlTable('Surface totals', ['Boundary', 'Area (m²)', 'Mean (mol/m²)', 'Total (mol)', 'SE (mol)'],
      report.surface.rows.map(row => [row.boundary, row.area_m2, row.mean_mol_m2, row.total_mol, row.se_mol]), true) :
    report.kind === 'distribution' ? '<h2>' + (report.spatial ? 'Spatial statistics' : 'Nodal statistics') + '</h2>' +
      htmlTable('Distribution statistics', ['Statistic', 'Value'], distributionRows(report), true) :
    report.kind === 'wall' ? `<h2>Wall ${report.boundary}</h2><p>${report.count} faces · ${report.measure} ${escape(report.measure_unit)}</p>` +
      (report.density_kg_m3 != null ? '<p>Archived density ' + report.density_kg_m3 + ' kg/m³</p>' : '') +
      (report.reference_speed_m_s != null ? '<p>Reference speed ' + report.reference_speed_m_s + ' m/s · Dynamic pressure ' +
        report.reference_pressure_Pa + ' Pa</p>' : '') +
      htmlTable('Wall statistics', ['Statistic', report.unit === '1' ? 'Value' : 'Value (' + report.unit + ')'],
        [['Minimum', report.statistics.minimum], ['Weighted mean', report.statistics.mean], ['Maximum', report.statistics.maximum]], true) :
    lines ? '<h2>Line statistics</h2><p>' + escape(lines.note) + '</p>' +
      htmlTable('Line statistics', ['Statistic', ...lines.rows.map(row => row.name)],
        lines.labels.map((label, i) => [label, ...lines.rows.map(row => row.values[i])]), true) : ''
  const figure = graphics.filter(graphic => graphic.png.startsWith('data:image/png;base64,')).map(({ png, label, legend }) =>
    `<figure><figcaption>${escape(label)}</figcaption><img src="${escape(png)}" alt="${escape(label)}">` +
    (legend.length ? '<ul class="curves">' + legend.map(item => {
      const colour = /^rgb\(\d{1,3}, \d{1,3}, \d{1,3}\)$/.test(item.colour) ? item.colour : '#405b7a'
      const pattern = item.pattern === 'dashed' || item.pattern === 'dotted' ? item.pattern : 'solid'
      return `<li><span aria-hidden="true" style="border-top:2px ${pattern} ${colour}"></span>${escape(item.label)}</li>`
    }).join('') + '</ul>' : '') + '</figure>').join('')
  const files = attachment ? analysisAttachments(attachment.stem, attachment.title, spec, report, data) : ''
  const table = htmlTable('Numerical data', headings, rows)
  const difference = report.kind === 'field-difference'
    ? `<p>Difference SHA-256 <code>${escape(report.difference_hash)}</code></p>`
    : report.kind === 'streamlines' ? `<p>Streamline SHA-256 <code>${escape(report.streamline_hash)}</code></p>`
    : report.kind === 'cartesian-grid' ? `<p>Sampled grid SHA-256 <code>${escape(report.sample_hash)}</code></p>` : ''
  const window = report.kind === 'temporal-field' ? htmlTable('Archived frames', ['Frame', 'Time (s)', 'Field SHA-256'],
    report.frames.map(row => [row.frame + 1, row.time_s, row.field_sha256])) :
    report.kind === 'profile-overlay' ? htmlTable('Archived frames', ['Frame', 'Time (s)', 'Archived field SHA-256'],
      report.curves.map(({ source }) => [source.quantity.frame + 1, source.quantity.time_s, source.evaluation?.checksum])) :
    report.kind === 'cells' && report.cells.window ? htmlTable('Archived native frames', ['Frame', 'Time (s)', 'Output directory', 'Native cells SHA-256'],
      report.cells.window.inputs.map(row => [row.frame + 1, row.time_s, row.time_directory, row.cell_hash])) : ''
  const distribution = report.kind === 'cells' && report.cells.distribution ? htmlCellDistribution(report.cells) : ''
  const named = 'named_selection' in report ? report.named_selection : undefined
  const region = named ? `<p>Archived named set ${escape(named.label)}<br>Selection SHA-256 <code>${escape(named.checksum)}</code></p>` : ''
  const body = `<p>${escape(method(report))}</p>${region}${figure}${summary}${files}${table}${distribution}` +
    `<h2>Source</h2><ul>${provenance}</ul>${difference}${window}<details><summary>Query</summary><pre>${escape(JSON.stringify(spec, null, 2))}</pre></details>`
  return subheading ? body.replaceAll('<h2>', '<h3>').replaceAll('</h2>', '</h3>') : body
}

function htmlCellDistribution(report: CellReport) {
  const histogram = report.distribution!
  const row = report.rows[histogram.index]
  const unit = report.measure_unit === 'm^2' ? 'm²' : 'm³'
  const limit = histogram.threshold == null ? '' : '<p>Threshold ' + escape(histogram.threshold) + ' ' + escape(row.unit) +
    ' · Below / equal / above ' + [histogram.below, histogram.equal, histogram.above].map(escape).join(' / ') + ' ' + unit + '</p>'
  return '<h2>Native cell distribution</h2><p>' + escape(row.expression) + ' · Cell field SHA-256 <code>' +
    escape(histogram.values_sha256) + '</code></p>' + limit + htmlTable('Native cell intervals',
    [`Lower (${row.unit})`, `Upper (${row.unit})`, `Measure (${unit})`, 'Share (%)'],
    histogram.intervals.map((amount, i) => [histogram.edges[i], histogram.edges[i+1], amount, 100*amount/report.measure]))
}

function htmlDocument(title: string, body: string) {
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escape(title)}</title><style>
    body{margin:clamp(1rem,4vw,2rem);color:#233447;font:14px/1.5 system-ui,sans-serif}code{overflow-wrap:anywhere}
    .report-table{max-width:100%;overflow-x:auto;margin:0 0 1rem}
    table{border-collapse:collapse}td,th{padding:.35rem .5rem;border:1px solid #d7dfe6;text-align:right;font-variant-numeric:tabular-nums}
    th,summary{background:#f6f8fa;text-align:left}img{max-width:100%;height:auto}li{margin-block:.5rem}
    figure{margin:1rem 0;max-width:920px;break-inside:avoid}figcaption{font-weight:600}
    nav a{color:#145f68;text-underline-offset:.15em}
    .curves{display:flex;flex-wrap:wrap;gap:1rem;list-style:none;padding:0}.curves span{display:inline-block;width:1.2rem;margin-right:.35rem;vertical-align:middle}
    section{border-block-start:1px solid #d7dfe6;margin-block:1.5rem;padding-block:1rem}pre{white-space:pre-wrap}
    @media print{h2,h3{break-after:avoid}thead{display:table-header-group}tr{break-inside:avoid}
      .report-table{overflow:visible}table{width:100%;table-layout:fixed}td,th{overflow-wrap:anywhere}}
    </style><h1>${escape(title)}</h1>${body}</html>`
}

type ReportAnalysisEntry = {
  title: string; version: number; spec: AnalysisSpec; result?: AnalysisReport; issue?: string
  graphics?: AnalysisFigure[]; graphicsUnavailable?: boolean
}
type ReportPlotEntry = {
  title: string; version: number; plot: string; run: string; revision: number; source?: FieldSource
  image?: string; issue?: string
  annotation?: import('./scene').NodeLocation
}

function htmlPlot(entry: ReportPlotEntry) {
  const source = entry.source
  const image = entry.image?.startsWith('data:image/png;base64,')
    ? `<figure><img src="${escape(entry.image)}" alt="${escape(entry.title)}"></figure>`
    : `<p>Figure unavailable. ${escape(entry.issue)}</p>`
  const point = entry.annotation
  const note = point ? `<p>${escape(point.label || (point.end === 'minimum' ? 'Minimum' : 'Maximum'))} · Node ${point.node} · ` +
    `${point.value} ${escape(source?.quantity.unit)} · XYZ (m) ${escape(point.xyz_m.join(', '))}</p>` : ''
  return `<p>Saved plot version ${entry.version}</p>${image}${note}<h3>Source</h3><ul>` +
    `<li>Run ${escape(entry.run)} · Revision ${entry.revision}${source ? ' · Frame ' + source.quantity.frame : ''}</li>` +
    (source ? `<li>Artifact <code>${escape(source.artifact)}</code><br>Mesh <code>${escape(source.mesh_hash)}</code><br>` +
      `Field <code>${escape(source.field_hash)}</code></li>` : '') +
    `<li>Plot <code>${escape(entry.plot)}</code></li></ul>`
}

export function exportProjectReport(title: string, version: number | undefined, entries: (ReportAnalysisEntry | ReportPlotEntry)[],
                                    includeData = false) {
  const index = '<nav aria-label="Contents"><ol>' + entries.map((entry, i) =>
    `<li><a href="#section-${i+1}">${escape(entry.title)}</a></li>`).join('') + '</ol></nav>'
  const sections = entries.map((entry, i) => {
    let content: string
    if ('plot' in entry) content = htmlPlot(entry)
    else {
      const { version, spec, result, issue, graphics, graphicsUnavailable } = entry
      content = `<p>Saved analysis version ${version}</p>` +
        (graphicsUnavailable ? '<p>The analysis graphics could not be rendered during export.</p>' : '') +
        (result ? htmlAnalysis(spec, result, graphics, true, includeData
          ? { stem: 'section-' + (i+1) + '-v' + version, title: entry.title } : undefined) :
          `<p>Result unavailable. ${escape(issue)} Source revision ${spec.source.revision}.</p>`)
    }
    return `<section id="section-${i+1}"><h2>${escape(entry.title)}</h2>${content}</section>`
  }).join('')
  const versionLabel = version ? 'Project report version ' + version : 'Draft report'
  download(new Blob([htmlDocument(title, `<p>${versionLabel}</p>${index}${sections}`)], {type:'text/html'}),
    reportFilename(title))
}

function slug(title: string, fallback = 'engineering-analysis') {
  return title.replace(/[^\p{L}\p{N}_-]+/gu, '-').replace(/^-|-$/g, '') || fallback
}

function reportFilename(title: string) {
  return 'studio-report-' + Array.from(slug(title, 'analysis')).slice(0, 52).join('') + '.html'
}

function analysisCsv(spec: AnalysisSpec, report: AnalysisReport, { headings, rows } = resultTable(report)) {
  const [a, b] = sources(report)
  const lines = lineSummary(report)
  const cases = report.kind === 'profile' ? [report.primary.case, report.reference?.case] : []
  const origin = report.kind === 'detector' ? ['Method', 'Run', 'Revision', 'Artifact', 'Calibration SHA-256',
    'Total (' + report.unit + ')', 'Standard error (' + report.unit + ')', 'Query JSON'] :
    report.kind === 'photochemistry' ? ['Method', 'Run', 'Revision', 'Artifact', 'Yield SHA-256',
    'Share SHA-256', 'Query JSON'] : report.kind === 'wall' ? ['Method', 'Run', 'Revision', 'Artifact',
    'Output directory', 'Wall face SHA-256', 'foamPostProcess SHA-256',
    ...(report.stress_hash ? ['wallShearStress SHA-256', 'yPlus SHA-256'] : []), 'Query JSON'] :
    report.kind === 'particle-trace' ? ['Method', 'Run', 'Revision', 'Artifact', 'Mesh SHA-256',
      'Archived velocity frames', 'Flow convergence', 'Release JSON',
      ...(report.tracking.stokes ? [report.tracking.stokes.drag_model === 'schiller-naumann'
        ? 'Schiller–Naumann sphere JSON' : 'Stokes sphere JSON'] : [])] :
    ['Method', 'Run A', 'Revision A', 'Frame A', 'Artifact A', 'Field hash A',
    'Run B', 'Revision B', 'Frame B', 'Artifact B', 'Field hash B', 'Cell hash']
  const values = report.kind === 'detector' ? [method(report), report.source.run, report.source.revision,
    report.source.artifact, report.profile_hash, report.total, report.standard_error, JSON.stringify(spec)] :
    report.kind === 'photochemistry' ? [method(report), report.source.run, report.source.revision,
    report.source.artifact, report.yield_hash, report.share_hash, JSON.stringify(spec)] :
    report.kind === 'wall' ? [report.method, report.source.run, report.source.revision, report.source.artifact,
    report.time_directory, report.face_hash, report.utility_hash,
    ...(report.stress_hash ? [report.stress_hash, report.y_plus_hash] : []), JSON.stringify(spec)] :
    report.kind === 'particle-trace' ? [method(report), report.source.run, report.source.revision, report.source.artifact,
      report.source.mesh_hash, JSON.stringify(report.velocity_frames), report.convergence,
      JSON.stringify(report.tracking.release), ...(report.tracking.stokes ? [JSON.stringify(report.tracking.stokes)] : [])] :
    [method(report), a?.run, a?.revision, a?.quantity.frame, a?.artifact, a?.field_hash,
    b?.run, b?.revision, b?.quantity.frame, b?.artifact, b?.field_hash,
    report.kind === 'cells' ? report.cells.cell_hash : null]
  if ('named_selection' in report && report.named_selection) {
    origin.push('Archived named set', 'Selection SHA-256')
    values.push(report.named_selection.label, report.named_selection.checksum)
  }
  if (report.kind === 'cells' && report.cells.window) {
    const { window } = report.cells
    origin.push('Statistic', 'Window start (s)', 'Window end (s)', 'Statistic SHA-256', 'Native frames SHA-256', 'Native frame inputs')
    values.push(window.statistic, window.start_s, window.end_s, window.values_sha256, window.inputs_sha256, JSON.stringify(window.inputs))
  } else if (report.kind === 'cells') {
    const { quantity } = report.cells.source
    origin.push('Time (s)', 'Native output directory')
    values.push(quantity.study === 'time' ? quantity.time_s : null, report.cells.time_directory)
  }
  if (report.kind === 'cells') {
    origin.push('Mesh SHA-256', 'Cell count', 'Measure', 'Measure unit', 'Query JSON')
    values.push(report.cells.source.mesh_hash, report.cells.count, report.cells.measure, report.cells.measure_unit, JSON.stringify(spec))
  }
  if (report.kind === 'wall' && report.density_kg_m3 != null) {
    origin.push('Archived density (kg/m³)', 'Reference speed (m/s)', 'Reference dynamic pressure (Pa)')
    values.push(report.density_kg_m3, report.reference_speed_m_s, report.reference_pressure_Pa)
  }
  if (report.kind === 'integral' && report.expression_results || report.kind === 'series' && report.expression_group) {
    origin.push('Mesh SHA-256', 'Query JSON')
    values.push(report.source.mesh_hash, JSON.stringify(spec))
  }
  if (report.kind === 'distribution') {
    origin.push('Field', 'Quantity', 'Mesh SHA-256', 'Query JSON', ...distributionRows(report).map(([k]) => k))
    values.push(report.source.evaluation?.field ?? '', report.source.evaluation?.name ?? '',
      report.source.mesh_hash, JSON.stringify(spec),
      ...distributionRows(report).map(([,v]) => v))
  }
  if (report.kind === 'field-difference') {
    origin.push('Shared mesh SHA-256', 'Difference SHA-256', 'Nodes')
    values.push(report.source.mesh_hash, report.difference_hash, report.count)
  }
  if (report.kind === 'cartesian-grid') {
    origin.push('Mesh SHA-256', 'Sampled grid SHA-256', 'Coverage', 'Query JSON')
    values.push(report.source.mesh_hash, report.sample_hash, `${report.inside}/${report.values.length}`, JSON.stringify(spec))
  }
  if (report.kind === 'temporal-field') {
    origin.push('Mesh SHA-256', 'Temporal field SHA-256', 'Duration (s)', 'Archived frames JSON', 'Query JSON')
    values.push(report.source.mesh_hash, report.source.field_hash, report.duration_s, JSON.stringify(report.frames), JSON.stringify(spec))
  }
  if (report.kind === 'profile-overlay') {
    origin.push('Mesh SHA-256', 'Selected frames', 'Query JSON')
    values.push(report.source.mesh_hash, JSON.stringify(report.curves.map(curve => curve.source.quantity.frame)), JSON.stringify(spec))
  }
  if (report.kind === 'streamlines') {
    origin.push('Native velocity SHA-256', 'Mesh SHA-256', 'Streamline SHA-256', 'Terminations', 'Query JSON')
    values.push(report.source.evaluation?.checksum, report.source.mesh_hash, report.streamline_hash,
      JSON.stringify(report.lines.map(line => line.stops)), JSON.stringify(spec))
  }
  if (report.kind === 'profile') {
    if (report.primary.drop && report.reference?.drop) {
      const unit = report.primary.source.quantity.unit
      origin.push('Initial A (' + unit + ')', 'Initial B (' + unit + ')')
      values.push(report.primary.drop.initial, report.reference.drop.initial)
    }
    if (report.relative_l2_percent != null) {
      origin.push('Relative L2 difference (%)')
      values.push(report.relative_l2_percent)
    }
    origin.push('Quantity A', 'Quantity B')
    values.push(profileLabel(report.primary), report.reference && profileLabel(report.reference))
  }
  if (cases.some(Boolean)) {
    origin.push('Sweep case A', 'Sweep case B')
    values.push(...cases.map(trial => trial && caseTitle(trial)))
  }
  if (lines) {
    origin.push('Line method', ...lines.rows.flatMap(r => lines.labels.map(l => r.name + ' ' + l)))
    values.push(lines.note, ...lines.rows.flatMap(r => r.values))
  }
  return [[...headings, ...origin], ...rows.map((r) => [...r, ...values])]
    .map((r) => r.map(csvCell).join(',')).join('\r\n') + '\r\n'
}

function analysisJson(title: string, spec: AnalysisSpec, report: AnalysisReport) {
  return JSON.stringify({ title, spec, report }, null, 2) + '\n'
}

function dataFile(filename: string, mime: string, content: string, label: string) {
  const bytes = new TextEncoder().encode(content)
  const chunks = []
  for (let offset = 0; offset < bytes.length; offset += 16384) {
    chunks.push(String.fromCharCode(...bytes.subarray(offset, offset + 16384)))
  }
  return `<a download="${escape(filename)}" href="data:${mime};base64,${btoa(chunks.join(''))}">${escape(label)}</a>`
}

function analysisAttachments(stem: string, title: string, spec: AnalysisSpec, report: AnalysisReport,
                             table: ReturnType<typeof resultTable>) {
  const name = slug(title).slice(0, 50)
  return '<ul aria-label="Analysis data files">' +
    '<li>' + dataFile(stem + '-' + name + '.csv', 'text/csv;charset=utf-8', analysisCsv(spec, report, table), 'Download CSV') +
    '</li><li>' + dataFile(stem + '-' + name + '.json', 'application/json', analysisJson(title, spec, report), 'Download JSON') +
    '</li></ul>'
}

export function exportAnalysis(title: string, spec: AnalysisSpec, report: AnalysisReport,
                               format: 'csv' | 'json' | 'html', graphics?: AnalysisFigure[]) {
  const filename = slug(title)
  const content = format === 'csv' ? analysisCsv(spec, report) : format === 'json' ? analysisJson(title, spec, report) :
    htmlDocument(title, htmlAnalysis(spec, report, graphics))
  const mime = { csv: 'text/csv', json: 'application/json', html: 'text/html' }[format]
  download(new Blob([content], {type: mime}), format === 'html' ? reportFilename(title) : `${filename}.${format}`)
}
