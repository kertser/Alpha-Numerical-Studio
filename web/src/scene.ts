import { seedAxis } from './flowLines.ts'
import { isQuality, qualityNames, type QualityMetric } from './meshQuality.ts'
import { fieldLabel } from './fieldCatalogue.ts'
import { boundaryPower, rayEvents, type RayInteraction } from './opticalGrid.ts'
import type { Entity, PlotVolume, Source, TemporalWindow } from '../../experiments/p2/contracts'

export const fixedSnapshot = (source?: FieldSource | null): source is FieldSource =>
  !!source && source.quantity.configuration === 'undeformed' &&
    (source.quantity.study === 'stationary' || source.quantity.study === 'time')

export const planarFlux = (name: string) =>
  ['electric_field', 'electric_displacement', 'conduction_current', 'electrolyte_current', 'heat_flux', 'temperature_gradient', 'ion_flux', 'migration_flux', 'diffusive_flux', 'convective_flux', 'species_flux'].includes(name)

export const velocityBackground = (name: string, section = false) =>
  ['pressure', 'total_pressure', 'dynamic_pressure', 'velocity', 'strain_rate', 'velocity_divergence', 'rotation_q',
    section ? 'vorticity' : 'vorticity_z'].includes(name) || !section && name === 'vorticity_theta' ||
  ['temperature', 'T', 'concentration', 'advective_rate', 'heat_advection', 'local_temperature_rate', 'material_temperature_rate'].includes(name)
const fluidFields = ['pressure', 'velocity', 'total_pressure', 'dynamic_pressure', 'vorticity',
  'vorticity_theta', 'strain_rate', 'velocity_divergence', 'rotation_q',
  'temperature_gradient', 'advective_rate', 'heat_advection', 'material_temperature_rate']

export type Geometry = {
  project: string
  revision: number
  build: string
  component: string
  topology: string
  domains: number
  boundaries: number
  terminals: { ref: Entity; bounds_m: number[] }[]
}
export type Cut = {
  level?: number | null
  additionalLevels?: number[] | null
  normal: number[]
  position: number
  additional?: number[] | null
  additionalNormals?: (number[] | null)[] | null
  contours: number
  outline: boolean
}
export type VolumeResolution = 32 | 48 | 64
export type VolumeCropBounds = NonNullable<PlotVolume['crop']>
export type VolumeStyle = { opacity: number; floor: number; crop?: VolumeCropBounds | null }
export type VolumeGrid = {
  resolution: VolumeResolution; dimensions: number[]; origin: number[]; spacing: number[]
  valid: number; minimum: number; maximum: number
}
type Section = { level?: number; span_m?: [number, number]; normal?: number[]; area: number; mean: number; offset: number; minimum: number; maximum: number }
export type Metric = QualityMetric | 'size' | 'domain' | 'boundary'
export const metricNames = {
  ...qualityNames,
  size: 'Longest edge (m)',
  domain: 'Domain',
  boundary: 'Boundary',
}
type NativeQuantity = Omit<Source['quantity'], 'field' | 'unit' | 'selection'> & {
  selection: 'all domains' | `domain ${number}`
} & (
    | { field: 'potential' | 'terminal_potential' | 'phil'; unit: 'V' }
    | { field: 'u'; unit: '1' }
    | { field: 'concentration'; unit: 'mol/m^3' }
    | { field: 'pressure' | 'transient_acoustic_pressure'; unit: 'Pa' }
    | { field: 'flux_density'; unit: 'T' }
    | { field: 'displacement_norm' | 'beam_displacement_norm' | 'shell_displacement_norm' | 'deflection'; unit: 'm' }
  )
export type Evaluation = { field: string; checksum: string; name: string; derived: boolean }
type NodalQuantity = Omit<Source['quantity'], 'field' | 'unit' | 'selection'> & {
  selection: 'all domains' | `domain ${number}`
} & {
  field: 'nodal'
  unit:
    | 'm'
    | 'rad'
    | 'T'
    | 'V/m'
    | 'C/m^2'
    | 'Pa*s'
    | 'K/m' | 'K/s'
    | '1/m' | 'N' | 'N*m' | 'N/m' | 'J/m^2'
    | 'J/m^3'
    | 'A/m^2'
    | 'W/m^2'
    | 'W/m^3'
    | 'Wb/m'
    | 'Pa'
    | 'Pa/s'
    | 'm/s'
    | 'm/s^2'
    | 'm^2/s^2'
    | 'm^2/s^3'
    | '1/s'
    | '1/s^2'
    | 'mol/(m^2*s)'
    | 'K'
    | 'V'
    | 'mol/m^3'
    | '1'
}
type HarmonicQuantity = Omit<Source['quantity'], 'study' | 'frame' | 'field' | 'unit'> & {
  study: 'freq'
  frequency_Hz: number
  frame: number
} & (
    | { field: 'displacement_amplitude' | 'beam_displacement_amplitude' | 'shell_displacement_amplitude' | 'nodal'; unit: 'm' }
    | { field: 'az_amplitude' | 'nodal'; unit: 'Wb/m' }
    | { field: 'nodal'; unit: 'T' | 'A/m' | 'A/m^2' | 'W/m^3' | 'm/s' | 'm/s^2' | 'W/m^2' | 'K' | 'rad' }
    | { field: 'nodal'; unit: 'dB' }
    | { field: 'nodal'; unit: '1' }
    | { field: 'pressure_amplitude' | 'nodal'; unit: 'Pa' }
  )
type ModalQuantity = Omit<Source['quantity'], 'study' | 'frame' | 'field' | 'unit'> & {
  study: 'eigen'
  frame: number
  mode: number
  frequency_Hz?: number
  load_factor?: number
  field: 'mode_norm' | 'beam_mode_norm' | 'shell_mode_norm' | 'plate_mode' | 'acoustic_mode' | 'nodal'
  unit: 'a.u.'
}
type TimedQuantity = Omit<Source['quantity'], 'configuration' | 'study' | 'frame' | 'field' | 'unit'> & {
  study: 'time'
  frame: number
  time_s: number
  configuration: 'undeformed' | 'moving'
} & (
    | { field: 'flux_density' | 'nodal'; unit: 'T' }
    | { field: 'nodal'; unit: 'Wb/m' | 'A/m^2' | 'V/m' | 'W/m^3' | 'K/m' | 'K/s' }
    | { field: 'phil' | 'nodal'; unit: 'V' }
    | { field: 'u' | 'liquid_fraction' | 'nodal'; unit: '1' }
    | { field: 'concentration' | 'nodal'; unit: 'mol/m^3' }
    | { field: 'pressure' | 'transient_acoustic_pressure' | 'nodal'; unit: 'Pa' }
    | { field: 'nodal'; unit: 'Pa/s' }
    | { field: 'nodal'; unit: 'm/s' }
    | { field: 'nodal'; unit: 'm/s^2' }
    | { field: 'T' | 'nodal'; unit: 'K' }
    | { field: 'displacement_norm' | 'beam_displacement_norm' | 'shell_displacement_norm' | 'nodal'; unit: 'm' }
    | { field: 'nodal'; unit: 'rad' }
  )
