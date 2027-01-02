import { copyTitle } from './analysisTitle'
import { ProjectReports } from './ProjectReports'
import { captureAnalysisFigures, readAnalysisFigures } from './analysisFigures'
import { LocateHistoryPoint, LocateSample, ShowField } from './ProfileLocator'
import { lengthValue, Position, useCoordinateUnit, type LengthUnit } from './CoordinateFields'
import { CellMap } from './CellMap'
import { CartesianGridForm, CartesianGridView, type GridView } from './CartesianGrid'
import { CellDistribution, CellDistributionChart } from './CellDistribution'
import { ChemicalSurface, restoreFilm, type FilmView } from './ChemicalSurface'
import { DetectorForm } from './DetectorForm'
import { ParticleReleaseDialog } from './Dataset'
import { ParticleResults } from './ParticleResults'
import { loadReadings, transportReadings } from './transport'
import { DirectivityMap } from './DirectivityMap'
import { DistributionChart, DistributionForm } from './NodeDistribution'
import { IntegralForm, type IntegrationScope } from './IntegralForm'
import { FoamFlowForm, type FoamFlowDraft } from './FoamFlowForm'
import { chartScale, displayUnit, fieldLabel, magneticVector } from './fieldCatalogue'
import { sectionView, type SectionView } from './opticalGrid'
import { PhotochemicalVolume } from './OpticalVolume'
import { PhotochemicalForm } from './PhotochemicalForm'
import { WallAnalysisForm, WallAnalysisPlot, wallQuantity } from './WallAnalysis'
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Download } from 'lucide-react'
import type { AcousticPowerAnalysis, AnalysisField, AnalysisRun, CellAnalysis, DifferenceAnalysis, IntegralAnalysis, ProfileAnalysis, SectionPortAnalysis, StreamlineAnalysis, TemporalFieldAnalysis, TemporalWindow, ThermalReactionAnalysis, WallAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { ReviewDialog } from './Engineering'
import { explain, type Client } from './api'
import { describe, reading, ProfileChart, XYChart } from './ScientificChart'
import { profileLabel, profileQuantity, caseTitle, type SweepCase, exportAnalysis, lineSummary, resultTable, sectionIntegralUnit, type AnalysisReport, type AnalysisSpec, type SavedAnalysis,
  type ProfileOverlayReport, type SeriesReport, type StreamlineReport } from './analysisReport'
import { fieldTitle, type FieldSource, type ParticlePath, type StreamlineOverlay } from './scene'
import { PolarResponse, PolarProfile } from './PolarResponse'
import './analysis-workbench.css'

type ResponseView = {
  probe: number
  difference: boolean
  inspect: (index: number, difference: boolean) => void
  polar: boolean
  comparison: ChartView
  compare: (view: ChartView) => void
  toggle: (polar: boolean) => void
  disabled: boolean
  scale?: ProfileAnalysis['plot_scale']
  setScale: (axis: 'values' | 'frequency', enabled: boolean) => void
}

type OverlayView = { frame: number; sample: number; unit?: LengthUnit }
type SavedView = { section?: SectionView; film?: FilmView; grid?: GridView; overlay?: OverlayView }
export type AnalysisBookmark = Pick<SavedAnalysis, 'analysis' | 'version'> & SavedView & { evaluated: boolean }
type DifferenceDraft = Omit<DifferenceAnalysis, 'reference'> & { reference?: AnalysisField | null }
type CellDraft = Omit<CellAnalysis, 'expressions'> & { expressions: string[] }
export type AnalysisDraft = { evaluateOnOpen?: boolean; saved?: SavedAnalysis; spec: AnalysisSpec | DifferenceDraft; title: string; report?: AnalysisReport; scope?: IntegrationScope }
type DraftSpec = Exclude<AnalysisSpec, CellAnalysis | { kind: 'foam-flow' | 'field-difference' }> | DifferenceDraft |
  CellDraft | FoamFlowDraft
type Input = Omit<AnalysisDraft, 'spec'> & SavedView & { spec: DraftSpec }
type Reference = { source: AnalysisField; requested?: number; case?: SweepCase }
type ArchivedTarget = {
  source: AnalysisRun; frames: { frame: number | null; time_s: number | null }[]; case?: SweepCase; window?: TemporalWindow
}
type ChartView = 'values' | 'difference' | 'relative'
const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'short', timeStyle: 'medium' })

function analysisName(spec: DraftSpec) {
  if (spec.kind === 'cartesian-grid') return 'Cartesian sampling grid'
  if (spec.kind === 'field-difference') return 'Field difference'
  if (spec.kind === 'temporal-field') return 'Time statistics map'
  if (spec.kind === 'streamlines') return 'Spatial streamlines'
  if (spec.kind === 'foam-flow') return 'Native boundary history'
  if (spec.kind === 'foam-domain-flow') return 'Native domain flow history'
  if (spec.kind === 'pde-diffusion') return 'Diffusive flux history'
  if (spec.kind === 'acoustic-power') return 'Acoustic power spectrum'
  if (spec.kind === 'section-port') return 'Elmer boundary history'
  if (spec.kind === 'thermal-reaction') return spec.monitor ? 'Boundary heat monitor history' : 'Prescribed-temperature reaction history'
  if (spec.kind === 'support-reaction') return 'Support force history'
  if (spec.kind === 'distribution') return spec.weight === 'spatial' ? 'Spatial distribution' : 'Nodal distribution'
  if (spec.kind === 'integral') return spec.magnetic_force ? 'Axial magnetic force' : spec.reduction === 'outward' ? 'Outward acoustic power over frequency'
    : spec.history_axis ? 'Spatial ' + spec.reduction + ' over ' + spec.history_axis : 'Integral and mean'
  if (spec.kind === 'detector') return 'Detector signal'
  if (spec.kind === 'particle-trace') return 'Particle tracking'
  if (spec.kind === 'photochemistry') return spec.boundaries ? 'Surface photochemistry' : 'Fixed-field photochemistry'
  if (spec.kind === 'cells') return 'Cell calculations'
  if (spec.kind === 'wall') return wallQuantity[spec.quantity] + (spec.history ? ' history' : '')
  if (spec.overlay_frames) return 'Profile at saved times'
  if (spec.history_axis) return spec.history_axis === 'time' ? 'Point history' : 'Frequency response'
  if (spec.exterior_tag && spec.source.field === 'scattered_phasor')
    return spec.directivity ? 'Scattering directivity' : 'Scattered pressure magnitude'
  if (spec.directivity) return 'Exterior directivity'
  if (spec.exterior_tag) return 'Exterior pressure magnitude'
  if (spec.curve) return 'Parametric profile'
  if (spec.arc) return 'Circular profile'
  if (spec.via_m) return 'Polyline profile'
  return spec.end_m ? 'Line profile' : 'Coordinate probe'
}

function validated(spec: DraftSpec): AnalysisSpec | undefined {
  if (spec.kind === 'field-difference') return spec.reference ? { ...spec, reference: spec.reference } : undefined
  if (spec.kind === 'foam-flow') {
    const [first, ...rest] = spec.boundaries
    return first && rest.length < 64 ? { ...spec, boundaries: [first, ...rest] } : undefined
  }
  if (spec.kind === 'integral') {
    if (spec.moment_origin_m?.some(x => !Number.isFinite(x))) return
    if (spec.expressions) {
      const formulas = new Set(spec.expressions.map(expression => expression.trim()))
      if (formulas.has('') || formulas.size !== spec.expressions.length) return
    }
  }
  if (spec.kind === 'cartesian-grid') {
    const valid = spec.counts.every((count, i) => Number.isInteger(count) && count >= 1 && count <= 65 &&
      Number.isFinite(spec.minimum_m[i]) && Number.isFinite(spec.maximum_m[i]) &&
      (count === 1 ? spec.minimum_m[i] === spec.maximum_m[i] : spec.minimum_m[i] < spec.maximum_m[i]))
    if (!valid || spec.counts.reduce((n, count) => n * count, 1) > 16384) return
  }
  if (spec.kind !== 'cells') return spec
  const [first, ...rest] = spec.expressions
  return first && rest.length < 8 ? { ...spec, expressions: [first, ...rest] } : undefined
}

function invalidInputs(spec: DraftSpec) {
  if (spec.kind === 'field-difference') return 'Select Solution B.'
  if (spec.kind === 'cartesian-grid') return 'Enter increasing bounds and use at most 16,384 grid points.'
  if (spec.kind === 'integral' && spec.expressions) return 'Enter a distinct formula for each expression.'
  return 'Enter one to eight expressions.'
}

function sourceTime(entry?: Reference) {
  const stamp = entry?.requested && new Date(entry.requested * 1000)
  return stamp && Number.isFinite(stamp.getTime()) ? date.format(stamp) : undefined
}

function sourceName(source: AnalysisField, entry?: Reference) {
  return [entry?.case && caseTitle(entry.case), 'Revision ' + source.revision, sourceTime(entry)]
    .filter(Boolean).join(' · ')
}

function failureText(reason: unknown) {
  const code = (reason as { error?: string })?.error
  if (code === 'detector-input' || code === 'photochemical-input' || code === 'integration-expression')
    return (reason as {details?: {reason?: string}}).details?.reason || explain(reason)
  return ({
    'exterior-point-required': 'Place every sample outside the radiation sphere. Check the centre and radius.',
    'exterior-reference-mismatch': 'The reconstructed exterior field differs from the saved complex receiver pressure.',
    'exterior-source-required': 'Select an archived 3D pressure field with a spherical radiation surface and an exterior receiver.',
    'analysis-arc': 'Enter at least three samples and an increasing angular range of at most 360°.',
    'analysis-tangential-source': 'Choose a Cartesian velocity field and an arc in its plane of definition.',
    'integration-selection': 'Choose one or more distinct entities from this archived mesh.',
    'integration-source': 'This quantity or geometry does not support the selected integration method.',
    'traction-unavailable': 'Choose exterior boundaries of a single stationary small-strain solid or reset the moment origin.',
    'traction-domain-side': 'Select boundary faces connected to the chosen domain in the archived 3D solid.',
    'integration-unavailable': 'The selection has no positive physical measure or valid integral.',
    'foam-flow-history-unavailable': 'This archived solution lacks native boundary samples.',
    'foam-domain-history-unavailable': 'This archive lacks native interface flow at saved times.',
    'foam-domain-selection': 'Choose a connected domain pair from the archived flow results.',
    'foam-flow-selection': 'Choose the required open boundaries for this quantity.',
    'foam-flow-history-mismatch': 'The native boundary data differ from the sealed solution.',
    'section-port-selection': 'The selected boundary is missing from one or more saved frames.',
    'section-port-unavailable': 'This archive lacks the samples required for the selected quantity.',
    'heat-reaction-history-unavailable': 'Choose a transient conjugate heat archive with prescribed-temperature reaction samples.',
    'heat-reaction-history-mismatch': 'The reaction samples do not match the sealed Elmer frames.',
    'temporal-field-window': 'Choose two distinct saved times in increasing order.',
    'temporal-field-source': 'The selected window must contain the same nodal field on one fixed mesh.',
    'analysis-profile-overlay-path': 'Select a spatial path and use frames from a single solution.',
    'analysis-profile-overlay-times': 'Choose two to four distinct saved times.',
    'analysis-profile-overlay-source': 'Every selected time must contain the same nodal field on one fixed mesh.',
    'magnetic-force-scope': 'Select bodies with an intact exterior in current-free air or vacuum.',
    'magnetic-force-source': 'Choose an archived stationary axisymmetric magnetic field with native air-side data.',
    'acoustic-power-selection': 'Choose an available boundary side or volume source in archived Results.',
    'pde-diffusion-history-unavailable': 'The archived study has fewer than two available diffusive flux outputs.',
    'pde-diffusion-selection': 'Choose a domain or boundary side from the archived diffusive flux report.',
    'support-reaction-history-unavailable': 'The solution has no support reaction on one or more saved outputs.',
    'support-reaction-selection': 'Choose a restrained force component available across the saved outputs.',
    'acoustic-power-unavailable': 'The selected power is unavailable at one or more saved frequencies.',
    'acoustic-flux-unavailable': 'Choose exterior faces or edges of the archived homogeneous acoustic model.',
    'wall-source-unavailable': 'This archived solution lacks native wall data.',
    'wall-source-mismatch': 'The wall-face data do not match the sealed solution.',
    'wall-history-unavailable': 'The archive has fewer than two native wall outputs.',
    'wall-frame-unavailable': 'This saved time does not contain native wall data.',
    'particle-trace-source': 'Use an archived 3D single-phase flow on a fixed mesh.',
    'particle-trace-inlet': 'Inlet release requires a designated inlet in the archived flow.',
    'particle-trace-outlet': 'The archived flow needs a designated outlet to classify recovered particles.',
    'stokes-fluid-source': 'Choose a 3D single-phase OpenFOAM archive with fluid density and molecular viscosity.',
    'stokes-motion-conflict': 'Choose manual relaxation and acceleration or a spherical drag model.',
    'stokes-parameters': 'The particle inputs produce values outside the supported numerical range.',
    'step-limit': 'The resolved duration and step exceed 2000 nominal steps. Shorten the tracking duration or review the particle inputs.',
    'release-budget': 'The resolved release exceeds the total tracking budget. Shorten the duration or release fewer particles.',
    'particle-release-time': 'Release all particles before the last saved velocity frame.',
    'invalid-injection': 'The release could not be placed in the archived fluid mesh.',
    'wall-quantity-unavailable': 'The selected wall does not provide that quantity.',
    'wall-density-unavailable': 'The archived wall data do not include a positive fluid density.',
    'wall-reference-speed': 'Enter a positive reference speed for the skin-friction coefficient.',
    'wall-face-range': 'Choose an available coordinate axis and enter increasing range limits.',
    'wall-face-range-empty': 'No original wall face centre lies in this range.',
    'wall-friction-range': 'The wall calculation exceeds the numerical range. Review the archived fluid and the reference speed.',
    'analysis-source-unavailable': 'The saved solution is unavailable. Check its job and archive.',
    'analysis-source-changed': 'The saved source has a different revision or archive. Select the original solution.',
    'analysis-drop-start': 'Move the first sample inside both solutions to define the reference value.',
    'analysis-drop-path': 'Choose a path for a drop comparison.',
    'analysis-curve': 'Use increasing parameter bounds, finite coordinates and at least three samples.',
    'analysis-curve-spacing': 'Successive points coincide. Increase the sample count or check the path equations.',
    'analysis-curve-expression': 'Check the offsets. Use s, constants and real dimensionless expressions in the selected unit.',
    'analysis-polyline': 'Use distinct consecutive vertices and include at least one sample per vertex.',
    'analysis-comparison-basis': 'Comparison requires the same quantity, study, frame and physical reference.',
    'analysis-grid-range': 'Set increasing bounds on at least two axes and use up to 16,384 points.',
    'analysis-grid-source': 'Choose a nodal field on a fixed Cartesian mesh.',
    'analysis-grid-plane': 'For a planar solution, sample an XY grid at Z = 0.',
    'analysis-field-unavailable': 'This field is unavailable in the selected archive.',
    'analysis-series-unavailable': 'The selected solution has fewer than two saved frames.',
    'analysis-series-axis': 'The saved frame times or frequencies are missing or out of order.',
    'analysis-series-location': 'Use up to four fixed probes from one archived series.',
    'duplicate-probe': 'Two probes share coordinates. Edit or remove one of them.',
    'stale-analysis': 'This analysis changed in another window. Reload the saved list.',
    'coincident-profile-endpoints': 'Choose different endpoints for the profile.',
    'streamline-source': 'Choose a fixed Cartesian 3D velocity field on a supported tetrahedral mesh.',
    'streamline-seed': 'Place every seed inside the fluid mesh. Move the point or shorten the seed line.',
    'streamline-seed-line': 'Choose different endpoints for the seed line.',
    'streamline-length': 'Choose a length between one millionth and ten times the mesh diagonal.',
  } as Record<string, string>)[code || ''] || explain(reason)
}