export function modeLabel(q: ModalQuantity) {
  return (
    'Mode ' +
    q.mode +
    ' · ' +
    (q.load_factor !== undefined
      ? 'Load factor ' + q.load_factor.toPrecision(7)
      : q.field === 'acoustic_mode' && q.frequency_Hz === 0
        ? 'Uniform pressure (0 Hz)' : q.frequency_Hz!.toPrecision(7) + ' Hz')
  )
}
export type FieldSource = (
  | Source
  | (Omit<Source, 'quantity'> & {
      quantity: NativeQuantity | NodalQuantity | TimedQuantity | HarmonicQuantity | ModalQuantity
    })
) & {
  evaluation?: Evaluation; difference?: import('../../experiments/p2/contracts').AnalysisField;
  temporal?: TemporalWindow; temporal_interval_s?: [number, number]
}
export function fieldTitle(source?: FieldSource | null): string {
  if (source?.temporal) return fieldTitle({ ...source, temporal: undefined }) +
    (source.temporal.statistic === 'mean' ? ' · Time mean' : ' · RMS fluctuation')
  if (source?.difference) return fieldTitle({ ...source, difference: undefined }) + ' · B − A'
  const e = source?.evaluation
  if (e?.field === 'vorticity') return 'Vorticity · ' + e.name
  if (e?.field === 'vorticity_theta') return 'Azimuthal vorticity · θ about +Y'
  if (e?.field === 'vorticity_z') return 'Vorticity · z'
  if (e?.field === 'strain_rate') return 'Shear rate'
  if (e && ['electric_field', 'electric_displacement', 'conduction_current'].includes(e.field))
    return fieldLabel(e.field) + ' · ' + e.name
  if (e && ['electric_energy', 'ohmic_loss'].includes(e.field)) return fieldLabel(e.field)
  if (e?.field === 'heat_flux') return 'Conductive heat flux · ' + e.name
  if (e?.field === 'electrode_current') return 'Solid electrode current density · ' + e.name
  if (e?.field === 'electrolyte_current') return 'Electrolyte current density · ' + e.name
  if (e?.field === 'electrolyte_heat') return 'Electrolyte Joule heating'
  if (e?.field === 'species_flux') return 'Total species flux · ' + e.name
  if (e?.field === 'convective_flux') return 'Advective flux · ' + e.name
  if (e?.field === 'ion_flux') return 'Total ion flux · ' + e.name
  if (e?.field === 'migration_flux') return 'Migration flux · ' + e.name
  if (e?.field === 'diffusive_flux') return 'Diffusive flux · ' + e.name
  if (e?.field === 'rotation_q') return 'Q criterion'
  if (e?.field === 'velocity_divergence') return 'Velocity divergence'
  if (e?.field === 'acoustic_velocity') return 'Acoustic velocity · ' + (e.name === 'Magnitude' ? 'Phasor norm' : e.name)
  if (e?.field === 'incident_phasor') return 'Incident pressure · ' + e.name
  if (e?.field === 'scattered_phasor') return 'Scattered pressure · ' + e.name
  if (e?.field === 'scattered_level') return 'Scattered sound pressure level'
  if (e?.field === 'active_intensity') return 'Active intensity · ' + e.name
  if (e?.field === 'reactive_intensity') return 'Reactive intensity · ' + e.name
  if (e?.field === 'electrolyte_heat') return 'Electrolyte Joule heating'
  if (e?.field === 'phis') return 'Electrode potential'
  if (e?.field === 'phil') return 'Electrolyte potential'
  if (e && ['flux_density_phasor', 'magnetic_field_phasor', 'current_density_phasor'].includes(e.field)) {
    const symbol = e.field === 'flux_density_phasor' ? 'B' : e.field === 'magnetic_field_phasor' ? 'H' : 'J'
    return symbol + ' · ' + (e.name === 'Magnitude' ? 'Phasor norm' : e.name)
  }
  if (e)
    return e.derived && (e.field === 'stress' || e.field === 'sound_level')
      ? e.name
      : e.field === e.name
        ? fieldLabel(e.field)
        : fieldLabel(e.field) + ' · ' + e.name
  if (source?.quantity.field === 'az_amplitude') return 'Magnetic vector potential amplitude'
  if (source?.quantity.field === 'pressure_amplitude') return 'Acoustic pressure amplitude'
  if (source?.quantity.field === 'transient_acoustic_pressure') return 'Instantaneous acoustic pressure'
  if (source?.quantity.field === 'displacement_amplitude') return 'Displacement amplitude'
  if (source?.quantity.field === 'shell_displacement_amplitude') return 'Shell displacement amplitude'
  if (source?.quantity.field === 'plate_mode') return 'Plate mode · signed deflection'
  if (source?.quantity.field === 'acoustic_mode') return 'Acoustic pressure mode'
  if (source?.quantity.field === 'mode_norm') return 'Mode shape magnitude'
  if (source?.quantity.field === 'beam_mode_norm') return 'Beam mode displacement · Magnitude'
  if (source?.quantity.field === 'shell_mode_norm') return 'Shell mode displacement · Magnitude'
  if (source?.quantity.field === 'terminal_potential') return 'Unit terminal potential'
  if (source?.quantity.field === 'deflection') return 'Plate deflection'
  if (source?.quantity.field === 'flux_density') return 'Magnetic flux density magnitude'
  if (source?.quantity.field === 'phil') return 'Electrolyte potential'
  if (source?.quantity.field === 'u') return 'Dependent variable u'
  if (source?.quantity.field === 'concentration') return 'Concentration'
  if (source?.quantity.field === 'liquid_fraction') return 'Liquid volume fraction'
  if (source?.quantity.field === 'potential') return 'Electric potential'
  return source?.quantity.field === 'pressure'
    ? 'Pressure'
    : source?.quantity.field === 'displacement_norm' || source?.quantity.field === 'beam_displacement_norm' || source?.quantity.field === 'shell_displacement_norm'
      ? 'Displacement magnitude'
      : 'Temperature'
}
export type Deformation = { scale: number | 'auto'; phase_deg: number; outline: boolean }
export type OpticalMap = {
  quantity: 'incident' | 'absorbed' | 'escaped' | 'detector'
  band: number | null
  history: number | null
  detector?: number | null
}
export function sameMap(x?: OpticalMap, y?: OpticalMap) {
  return x?.quantity === y?.quantity && x?.band === y?.band && x?.history === y?.history &&
    (x?.detector ?? null) === (y?.detector ?? null)
}
export type Layer = {
  mirrored?: boolean
  optical?: OpticalMap
  deformation?: Deformation
  cut?: Cut
  volume?: VolumeResolution
  metric?: Metric
  qualityBins?: [number, number]
  worst?: number
  build?: string
  sweepReview?: string
  packet?: string
  topology?: string
  component?: string
  nativeMesh?: 'OpenFOAM'
  project: string
  revision: number
  run: string | null
  artifact: string | null
  source: FieldSource | null
}
export type Manifest = Geometry &
  Layer & {
    volumeRange?: [number, number]
    volumeAvailable?: boolean
    volumeGrid?: VolumeGrid
    seedAxis?: 0 | 1
    velocityHash?: string
    fluxHash?: string
    sectionFlux?: { checksum: string; axis: number }
    sectionVelocity?: { checksum: string; axis: number }
    meridian?: boolean
    mirrorAvailable?: boolean
    opticalTotal?: {
      area: number; power: number; error: number; histories: number; rayBand: number; samples: number; rayEventSchema?: 1
      detector?: {label: string; measurement: 'escaped' | 'incident' | 'entered' | 'forward' | 'backward' | 'net'; axis: number[]; maxAbs: number}
    }
    ray?: number[][]
    rayInteractions?: RayInteraction[]
    radiantBoundaries?: import('./opticalGrid').BoundaryPower[]
    metrics?: {
      histogram: number[]
      minimumQuality: number | null
      maximumQuality: number | null
      meanQuality?: number | null
      qualityPercentiles?: number[] | null
      edgeRatio?: [number, number, number, number] | null
      unavailableEdgeRatio?: number
      zeroQuality?: number
      sectionOffset?: number
      sectionElements?: number
      selectedElements: number
      smallest: number
      largest: number
      nodes: number
      elements: number
    }
    section?: Section
    sections?: (Section & { position: number; triangles: number })[]
    isosurfaces?: { level: number; area: number; triangles: number }[]
    cad?: boolean
    meshFrame?: string
    elementOrder?: 1 | 2
    elementFamily?: 'line2' | 'tri3' | 'quad4' | 'quad9' | 'triQuad4' | 'triQuad9' | 'hex8'
    curvedShell?: boolean
    flatShell?: boolean
    nativeShellEdges?: boolean
    nativePlanarEdges?: boolean
    nativeHexEdges?: boolean
    plotEvaluation?: Evaluation
    deformationField?: 'shell_displacement' | 'shell_mode' | 'shell_displacement_phasor' | 'beam_displacement' | 'beam_mode' | 'displacement' | 'mode_shape' | 'displacement_phasor' | 'beam_displacement_phasor' | 'deflection' | 'plate_mode'
    deformationFactor?: number
    referenceLines?: number
    surface?: 'boundary' | 'domain'
    fluidDomain?: number
    domain3D?: number
    vertices?: number
    curves?: number
    version: number
    points: number
    triangles: number
    lines: number
    hash: string
    world: string
    signatures: Record<number, string>
    owners: Record<number, string | null>
    representation: string
  }