type IntegralFrame = {source: FieldSource; fields: {name: string; hash: string}[]}
type IntegralTarget = {source: AnalysisField; label: string}

function ReuseNodalExpressions({ client, spec, copy }: {
  client: Client; spec: IntegralAnalysis; copy: (source: AnalysisField) => void
}) {
  const [visible, show] = useState(false)
  const [targets, setTargets] = useState<IntegralTarget[]>([])
  const [before, setBefore] = useState<string | undefined>()
  const [choice, choose] = useState('')
  const [busy, wait] = useState(false)
  const [issue, warn] = useState('')
  const request = useRef<AbortController>(null)
  useEffect(() => () => request.current?.abort(), [])
  const origin = spec.source
  const id = (source: AnalysisField) => source.run + '/' + (source.frame ?? 0)

  async function list(older?: string) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    wait(true)
    warn('')
    try {
      const [frames, references] = await Promise.allSettled([
        older ? Promise.resolve(undefined) : client.query<{result: {series?: IntegralFrame[]}}>({op: 'run', run: origin.run}, controller.signal),
        client.query<{references: Reference[]; before_run?: string}>({op: 'analysis-references', source: origin,
          ...(older && {before_run: older})}, controller.signal),
      ])
      if (controller.signal.aborted) return
      const archives = frames.status === 'fulfilled' ? frames.value?.result.series ?? [] : []
      const current = archives[origin.frame ?? 0]?.source
      const timeLabel = (quantity?: FieldSource['quantity']) => quantity?.study === 'time' ? describe(quantity.time_s) + ' s' :
        quantity?.study === 'freq' ? describe(quantity.frequency_Hz) + ' Hz' : ''
      const samples = archives.flatMap(({source, fields}) => {
        const field = fields.find(field => field.name === origin.field)
        return !field || source.quantity.frame === (origin.frame ?? 0) || source.mesh_hash !== origin.mesh ||
          source.quantity.configuration !== current?.quantity.configuration ? [] :
          [{source: {...origin, frame: source.quantity.frame, checksum: field.hash},
            label: 'Current dataset · ' + timeLabel(source.quantity)}]
      })
      const other = references.status === 'fulfilled' ? references.value.references : []
      const following = other.filter(entry => !spec.entities.length || entry.source.mesh === origin.mesh)
        .map(entry => ({source: entry.source,
          label: [sourceName(entry.source, entry), timeLabel(current?.quantity), entry.source.run.slice(0,8)].filter(Boolean).join(' · ')}))
      setTargets(previous => older ? [...previous, ...following] : [...samples, ...following])
      setBefore(references.status === 'fulfilled' ? references.value.before_run : undefined)
      if (frames.status === 'rejected' && references.status === 'rejected') warn(failureText(references.reason))
    } finally {
      if (!controller.signal.aborted) wait(false)
    }
  }

  if (!visible) return <button type="button" onClick={() => {show(true); void list()}}>Reuse expressions…</button>
  const selected = targets.find(entry => id(entry.source) === choice)
  return <div className="engineering-form">
    <EngineeringField label="Target nodal dataset" hint={spec.entities.length
      ? 'The new dataset must retain the selected entities on the same mesh.'
      : 'The group will use each dataset’s available domains.'}>
      <select value={choice} onChange={event => choose(event.target.value)} disabled={busy || !targets.length}>
        <option value="">{busy ? 'Finding archived datasets…' : targets.length ? 'Select a dataset…' : 'No other compatible datasets found'}</option>
        {targets.map(({source,label}) => <option key={id(source)} value={id(source)}>{label}</option>)}
      </select>
    </EngineeringField>
    <div className="engineering-actions">
      <button type="button" disabled={busy || !selected} onClick={() => selected && copy(selected.source)}>Evaluate copy</button>
      {before && <button type="button" disabled={busy} onClick={() => void list(before)}>Find older datasets</button>}
      <button type="button" onClick={() => {request.current?.abort(); show(false); wait(false); choose('')}}>Cancel</button>
    </div>
    {issue && <p role="alert">{issue}</p>}
  </div>
}

type Vertex = ProfileAnalysis['start_m']
const midpoint = (a: Vertex, b: Vertex): Vertex => [(a[0]+b[0])/2, (a[1]+b[1])/2, (a[2]+b[2])/2]

function ArchivedDatasetPicker({ client, spec, copy }: {
  client: Client; spec: CellDraft | WallAnalysis
  copy: (source: AnalysisRun, frame: number | null, window?: TemporalWindow) => void
}) {
  const [visible, show] = useState(false)
  const [targets, setTargets] = useState<ArchivedTarget[]>([])
  const [before, setBefore] = useState<string | null>(null)
  const [choice, choose] = useState('')
  const [loading, wait] = useState(false)
  const [error, fail] = useState('')
  const request = useRef<AbortController>(null)
  useEffect(() => () => request.current?.abort(), [])

  function load(older?: string) {
    const controller = new AbortController()
    request.current?.abort()
    request.current = controller
    wait(true)
    fail('')
    client.query<{ targets: ArchivedTarget[]; before_run: string | null }>(spec.kind === 'wall'
      ? { op: 'wall-analysis-sources', spec, before_run: older }
      : { op: 'cell-analysis-sources', source: spec.source, window: spec.window, before_run: older }, controller.signal)
      .then(value => {
        if (!controller.signal.aborted) {
          setTargets(current => older ? [...current, ...value.targets] : value.targets)
          setBefore(value.before_run)
        }
      })
      .catch(issue => { if (!controller.signal.aborted) fail(failureText(issue)) })
      .finally(() => { if (!controller.signal.aborted) wait(false) })
  }

  if (!visible) return <button type="button" onClick={() => { show(true); load() }}>Reuse on another dataset…</button>
  const choices = targets.flatMap(({ source, frames, window, case: trial }) => frames.filter(sample =>
    source.run !== spec.source.run || (sample.frame ?? frames.at(-1)?.frame ?? null) !== (spec.frame ?? frames.at(-1)?.frame ?? null))
    .map(sample => ({ source, ...sample, window, trial, id: source.run + '/' + sample.frame })))
  const selected = choices.find(entry => entry.id === choice)
  return <div className="engineering-form">
    <EngineeringField label={spec.kind === 'wall' ? 'Archived wall dataset' : 'Archived cell dataset'}
      hint={spec.kind === 'wall' ? 'The copy keeps the wall, quantity and reference speed on the selected native faces.'
        : spec.window ? 'The copy keeps the time interval and uses the target’s archived samples.'
          : 'The same expressions will be evaluated on the selected native cells.'}>
      <select value={choice} onChange={e => choose(e.target.value)} disabled={loading || !choices.length}>
        <option value="">{loading ? 'Finding archived datasets…' : choices.length ? 'Select a dataset…' : 'No other compatible datasets found'}</option>
        {choices.map(({ id, source, trial, time_s }) => <option value={id} key={id}>
          {[trial && caseTitle(trial), 'Revision ' + source.revision, time_s === null ? undefined : describe(time_s) + ' s',
            source.run.slice(0, 8)].filter(Boolean).join(' · ')}
        </option>)}
      </select>
    </EngineeringField>
    <div className="engineering-actions">
      <button type="button" disabled={!selected || loading}
        onClick={() => selected && copy(selected.source, selected.frame, selected.window)}>Evaluate copy</button>
      {before && <button type="button" disabled={loading} onClick={() => load(before)}>Find older datasets</button>}
      <button type="button" onClick={() => { request.current?.abort(); show(false) }}>Cancel</button>
    </div>
    {error && <p role="alert">{error}</p>}
  </div>
}

function Coordinates({ spec, change }: { spec: ProfileAnalysis; change: (next: ProfileAnalysis) => void }) {
  const [orientation, flip] = useState(false)
  const complete = [spec.start_m, ...(spec.via_m ?? []), ...(spec.probes_m ?? []), spec.end_m].every(point => !point || point.every(Number.isFinite))
  const { unit, control } = useCoordinateUnit(complete && (!spec.arc || Number.isFinite(spec.arc.radius_m)))
  if (spec.history_axis) {
    const extra = spec.probes_m ?? []
    const setProbes = (points: Vertex[]) => {
      const [first, ...rest] = points
      const reset = points.length < extra.length
      change({ ...spec, probes_m: first ? [first, ...rest] : undefined,
        probe_index: reset ? undefined : spec.probe_index, probe_view: reset ? undefined : spec.probe_view })
    }
    const electromagnetic = magneticVector(spec.source.field)
    const tensor = spec.source.field === 'elastic_stress_phasor'
    const vector = electromagnetic || ['displacement_phasor', 'solid_velocity_phasor', 'solid_acceleration_phasor',
      'acoustic_velocity', 'beam_displacement_phasor', 'beam_rotation_phasor',
      'shell_displacement_phasor', 'shell_director_phasor'].includes(spec.source.field)
    const components = tensor ? (['xx', 'yy', 'zz', 'xy', 'yz', 'xz'] as const)
      : vector ? (['x', 'y', 'z'] as const) : []
    const component = spec.phasor_axis ?? components.find(axis =>
      [`Re ${axis}`, `Im ${axis}`, `${axis} amplitude`].includes(spec.source.name)
    ) ?? (spec.source.field === 'current_density_phasor' ? 'z' : components[0])
    const harmonic = spec.history_axis === 'frequency' && (components.length > 0 ||
      ['acoustic_phasor', 'az_phasor', 'incident_phasor', 'scattered_phasor'].includes(spec.source.field))
    return <>
      {control}
      <Position unit={unit} name={extra.length ? 'Probe A' : 'Position'} point={spec.start_m}
        change={(start_m) => change({ ...spec, start_m })} />
      {extra.map((point, i) => <div className="history-probe" key={orientation + '-' + i}>
        <Position unit={unit} name={'Probe ' + 'BCD'[i]} point={point}
          change={next => setProbes(extra.map((p, j) => j === i ? next : p))} />
        <button type="button" aria-label={'Remove probe ' + 'BCD'[i]} onClick={() => {
          flip(!orientation)
          setProbes(extra.filter((_, j) => j !== i))
        }}>Remove</button>
      </div>)}
      {extra.length < 3 && <div className="engineering-actions">
        <button type="button" disabled={!complete}
          onClick={() => setProbes([...extra, [...(extra.at(-1) ?? spec.start_m)]])}>Add probe</button>
        <small>Edit the copied coordinates to compare locations.</small>
      </div>}
      {harmonic && <>
        <EngineeringField label="Point response" hint={spec.phasor
          ? 'Interpolate the complex field first. Peak phasor convention Re(q exp(+iωt)).'
          : 'Interpolate the selected nodal quantity.'}>
          <select value={spec.phasor ?? ''} onChange={(event) => {
            const phasor = (event.target.value || undefined) as ProfileAnalysis['phasor']
            change({...spec, phasor, phasor_view: phasor ? spec.phasor_view : undefined, phasor_axis: phasor ? component : undefined})
          }}>
            <option value="">Selected nodal quantity</option>
            <option value="amplitude">Peak amplitude</option>
            <option value="rms">RMS</option>
            <option value="phase">Phase (°)</option>
            <option value="real">Real part</option>
            <option value="imaginary">Imaginary part</option>
          </select>
        </EngineeringField>
        {components.length > 0 && spec.phasor && <EngineeringField label={tensor ? 'Stress component' :
          spec.source.field === 'displacement_phasor' ? 'Displacement component' : 'Field component'}>
          <select value={component} onChange={e=>change({...spec,phasor_axis:e.target.value as ProfileAnalysis['phasor_axis']})}>
            {components.map(axis=><option key={axis} value={axis}>{axis.toUpperCase()}</option>)}
          </select>
        </EngineeringField>}
      </>}
    </>
  }
  const curve = spec.curve
  const via = spec.via_m
  const line = !!spec.end_m
  const arc = spec.arc
  return (
    <>
      {spec.exterior_tag && (
        <p>Finite-distance {spec.source.field === 'scattered_phasor' ? 'scattered pressure' : 'pressure'} from {spec.exterior_tag}. Place samples outside the radiation sphere.
          For an angular pattern, use the centre of the source and a fixed observation radius.</p>
      )}
      {spec.directivity ? <>
        <EngineeringField label="Map quantity" hint={spec.directivity.normalization === 'pressure'
          ? 'One scale across all frequencies.' : 'Normalize independently at each frequency.'}>
          <select value={spec.directivity.normalization} onChange={e => change({...spec, directivity: {
            ...spec.directivity, normalization: e.target.value as 'pressure' | 'axis' | 'peak',
          }})}>
            <option value="peak">Sampled peak (dB)</option>
            <option value="axis">Reference direction (dB)</option>
            <option value="pressure">Pressure amplitude (Pa)</option>
          </select>
        </EngineeringField>
        {spec.directivity.normalization === 'axis' && <EngineeringField label="Reference angle (°)">
          <input type="number" min="-360" max="360" required step="any" defaultValue={spec.directivity.axis_deg ?? 0}
            onChange={e => change({...spec, directivity:{...spec.directivity!, axis_deg:e.target.valueAsNumber}})} />
        </EngineeringField>}
        <label><input type="checkbox" checked={!!spec.directivity.log_frequency}
          onChange={e => change({...spec, directivity:{...spec.directivity!, log_frequency:e.target.checked}})} />
          Logarithmic frequency axis</label>
      </> : <EngineeringField label="Location">
        <select value={curve ? 'curve' : arc ? 'arc' : via ? 'polyline' : line ? 'line' : 'point'} onChange={(event) => {
          const next = event.target.value
          const clear = next === 'point' && ['pressure','potential'].includes(spec.source.field)
          const end = spec.end_m ?? spec.start_m
          change({ ...spec, ...(clear ? {reference: undefined, comparison_view: undefined} : {}),
            overlay_frames: next === 'point' ? undefined : spec.overlay_frames,
            end_m: next === 'line' || next === 'polyline' ? end : undefined,
            curve: next === 'curve' ? { minimum: 0, maximum: 1, unit: 'mm',
              x: spec.end_m ? ((end[0] - spec.start_m[0])*1000) + '*s' : '10*s',
              y: ((end[1] - spec.start_m[1])*1000) + '*s',
              z: ((end[2] - spec.start_m[2])*1000) + '*s' } : undefined,
            via_m: next === 'polyline' ? [midpoint(spec.start_m, end)] : undefined,
            arc: next === 'arc' ? { plane: 'xy', radius_m: .01, start_deg: 0, stop_deg: 360, plot: 'polar' } : undefined,
            count: next === 'curve' || next === 'arc' || next === 'polyline' ? Math.max(3, spec.count ?? 65) : spec.count })
        }}>
          <option value="point">Point</option>
          <option value="line">Straight line</option>
          {!spec.exterior_tag && <option value="polyline">Polyline</option>}
          {!spec.exterior_tag && <option value="curve">Parametric curve</option>}
          <option value="arc">Circle or arc</option>
        </select>
      </EngineeringField>}
      {control}
      {spec.end_m && <div className="engineering-actions">
        <button type="button" disabled={!complete} onClick={() => {
          flip(v => !v)
          const reversed: ProfileAnalysis['via_m'] = via ? [...via] : undefined
          reversed?.reverse()
          change({ ...spec, start_m: spec.end_m!, end_m: spec.start_m, via_m: reversed })
        }}>Reverse path</button>
        {via && <button type="button" disabled={!complete || via.length >= 32} onClick={() => {
          change({ ...spec, via_m: [midpoint(spec.start_m, via[0]), ...via],
            count: Math.max(via.length + 3, spec.count ?? 65) })
        }}>Insert after start</button>}
      </div>}
      <Position unit={unit} key={'start' + orientation} name={curve ? 'Origin' : arc ? 'Centre' : line ? 'Start' : 'Position'} point={spec.start_m} change={(start_m) => change({ ...spec, start_m })} />
      {arc && <>
        {spec.source.field === 'velocity' && <EngineeringField label="Arc quantity">
          <select value={arc.tangential ? 'tangent' : 'selected'} onChange={e => change({
            ...spec, overlay_frames: e.target.value === 'tangent' ? undefined : spec.overlay_frames,
            arc: e.target.value === 'tangent' ? { ...arc, tangential: true, plot: 'angle' } :
              { ...arc, tangential: undefined },
          })}>
            <option value="selected">Selected velocity quantity</option>
            <option value="tangent">Tangential velocity</option>
          </select>
        </EngineeringField>}
        <EngineeringField label="Plane" hint={`From +${arc.plane[0]} toward +${arc.plane[1]}. Include both endpoints.`}>
          <select value={arc.plane} onChange={e => change({...spec, arc:{...arc, plane:e.target.value as typeof arc.plane}})}>
            <option value="xy">XY</option><option value="yz">YZ</option><option value="zx">ZX</option>
          </select>
        </EngineeringField>
        <EngineeringField label={`Radius (${unit})`}>
          <input type="number" required key={unit} min="0" max={lengthValue(1e9, unit)} step="any" defaultValue={lengthValue(arc.radius_m, unit)}
            onChange={e => change({...spec, arc:{...arc, radius_m:lengthValue(e.target.valueAsNumber, unit, true)}})} />
        </EngineeringField>
        {(['start_deg', 'stop_deg'] as const).map(key => (
          <EngineeringField key={key} label={key === 'start_deg' ? 'Start (°)' : 'End (°)'}>
            <input type="number" required min="-360" max={key === 'start_deg' ? 360 : 720} step="any" defaultValue={arc[key]}
              onChange={e => change({...spec, arc:{...arc, [key]:e.target.valueAsNumber}})} />
          </EngineeringField>
        ))}
      </>}
      {curve && <>
        <EngineeringField label="Offset unit">
          <select value={curve.unit} onChange={e => change({...spec, curve: {...curve, unit: e.target.value as typeof curve.unit}})}>
            <option value="m">m</option><option value="mm">mm</option><option value="um">µm</option>
          </select>
        </EngineeringField>
        <p className="muted">Offsets from the origin. Use s and real expressions such as 4*cos(2*pi*s). Angles use radians.</p>
        {(['x','y','z'] as const).map(axis => (
          <EngineeringField key={axis} label={axis + '(s)'}>
            <input type="text" spellCheck={false} maxLength={160} required value={curve[axis]}
              onChange={e => change({...spec, curve: {...curve, [axis]: e.target.value}})} />
          </EngineeringField>
        ))}
        {(['minimum','maximum'] as const).map(key => (
          <EngineeringField key={key} label={key === 'minimum' ? 'Start s' : 'End s'}>
            <input type="number" step="any" required defaultValue={curve[key]}
              onChange={e => change({...spec, curve: {...curve, [key]: e.target.valueAsNumber}})} />
          </EngineeringField>
        ))}
      </>}
      {(line || arc || curve) && (
        <>
          {via && spec.end_m && <>
            <p className="muted">Samples include every vertex. Distance follows the path. Use Z = 0 for a planar section.</p>
            <div key={via.length + String(orientation)}>
              {via.map((point, i) => (
                <div key={i}>
                  <Position unit={unit} name={'Via ' + (i + 1)} point={point} change={next => {
                    const vertices: NonNullable<ProfileAnalysis['via_m']> = [...via]
                    vertices[i] = next
                    change({ ...spec, via_m: vertices })
                  }} />
                  <div className="row">
                    <button type="button" disabled={!complete || via.length >= 32} aria-label={'Insert after vertex ' + (i + 1)}
                      onClick={() => {
                        const vertices: NonNullable<ProfileAnalysis['via_m']> = [...via]
                        vertices.splice(i + 1, 0, midpoint(point, via[i + 1] ?? spec.end_m!))
                        change({ ...spec, via_m: vertices, count: Math.max(vertices.length + 2, spec.count ?? 65) })
                      }}>Insert after</button>
                    <button type="button" aria-label={'Remove vertex ' + (i + 1)} onClick={() => {
                      const vertices: NonNullable<ProfileAnalysis['via_m']> = [...via]
                      vertices.splice(i, 1)
                      change({ ...spec, via_m: vertices.length ? vertices : undefined })
                    }}>Remove</button>
                  </div>
                </div>
              ))}
            </div>
          </>}
          {spec.end_m && <Position unit={unit} key={'end' + orientation} name="End" point={spec.end_m} change={(end_m) => change({ ...spec, end_m })} />}
          <EngineeringField label="Samples">
            <input type="number" required min={arc || curve ? 3 : 2 + (via?.length ?? 0)} max={256} step={1} name="samples" key={via?.length ?? (arc || curve ? -1 : 0)} defaultValue={spec.count ?? 65}
              onChange={(event) => change({ ...spec, count: event.target.valueAsNumber })} />
          </EngineeringField>
        </>
      )}
    </>
  )
}