export type Camera = {
  position: number[]
  target: number[]
  up: number[]
  scale: number
  angle: number
  fitSpan?: [number, number]
  parallel: boolean
}
export type NodeLocation = {
  end: 'minimum' | 'maximum'; value: number; node: number; xyz_m: number[]
  label?: string
  principal_axis?: [number, number, number] | null
}
export type ParticlePath = { reveal?: boolean; run: string; particle: number; points: number[][]; sample: number }
export type StreamlineOverlay = {
  source: Pick<FieldSource, 'run' | 'artifact' | 'field_hash'> & { frame: number }
  hash: string; active: number; sample: number; paths: number[][][]; seeds: number[][]
}
export function matchesStreamlines(overlay?: StreamlineOverlay, source?: FieldSource | null) {
  return !!overlay && !!source && overlay.source.run === source.run &&
    overlay.source.artifact === source.artifact && overlay.source.field_hash === source.field_hash &&
    overlay.source.frame === source.quantity.frame && !source.difference
}
export type Style = {
  flow?: import('./flowLines').FlowStyle
  volumeStyle?: VolumeStyle
  divisions?: number
  contourLevels?: number[]
  palette?: import('./colors').Palette
  centerK?: number
  limits?: import('./colors').Limits
  mode: 'Surface' | 'Interfaces' | 'Mesh' | 'Wire' | 'Temperature'
  shells?: Record<string, import('./caps').Shell[]>
  masks?: Record<string, number[]>
  muted?: string[]
  plane?: import('./selection').Plane
  opacity?: Record<number, number>
  hidden?: number[]
  invisibleCurves?: number[]
  invisiblePoints?: number[]
  toolFaces?: number[]
  symbols?: import('./physicsSymbols').PhysicsSymbol[]
  symbolDensity?: number
  symbolScale?: number
  symbolSizing?: 'uniform' | 'magnitude'
  qualityFocus?: [number, number]
  symbolsThrough?: boolean
  nodeLocation?: NodeLocation
  particlePath?: ParticlePath
  streamlines?: StreamlineOverlay
  highlight?: 'face' | 'curve' | 'point'
  visible: boolean
  edges: boolean
  axes: boolean
}
export type Gesture = {
  bounds?: number[]
  orbit?: number[]
  pan?: number[]
  zoom?: number
  direction?: number[]
  orient?: string
  project?: boolean
  epoch?: number
  probe?: number[] | null
  anchor?: [number, number, number] | null
  query?: import('./selection').Query
  snapshot?: boolean
  captureId?: string
  thumbnail?: boolean
  restore?: Camera
}
export type Frame = {
  flow?: { count: number; peak: number; plane: number; mode: "arrows" | "streamlines"; axis: 0 | 1 } | null
  contourLevels?: number[] | null
  scalar?: {
    dataMin: number
    dataMax: number
    padded?: boolean
    minimum: number
    maximum: number
    palette?: Style['palette']
    center?: number
  }
  camera: Camera
  axis: number[][]
  disk: number[][]
  heap: number
  gl: string
  driver: string
  vendor: string
  initMs: number
  window: string
  ms: number
  png?: Blob
  captureId?: string
  thumbnail?: Blob
  pixels: number[]
  highlights: number
  symbolCount?: number
  pathPoints?: number
  streamlineCount?: number
  streamlineSample?: number
  lineStart?: { xyz_m: [number, number, number]; cursor?: [number, number] }
  surfaceProbe?: import('./selection').SurfaceSample & { cursor?: [number, number] }
  nodeCursor?: [number, number, number]
  nodeAxis?: [number, number, number, number]
  pathCursor?: [number, number]
  pathSelection?: [number, number]
  curveCount?: number
  cap?: { areas: number[]; fallback: boolean }
  draws: number
}
export type Filter = {
  op: 'slice' | 'isosurface' | 'probe'
  source: Source
  parameters: Record<string, number>
  sequence: number
}
export interface Renderer {
  load(raw: ArrayBuffer, layer: Layer): void
  gesture(action: Gesture): void
  display(style: Style, faces: number[]): void
  dispose(): void
}