type ShowFrame = (source: FieldSource, streamlines?: StreamlineOverlay) => void
type InspectStreamline = (hash: string, track: number, sample: number) => void

export function AnalysisWorkbench({ client, incoming, showFrame, initial, visible, remember, onSaved, particlePath, previewParticle,
  inspectStreamline, clearStreamlines }: {
  onSaved?: () => void
  client: Client; incoming?: AnalysisDraft; showFrame: ShowFrame
  initial?: AnalysisBookmark; visible: boolean; remember: (bookmark?: AnalysisBookmark, persist?: boolean) => void | Promise<unknown>
  particlePath?: ParticlePath
  previewParticle?: (source: FieldSource, path?: ParticlePath) => void
  inspectStreamline: InspectStreamline
  clearStreamlines: () => void
}) {
  const restore = useRef(initial)
  const [index, list] = useState<SavedAnalysis[]>()
  const [reportsOpen, showReports] = useState(false)
  const [editingRelease, editRelease] = useState(false)
  const [input, setInput] = useState<Input>()
  const [queued, queue] = useState<AnalysisDraft>()
  useLayoutEffect(() => {
    if (queued && detail.current) detail.current.scrollTop = 0
  }, [queued])
  const [issue, setIssue] = useState('')
  const warning = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    if (issue) warning.current?.scrollIntoView({block: 'nearest'})
  }, [issue])
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirm, review] = useState(false)
  const [epoch, reset] = useState(0)
  const [generation, reload] = useState(0)
  const [references, setReferences] = useState<Reference[]>()
  const [primaryCase, identifyCase] = useState<Reference["case"]>()
  const [olderRun, setOlderRun] = useState<string>()
  const [finding, setFinding] = useState(false)
  const referenceRequest = useRef<AbortController>(null)
  const [referenceIssue, setReferenceIssue] = useState('')
  const request = useRef<AbortController>(null)
  const detail = useRef<HTMLDivElement>(null)
  const answer = useRef<HTMLDivElement>(null)
  const [mapSlot, setMapSlot] = useState<HTMLFieldSetElement | null>(null)
  const [evaluation, reveal] = useState(0)
  function showAnswer() {
    const panel = detail.current
    const result = answer.current
    if (!panel || !result) return
    result.scrollTop = 0
    // A stacked report can be taller than the entire dock. Scroll only the
    // dock, keeping the viewport, tree and other floating editors in place.
    if (getComputedStyle(result.parentElement!).display !== 'grid') {
      panel.scrollTop += result.getBoundingClientRect().top - panel.getBoundingClientRect().top
    } else {
      const map = panel.querySelector('.integration-map')
      const form = map?.closest('fieldset')
      if (form && map) {
        const bottom = form.getBoundingClientRect().bottom
        if (map.getBoundingClientRect().bottom > bottom)
          form.scrollTop += map.getBoundingClientRect().bottom - bottom + 4
      }
    }
  }
  useLayoutEffect(() => {
    if (detail.current) detail.current.scrollTop = 0
  }, [epoch, queued])
  useLayoutEffect(showAnswer, [evaluation])
  useLayoutEffect(() => {
    const panel = detail.current
    if (!panel) return
    const observer = new ResizeObserver(() => {
      const result = answer.current
      if (!result || panel.scrollTop < 1 || getComputedStyle(result.parentElement!).display === 'grid') return
      // Wrapping a form row must not leave half of the submit strip above
      // a report. Preserve deliberate scroll positions inside either pane.
      const gap = result.getBoundingClientRect().top - panel.getBoundingClientRect().top
      if (gap > 0 && gap <= 44) panel.scrollTop += gap
    })
    observer.observe(panel)
    return () => observer.disconnect()
  }, [])
  const original = useRef<Input | undefined>(undefined)
  const retry = useRef<{ signature: string; analysis: string; key: string; title: string } | undefined>(undefined)
  const current = useRef(input)
  current.current = input
  const changed = !!input && (input.title !== original.current?.title ||
    JSON.stringify(input.spec) !== JSON.stringify(original.current?.spec))
  const difference = input?.spec.kind === 'field-difference' ? input.spec : undefined
  const identicalMesh = !!difference
  const field = difference?.source ?? (input?.spec.kind === 'profile' && !input.spec.exterior_tag && !input.spec.history_axis &&
    !input.spec.overlay_frames
    ? input.spec.source : undefined)
  const fieldKey = field && JSON.stringify(field)

  function open(draft?: Input) {
    restore.current = undefined
    request.current?.abort()
    request.current = null
    retry.current = undefined
    original.current = draft
    if (!draft?.saved) remember(undefined)
    else if (!draft.report) remember(bookmark(draft.saved, false))
    setInput(draft)
    reset((value) => value + 1)
    setBusy(false)
    setIssue('')
    setNotice('')
    if (draft && !draft.saved && !draft.report && (draft.evaluateOnOpen || draft.spec.kind === 'cells' && draft.spec.view)) {
      const spec = validated(draft.spec)
      if (spec) evaluate(draft, spec)
    }
  }

  function bookmark(saved: SavedAnalysis, evaluated: boolean, view?: SavedView): AnalysisBookmark {
    return { analysis: saved.analysis, version: saved.version, evaluated, section: sectionView(view?.section),
      film: restoreFilm(view?.film), grid: view?.grid, overlay: view?.overlay }
  }

  function reopen(saved: SavedAnalysis, evaluated: boolean, view?: SavedView) {
    const draft = { title: saved.title, spec: saved.spec, saved, section: sectionView(view?.section),
      film: restoreFilm(view?.film), grid: view?.grid, overlay: view?.overlay }
    open(draft)
    if (evaluated) evaluate(draft, saved.spec)
  }

  useEffect(() => {
    if (!incoming) return
    const active = current.current
    // An explicit new selection can supersede the read-only restore of a
    // saved query. Keep writes and edited drafts until the user resolves them.
    const readingSaved = active?.saved && request.current
    if ((busy && !readingSaved) || active && (active.title !== original.current?.title ||
      JSON.stringify(active.spec) !== JSON.stringify(original.current?.spec))) {
      queue(incoming)
      return
    }
    queue(undefined)
    open(incoming)
  }, [incoming])

  useEffect(() => {
    const abort = new AbortController()
    client.query<{ analyses: SavedAnalysis[] }>({ op: 'analyses' }, abort.signal)
      .then((response) => { if (!abort.signal.aborted) list(response.analyses) })
      .catch((error) => { if (!abort.signal.aborted) setIssue(failureText(error)) })
    return () => abort.abort()
  }, [client, generation])

  useEffect(() => {
    const target = restore.current
    if (!index || !target || !visible || incoming || current.current) return
    restore.current = undefined
    // Preferences carry no query, field data or paths. Verify the exact saved
    // version in this project's catalogue before requesting archived samples.
    const saved = index.find(entry => entry.analysis === target.analysis && entry.version === target.version)
    if (saved) reopen(saved, target.evaluated === true, target)
    else {
      remember(undefined)
      setNotice('The previous analysis changed or was removed. Choose a saved analysis.')
    }
  }, [index, visible, incoming])

  function findReferences(key: string, before_run?: string) {
    referenceRequest.current?.abort()
    const controller = new AbortController()
    referenceRequest.current = controller
    setFinding(true)
    setReferenceIssue('')
    client.query<{ references: Reference[]; primary_case?: Reference['case']; before_run?: string }>(
      { op: 'analysis-references', source: JSON.parse(key), ...(identicalMesh && { identical_mesh: true }),
        ...(before_run && { before_run }) }, controller.signal)
      .then(response => {
        if (controller.signal.aborted) return
        setReferences(old => before_run ? [...(old ?? []), ...response.references] : response.references)
        setOlderRun(response.before_run)
        identifyCase(response.primary_case)
      })
      .catch(error => {
        if (controller.signal.aborted) return
        if (error?.error === 'analysis-comparison-basis') setReferences([])
        else setReferenceIssue(failureText(error))
      })
      .finally(() => { if (!controller.signal.aborted) setFinding(false) })
  }

  useEffect(() => {
    setReferences(undefined)
    setOlderRun(undefined)
    identifyCase(undefined)
    setReferenceIssue('')
    setFinding(false)
    if (fieldKey) findReferences(fieldKey)
    return () => referenceRequest.current?.abort()
  }, [client, fieldKey, identicalMesh])

  useEffect(() => () => request.current?.abort(), [])

  function change(spec: DraftSpec) {
    setInput((draft) => draft && { ...draft, spec, report: undefined })
    setIssue('')
    setNotice('')
  }

  function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input || busy) return
    const spec = validated(input.spec)
    if (!spec) return setIssue(invalidInputs(input.spec))
    if (spec.kind === 'profile' && spec.arc && spec.arc.radius_m <= 0) return setIssue('Radius must be positive.')
    evaluate(input, spec)
  }

  function evaluate(draft: Input, spec: AnalysisSpec) {
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setIssue('')
    client.query<AnalysisReport>({ op: 'evaluate-analysis', spec }, controller.signal)
      .then((report) => {
        if (!controller.signal.aborted) {
          setInput({ ...draft, report })
          if (draft.saved && JSON.stringify(draft.saved.spec) === JSON.stringify(spec))
            remember(bookmark(draft.saved, true, draft))
          reveal(value => value + 1)
        }
      })
      .catch((error) => { if (!controller.signal.aborted) setIssue(failureText(error)) })
      .finally(() => {
        if (request.current === controller) {
          request.current = null
          setBusy(false)
        }
      })
  }

  function switchTo(next: AnalysisDraft) {
    queue(undefined)
    if (next.saved) reopen(next.saved, true)
    else open(next)
  }

  async function write(remove = false, next?: AnalysisDraft, copy = false) {
    if (!input || busy) return
    const spec = validated(input.spec)
    if (!remove && !spec) return setIssue(invalidInputs(input.spec))
    if (!remove && spec?.kind === 'profile' && spec.arc && spec.arc.radius_m <= 0) return setIssue('Radius must be positive.')
    const target = copy ? undefined : input.saved
    const previous = target?.version ?? 0
    const signature = JSON.stringify([remove, copy, input.saved?.analysis, previous, input.title, spec])
    if (retry.current?.signature !== signature) {
      retry.current = { signature,
        title: copy ? copyTitle(input.title, (index ?? []).map(entry => entry.title)) : input.title,
        analysis: target?.analysis || crypto.randomUUID().replaceAll('-', ''),
        key: crypto.randomUUID().replaceAll('-', '') }
    }
    const { analysis, key, title } = retry.current
    setBusy(true)
    setIssue('')
    setNotice('')
    try {
      if (remove && input.saved) {
        await client.query({ op: 'remove-analysis', key, analysis, previous })
        open()
        await remember(undefined, true)
        setNotice('Analysis removed.')
      } else if (spec) {
        const saved = await client.query<SavedAnalysis>({ op: 'save-analysis', key, analysis,
          previous, title, spec })
        const canonical = { ...input, saved, title: saved.title, spec: saved.spec }
        original.current = canonical
        setInput(canonical)
        await remember(bookmark(saved, !!canonical.report, canonical), true)
        if (next) switchTo(next.saved?.analysis === saved.analysis ? canonical : next)
        setNotice(copy ? 'Copy saved. Editing ' + saved.title + '.' : 'Analysis saved.')
      }
      retry.current = undefined
      onSaved?.()
      reload((value) => value + 1)
    } catch (error) {
      setIssue(failureText(error))
    } finally {
      setBusy(false)
    }
  }

  const lines = input?.spec.kind === 'profile' ? input.spec : undefined
  const domainFlow = input?.spec.kind === 'foam-domain-flow' ? input.spec : undefined
  const displayField = (lines ?? difference ??
    (input?.spec.kind === 'streamlines' || input?.spec.kind === 'temporal-field' ? input.spec : undefined))?.source
  const seriesSpec = lines || domainFlow || (input?.spec.kind === 'foam-flow' || input?.spec.kind === 'thermal-reaction' || input?.spec.kind === 'acoustic-power' ||
    input?.spec.kind === 'section-port' || input?.spec.kind === 'pde-diffusion' || input?.spec.kind === 'support-reaction' ||
    input?.spec.kind === 'integral' && input.spec.history_axis ||
    input?.spec.kind === 'wall' && input.spec.history ? input.spec : undefined)
  const expressions = input?.spec.kind === 'cells' ? input.spec.expressions : []
  const report = input?.report
  useEffect(() => {
    if (report?.kind !== 'particle-trace') return
    return () => previewParticle?.(report.source)
  }, [report])
  useEffect(() => {
    if (report?.kind === 'streamlines') return clearStreamlines
  }, [report, clearStreamlines])
  const emptySelection = difference ? !difference.reference : input?.spec.kind === 'foam-flow' ? !input.spec.boundaries.length
    : input?.spec.kind === 'integral' && (input.spec.level === 'boundary' || input.spec.magnetic_force === true) && !input.spec.entities.length
  const exportable = input && validated(input.spec)
  const dropField = lines?.source.field === 'pressure' ? 'pressure' : lines?.source.field === 'total_pressure' ? 'total pressure' : lines?.source.field === 'potential' ? 'voltage' : undefined
  const currentReference = difference?.reference ?? lines?.reference
  const available = currentReference && !references?.some((r) => r.source.run === currentReference.run)
    ? [...(references || []), { source: currentReference }] : references || []
  const referenceEntry = available.find((entry) => entry.source.run === currentReference?.run)
  const referenceTime = sourceTime(referenceEntry)
  const reportAction = <button type="button" onClick={() => showReports(true)}>Project reports…</button>

  return (
    <div className="analysis-workbench">
      {(!input || index?.length !== 0) && <nav className="analysis-index" aria-label="Saved analyses">
        <h3>Saved analyses</h3>
        {reportAction}
        {index?.length ? index.map((entry) => (
          <button key={entry.analysis} aria-current={entry.analysis === input?.saved?.analysis || undefined}
            disabled={busy || (entry.analysis === input?.saved?.analysis && changed)} onClick={() => {
              const next = { saved: entry, title: entry.title, spec: entry.spec }
              if (changed) queue(next)
              else switchTo(next)
            }}>
            <span>{entry.title}</span><small>{analysisName(entry.spec)} · r{entry.spec.source.revision}</small>
            {index.some(other => other !== entry && other.title === entry.title) && <small>{date.format(new Date(entry.modified * 1000))}</small>}
          </button>
        )) : <p>{index ? 'Saved queries appear here.' : 'Reading analyses…'}</p>}
        <button type="button" disabled={busy} onClick={() => reload((value) => value + 1)}>Refresh</button>
      </nav>}
      <div ref={detail} className="analysis-detail" data-report={!!report && !!exportable}>
        {input && index?.length === 0 && <div className="engineering-actions">{reportAction}</div>}
        {notice && <p role="status">{notice}</p>}
        {issue && <p ref={warning} role="alert">{issue}</p>}
        {queued && <div className="analysis-pending">
          <p>{changed ? 'Save the current edits before switching to ' : 'Ready to open '}{queued.title}.</p>
          <div className="engineering-actions">
            {changed && <button disabled={busy || emptySelection || !input?.title.trim()}
              onClick={() => {
                const form = detail.current?.querySelector('form')
                if (form?.reportValidity()) void write(false, queued)
              }}>Save and open</button>}
            <button disabled={busy} onClick={() => switchTo(queued)}>
              {changed ? 'Discard and open' : 'Open new analysis'}
            </button>
            <button onClick={() => queue(undefined)}>Keep editing</button>
          </div>
        </div>}
        {input ? (
          <div className="analysis-body">
            <form key={epoch} id="analysis-workbench-form" onSubmit={run} autoComplete="off">
              <fieldset className="engineering-form" disabled={busy}>
                <legend>{analysisName(input.spec)}</legend>
                <EngineeringField label="Name" stacked>
                  <input name="title" required maxLength={80} value={input.title}
                    onChange={(event) => setInput({ ...input, title: event.target.value })} />
                </EngineeringField>
                <PropertyFacts rows={[[
                  difference ? 'Solution A' : lines?.reference ? 'Source A' : 'Dataset', field && primaryCase
                    ? sourceName(field, { source: field, case: primaryCase }) : `Solution · Revision ${input.spec.source.revision}`,
                ], ...(displayField ? [['Source quantity', [fieldLabel(displayField.field),
                  !lines?.phasor && displayField.field !== displayField.name && displayField.name]
                  .filter(Boolean).join(' · ')] as [string, string]] : [])]} />
                {difference ? <>
                  <EngineeringField label="Solution B" stacked hint={
                    ['concentration', 'concentration_c2'].includes(difference.source.field)
                      ? 'Compare the same dissolved species at each node of the shared mesh.'
                      : 'The map shows B − A at each node of the shared mesh.'
                  }>
                    <select required value={currentReference?.run || ''} disabled={!available.length}
                      onChange={event => change({ ...difference,
                        reference: available.find(entry => entry.source.run === event.target.value)?.source })}>
                      <option value="">{finding ? 'Finding matching solutions…' : available.length
                        ? 'Select a solution…' : 'No compatible solution in this archive range'}</option>
                      {available.map(entry => <option key={entry.source.run} value={entry.source.run}>
                        {sourceName(entry.source, entry)} · {entry.source.run.slice(0, 8)}
                      </option>)}
                    </select>
                  </EngineeringField>
                  {fieldKey && olderRun && <button type="button" disabled={finding}
                    onClick={() => findReferences(fieldKey, olderRun)}>Find older comparison solutions</button>}
                  {referenceIssue && <small>{referenceIssue}</small>}
                </> : input.spec.kind === 'cartesian-grid' ? <CartesianGridForm spec={input.spec} change={change} /> :
                  input.spec.kind === 'temporal-field' ? <TemporalFieldForm client={client} spec={input.spec} change={change} /> :
                  input.spec.kind === 'distribution' ? <DistributionForm spec={input.spec} change={change} /> :
                  input.spec.kind === 'streamlines' ? <StreamlineForm key={epoch} spec={input.spec} change={change} /> :
                  input.spec.kind === 'integral' ? <IntegralForm mapSlot={mapSlot} client={client} initial={input.scope} spec={input.spec} change={change} /> :
                  input.spec.kind === 'foam-flow' ? <FoamFlowForm client={client} spec={input.spec} change={change} /> :
                  domainFlow ? <>
                    <PropertyFacts rows={[["Domain A", String(domainFlow.domains[0])], ["Domain B", String(domainFlow.domains[1])]]} />
                    <EngineeringField label="Domain flow quantity">
                      <select value={domainFlow.quantity ?? 'net'} onChange={event => change({ ...domainFlow,
                        quantity: event.target.value as 'net' | 'a-to-b' | 'b-to-a' })}>
                        <option value="net">Net A to B</option><option value="a-to-b">A to B</option>
                        <option value="b-to-a">B to A</option>
                      </select>
                    </EngineeringField>
                  </> :
                  input.spec.kind === 'thermal-reaction' ? <ThermalReactionForm spec={input.spec} change={change} /> :
                  input.spec.kind === 'support-reaction' ? <p>Force component {input.spec.axis.toUpperCase()}</p> :
                  input.spec.kind === 'acoustic-power' ? <AcousticPowerForm spec={input.spec} change={change} /> :
                  input.spec.kind === 'pde-diffusion' ? <p>Domain {input.spec.domain}
                    {input.spec.boundary === undefined || input.spec.boundary === null
                      ? ' · Net outward diffusion' : ' · Boundary ' + input.spec.boundary}</p> :
                  input.spec.kind === 'section-port' ? <SectionPortForm key={input.spec.source.run + ':' + input.spec.boundary}
                    spec={input.spec} change={change}
                    port={report?.kind === 'series' ? report.section_port : undefined} /> :
                  input.spec.kind === 'detector' ? <DetectorForm spec={input.spec} change={change} /> :
                  input.spec.kind === 'particle-trace' ? <>
                    <PropertyFacts rows={[
                      ['Release', 'mode' in input.spec.release ? input.spec.release.mode : 'Point'],
                      ['Motion', input.spec.stokes ? (input.spec.stokes.drag_model === 'schiller-naumann'
                        ? 'Spherical Schiller–Naumann drag and buoyancy' : 'Spherical Stokes drag and buoyancy')
                        : input.spec.release.inertia ? 'Inertial · linear drag' : 'Passive'],
                      ['Tracking duration', reading(input.spec.release.duration, 's')],
                    ]}/>
                    <button type="button" onClick={() => editRelease(true)}>Edit release…</button>
                  </> :
                  input.spec.kind === 'wall' ? <WallAnalysisForm client={client} spec={input.spec} change={change} /> :
                  input.spec.kind === 'photochemistry' ? <PhotochemicalForm spec={input.spec} change={change} /> : lines ? (
                  <>
                    <Coordinates spec={lines} change={change} />
                    {lines.source.frame != null && !lines.reference && !lines.history_axis && !lines.exterior_tag &&
                      !lines.arc?.tangential && (lines.end_m || lines.curve || lines.arc) &&
                      <ProfileOverlayForm client={client} spec={lines} change={change} />}
                    {!lines.overlay_frames && !lines.exterior_tag && !lines.history_axis &&
                      (!dropField || lines.end_m || lines.arc || lines.curve) && (available.length > 0 || !references && !referenceIssue) && (
                      <EngineeringField label={dropField ? 'Compare ' + dropField + ' drop with' : 'Compare with'} stacked hint={referenceTime
                        ? `Solution B submitted ${referenceTime}`
                        : 'Both solutions use the same sample locations.'}>
                        <select value={currentReference?.run || ''} disabled={!available.length}
                          onChange={(event) => change({ ...lines,
                            comparison_view: event.target.value ? lines.comparison_view : undefined,
                            reference: available.find((item) => item.source.run === event.target.value)?.source })}>
                          <option value="">{references || available.length ? 'Select a solution…' : 'Finding compatible solutions…'}</option>
                          {available.map((entry) => <option key={entry.source.run} value={entry.source.run}>
                            {sourceName(entry.source, entry)}
                          </option>)}
                        </select>
                      </EngineeringField>
                    )}
                    {dropField && !lines.overlay_frames && !lines.history_axis && available.length > 0 && <small>
                      {lines.end_m || lines.arc || lines.curve ? 'Comparisons subtract each sample from the first value on its own path.'
                        : 'Choose a path to compare drops between solutions.'}
                    </small>}
                    {fieldKey && olderRun && <button type="button" disabled={finding}
                      onClick={() => findReferences(fieldKey, olderRun)}>
                      {finding ? 'Checking archives…' : 'Find older comparison solutions'}
                    </button>}
                    {referenceIssue && <small>{referenceIssue}</small>}
                  </>
                ) : input.spec.kind === 'cells' && input.spec.window ? (
                  <CellTimeForm client={client} spec={input.spec} change={change} />
                ) : (
                  <EngineeringField label="Expressions" hint="One expression per line.">
                    <textarea name="expressions" rows={3} required defaultValue={expressions.join('\n')}
                      spellCheck={false} onChange={(event) => change({ ...input.spec, kind: 'cells', view: undefined, distribution: undefined,
                        expressions: event.target.value.split('\n').map((line) => line.trim()).filter(Boolean) })} />
                  </EngineeringField>
                )}
              </fieldset>
              <fieldset className="analysis-submit" disabled={busy}>
                {input.spec.kind === 'cells' && input.saved &&
                  <ArchivedDatasetPicker key={input.spec.source.run + '/' + input.spec.window?.first + '/' + input.spec.window?.last +
                    '/' + input.spec.window?.statistic} client={client} spec={input.spec} copy={(source, frame, window) => {
                    if (input.spec.kind !== 'cells' || !validated(input.spec)) return setIssue('Enter at least one valid expression.')
                    const view = input.spec.view ? { ...input.spec.view, through_cell: undefined } : undefined
                    open({ title: copyTitle(input.title, (index ?? []).map(entry => entry.title)),
                      spec: { ...input.spec, source, frame: frame ?? undefined, window, view }, evaluateOnOpen: true })
                  }} />}
                {input.spec.kind === 'wall' && input.saved &&
                  <ArchivedDatasetPicker key={input.spec.source.run + '/' + input.spec.boundary + '/' + input.spec.quantity +
                    '/' + input.spec.history + '/' + input.spec.reference_speed_m_s}
                    client={client} spec={input.spec} copy={(source, frame) => {
                      if (input.spec.kind !== 'wall') return
                      open({ title: copyTitle(input.title, (index ?? []).map(entry => entry.title)),
                        spec: { ...input.spec, source, frame: frame ?? undefined }, evaluateOnOpen: true })
                    }} />}
                {input.spec.kind === 'integral' && input.spec.expressions && input.saved &&
                  <ReuseNodalExpressions key={input.spec.source.run + '/' + input.spec.source.frame}
                    client={client} spec={input.spec} copy={source => {
                      if (input.spec.kind !== 'integral' || !validated(input.spec))
                        return setIssue('Enter a distinct formula for each expression.')
                      open({ title: copyTitle(input.title, (index ?? []).map(entry => entry.title)),
                        spec: { ...input.spec, source }, evaluateOnOpen: true })
                    }} />}
                <div className="engineering-actions">
                  <button className="primary" type="submit" disabled={emptySelection}>{busy ? 'Working…' : 'Evaluate'}</button>
                  <button type="button" disabled={emptySelection || !input.title.trim() || !changed && !!input.saved}
                    onClick={(event) => {
                      if (event.currentTarget.form?.reportValidity()) void write()
                    }}>Save analysis</button>
                  {report && exportable && <button type="button" className="analysis-jump" onClick={() => {
                    showAnswer()
                    answer.current?.focus({ preventScroll: true })
                  }}>View result</button>}
                  {changed && <button type="button" onClick={() => open(original.current)}>Discard edits</button>}
                  {input.saved && <button type="button" disabled={emptySelection || !input.title.trim()}
                    onClick={event => {
                      if (event.currentTarget.form?.reportValidity()) void write(false, undefined, true)
                    }}>Save a copy</button>}
                  {input.saved && <button type="button" onClick={() => review(true)}>Remove…</button>}
                  {index?.length === 0 && <button type="button" onClick={() => reload(value => value + 1)}>Refresh saved list</button>}
                </div>
              </fieldset>
            </form>
            {input.spec.kind === 'integral' && input.spec.level === 'boundary' &&
              <fieldset className="analysis-map-slot" ref={setMapSlot} disabled={busy} />}
            {report && exportable && (
              <div ref={answer} className="analysis-report" tabIndex={-1}>
                <ReportView key={epoch} report={report} showFrame={showFrame}
                  inspectStreamline={inspectStreamline}
                  particlePath={particlePath} previewParticle={previewParticle}
                  cells={report.kind === 'cells' && exportable.kind === 'cells' && <>
                    <CellMap report={report.cells} busy={busy} view={exportable.view} update={view => {
                      if (busy) return
                      const spec = { ...exportable, view }
                      const previous = exportable.view
                      if (view && (!previous || previous.index !== view.index ||
                        previous.normal !== view.normal || previous.percent !== view.percent || previous.through_cell !== view.through_cell)) {
                        evaluate({ ...input, spec }, spec)
                      } else {
                        setInput({ ...input, spec, report: view ? report :
                          { kind: 'cells', cells: { ...report.cells, section: undefined } } })
                        setNotice('')
                      }
                    }} />
                    <CellDistribution key={exportable.expressions.join('\n')} report={report.cells}
                      settings={exportable.distribution} busy={busy} apply={distribution => {
                        if (busy) return
                        const spec = { ...exportable, distribution }
                        if (distribution) evaluate({ ...input, spec }, spec)
                        else setInput({ ...input, spec, report: { kind: 'cells', cells: { ...report.cells, distribution: undefined } } })
                      }} />
                  </>}
                  grid={input.grid} selectGrid={grid => {
                    setInput({ ...input, grid })
                    if (input.saved && !changed) remember(bookmark(input.saved, true, { grid }))
                  }}
                  overlay={input.overlay} selectOverlay={overlay => {
                    setInput({ ...input, overlay })
                    if (input.saved && !changed) remember(bookmark(input.saved, true, { overlay }))
                  }}
                  film={input.film} selectFilm={film => {
                    setInput({ ...input, film })
                    if (input.saved && !changed) remember(bookmark(input.saved, true, { film }))
                  }}
                  section={input.section} selectSection={section => {
                    setInput({ ...input, section })
                    if (input.saved && !changed) remember(bookmark(input.saved, true, { section }))
                  }} changePlot={plot => {
                  if (busy || !lines?.arc || report.kind !== 'profile') return
                  const arc = { ...lines.arc, plot }
                  setInput({ ...input, spec: { ...lines, arc },
                    report: { ...report, primary: { ...report.primary, arc } } })
                  setNotice('')
                }} responseView={{
                  polar: lines?.phasor_view === 'polar', disabled: busy,
                  probe: lines?.probe_index ?? 0,
                  difference: lines?.probe_view === 'difference',
                  inspect: (index, difference) => {
                    if (busy || !lines?.probes_m) return
                    setInput({ ...input, spec: { ...lines, probe_index: index || undefined,
                      probe_view: index && difference ? 'difference' : undefined } })
                    setNotice('')
                  },
                  comparison: lines?.comparison_view ?? 'values',
                  scale: seriesSpec?.plot_scale,
                  setScale: (axis, enabled) => {
                    if (busy || !seriesSpec) return
                    const scale = { values: false, frequency: false, ...seriesSpec.plot_scale, [axis]: enabled }
                    setInput({ ...input, spec: { ...seriesSpec, plot_scale: scale.values || scale.frequency ? scale : undefined } })
                    setNotice('')
                  },
                  compare: view => {
                    if (!lines?.reference || busy) return
                    setInput({ ...input, spec: { ...lines, comparison_view: view === 'values' ? undefined : view } })
                    setNotice('')
                  },
                  toggle: (polar) => {
                    if (!lines?.phasor || busy) return
                    setInput({ ...input, spec: { ...lines, phasor_view: polar ? 'polar' : undefined } })
                    setNotice('')
                  },
                }} exports={(
                  <div className="engineering-actions">
                    <button type="button" className="analysis-jump" onClick={() => {
                      const panel = detail.current
                      if (!panel) return
                      panel.scrollTop = 0
                      panel.querySelector<HTMLInputElement>('input[name="title"]')?.focus({ preventScroll: true })
                    }}>Edit inputs</button>
                    {(!input.saved || changed) && <button type="button" disabled={busy || !input.title.trim() || emptySelection}
                      onClick={() => {
                        if (detail.current?.querySelector('form')?.reportValidity()) void write()
                      }}>{input.saved ? 'Save changes' : 'Save to project'}</button>}
                    {(['csv', 'json', 'html'] as const).map((type) => (
                      <button key={type} onClick={() => exportAnalysis(input.title, exportable, report, type,
                        type === 'html' ? readAnalysisFigures(answer.current) : undefined)}>
                        <Download aria-hidden="true" />{type === 'html' ? 'Export report' : `Export ${type.toUpperCase()}`}
                      </button>
                    ))}
                  </div>
                )} />
              </div>
            )}
          </div>
        ) : <p>Open a coordinate probe, line profile, photochemistry or cell calculation from Results to start an analysis.</p>}
      </div>
      {confirm && input?.saved && (
        <ReviewDialog title="Remove saved analysis?" cancel={() => review(false)} actions={(
          <>
            <button onClick={() => review(false)}>Cancel</button>
            <button className="danger" onClick={() => { review(false); void write(true) }}>Remove analysis</button>
          </>
        )}><p>{input.saved.title}</p></ReviewDialog>
      )}
      {reportsOpen && <ProjectReports client={client} analyses={index ?? []} close={() => showReports(false)} capture={savedFigures} />}
      {editingRelease && input?.spec.kind === 'particle-trace' && <ParticleReleaseDialog
        release={input.spec.release} start={report?.kind === 'particle-trace' ? report.velocity_frames[0]?.time_s : undefined}
        stokes={input.spec.stokes ?? undefined} stokesSupported={report?.kind === 'particle-trace' && report.stokes_supported}
        close={() => editRelease(false)} apply={(release, stokes) => {
          if (input.spec.kind !== 'particle-trace') return
          const spec = { ...input.spec, release, stokes }
          const draft = { ...input, spec, report: undefined }
          editRelease(false)
          setInput(draft)
          evaluate(draft, spec)
        }} />}
    </div>
  )
}