export async function readScene(raw: ArrayBuffer, expected: Layer) {
  if (expected.packet) {
    const actual = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', raw)), (x) =>
      x.toString(16).padStart(2, '0'),
    ).join('')
    if (actual !== expected.packet) throw Error('CAD packet mismatch')
  }
  const size = new DataView(raw).getUint32(0, true)
  if (size > 32768 || raw.byteLength > 17 * 1024 * 1024) throw Error('Scene exceeds display budget')
  const m: Manifest = JSON.parse(new TextDecoder().decode(new Uint8Array(raw, 4, size)))
  const { points: n, triangles: c, lines: l, source: s } = m
  if (
    m.version !== 1 ||
    m.world !== 'm' ||
    m.project !== expected.project ||
    m.revision !== expected.revision ||
    m.run !== expected.run ||
    m.artifact !== expected.artifact ||
    !!s !== !!expected.source ||
    m.metric !== expected.metric ||
    !!m.mirrored !== !!expected.mirrored ||
    (m.mirrored && (!m.meridian || !m.mirrorAvailable || !s || m.surface !== 'domain' || m.cut || m.metric || m.deformation)) ||
    !sameMap(m.optical, expected.optical) || !!m.optical !== !!m.opticalTotal || m.ray !== undefined || m.radiantBoundaries !== undefined ||
    (m.optical && (s || m.metric || !m.run || m.cad || m.cut || m.deformation)) ||
    !!m.deformation !== !!expected.deformation ||
    (m.deformation &&
      (m.deformation.scale !== expected.deformation?.scale ||
        m.deformation.phase_deg !== expected.deformation?.phase_deg ||
        m.deformation.outline !== expected.deformation?.outline ||
        !Number.isFinite(m.deformationFactor))) ||
    (m.referenceLines !== undefined &&
      (!m.deformation?.outline ||
        !Number.isSafeInteger(m.referenceLines) ||
        m.referenceLines < 1 ||
        m.referenceLines > l)) ||
    String(m.qualityBins) !== String(expected.qualityBins) ||
    (m.volumeRange && (!s || m.volumeRange.length !== 2 || !m.volumeRange.every(Number.isFinite) ||
      m.volumeRange[0] > m.volumeRange[1])) ||
    !!m.cut !== !!expected.cut ||
    m.volumeGrid?.resolution !== expected.volume ||
    (m.nativePlanarEdges !== undefined && (m.nativePlanarEdges !== true || !l || m.surface !== 'domain' ||
      !['triQuad4', 'triQuad9'].includes(m.elementFamily ?? '') || !!m.cut || !!m.metric)) ||
    (m.nativeShellEdges !== undefined && (m.nativeShellEdges !== true || !(m.curvedShell || m.flatShell) || !l)) ||
    (m.nativeHexEdges !== undefined && (m.nativeHexEdges !== true || !l || m.elementFamily !== 'hex8' || !!m.cut || !!m.metric)) ||
    (!!m.metric && (!!s || !m.run || !Object.hasOwn(metricNames, m.metric))) ||
    (m.cut &&
      ((!s && m.metric && !isQuality(m.metric)) ||
        m.cut.level !== expected.cut?.level ||
        String(m.cut.additionalLevels ?? '') !== String(expected.cut?.additionalLevels ?? '') ||
        String(m.cut.additional ?? '') !== String(expected.cut?.additional ?? '') ||
        JSON.stringify(m.cut.additionalNormals ?? null) !== JSON.stringify(expected.cut?.additionalNormals ?? null) ||
        (m.cut.level != null && (!s || !m.volumeRange || !Number.isFinite(m.cut.level) ||
          !m.section || m.section.level !== m.cut.level || !(m.section.area > 0) || !Number.isFinite(m.section.area) ||
          !(m.volumeRange[0] < m.cut.level && m.cut.level < m.volumeRange[1]))) ||
        m.cut.position !== expected.cut?.position ||
        m.cut.normal.join() !== expected.cut?.normal.join() ||
        m.cut.contours !== expected.cut?.contours ||
        m.cut.outline !== expected.cut?.outline)) ||
    !!expected.build !== !!m.cad ||
    (m.cad &&
      (m.build !== expected.build ||
        !expected.packet ||
        m.topology !== expected.topology ||
        m.component !== expected.component ||
        !Number.isSafeInteger(m.vertices) ||
        m.vertices! < 0 ||
        m.vertices! > n ||
        !Number.isSafeInteger(m.curves) ||
        m.curves! < 0 ||
        !['domain', 'boundary'].includes(m.surface!) ||
        c > 250000 ||
        n > 250000 ||
        (!c && !l))) ||
    (m.curvedShell !== undefined && m.flatShell !== undefined) ||
    (m.elementFamily === 'tri3' && !m.flatShell) ||
    ([m.curvedShell, m.flatShell].some(shell => shell !== undefined && (shell !== true ||
      (m.curvedShell ? m.elementFamily !== 'quad4' : !['quad4', 'tri3'].includes(m.elementFamily ?? '')) ||
      m.surface !== 'domain' || !m.run || !!m.cut || !!m.metric || !!m.volumeGrid))) ||
    (m.elementFamily === 'line2' && (c !== 0 || !l || !m.run || m.surface !== 'domain' || !!m.cut || !!m.metric)) ||
    ![n, c, l].every((v, i) => Number.isSafeInteger(v) && v >= (m.cad || i === 2 || i === 1 && m.elementFamily === 'line2' ? 0 : 1) && v <= 750000)
  )
    throw Error('Scene identity mismatch')
  if (m.cut?.additional) {
    const positions = [m.cut.position, ...m.cut.additional]
    const directions = [m.cut.normal, ...m.cut.additional.map((_, index) => m.cut!.additionalNormals?.[index] ?? m.cut!.normal)]
    const slices = m.sections
    if (!s || !m.section || !slices || slices.length !== positions.length || slices.length < 2 || slices.length > 3 ||
        slices.some(({ position, offset, area, mean, minimum, maximum, triangles, span_m: span, normal }, index) => {
          const direction = directions[index]
          const length = Math.hypot(...direction)
          return position !== positions[index] || !(position > 0 && position < 1) ||
            !span || span.length !== 2 || !span.every(Number.isFinite) || !(span[0] < span[1]) ||
            !normal || normal.length !== 3 || !normal.every((x, axis) => Math.abs(x - direction[axis]/length) <= 1e-12) ||
            ![offset, area, mean, minimum, maximum].every(Number.isFinite) || !(area > 0) || minimum > maximum ||
            Math.abs(offset - (span[0] + position * (span[1] - span[0]))) > 1e-12 * Math.max(...span.map(Math.abs)) ||
            !Number.isSafeInteger(triangles) || triangles < 1
        }) ||
        slices.reduce((sum, slice) => sum + slice.triangles, 0) !== c)
      throw Error('Section identity mismatch')
  } else if (m.sections !== undefined) throw Error('Unexpected section metadata')
  if (m.cut?.additionalLevels) {
    const levels = [m.cut.level, ...m.cut.additionalLevels]
    const surfaces = m.isosurfaces
    const range = m.volumeRange
    if (!range || !m.section || !surfaces || surfaces.length !== levels.length || levels.length < 2 || levels.length > 3 ||
        new Set(levels).size !== levels.length || surfaces[0].area !== m.section.area ||
        surfaces.some(({ level, area, triangles }, index) => level !== levels[index] || !(range[0] < level && level < range[1]) ||
          !Number.isFinite(area) || area <= 0 || !Number.isSafeInteger(triangles) || triangles < 1) ||
        surfaces.reduce((sum, surface) => sum + surface.triangles, 0) !== c)
      throw Error('Isosurface identity mismatch')
  } else if (m.isosurfaces !== undefined) throw Error('Unexpected isosurface metadata')
  if (
    s &&
    (s.run !== m.run ||
      s.artifact !== m.artifact ||
      s.project !== m.project ||
      s.revision !== m.revision ||
      s.attempt !== expected.source?.attempt ||
      s.input_hash !== expected.source?.input_hash ||
      s.study !== expected.source?.study ||
      s.mesh_hash !== expected.source?.mesh_hash ||
      s.field_hash !== expected.source?.field_hash ||
      differenceIdentity(s.difference) !== differenceIdentity(expected.source?.difference) ||
      temporalIdentity(s) !== temporalIdentity(expected.source) ||
      s.quantity.field !== expected.source?.quantity.field ||
      s.quantity.unit !== expected.source.quantity.unit ||
      (s.quantity.field === 'nodal'
        ? !s.evaluation ||
          !expected.source.evaluation ||
          s.evaluation.name !== expected.source.evaluation.name ||
          s.evaluation.field !== expected.source.evaluation.field ||
          s.evaluation.derived !== expected.source.evaluation.derived ||
          s.evaluation.checksum !== expected.source.evaluation.checksum ||
          ((s.quantity.unit === 'mol/(m^2*s)') !== ['ion_flux', 'migration_flux', 'diffusive_flux', 'convective_flux', 'species_flux'].includes(s.evaluation.field)) ||
          (s.quantity.study === 'stationary' && ((s.quantity.unit === 'W/m^2') !== (s.evaluation.field === 'heat_flux'))) ||
          ((s.quantity.unit === 'V/m') !== (s.evaluation.field === 'electric_field')) ||
          ((s.quantity.unit === 'C/m^2') !== (s.evaluation.field === 'electric_displacement')) ||
          ((s.quantity.unit === 'Pa*s') !== (s.evaluation.field === 'dynamic_viscosity')) ||
          (s.evaluation.field === 'dynamic_viscosity' &&
            (!s.evaluation.derived || !['stationary', 'time'].includes(s.quantity.study))) ||
          ((s.quantity.unit === 'K/m') !== (s.evaluation.field === 'temperature_gradient')) ||
          ((s.quantity.unit === 'K/s') !== ['advective_rate', 'local_temperature_rate', 'material_temperature_rate'].includes(s.evaluation.field)) ||
          (s.evaluation.field === 'heat_advection' && s.quantity.unit !== 'W/m^3') ||
          (['temperature_gradient', 'advective_rate', 'heat_advection'].includes(s.evaluation.field) &&
            (!s.evaluation.derived || !['stationary', 'time'].includes(s.quantity.study))) ||
          (['local_temperature_rate', 'material_temperature_rate'].includes(s.evaluation.field) &&
            (!s.evaluation.derived || s.quantity.study !== 'time')) ||
          ((s.quantity.unit === '1/m') !== (s.evaluation.field === 'plate_curvature')) ||
          ((s.quantity.unit === 'N') !== ['plate_moment', 'shell_bending_moment', 'beam_axial_force', 'beam_shear_2', 'beam_shear_3'].includes(s.evaluation.field)) ||
          ((s.quantity.unit === 'N/m') !== (s.evaluation.field === 'shell_membrane_force')) ||
          ((s.quantity.unit === 'N*m') !== ['beam_torque', 'beam_bending_2', 'beam_bending_3'].includes(s.evaluation.field)) ||
          ((s.quantity.unit === 'J/m^2') !== (s.evaluation.field === 'plate_bending_energy')) ||
          (['plate_top', 'plate_bottom', 'shell_top', 'shell_bottom'].includes(s.evaluation.field) && s.quantity.unit !== 'Pa') ||
          (['plate_curvature', 'plate_moment', 'plate_bending_energy', 'plate_top', 'plate_bottom'].includes(s.evaluation.field)
            && (!s.evaluation.derived || s.quantity.study !== 'stationary')) ||
          (['shell_membrane_force', 'shell_bending_moment', 'shell_top', 'shell_bottom'].includes(s.evaluation.field)
            && (!m.flatShell || !s.evaluation.derived || s.quantity.study !== 'stationary')) ||
          ((s.quantity.unit === 'J/m^3') !== (s.evaluation.field === 'electric_energy')) ||
          (s.evaluation.field === 'conduction_current' && s.quantity.unit !== 'A/m^2') ||
          (['dynamic_pressure', 'total_pressure'].includes(s.evaluation.field) &&
            (s.quantity.unit !== 'Pa' || !s.evaluation.derived || s.quantity.study !== 'stationary')) ||
          (['small_strain', 'green_strain', 'volume_ratio'].includes(s.evaluation.field) &&
            (s.quantity.unit !== '1' || !s.evaluation.derived || s.quantity.study !== 'stationary')) ||
          (s.evaluation.field === 'ohmic_loss' && s.quantity.unit !== 'W/m^3') ||
          (s.evaluation.field === 'electrolyte_current' && s.quantity.unit !== 'A/m^2') ||
          (s.evaluation.field === 'solid_velocity_phasor' && (s.quantity.unit !== 'm/s' || s.quantity.study !== 'freq')) ||
          ((s.quantity.unit === 'm/s^2') !== ['solid_acceleration_phasor', 'solid_acceleration'].includes(s.evaluation.field)) ||
          (s.evaluation.field === 'solid_acceleration_phasor' && s.quantity.study !== 'freq') ||
          (['solid_velocity', 'solid_acceleration'].includes(s.evaluation.field) &&
            (s.quantity.study !== 'time' || !s.evaluation.derived ||
              (s.evaluation.field === 'solid_velocity' && s.quantity.unit !== 'm/s'))) ||
          (s.evaluation.field === 'elastic_stress_phasor' &&
            (s.quantity.unit !== 'Pa' || s.quantity.study !== 'freq' || !s.evaluation.derived)) ||
          (s.quantity.unit === '1/s^2' && s.evaluation.field !== 'rotation_q') ||
          (s.quantity.unit === '1/s' && !['strain_rate', 'velocity_divergence', 'vorticity', 'vorticity_z', 'vorticity_theta', 'omega'].includes(s.evaluation.field)) ||
          ![
            'm',
            'rad',
            'T',
            'K/m', 'K/s', '1/m', 'N', 'N*m', 'N/m', 'J/m^2',
            'V/m', 'C/m^2', 'J/m^3', 'A/m^2', 'Pa*s',
            'A/m',
            'Wb/m',
            'W/m^3',
            'W/m^2',
            'Pa',
            'Pa/s',
            'm/s', 'm/s^2',
            'm^2/s^2',
            'm^2/s^3',
            '1/s',
            '1/s^2',
            'mol/(m^2*s)',
            'K',
            'V',
            'a.u.',
            'dB',
            'mol/m^3',
            '1',
          ].includes(s.quantity.unit)
        : !!s.evaluation ||
          !!expected.source.evaluation ||
          ![
            'T:K',
            'phil:V',
            'potential:V',
            'terminal_potential:V',
            'pressure:Pa',
            'transient_acoustic_pressure:Pa',
            'flux_density:T',
            'u:1',
            'liquid_fraction:1',
            'concentration:mol/m^3',
            'displacement_norm:m',
            'beam_displacement_norm:m',
            'shell_displacement_norm:m',
            'deflection:m',
            'mode_norm:a.u.',
            'beam_mode_norm:a.u.',
            'shell_mode_norm:a.u.',
            'plate_mode:a.u.',
            'acoustic_mode:a.u.',
            'pressure_amplitude:Pa',
            'az_amplitude:Wb/m',
            'displacement_amplitude:m',
            'beam_displacement_amplitude:m',
            'shell_displacement_amplitude:m',
          ].includes(s.quantity.field + ':' + s.quantity.unit)) ||
      s.quantity.frame !== expected.source.quantity.frame ||
      s.quantity.study !== expected.source.quantity.study ||
      (s.quantity.study === 'freq'
        ? expected.source.quantity.study !== 'freq' ||
          s.quantity.frequency_Hz !== expected.source.quantity.frequency_Hz ||
          !Number.isFinite(s.quantity.frequency_Hz) ||
          s.quantity.frequency_Hz <= 0 ||
          !Number.isInteger(s.quantity.frame) ||
          s.quantity.frame < 0 ||
          s.quantity.frame >= 32 ||
          (s.quantity.unit === 'dB'
            ? !s.evaluation?.derived ||
              !((s.evaluation.field === 'sound_level' && s.evaluation.name === 'Sound pressure level') ||
                (s.evaluation.field === 'scattered_level' && s.evaluation.name === 'Scattered sound pressure level'))
            : !['m', 'Pa', 'Wb/m'].includes(s.quantity.unit) &&
              ((['m/s', 'm/s^2', 'W/m^2'].includes(s.quantity.unit) && !s.evaluation?.derived) ||
              !['W/m^3:eddy_loss', 'K:temperature', 'T:flux_density_phasor', 'A/m:magnetic_field_phasor',
                'm/s:acoustic_velocity', 'm/s:solid_velocity_phasor', 'm/s^2:solid_acceleration_phasor',
                'W/m^2:active_intensity', 'W/m^2:reactive_intensity',
                'A/m^2:current_density_phasor', 'rad:beam_rotation_phasor', '1:shell_director_phasor'].includes(s.quantity.unit + ':' + s.evaluation?.field)))
        : s.quantity.study === 'eigen'
          ? expected.source.quantity.study !== 'eigen' ||
            s.quantity.mode !== expected.source.quantity.mode ||
            s.quantity.frequency_Hz !== expected.source.quantity.frequency_Hz ||
            s.quantity.load_factor !== expected.source.quantity.load_factor ||
            (s.quantity.load_factor === undefined
              ? !Number.isFinite(s.quantity.frequency_Hz) || s.quantity.frequency_Hz! < 0 ||
                (s.quantity.frequency_Hz === 0 && s.quantity.field !== 'acoustic_mode' && s.evaluation?.field !== 'acoustic_mode')
              : s.quantity.frequency_Hz !== undefined ||
                !Number.isFinite(s.quantity.load_factor) ||
                s.quantity.load_factor === 0) ||
            !Number.isInteger(s.quantity.frame) ||
            s.quantity.frame < 0 ||
            s.quantity.frame >= 12 ||
            s.quantity.mode !== s.quantity.frame + 1 ||
            s.quantity.unit !== 'a.u.'
          : s.quantity.study === 'time'
            ? expected.source.quantity.study !== 'time' ||
              s.quantity.time_s !== expected.source.quantity.time_s ||
              !Number.isFinite(s.quantity.time_s) ||
              s.quantity.time_s < 0 ||
              (s.quantity.time_s === 0 &&
                (s.quantity.configuration !== 'moving' || s.quantity.frame !== 0)) ||
              !Number.isInteger(s.quantity.frame) ||
              s.quantity.frame < 0 ||
              s.quantity.frame >= 64 ||
              s.quantity.unit !== expected.source.quantity.unit ||
              (['K/m', 'K/s', 'V/m', 'W/m^3', 'mol/(m^2*s)', 'Pa*s'].includes(s.quantity.unit) || s.evaluation?.field === 'conduction_current'
                ? !s.evaluation?.derived || !['K/m:temperature_gradient', 'V/m:electric_field',
                    'K/s:advective_rate', 'K/s:local_temperature_rate', 'K/s:material_temperature_rate',
                    'mol/(m^2*s):species_flux', 'mol/(m^2*s):convective_flux', 'mol/(m^2*s):diffusive_flux',
                    'W/m^3:heat_advection', 'W/m^3:ohmic_loss', 'A/m^2:conduction_current',
                    'Pa*s:dynamic_viscosity'].includes(s.quantity.unit + ':' + s.evaluation.field)
                : s.quantity.unit === 'Pa/s' ? s.evaluation?.field !== 'acoustic_pressure_rate' || s.evaluation.derived
                : s.quantity.unit === 'rad' ? s.evaluation?.field !== 'beam_rotation'
                : !['V', 'K', 'm', 'T', 'Wb/m', 'A/m^2', 'Pa', 'm/s', 'm/s^2', 'mol/m^3', '1'].includes(s.quantity.unit))
            : s.quantity.frame !== 0 || s.quantity.study !== 'stationary') ||
      s.quantity.components !== 1 ||
      s.quantity.selection !== expected.source.quantity.selection ||
      (m.fluidDomain !== undefined &&
        (!Number.isInteger(m.fluidDomain) || m.fluidDomain < 1 || m.surface !== 'domain' ||
          s.quantity.selection !== 'domain ' + m.fluidDomain ||
          !fluidFields.includes(s.evaluation?.field ?? ''))) ||
      (m.domain3D !== undefined &&
        (!Number.isInteger(m.domain3D) || m.domain3D < 1 || m.surface !== 'domain' || m.fluidDomain !== undefined ||
          s.quantity.selection !== 'domain ' + m.domain3D ||
          !['phil', 'phis', 'electrolyte_current', 'electrode_current'].includes(s.evaluation?.field ?? s.quantity.field))) ||
      (s.quantity.selection !== 'all domains' &&
        (m.surface !== 'domain' ||
          !/^domain [1-9][0-9]*$/.test(s.quantity.selection) ||
          !['phil', 'phis', 'electrolyte_heat', 'electrolyte_current', 'electrode_current', ...fluidFields].includes(s.evaluation?.field ?? s.quantity.field))) ||
      s.quantity.step !== 0 ||
      s.quantity.association !== 'point' ||
      s.quantity.dtype !== 'float64' ||
      s.quantity.configuration !== expected.source.quantity.configuration ||
      (s.quantity.configuration !== 'undeformed' &&
        !(
          s.quantity.study === 'time' &&
          s.quantity.configuration === 'moving' &&
          ['V', 'mol/m^3'].includes(s.quantity.unit)
        )))
  )
    throw Error('Field source mismatch')
  const data = raw.slice(4 + size)
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data)), (x) =>
    x.toString(16).padStart(2, '0'),
  ).join('')
  const count = m.opticalTotal?.samples ?? 0
  const eventSchema = m.opticalTotal?.rayEventSchema
  const detector = m.opticalTotal?.detector
  if (!Number.isSafeInteger(count) || count < 0 || count > 16384 ||
      ((m.optical?.quantity === 'detector') !== !!detector) ||
      (detector && (typeof detector.label !== 'string' || !['escaped', 'incident', 'entered', 'forward', 'backward', 'net'].includes(detector.measurement) ||
        !Array.isArray(detector.axis) || detector.axis.length !== 3 || !detector.axis.every(Number.isFinite) ||
        !Number.isFinite(detector.maxAbs) || detector.maxAbs < 0 || count !== 0)) ||
      (eventSchema !== undefined && (eventSchema !== 1 || !m.optical || count < 2)) ||
      (!!m.optical && (m.optical.history !== null) !== (count > 1)) ||
      (m.opticalTotal && (![m.opticalTotal.power, m.opticalTotal.error, m.opticalTotal.area].every(Number.isFinite) ||
        !Number.isSafeInteger(m.opticalTotal.rayBand) || m.opticalTotal.rayBand < 0 ||
        !Number.isSafeInteger(m.opticalTotal.histories) || m.opticalTotal.histories < 0)))
    throw Error('Invalid optical surface data')
  if (m.sectionVelocity && (!/^[a-f0-9]{64}$/.test(m.sectionVelocity.checksum) ||
      ![0, 1, 2].includes(m.sectionVelocity.axis) || !m.volumeRange || !fixedSnapshot(s)))
    throw Error('Invalid section velocity')
  if (m.velocityHash !== undefined && (!/^[a-f0-9]{64}$/.test(m.velocityHash) ||
      !fixedSnapshot(s) || m.mirrored || m.deformation || (s.quantity.selection !== 'all domains' && m.fluidDomain === undefined) ||
      (m.cut ? m.velocityHash !== m.sectionVelocity?.checksum || m.cut.level != null || !m.section ||
        (m.surface === 'domain' && m.fluidDomain === undefined) ||
        !velocityBackground(s.evaluation?.field ?? s.quantity.field, true)
        : m.surface !== 'domain' || m.fluidDomain !== undefined || !velocityBackground(s.evaluation?.field ?? s.quantity.field))))
    throw Error('Invalid velocity projection')
  if (m.sectionFlux && (m.sectionVelocity || m.velocityHash || !s?.evaluation || !planarFlux(s.evaluation.field) ||
      !/^[a-f0-9]{64}$/.test(m.sectionFlux.checksum) || m.sectionFlux.checksum !== s.evaluation.checksum ||
      ![0, 1, 2].includes(m.sectionFlux.axis) || !m.volumeRange || !fixedSnapshot(s)))
    throw Error('Invalid section flux')
  if (m.fluxHash !== undefined && (!/^[a-f0-9]{64}$/.test(m.fluxHash) || m.velocityHash !== undefined ||
      m.mirrored || m.deformation || m.sectionVelocity ||
      (m.cut ? m.fluxHash !== m.sectionFlux?.checksum || m.cut.level != null || !m.section || m.surface === 'domain'
        : m.surface !== 'domain' || m.sectionFlux) ||
      !fixedSnapshot(s) || s.quantity.selection !== 'all domains' ||
      !s.evaluation || !planarFlux(s.evaluation.field) || m.fluxHash !== s.evaluation.checksum))
    throw Error('Invalid flux projection')
  const vectorBytes = m.velocityHash || m.fluxHash ? (m.cut ? 24 : 16) * n : 0
  const scalar = s || m.metric || m.optical
  const rayColumns = eventSchema ? 7 : 4
  const rayBytes = rayColumns * 8 * count
  const grid = m.volumeGrid
  const volumeSelection = m.fluidDomain === undefined ? 'all domains' : 'domain ' + m.fluidDomain
  if (grid && (!m.volumeAvailable || !fixedSnapshot(s) || s.quantity.selection !== volumeSelection ||
      m.cut || m.optical || m.deformation || (m.surface === 'domain') !== (m.fluidDomain !== undefined) || !m.volumeRange ||
      ![grid.dimensions, grid.origin, grid.spacing].every(v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite)) ||
      !grid.dimensions.every(v => Number.isSafeInteger(v) && v >= 4 && v <= grid.resolution) || grid.spacing.some(v => v <= 0) ||
      grid.minimum !== m.volumeRange[0] || grid.maximum !== m.volumeRange[1])) throw Error('Invalid scalar volume grid')
  const samples = grid?.dimensions.reduce((a, b) => a*b, 1) ?? 0
  const surfaceBytes = (scalar ? 32 : 24) * n + vectorBytes + rayBytes + 16 * c + (m.cad ? 12 : 8) * l
  if (hash !== m.hash || data.byteLength !== surfaceBytes + 5*samples)
    throw Error('Damaged display data')
  const volume = grid && {
    grid,
    scalar: new Float32Array(data, surfaceBytes, samples),
    mask: new Uint8Array(data, surfaceBytes + 4*samples, samples),
  }
  if (volume && (!volume.scalar.every(value => value >= 0 && value <= 1) ||
      !volume.mask.every(value => value === 0 || value === 255) || !grid!.valid ||
      volume.mask.reduce((count, value) => count + Number(value === 255), 0) !== grid!.valid))
    throw Error('Invalid volume samples')
  const xyz = new Float64Array(data, 0, n * 3),
    temp = scalar ? new Float64Array(data, 24 * n, n) : null
  const velocity = m.velocityHash || m.fluxHash ? new Float64Array(data, 32*n, vectorBytes / 8) : undefined
  if (velocity && !velocity.every(Number.isFinite)) throw Error('Non-finite vector')
  const offset = (scalar ? 32 : 24) * n + vectorBytes + rayBytes
  if (count) {
    const samples = new Float64Array(data, 32 * n, rayColumns * count)
    if (!samples.every(Number.isFinite)) throw Error('Invalid optical history')
    m.ray = Array.from({ length: count }, (_, i) => Array.from(samples.subarray(i * rayColumns, i * rayColumns + 4)))
    if (eventSchema) {
      let previous = 0
      m.rayInteractions = Array.from({length: count}, (_, i) => {
        const offset = i * rayColumns + 4
        const opticalPath = samples[offset], event = samples[offset+1], entity = samples[offset+2]
        if (opticalPath < previous || !Number.isSafeInteger(event) || event < 0 || event >= rayEvents.length
          || !Number.isSafeInteger(entity) || entity < -1 || (!i && (opticalPath !== 0 || event !== 0)))
          throw Error('Invalid optical ray event')
        previous = opticalPath
        return {opticalPath, event, entity}
      })
    }
  }
  const tri = new Int32Array(data, offset, 3 * c),
    faces = new Int32Array(data, offset + c * 12, c),
    lines = new Int32Array(data, offset + c * 16, l * 2),
    curves = m.cad ? new Int32Array(data, offset + c * 16 + l * 8, l) : undefined
  if (
    (s &&
      s.quantity.selection !== 'all domains' &&
      !faces.every((id) => s.quantity.selection === 'domain ' + id)) ||
    (curves && !curves.every((i) => i > 0 && i <= m.curves!)) ||
    !xyz.every(Number.isFinite) ||
    (temp && !temp.every(Number.isFinite)) ||
    !tri.every((i) => i >= 0 && i < n) ||
    !lines.every((i) => i >= 0 && i < n) ||
    !faces.every((i) => i > 0 && Object.hasOwn(m.owners, i) && /^[0-9a-f]{64}$/.test(m.signatures[i]))
  )
    throw Error('Invalid connectivity or values')
  for (const { ref } of m.terminals) {
    if (
      ref.signature !== m.signatures[ref.number] ||
      ref.owner !== m.owners[ref.number] ||
      ref.topology !== m.topology ||
      ref.build !== m.build ||
      ref.revision !== m.revision ||
      ref.project !== m.project ||
      ref.component !== m.component
    )
      throw Error('Terminal identity mismatch')
  }
  if (m.optical && temp) {
    m.radiantBoundaries = boundaryPower(xyz, temp, tri, faces)
  }
  if (velocity) m.seedAxis = seedAxis(xyz, tri, velocity, m.cut?.normal)
  return { m, xyz, temp, tri, faces, lines, curves, velocity, volume }
}

export type FrameRequest = { id: string; index: number; accept: (frame: Frame) => void }

// Two quantities may have identical bytes, especially zero components.
// Frame changes within a series intentionally keep the same plot controls.
export function plotQuantity(source?: FieldSource | null) {
  const e = source?.evaluation
  return JSON.stringify([source?.quantity.field, e?.field, e?.name, e?.derived, differenceIdentity(source?.difference), temporalIdentity(source)])
}

function temporalIdentity(source?: FieldSource | null) {
  const window = source?.temporal
  return window && JSON.stringify([window.first, window.last, window.statistic, source.temporal_interval_s])
}

function differenceIdentity(source?: FieldSource['difference']) {
  return source && JSON.stringify([source.run, source.artifact, source.revision, source.frame ?? null,
    source.mesh, source.field, source.checksum, source.name, source.derived])
}

export function sameQuantity(shown?: FieldSource | null, wanted?: FieldSource | null) {
  return shown?.field_hash === wanted?.field_hash && shown?.mesh_hash === wanted?.mesh_hash &&
    shown?.quantity.frame === wanted?.quantity.frame && shown?.evaluation?.checksum === wanted?.evaluation?.checksum &&
    plotQuantity(shown) === plotQuantity(wanted)
}

// A palette or overlay edit only repaints an existing scene. Its verified
// metadata remains current until a new scene transfer is actually requested.
export function sceneKey(layer: Layer) {
  return JSON.stringify([
    layer.source?.quantity.frame, layer.source?.field_hash, layer.source?.quantity.field, layer.cut, layer.metric, layer.volume,
    layer.optical, layer.mirrored, layer.qualityBins, layer.deformation, layer.source?.evaluation,
    differenceIdentity(layer.source?.difference), temporalIdentity(layer.source),
  ]) + (layer.build || layer.run || 'cad' + layer.revision)
}