function SectionPortForm({ spec, change, port }: {
  spec: SectionPortAnalysis; change: (spec: SectionPortAnalysis) => void; port?: SeriesReport['section_port']
}) {
  const [archived, setArchived] = useState(port)
  useEffect(() => { if (port) setArchived(port) }, [port])
  const options = port ?? archived
  const species = options?.species ?? (['c', 'c2'] as const).filter(key => spec.quantity.endsWith('-' + key))
  return <>
    <EngineeringField label="Quantity" hint={`Boundary ${spec.boundary}`}>
      <select value={spec.quantity} onChange={event =>
        change({ ...spec, quantity: event.target.value as SectionPortAnalysis['quantity'] })}>
        <option value="flow">Outward flow</option>
        <option value="pressure">Mean pressure</option>
        {(options?.thermal || spec.quantity === 'temperature') && <option value="temperature">Mixed temperature</option>}
        {(options?.heat_available || spec.quantity === 'heat') && <option value="heat">Heat carried by flow</option>}
        {species.map(key => <optgroup key={key} label={`Species ${key}`}>
          <option value={`advective-${key}`}>Advective rate · {key}</option>
          <option value={`mixed-${key}`}>Mixed concentration · {key}</option>
        </optgroup>)}
      </select>
    </EngineeringField>
    {spec.quantity === 'heat' && <EngineeringField label="Heat reference temperature" hint="K">
      <input type="number" min="0" step="any" placeholder="300" value={spec.reference_temperature_K ?? ''}
        onChange={event => change({ ...spec, reference_temperature_K: Number.isFinite(event.target.valueAsNumber)
          ? event.target.valueAsNumber : undefined })} />
    </EngineeringField>}
  </>
}

function AcousticPowerForm({ spec, change }: { spec: AcousticPowerAnalysis; change: (spec: AcousticPowerAnalysis) => void }) {
  if (spec.quantity === 'absorption') return <p>Absorbed power over all fluid domains.</p>
  const sourceWork = spec.quantity === 'source-active' || spec.quantity === 'source-reactive'
  const hint = sourceWork ? (spec.domain == null ? 'All monopole sources' : `Volume source in domain ${spec.domain}`)
    : `Domain ${spec.domain} · Boundary ${spec.boundary}`
  return <EngineeringField label="Quantity" hint={hint}>
    <select value={spec.quantity} onChange={event =>
      change({ ...spec, quantity: event.target.value as AcousticPowerAnalysis['quantity'] })}>
      {sourceWork ? <>
        <option value="source-active">Active source work</option>
        <option value="source-reactive">Reactive source work</option>
      </> : <>
        <option value="active">Active acoustic power</option>
        <option value="reactive">Reactive acoustic power</option>
      </>}
    </select>
  </EngineeringField>
}

function ThermalReactionForm({spec, change}: {spec: ThermalReactionAnalysis; change: (spec: ThermalReactionAnalysis) => void}) {
  return <EngineeringField label="Quantity"
    hint={spec.monitor ? 'Uses the selected prescribed-temperature condition. Energy starts at the first recorded solver step.'
      : 'Uses the union of prescribed-temperature faces. Energy starts at the first saved field.'}>
    <select value={spec.quantity} onChange={event => change({...spec, quantity: event.target.value as ThermalReactionAnalysis['quantity']})}>
      <option value="power">Outward heat rate</option>
      <option value="energy">Cumulative outward heat</option>
    </select>
  </EngineeringField>
}

function TemporalFieldForm({ client, spec, change }: {
  client: Client; spec: TemporalFieldAnalysis; change: (spec: TemporalFieldAnalysis) => void
}) {
  return <TimeWindowFields client={client} run={spec.source.run} window={spec.window} update={window => change({ ...spec, window })} />
}

function ProfileOverlayForm({ client, spec, change }: {
  client: Client; spec: ProfileAnalysis; change: (spec: ProfileAnalysis) => void
}) {
  const { run, artifact, mesh, field } = spec.source
  const [times, setTimes] = useState<{ frame: number; time: number }[]>([])
  useEffect(() => {
    const request = new AbortController()
    setTimes([])
    client.query<{ result?: { series?: { source: FieldSource; fields?: { name: string; coordinates?: string;
      association?: string; layout?: string }[] }[] } }>({ op: 'run', run }, request.signal)
      .then(row => {
        if (request.signal.aborted) return
        setTimes(row.result?.series?.flatMap(({ source, fields }) => {
          const q = source.quantity
          const record = fields?.find(item => item.name === field)
          const scoped = record?.layout?.startsWith('Elmer fluid domain') ||
            ['Elmer domain potential', 'Derived electrolyte domain heating'].includes(record?.layout ?? '')
          return q.study === 'time' && q.configuration === 'undeformed' && source.artifact === artifact &&
            source.mesh_hash === mesh && record?.coordinates === 'Cartesian' && record.association === 'point' &&
            !scoped ? [{ frame: q.frame, time: q.time_s }] : []
        }) ?? [])
      })
      .catch(() => { if (!request.signal.aborted) setTimes([]) })
    return () => request.abort()
  }, [client, run, artifact, mesh, field])
  const selected = spec.overlay_frames
  if (times.length < 2 && !selected) return null
  const remaining = times.filter(({ frame }) => !selected?.includes(frame))
  function update(frames: number[]) {
    const [first, second, ...rest] = [...frames].sort((a, b) => a - b)
    if (first !== undefined && second !== undefined) change({ ...spec, overlay_frames: [first, second, ...rest] })
  }
  return <>
    <label><input type="checkbox" checked={!!selected} disabled={times.length < 2 && !selected}
      onChange={event => event.target.checked ? update([times[0].frame, times.at(-1)!.frame]) :
        change({ ...spec, overlay_frames: undefined })} /> Overlay saved times</label>
    {selected && <>
      {selected.map((frame, index) => <EngineeringField key={index} label={`Profile time ${index + 1}`}>
        <select value={frame} onChange={event => update(selected.map((value, i) =>
          i === index ? Number(event.target.value) : value))}>
          {!times.some(item => item.frame === frame) && <option value={frame}>Frame {frame + 1}</option>}
          {times.map(item => <option key={item.frame} value={item.frame}
            disabled={item.frame !== frame && selected.includes(item.frame)}>{describe(item.time)} s</option>)}
        </select>
      </EngineeringField>)}
      <div className="engineering-actions">
        {remaining.length > 0 && selected.length < 4 && <button type="button"
          onClick={() => update([...selected, remaining[0].frame])}>Add time</button>}
        {selected.length > 2 && <button type="button" onClick={() => update(selected.slice(0, -1))}>Remove last time</button>}
      </div>
    </>}
  </>
}

function TimeWindowFields({ client, run, window, update, cellQuantity }: {
  client: Client; run: string; window: TemporalWindow; update: (window: TemporalWindow) => void
  cellQuantity?: { value: string; change: (value: string) => void }
}) {
  type SampleTime = { frame: number; time_s: number }
  const [samples, setSamples] = useState<{ times: SampleTime[]; phase: boolean }>()
  const [error, setError] = useState('')
  const nativeCells = !!cellQuantity
  useEffect(() => {
    const request = new AbortController()
    setSamples(undefined)
    setError('')
    client.query<{ result?: { series?: { source: FieldSource }[]; foam?: { cell_frames?: SampleTime[]; tank?: unknown } } }>(
      { op: 'run', run }, request.signal)
      .then(row => {
        if (request.signal.aborted) return
        const frames = nativeCells ? row.result?.foam?.cell_frames : row.result?.series?.map(({ source }, frame) =>
          ({ frame, time_s: source.quantity.study === 'time' ? source.quantity.time_s : NaN }))
        if (frames && frames.length > 1 && frames.every(frame => Number.isFinite(frame.time_s)))
          setSamples({ times: frames, phase: !!row.result?.foam?.tank })
        else setError('This archive does not contain a time series.')
      })
      .catch(reason => { if (!request.signal.aborted) setError(explain(reason)) })
    return () => request.abort()
  }, [client, run, nativeCells])
  const times = samples?.times
  return <>
    {cellQuantity && <EngineeringField label="Cell quantity">
      <select value={cellQuantity.value} onChange={event => cellQuantity.change(event.target.value)}>
        {(samples?.phase || cellQuantity.value === 'alpha') && <option value="alpha">Liquid volume fraction (1)</option>}
        <option value="speed">Speed (m/s)</option>
        <option value="p">Static pressure (Pa)</option>
        {['x', 'y', 'z'].map(axis => <option key={axis} value={'u' + axis}>Velocity ({axis.toUpperCase()}) (m/s)</option>)}
      </select>
    </EngineeringField>}
    <EngineeringField label="Statistic" hint={nativeCells ? 'The native cell samples are interpolated linearly between saved times.'
      : 'Each node is weighted by physical time between the saved frames.'}>
      <select value={window.statistic} onChange={event => update({ ...window,
        statistic: event.target.value === 'mean' ? 'mean' : 'fluctuation' })}>
        <option value="mean">Time-weighted mean</option>
        <option value="fluctuation">RMS fluctuation about the mean</option>
      </select>
    </EngineeringField>
    {times ? (['first', 'last'] as const).map(bound => <EngineeringField key={bound}
      label={bound === 'first' ? 'Start time' : 'End time'}>
      <select value={window[bound]} onChange={event => update({ ...window, [bound]: Number(event.target.value) })}>
        {times.map(({ frame, time_s }) => <option key={frame} value={frame}
          disabled={bound === 'first' ? frame >= window.last : frame <= window.first}>{describe(time_s)} s</option>)}
      </select>
    </EngineeringField>) : <p role="status">{error || 'Opening saved times…'}</p>}
  </>
}

function CellTimeForm({client, spec, change}: {client: Client; spec: CellDraft; change: (spec: CellDraft) => void}) {
  if (!spec.window) return null
  return <TimeWindowFields client={client} run={spec.source.run} window={spec.window}
    update={window => change({ ...spec, window })}
    cellQuantity={{ value: spec.expressions[0], change: value => change({ ...spec, expressions: [value],
      distribution: spec.distribution ? { ...spec.distribution, threshold: undefined } : undefined }) }} />
}

function StreamlineForm({spec, change}: {spec: StreamlineAnalysis; change: (spec: StreamlineAnalysis) => void}) {
  const { unit, control } = useCoordinateUnit(true)
  return <>
    {control}
    <EngineeringField label="Seed arrangement" hint="Line seeds are centred in equal segments. Place all seeds inside the fluid.">
      <select value={spec.end_m ? 'line' : 'point'} onChange={event =>
        change({...spec, end_m: event.target.value === 'line' ? [...spec.start_m] : undefined})}>
        <option value="point">One point</option>
        <option value="line">A line of seeds</option>
      </select>
    </EngineeringField>
    <Position name={spec.end_m ? 'Line start' : 'Seed point'} point={spec.start_m} unit={unit}
      change={start_m => change({...spec, start_m})} />
    {spec.end_m && <>
      <Position name="Line end" point={spec.end_m} unit={unit} change={end_m => change({...spec, end_m})} />
      <EngineeringField label="Number of seeds">
        <input type="number" min={2} max={8} step={1} required defaultValue={spec.count ?? 5}
          onChange={event => change({...spec, count: event.target.valueAsNumber})} />
      </EngineeringField>
    </>}
    <EngineeringField label="Trace direction" hint="Direction relative to the local velocity. Both directions start from each seed.">
      <select value={spec.direction ?? 'both'} onChange={event =>
        change({...spec, direction: event.target.value as StreamlineAnalysis['direction']})}>
        <option value="both">Both</option>
        <option value="forward">Forward</option>
        <option value="backward">Backward</option>
      </select>
    </EngineeringField>
    <EngineeringField label={`Maximum length per direction (${unit})`}>
      <input key={unit} type="number" inputMode="decimal" step="any" required
        defaultValue={Number.isFinite(spec.maximum_length_m) ? lengthValue(spec.maximum_length_m, unit) : ''}
        onChange={event => change({...spec, maximum_length_m: lengthValue(event.target.valueAsNumber, unit, true)})} />
    </EngineeringField>
  </>
}

function StreamlineResult({ report, showFrame, exports, inspect }: {
  report: StreamlineReport; showFrame?: ShowFrame; exports: ReactNode; inspect?: InspectStreamline
}) {
  const seedSample = (index: number) => report.lines[index].samples.findIndex(point => point.distance_m === 0)
  const [track, selectTrack] = useState(0)
  const [sample, selectSample] = useState(() => seedSample(0))
  const [tableOpen, setTableOpen] = useState(false)
  const line = report.lines[track]
  const time = report.source.quantity
  const selected = line.samples[sample]
  const peak = Math.max(...line.samples.map(point => Math.abs(point.distance_m)))
  const [unit, factor] = peak > 0 && peak < .001 ? ['µm', 1e6] : peak > 0 && peak < 1 ? ['mm', 1e3] : ['m', 1]
  const show = () => showFrame?.(report.source, {
    source: { run: report.source.run, artifact: report.source.artifact, field_hash: report.source.field_hash, frame: time.frame },
    hash: report.streamline_hash, active: track, sample,
    paths: report.lines.map(line => line.samples.map(point => point.xyz_m)),
    seeds: report.lines.map(line => line.samples.find(point => point.distance_m === 0)!.xyz_m),
  })
  function choose(index: number, point: number) {
    selectTrack(index)
    selectSample(point)
    inspect?.(report.streamline_hash, index, point)
  }
  return <>
    <div className="analysis-report-header"><h3>Spatial streamlines</h3>
      {showFrame && <button type="button" onClick={show}>Show streamlines in 3D</button>}{exports}
    </div>
    <details>
      <summary>{'time_s' in time ? `Saved time ${reading(time.time_s, 's')}` : 'Stationary solution'} · Integration method</summary>
      <p>{report.method}</p>
    </details>
    {report.lines.length > 1 && <EngineeringField label="Seed">
      <select value={track} onChange={event => {
        const index = Number(event.target.value)
        choose(index, seedSample(index))
      }}>
        {report.lines.map((item, index) => <option key={item.seed} value={index}>Seed {item.seed}</option>)}
      </select>
    </EngineeringField>}
    {line.samples.length > 1 && <XYChart key={track} ordinate="Speed" unit="m/s" argument="Signed arc length"
      argumentUnit={unit} label="Speed along streamline" active={sample} select={point => choose(track, point)}
      logarithmic={false} series={[{ label: `Seed ${line.seed}`, samples: line.samples.map(point =>
        ({ coordinate: point.distance_m * factor, value: point.speed_m_s })) }]} />}
    <PropertyFacts rows={[
      ...line.stops.map(stop => [stop.direction === 'forward' ? 'Forward termination' : 'Backward termination',
        stop.status.replaceAll('_', ' ') + (stop.boundary != null && stop.boundary > 0 ? ` · Boundary ${stop.boundary}` : '')] as [string, string]),
      ['Selected coordinate (m)', selected.xyz_m.map(value => Number(value.toPrecision(7))).join(', ')],
      ['Selected speed', reading(selected.speed_m_s, 'm/s')],
    ]} />
    <details onToggle={event => setTableOpen(event.currentTarget.open)}>
      <summary>Numerical samples · {line.samples.length.toLocaleString()}</summary>
      {tableOpen && <NumericalTable active={sample} choose={point => choose(track, point)} table={{
        headings: [`Signed arc length (${unit})`, 'X (m)', 'Y (m)', 'Z (m)', 'Speed (m/s)'],
        rows: line.samples.map(point => [point.distance_m * factor, ...point.xyz_m, point.speed_m_s]),
      }} />}
    </details>
  </>
}

function integralReading(value: number, unit: string) {
  const size = Math.abs(value)
  if (size > 0 && size < 1 && ['W', 'W/m', 'W/m^2', 'C', 'C/m', 'J', 'J/m', 'J/m^3', 'A', 'A/m'].includes(unit)) {
    const [prefix, factor] = size < 1e-12 ? ['f', 1e15] as const : size < 1e-9 ? ['p', 1e12] as const :
      size < 1e-6 ? ['n', 1e9] as const : size < .001 ? ['µ', 1e6] as const : ['m', 1000] as const
    return reading(value * factor, prefix + displayUnit(unit))
  }
  return reading(value, displayUnit(unit))
}

function savedFigures(spec: AnalysisSpec, report: AnalysisReport, signal: AbortSignal) {
  if (report.kind === 'integral' || report.kind === 'magnetic-force' || report.kind === 'field-difference' || report.kind === 'temporal-field' ||
      report.kind === 'profile' && report.primary.samples.length < 2)
    return Promise.resolve([])
  const profile = spec.kind === 'profile' ? spec : undefined
  const ignore = () => {}
  return captureAnalysisFigures(<ReportView report={report} exports={null}
    cells={report.kind === 'cells' && spec.kind === 'cells' && <>
      {spec.view && <CellMap report={report.cells} view={spec.view} busy update={ignore} />}
      {spec.distribution && <CellDistributionChart report={report.cells} />}
    </>}
    showFrame={ignore} changePlot={ignore} selectSection={ignore} selectFilm={ignore}
    responseView={{
      comparison: profile?.comparison_view ?? 'values',
      probe: profile?.probe_index ?? 0,
      difference: profile?.probe_view === 'difference',
      polar: profile?.phasor_view === 'polar',
      scale: 'plot_scale' in spec ? spec.plot_scale : undefined,
      compare: ignore, inspect: ignore, toggle: ignore, setScale: ignore, disabled: true,
    }} />, signal)
}

function ReportView({ report, cells, exports, showFrame, responseView, changePlot, section, selectSection, film, selectFilm, grid, selectGrid,
  overlay, selectOverlay,
  particlePath, previewParticle, inspectStreamline }: {
  cells?: ReactNode
  film?: FilmView; selectFilm: (view: FilmView) => void
  section?: SectionView; selectSection: (section?: SectionView) => void
  grid?: GridView; selectGrid?: (view: GridView) => void
  overlay?: OverlayView; selectOverlay?: (view: OverlayView) => void
  changePlot: (plot: 'polar' | 'angle' | 'distance') => void
  responseView: ResponseView
  report: AnalysisReport; exports: ReactNode; showFrame: ShowFrame
  particlePath?: ParticlePath
  previewParticle?: (source: FieldSource, path?: ParticlePath) => void
  inspectStreamline?: InspectStreamline
}) {
  const view = responseView.comparison
  const [active, select] = useState(() => report.kind !== 'profile' ? 0 : Math.max(0,
    report.comparison ? report.comparison.findIndex((sample) => sample.difference !== null)
      : report.primary.samples.findIndex((sample) => sample.value !== null)))
  if (report.kind === 'streamlines') return <StreamlineResult report={report} showFrame={exports ? showFrame : undefined}
    exports={exports} inspect={inspectStreamline} />
  if (report.kind === 'cartesian-grid') return <>
    <div className="analysis-report-header"><h3>{fieldTitle(report.source)} · Sampled grid</h3>{exports}</div>
    <CartesianGridView report={report} view={grid} update={selectGrid} />
  </>
  if (report.kind === 'profile-overlay') return <OverlayResult report={report} exports={exports} showFrame={showFrame}
    view={overlay} update={selectOverlay} />
  if (report.kind === 'temporal-field') return <>
    <div className="analysis-report-header"><h3>{fieldTitle(report.source)}</h3>
      <button type="button" onClick={() => showFrame(report.source)}>Show time statistics map</button>{exports}
    </div>
    <PropertyFacts rows={[
      ['Window', reading(report.frames[0].time_s, 's') + ' to ' + reading(report.frames.at(-1)!.time_s, 's')],
      ['Coverage', `${report.frames.length} archived fields · ${report.count.toLocaleString()} nodes`],
      ['Method', report.method],
    ]} />
    <NumericalTable table={resultTable(report)} />
  </>
  if (report.kind === 'field-difference') {
    const evaluation = report.reference.evaluation
    const source = evaluation && { ...report.source, field_hash: report.difference_hash, difference: {
      ...evaluation, run: report.reference.run, revision: report.reference.revision,
      artifact: report.reference.artifact, mesh: report.reference.mesh_hash,
      frame: report.reference.quantity.study === 'stationary' ? undefined : report.reference.quantity.frame,
    } }
    return <>
      <div className="analysis-report-header"><h3>Field difference · {fieldTitle(report.source)}</h3>
        {source && <button type="button" onClick={() => showFrame(source)}>Show B − A map</button>}{exports}
      </div>
      <p>{report.count.toLocaleString()} nodes · {report.method}</p>
      <PropertyFacts rows={[['Solution A', `Revision ${report.source.revision} · ${report.source.run.slice(0, 8)}`],
        ['Solution B', `Revision ${report.reference.revision} · ${report.reference.run.slice(0, 8)}`]]} />
      <NumericalTable table={resultTable(report)} />
    </>
  }
  const log = responseView.scale?.values === true
  if (report.kind === 'particle-trace') return <>
    <div className="analysis-report-header"><h3>Trajectories</h3>{exports}</div>
    <p>{report.method}</p>
    {report.convergence && report.convergence !== 'converged' &&
      <p>Flow solution convergence · {report.convergence.replaceAll('_', ' ')}</p>}
    <ParticleResults data={report.tracking} run={report.source.run} artifact={report.source.artifact}
      revision={report.source.revision} path={particlePath?.run === report.source.run &&
        ('tracks' in report.tracking ? report.tracking.tracks : [report.tracking])
          .some(track => track.position_m === particlePath.points) ? particlePath : undefined}
      preview={previewParticle ? path => previewParticle(report.source, path) : undefined} />
  </>
  if (report.kind === 'directivity') {
    const n = report.angles_deg.length
    const columns = report.settings.normalization === 'pressure' ? 7 : 9
    const offset = Math.floor(active / n) * n
    const table = resultTable({ ...report, spectra: [report.spectra[offset / n]] })
    return <>
      <div className="analysis-report-header"><h3>Exterior directivity</h3>{exports}</div>
      <DirectivityMap report={report} active={active} select={select} />
      <p>{report.method}</p>
      <NumericalTable table={{ headings: table.headings.slice(0,columns), rows: table.rows.map(r => r.slice(0,columns)) }}
        active={active % n} choose={i => select(offset + i)} />
    </>
  }
  if (report.kind === 'distribution') return <>
    <div className="analysis-report-header"><h3>{fieldTitle(report.source)}</h3><ShowField source={report.source} show={showFrame} />{exports}</div>
    <DistributionChart report={report} active={active} choose={select} />
    <NumericalTable table={resultTable(report)} active={active} choose={select} />
  </>
  if (report.kind === 'magnetic-force') return <>
    <div className="analysis-report-header"><h3>Revolved resultant</h3>
      <ShowField source={report.source} show={showFrame} />{exports}</div>
    <PropertyFacts rows={[
      ['Force along +Y', reading(report.axial_force_N, 'N')],
      ['Revolved surface', reading(report.surface_m2, 'm²')],
      ['Archived named set', report.named_selection?.label ?? ''],
      ['Selected bodies', report.domains.join(', ')],
      ['Adjacent air domains', report.air_domains.join(', ')],
    ]} />
    <p>{report.method}</p>
  </>
  if (report.kind === 'integral' && report.expression_results) return <>
    <div className="analysis-report-header"><h3>Nodal integrals and means</h3>
      <ShowField source={report.source} show={showFrame} />{exports}</div>
    <PropertyFacts rows={[
      ['Frequency', report.source.quantity.study === 'freq' ? reading(report.source.quantity.frequency_Hz, 'Hz') : ''],
      ['Time', report.source.quantity.study === 'time' ? reading(report.source.quantity.time_s, 's') : ''],
      ['Measure', describe(report.measure) + ' ' + report.measure_unit],
      ['Archived named set', report.named_selection?.label ?? ''],
      [report.level === 'domain' ? 'Domains' : 'Boundaries', report.entities.join(', ')],
    ]} />
    <div className="scientificTable" role="region" aria-label="Nodal expression results" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Expression</th><th scope="col">Integral</th><th scope="col">Weighted mean</th></tr></thead>
        <tbody>{report.expression_results.map(row => <tr key={row.expression.text}>
          <th scope="row"><code>{row.expression.text}</code></th>
          <td>{integralReading(row.integral, row.integral_unit)}</td>
          <td>{integralReading(row.mean, row.expression.unit)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>{report.method}</p>
  </>
  if (report.kind === 'integral') return <>
    <div className="analysis-report-header"><h3>Integral and mean</h3><ShowField source={report.source} show={showFrame} />{exports}</div>
    <PropertyFacts rows={[
      [report.expression ? 'Expression' : 'Quantity', report.expression?.text ?? fieldTitle(report.source)],
      ['Frequency', report.source.quantity.study === 'freq' ? reading(report.source.quantity.frequency_Hz, 'Hz') : ''],
      ['Time', report.source.quantity.study === 'time' ? reading(report.source.quantity.time_s, 's') : ''],
      ...(report.outward?.mass != null ? [
        ['Net outward mass flow', reading(report.outward.mass, report.outward.mass_unit!)],
        ['Density', reading(report.outward.density_kg_m3!, 'kg/m³')],
      ] as [string, string][] : []),
      ...(report.outward ? [['Net outward rate', integralReading(report.outward.value, report.outward.unit)] as [string, string]] : []),
      [report.outward || report.resultant ? 'Selected scalar integral' : 'Integral', integralReading(report.integral, report.integral_unit)],
      [report.port ? 'Area mean' : 'Weighted mean', integralReading(report.mean, report.expression?.unit ?? report.source.quantity.unit)],
      ['Measure', describe(report.measure) + ' ' + report.measure_unit],
      ['Archived named set', report.named_selection?.label ?? ''],
      [report.level === 'domain' ? 'Domains' : 'Boundaries', report.entities.join(', ')],
    ]} />
    {report.resultant && <>
      <h3>Force and moment · stress estimate</h3>
      {report.resultant.stress_domain !== undefined && <p>Outward normal of domain {report.resultant.stress_domain}</p>}
      <PropertyFacts rows={loadReadings(report.resultant).map(([label, value, unit]) =>
        [label, reading(value, unit)] as [string, string])} />
    </>}
    {report.port && <>
      <h3>Flow through opening</h3>
      <PropertyFacts rows={[
        ['Outward normal', report.port.normal],
        ...transportReadings(report.port).map(([label, value, unit]): [string, string] =>
          [label, value === null ? 'No net flow' : reading(value, unit)]),
      ]} />
      {report.port.bidirectional && <p className="warning">The flow changes direction. The signed mean can lie outside the sampled range.</p>}
    </>}
    <p>{report.method}</p>
  </>
  if (report.kind === 'detector') return <>
    <div className="analysis-report-header"><h3>{report.unit === 'A' ? 'Photocurrent' : 'Transmitted power'}</h3>{exports}</div>
    <PropertyFacts rows={[
      ['Detector', report.label + ' · ' + report.measurement],
      ['Total signal', reading(report.total, report.unit)],
      ['Optical standard error', reading(report.standard_error, report.unit)],
    ]} />
    {report.wavelengths_nm.length > 1 && <XYChart unit={report.unit} logarithmic={false}
      argument="Wavelength" argumentUnit="nm" label="Detector contributions" active={active} select={select}
      markSamples stems series={[{ label: 'Signal', samples: report.wavelengths_nm.map((coordinate, i) =>
        ({ coordinate, value: report.contributions[i] })) }]} />}
    <NumericalTable table={resultTable(report)} active={active} choose={select} />
    <p>{report.method}</p>
  </>
  if (report.kind === 'photochemistry') return <>
    <div className="analysis-report-header"><h3>Predicted photochemical amount</h3>{exports}</div>
    <PropertyFacts rows={[
      ['Integrated amount', describe(report.total_mol) + ' mol'],
      ['Optical standard error', describe(report.se_mol) + ' mol'],
      report.surface ? ['Area mean', reading(report.mean_mol_m2!, 'mol/m²')] : ['Grid mean', reading(report.mean_mol_m3!, 'mol/m³')],
      ['Spectral evaluation', report.evaluation],
    ]} />
    <NumericalTable table={resultTable(report)} choose={select} />
    <p>{report.assumption}</p><p>{report.uncertainty}</p>
    {report.surface && <ChemicalSurface data={report.surface} source={report.source} view={film} remember={selectFilm}
      yieldHash={report.yield_hash} shareHash={report.share_hash} />}
    {report.volume && <PhotochemicalVolume data={report.volume} run={report.source.run} artifact={report.source.artifact}
      wavelengths_nm={report.wavelengths_nm} section={section} select={selectSection} />}
  </>
  if (report.kind === 'series') return <HistoryReport report={report} responseView={responseView} exports={exports} showFrame={showFrame} />
  if (report.kind === 'wall') return <>
    <div className="analysis-report-header"><h3>{wallQuantity[report.quantity]}</h3>{exports}</div>
    <WallAnalysisPlot key={[report.face_hash, report.boundary, report.quantity, JSON.stringify(report.band)].join('/')} report={report} />
  </>
  const table = resultTable(report)
  const first = report.kind === 'profile' ? report.primary : undefined
  const reference = report.kind === 'profile' ? report.reference : undefined
  const comparison = report.kind === 'profile' ? report.comparison : undefined
  const method = report.kind === 'profile' ? report.comparison_method || report.primary.method : report.cells.method
  const sourceUnit = comparison && view === 'relative' ? '%' : first?.source.quantity.unit || ''
  const curves = !first ? [] : view !== 'values' && comparison ? [{
    label: view === 'difference' ? 'Difference' : 'Relative change',
    samples: comparison.map((row) => ({ ...row, value: view === 'difference' ? row.difference : row.relative_percent })),
  }] : report.kind === 'profile' && report.reference ? [
    { label: 'A · ' + (first.case ? caseTitle(first.case) : `Revision ${first.source.revision}`), samples: first.samples },
    { label: 'B · ' + (report.reference.case ? caseTitle(report.reference.case) : `Revision ${report.reference.source.revision}`), samples: report.reference.samples },
  ] : [{ label: 'Value', samples: first.samples }]
  const ordinate = first && (view !== 'values' && comparison ? curves[0].label + ' · ' : '') + profileQuantity(first)
  const lines = lineSummary(report)
  const difference = report.kind === 'profile' ? report.difference_statistics : undefined
  const graphable = !!first && first.samples.length > 1
  const values = curves.flatMap((curve) => curve.samples.flatMap((sample) => sample.value ?? []))
  const canLog = !!values.length && values.every((value) => value > 0)
  const current = Math.min(active, table.rows.length - 1)
  const arc = first?.arc
  const polarAllowed = !comparison && !!first?.samples.length &&
    first.samples.every(sample => sample.value !== null && sample.value >= 0)
  const chart = !arc ? 'distance' : arc.plot === 'polar' && !polarAllowed ? 'angle' : arc.plot
  const [graphUnit, factor] = chartScale(sourceUnit, chart === 'polar' ? 0 :
    values.reduce((peak, value) => Math.max(peak, Math.abs(value)), 0), first?.source.evaluation?.field)
  const series = factor === 1 ? curves : curves.map(curve => ({
    ...curve, samples: curve.samples.map(row => ({
      ...row, value: row.value === null ? null : row.value * factor,
    })),
  }))
  const selectedAngle = first?.samples[current]?.angle_deg
  const [lengthUnit, lengthScale] = chartScale('m', first?.samples.at(-1)?.distance_m ?? 0)
  const distance = (value: number) => reading(value * lengthScale, lengthUnit)
  const [differenceUnit, differenceScale] = chartScale(first?.source.quantity.unit ?? '', difference?.max_absolute ?? 0, first?.source.evaluation?.field)
  const fieldButton = first?.drop || first?.arc?.tangential ? 'Show source field' : 'Show field'
  const controls = first && <>
    <ShowField source={first.source} label={reference ? fieldButton + ' A' : fieldButton} show={showFrame} />
    {reference && <ShowField source={reference.source} label={fieldButton + ' B'} show={showFrame} />}
    <LocateSample profile={first} reference={reference} index={current} />
  </>
  return (
    <>
      <div className="analysis-report-header">
        <h3>{first ? profileLabel(first) : 'Result'}</h3>
        {exports}
      </div>
      {report.kind === 'profile' && report.reference && <b>Reference · {profileLabel(report.reference)}</b>}
      {first && !graphable && !comparison && factor !== 1 && first.samples[0]?.value != null && (
        <output className="analysis-single">{reading(first.samples[0].value * factor, graphUnit)}</output>
      )}
      {first && !graphable && <div className="analysis-chart-tools">{controls}</div>}
      {graphable && first && (
        <>
          <div className="analysis-chart-tools">
            {controls}
            {arc && <label>Plot
              <select value={chart} disabled={responseView.disabled}
                onChange={e => changePlot(e.target.value as 'polar' | 'angle' | 'distance')}>
                <option value="polar" disabled={!polarAllowed}>Polar field profile</option>
                <option value="angle">Value vs angle</option>
                <option value="distance">Value vs arc length</option>
              </select>
            </label>}
            {arc?.plot === 'polar' && !polarAllowed && <small>Polar radius requires one nonnegative field with valid samples.</small>}
            {comparison && <label>Chart
              <select aria-label="Chart" value={view} disabled={responseView.disabled} onChange={(event) => responseView.compare(event.target.value as ChartView)}>
                <option value="values">A and B</option>
                <option value="difference">B − A</option>
                <option value="relative">Relative change</option>
              </select>
            </label>}
            {first.vertices && <label>Jump to vertex
              <select value={first.vertices.includes(current) ? current : ''} onChange={e => select(Number(e.target.value))}>
                <option value="" disabled>Between vertices</option>
                {first.vertices.map((sample, i, all) => <option key={sample} value={sample}>
                  {i === 0 ? 'Start' : i === all.length-1 ? 'End' : 'Via ' + i} · {distance(first.samples[sample].distance_m)}
                </option>)}
              </select>
            </label>}
            {chart !== 'polar' && <label><input type="checkbox" checked={log && canLog} disabled={!canLog}
              onChange={(event) => responseView.setScale('values', event.target.checked)} /> Logarithmic scale</label>}
          </div>
          {chart === 'polar' ? <PolarProfile profile={first} active={current} select={select} /> :
            chart === 'angle' ? <XYChart ordinate={ordinate} label="Angular field profile" argument="Angle" argumentUnit="°"
              series={series.map(curve => ({label:curve.label, samples:curve.samples.map((row,i) =>
                ({coordinate:first.samples[i].angle_deg!,value:row.value}))}))}
              active={current} select={select} unit={graphUnit} logarithmic={log && canLog} markSamples /> :
            <ProfileChart ordinate={ordinate} series={series} vertices={first.vertices} active={current} select={select} unit={graphUnit} logarithmic={log && canLog} />}
          <div className="analysis-location">
            <label className="analysis-cursor">Sample
              <input type="range" min={0} max={first.samples.length - 1} value={current}
                aria-valuetext={selectedAngle === undefined ? distance(first.samples[current].distance_m) : describe(selectedAngle) + "°"}
                onChange={(event) => select(event.target.valueAsNumber)} />
            </label>
            <output aria-live="polite">
              {selectedAngle !== undefined && describe(selectedAngle) + "° · "}{first.curve && 's = ' + describe(first.samples[current].parameter!) + ' · '}{distance(first.samples[current].distance_m)} · {series.map((curve) => {
                const value = curve.samples[current].value
                return `${curve.label} ${value === null ? 'no value' : reading(value, graphUnit)}`
              }).join(' · ')}
            </output>
          </div>
        </>
      )}
      {report.kind === 'cells' && <PropertyFacts rows={[
        ...(report.cells.window ? [['Window', reading(report.cells.window.start_s, 's') + ' to ' + reading(report.cells.window.end_s, 's')],
          ['Coverage', report.cells.window.inputs.length + ' archived native cell fields']] as [string, string][] : [
          ['Saved time', report.cells.source.quantity.study === 'time' ? reading(report.cells.source.quantity.time_s, 's') : ''],
          ['Native output directory', report.cells.time_directory],
        ] as [string, string][]),
      ]} />}
      {cells}
      <p>{method}</p>
      {report.kind === 'profile' && comparison && <p>Shared coverage {report.coverage}/{comparison.length} samples</p>}
      {difference?.max_absolute_index !== undefined && difference.max_absolute !== undefined && first && (
        <button type="button" onClick={() => {
          responseView.compare('difference')
          select(difference.max_absolute_index!)
        }}>Largest |B − A| · {reading(difference.max_absolute * differenceScale, differenceUnit)} at {distance(difference.max_absolute_m!)}</button>
      )}
      {lines && (
        <section aria-label="Line statistics">
          <h3>Line statistics</h3>
          <div className="analysis-table" tabIndex={0}>
            <table>
              <thead><tr><th scope="col">Quantity</th>{lines.rows.map(r => <th key={r.name} scope="col">{r.name}</th>)}</tr></thead>
              <tbody>{lines.labels.map((label, i) => <tr key={label}>
                <th scope="row">{displayUnit(label)}</th>
                {lines.rows.map(row => <td key={row.name}>{row.values[i] == null ? '—' : describe(row.values[i])}</td>)}
              </tr>)}</tbody>
            </table>
          </div>
          <p>{lines.note}</p>
        </section>
      )}
      <NumericalTable table={table} active={graphable ? current : undefined} choose={select} />
    </>
  )
}

function OverlayResult({ report, exports, showFrame, view, update }: {
  report: ProfileOverlayReport; exports: ReactNode; showFrame: ShowFrame
  view?: OverlayView; update?: (view: OverlayView) => void
}) {
  const [cursor, setCursor] = useState<OverlayView>()
  const current = update ? view : cursor
  const curve = report.curves.find(entry => entry.source.quantity.frame === current?.frame) ?? report.curves[0]
  const active = current && Number.isInteger(current.sample) && current.sample >= 0 && current.sample < curve.samples.length
    ? current.sample : Math.max(0, curve.samples.findIndex(sample => sample.value !== null))
  const position = curve.samples[active]
  const frame = curve.source.quantity.frame
  const choose = update ?? setCursor
  const unit = current?.unit === 'mm' || current?.unit === 'µm' ? current.unit : 'm'
  const valueUnit = displayUnit(report.source.quantity.unit)
  const quantity = profileQuantity(curve)
  return <>
    <div className="analysis-report-header"><h3>{quantity} · Profile at saved times</h3>{exports}</div>
    <XYChart series={report.curves.map(({ source, samples }) => ({ label: reading(source.quantity.time_s, 's'),
      samples: samples.map(sample => ({ coordinate: lengthValue(sample.distance_m, unit), value: sample.value })),
    }))} ordinate={quantity} unit={valueUnit} argument="Arc length" argumentUnit={unit} logarithmic={false}
      active={active} select={sample => choose({ frame, sample, unit })} label={quantity + ' at saved times'} />
    {exports && <div className="engineering-actions">
      <EngineeringField label="Distance unit">
        <select value={unit} onChange={event => choose({ frame, sample: active, unit: event.target.value as LengthUnit })}>
          <option>m</option><option>mm</option><option>µm</option>
        </select>
      </EngineeringField>
      <EngineeringField label="Inspect time">
        <select value={frame} onChange={event => choose({ frame: Number(event.target.value), sample: active, unit })}>
          {report.curves.map(({ source }) => <option key={source.quantity.frame} value={source.quantity.frame}>
            {reading(source.quantity.time_s, 's')}
          </option>)}
        </select>
      </EngineeringField>
      <ShowField source={curve.source} show={showFrame} />
      <LocateSample profile={curve} index={active} />
    </div>}
    <p>{report.method}</p>
    <PropertyFacts rows={[
      ['Coordinates', curve.coordinates],
      ['Arc length', reading(lengthValue(position.distance_m, unit), unit)],
      ['Coverage', `${curve.samples.filter(sample => sample.value !== null).length} of ${curve.samples.length} samples`],
    ]} />
    <details><summary>Numerical samples · {reading(curve.source.quantity.time_s, 's')}</summary>
      <NumericalTable table={{
        headings: [`Arc length (${unit})`, 'X (m)', 'Y (m)', 'Z (m)', `Value (${valueUnit})`],
        rows: curve.samples.map(sample => [lengthValue(sample.distance_m, unit), ...sample.xyz_m, sample.value]),
      }} active={active} choose={sample => choose({ frame, sample, unit })} />
    </details>
  </>
}

function HistoryReport({ report: response, exports, showFrame, responseView }: {
  responseView: ResponseView
  report: SeriesReport; exports: ReactNode; showFrame: (source: FieldSource) => void
}) {
  const [formula, chooseFormula] = useState(0)
  const formulas = response.expression_group
  const formulaIndex = Math.min(formula, (formulas?.length ?? 1)-1)
  const chosenFormula = formulas?.[formulaIndex]
  const integration = response.integration
  const primary = chosenFormula && integration && integration.reduction !== 'outward' ? {
    ...response,
    integration: { ...integration, unit: chosenFormula.unit },
    samples: response.samples.map(sample => {
      const reading = sample.expression_results?.[formulaIndex]
      return { ...sample, value: reading?.[integration.reduction === 'mean' ? 'mean' : 'integral'] ?? null }
    }),
  } : response
  const location = responseView.probe
  const probes = [primary, ...(primary.probes ?? [])]
  const chosen = probes[location] ?? primary
  const report = { ...primary, ...chosen, time_statistics: chosen.time_statistics }
  const delta = responseView.difference ? primary.probes?.[location-1]?.difference : undefined
  const inspected = delta ? delta.samples.map((s, i) => ({ ...s, source: chosen.samples[i].source })) : chosen.samples
  const plotted = delta ? [{ samples: inspected }] : probes
  const all = plotted.flatMap(p => p.samples)
  const [active, select] = useState(() => {
    const anchor = report.samples.findIndex(sample => sample.frame === report.source.quantity.frame && sample.source)
    return anchor >= 0 ? anchor : Math.max(0, report.samples.findIndex(sample => sample.value !== null))
  })
  const log = responseView.scale?.values === true
  const logFrequency = responseView.scale?.frequency === true
  const argument = report.axis === 'time' ? 'Time' : 'Frequency'
  const phase = report.phasor === 'phase'
  const polar = !!report.phasor && responseView.polar
  const scope = report.integration
  const native = report.native_flow
  const section = report.section_port
  const thermal = report.thermal_reaction
  const support = report.support_reaction
  const power = report.acoustic_power
  const diffusion = report.pde_diffusion
  const wall = report.native_wall
  const statName = scope?.reduction === 'outward' ? 'Outward acoustic power'
    : scope?.reduction === 'mean' ? 'Spatial mean' : 'Spatial integral'
  const [argumentUnit, argumentFactor] = chartScale(report.axis_unit, report.samples.at(-1)?.coordinate ?? 0)
  const argumentText = (coordinate: number) => describe(coordinate * argumentFactor) + ' ' + argumentUnit
  const [unit, factor] = chartScale(phase ? '°' : section?.unit ?? diffusion?.unit ?? power?.unit ?? wall?.unit ?? thermal?.unit ?? support?.unit ?? native?.unit ?? scope?.unit ?? report.source.quantity.unit,
    polar ? 0 : Math.max(0, ...all.map(sample => Math.abs(sample.value ?? 0))),
    thermal ? 'thermal_reaction' : section ? 'section_port' : native ? 'native_flow' : (power || scope?.reduction === 'outward') ? 'acoustic_power' : undefined)
  const curves = plotted.map((probe, i) => ({
    label: delta ? 'Probe ' + 'ABCD'[location] + ' − A' : 'Probe ' + 'ABCD'[i],
    samples: probe.samples.map(sample => ({
      ...sample, coordinate: sample.coordinate * argumentFactor, value: sample.value === null ? null : sample.value * factor,
    })),
  }))
  const samples = curves[delta ? 0 : location].samples
  const outward = report.source.evaluation?.field === 'reactive_intensity' ? 'Reactive' : 'Active'
  const responseName = section?.label ?? diffusion?.label ?? power?.label ?? wall?.label ?? thermal?.label ?? support?.label ?? native?.label ?? (scope ? statName + ' · ' +
    (formulas ? 'Expression ' + (formulaIndex+1) : scope.reduction === 'outward' ? outward : report.expression ? 'Nodal expression' : fieldTitle(report.source)) : delta ? curves[0].label + ' · ' + fieldTitle(report.source) : report.phasor ? [report.phasor_axis?.toUpperCase(), {
    phase: 'Phase', rms: 'RMS', amplitude: 'Peak amplitude', real: 'Real part', imaginary: 'Imaginary part',
  }[report.phasor]].filter(Boolean).join(' ') : fieldTitle(report.source))
  const index = Math.min(active, report.samples.length - 1)
  const current = samples[index]
  const values = inspected.filter((sample) => sample.value !== null)
  const canLog = !phase && all.some(s => s.value !== null) && all.every(s => s.value === null || s.value > 0)
  const canLogFrequency = report.axis === 'frequency' && report.samples.every((sample) => sample.coordinate > 0)
  const statistics = delta ? delta.time_statistics : report.time_statistics
  const integralUnit = support ? (support.unit === 'N/m' ? 'N·s/m' : 'N·s') :
    thermal ? unit.replace('W', 'J') : section || diffusion || native?.domains || unit === 'W' || unit === 'W/m'
      ? sectionIntegralUnit(unit) : unit === '1' ? 's' : unit + '·s'
  const amplitudeUnit = displayUnit(report.source.quantity.unit)
  const table = polar ? {
    headings: ['Frequency (Hz)', 'Frame', 'Peak (' + amplitudeUnit + ')', 'Phase (°)', 'Real (' + amplitudeUnit + ')',
      'Imaginary (' + amplitudeUnit + ')', 'Issue'],
    rows: report.samples.map(({ coordinate, frame, complex, issue }) => [coordinate, frame, complex?.amplitude,
      complex?.phase, complex?.real, complex?.imaginary, complex?.amplitude === 0 ? 'Undefined phase at zero amplitude' : issue]),
  } : {
    headings: [`${argument} (${argumentUnit})`, report.heat_monitor ? 'Solver step' : 'Frame', `${responseName} (${unit})`, 'Issue'],
    rows: samples.map(({ coordinate, frame, step, value, issue }) => [coordinate, report.heat_monitor ? step : frame, value, issue]),
  }
  return (
    <>
      <div className="analysis-report-header">
        <h3>Response</h3>
        {exports}
      </div>
      {report.expression && !formulas && <p><code>{report.expression.text}</code></p>}
      {report.named_selection && <p>Archived named set · {report.named_selection.label}</p>}
      {native && <p>{native.domains ? `Domain A ${native.domains[0]} · Domain B ${native.domains[1]}` :
        native.labels.map((label, i) => [label, 'Boundary ' + native.boundaries[i]].filter(Boolean).join(' · ')).join(', ')}</p>}
      {section && <p>{[section.boundary_label, 'Boundary ' + section.boundary].filter(Boolean).join(' · ')}</p>}
      {wall && <p>{[wall.boundary_label, 'Boundary ' + wall.boundary].filter(Boolean).join(' · ')}</p>}
      <div className="analysis-chart-tools">
        {formulas && <EngineeringField label="Expression">
          <select value={formulaIndex} onChange={event => chooseFormula(Number(event.target.value))}>
            {formulas.map(({ text, unit }, index) => <option key={text} value={index}>{text} · {unit}</option>)}
          </select>
        </EngineeringField>}
        {primary.probes && <label>Inspect
          <select value={location} disabled={responseView.disabled}
            onChange={e => responseView.inspect(Number(e.target.value), !!delta)}>
            {probes.map((p, i) => <option key={i} value={i}>
              Probe {'ABCD'[i]} · {p.xyz_m?.map(describe).join(', ')} m
            </option>)}
          </select>
        </label>}
        {primary.probes && report.axis === 'time' && <label>
          <input type="checkbox" disabled={responseView.disabled} checked={!!delta}
            onChange={e => responseView.inspect(location || 1, e.target.checked)} />
          Difference from A
        </label>}
        {report.phasor && <label>Plot
          <select value={polar ? 'polar' : 'frequency'} disabled={responseView.disabled}
            onChange={event => responseView.toggle(event.target.value === 'polar')}>
            <option value="frequency">Response vs frequency</option>
            <option value="polar">Polar amplitude and phase</option>
          </select>
        </label>}
        {!polar && <label><input type="checkbox" checked={log && canLog} disabled={!canLog || responseView.disabled}
          onChange={(event) => responseView.setScale('values', event.target.checked)} /> Logarithmic values</label>}
        {!polar && canLogFrequency && <label><input type="checkbox" checked={logFrequency} disabled={responseView.disabled}
          onChange={(event) => responseView.setScale('frequency', event.target.checked)} /> Logarithmic frequency</label>}
      </div>
      {polar ? <PolarResponse report={report} active={index} select={select} /> :
      <XYChart separateMarkers={phase} ordinate={responseName}
        series={primary.probes ? curves : [{ label: responseName, samples }]} active={index} select={select} unit={unit}
        logarithmic={log && canLog} logArgument={logFrequency && canLogFrequency}
        argument={argument} argumentUnit={argumentUnit}
        label={diffusion ? 'Archived diffusive flux history' : power ? 'Archived acoustic power spectrum' : wall ? 'Archived wall history' : support ? 'Archived support force' : thermal || native || section ? 'Archived boundary response'
          : scope ? 'Archived spatial response' : 'Archived point response'} markSamples />}
      <div className="analysis-location history-location">
        <label className="analysis-cursor">{report.heat_monitor ? 'Solver step' : 'Frame'}
          <input type="range" min={0} max={report.samples.length - 1} value={index}
            aria-valuetext={argumentText(report.samples[index].coordinate)}
            onChange={(event) => select(event.target.valueAsNumber)} />
        </label>
        <output aria-live="polite">
          {primary.probes && 'ABCD'[location] + (delta ? ' − A · ' : ' · ')}{argumentText(report.samples[index].coordinate)} · {polar && current.complex
            ? `Re ${describe(current.complex.real)} · Im ${describe(current.complex.imaginary)} ${amplitudeUnit}`
            : current.value === null ? current.issue : reading(current.value, unit)}
        </output>
        <button type="button" disabled={!current.source} onClick={() => { if (current.source) showFrame(current.source) }}>
          {report.heat_monitor && !current.source ? 'No field at this step' : report.phasor || delta ? 'Show source frame' : 'Show selected frame'}
        </button>
        {!scope && <LocateHistoryPoint report={report} />}
      </div>
      <PropertyFacts rows={[
        ['Position (m)', report.xyz_m?.map(describe).join(', ') ?? ''],
        ['Reference A (m)', delta ? primary.xyz_m?.map(describe).join(', ') ?? '' : ''],
        ['Selection', scope ? (scope.level === 'domain' ? 'Domains ' : 'Boundaries ') + scope.entities.join(', ') : ''],
        ['Prescribed-temperature faces', thermal?.boundaries.join(', ') ?? ''],
        ['Support boundaries', support?.boundaries.join(', ') ?? ''],
        ['Force basis', support?.revolved ? 'Full revolution' : support?.unit === 'N/m' ? 'Per metre of section depth' : ''],
        ['Wall measure', wall ? reading(wall.measure, wall.measure_unit) : ''],
        ['Face range', wall?.band ? `${wall.band.axis.toUpperCase()} · ${describe(wall.band.lower_m)} to ${describe(wall.band.upper_m)} m` : ''],
        ['Reference speed', wall?.reference_speed_m_s ? reading(wall.reference_speed_m_s, 'm/s') : ''],
        ['Diffusion coefficient', diffusion ? reading(diffusion.diffusivity_m2_s, 'm²/s') : ''],
        ['Integration', diffusion?.revolved ? 'Full revolution' : ''],
        ['Measure', scope ? reading(scope.measure, scope.measure_unit) + (scope.revolved ? ' · Full revolution' : '') : ''],
        ['Coverage', `${values.length} of ${report.samples.length} ${report.heat_monitor ? 'solver steps' : 'saved frames'}`],
        ['Method', report.method],
        ['Time interval', statistics ? argumentText(statistics.start_s) + ' to ' + argumentText(statistics.end_s) : ''],
        ['Time RMS', statistics ? reading(statistics.rms * factor, unit) : ''],
        ['Time standard deviation', statistics ? reading(statistics.standard_deviation * factor, unit) : ''],
        ['Time mean', statistics ? reading(statistics.mean * factor, unit) : ''],
        ['Time integral', statistics ? `${describe(statistics.integral * factor)} ${integralUnit}` : ''],
        ['Time reduction', statistics?.method ?? ''],
      ]} />
      {primary.probes && <h4>Probe {'ABCD'[location]}</h4>}
      <NumericalTable table={table} active={index} choose={select} />
    </>
  )
}

function NumericalTable({ table, active, choose }: {
  table: ReturnType<typeof resultTable>; active?: number; choose?: (index: number) => void
}) {
  const container = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const pane = container.current
    const row = pane?.querySelector('tr[aria-current="true"]')
    if (!pane || !row) return
    const bounds = pane.getBoundingClientRect()
    const target = row.getBoundingClientRect()
    const top = bounds.top + (pane.querySelector('thead')?.getBoundingClientRect().height ?? 0)
    if (target.top < top) pane.scrollTop += target.top - top
    else if (target.bottom > bounds.top + pane.clientHeight) pane.scrollTop += target.bottom - bounds.top - pane.clientHeight + 2
  }, [active])
  const show = (value: typeof table.rows[number][number]) =>
    typeof value === 'number' ? describe(value) : value ?? '—'
  return (
    <div ref={container} className="analysis-table" role="region" tabIndex={0} aria-label="Numerical result table">
      <table>
        <thead><tr>{table.headings.map((heading) => <th key={heading} scope="col">{displayUnit(heading)}</th>)}</tr></thead>
        <tbody>
          {table.rows.map((row, index) => (
            <tr key={index} aria-current={index === active ? 'true' : undefined}>
              <th scope="row">{active !== undefined && choose ? <button type="button" onClick={() => choose(index)}>{show(row[0])}</button> : show(row[0])}</th>
              {row.slice(1).map((value, column) => <td key={column}>{show(value)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
