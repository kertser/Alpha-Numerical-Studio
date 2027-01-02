import { useDisplay } from './Display'
import { profileLocation, type FieldBounds } from './profileLocation'
import type { IntegrationScope } from './IntegralForm'
import { displayUnit, fieldLabel, fieldSymbol, matchesField } from './fieldCatalogue'
import { EngineeringDialog, EngineeringField, PropertyFacts } from './EngineeringForm'
import { fieldIdentity, magneticVector, recordChoice, sameChoice, type FieldChoice, type FieldPreferencesControls } from './fieldCatalogue'
import { LessonPlots, prepareLesson } from './TutorialGuide'
import { tutorialAnalyses } from './tutorialAnalysis'
import { SpatialProbe } from './SpatialProbe'
import { ParticleMotion, readMotion, readStokesSphere } from './ParticleMotion'
import { ParticleResults, type Tracking } from './ParticleResults'
import { fieldTitle, type FieldSource, type ParticlePath, type NodeLocation } from './scene'
import { useEffect, useRef, useState } from 'react'
import type { Release, StokesSphere } from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'
import type { AnalysisDraft } from './AnalysisWorkbench'

export function ParticleSetup({
  start,
  dirty,
  release,
  apply,
  locked,
  focus,
  stokes,
  stokesSupported = false,
  replay = false,
}: {
  start?: number
  release?: Release
  dirty?: (v: boolean) => void
  apply: (release: Release | null, stokes?: StokesSphere) => unknown
  locked: boolean
  focus?: boolean
  stokes?: StokesSphere
  stokesSupported?: boolean
  replay?: boolean
}) {
  const [error, setError] = useState('')
  const saved = release && 'mode' in release ? release : undefined
  const point = release && 'x' in release ? release : undefined
  const space = saved && 'first' in saved ? saved : undefined
  const [mode, setMode] = useState<'point' | 'inlet' | 'line' | 'region'>(saved?.mode || 'point')
  const inlet = mode === 'inlet'
  const spatial = mode === 'line' || mode === 'region'
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [motion, setMotion] = useState(stokes?.drag_model ?? (stokes ? 'stokes' : release?.inertia ? 'linear' : 'passive'))
  const inertial = motion === 'linear'
  const nonlinear = motion === 'schiller-naumann'
  const sphere = motion === 'stokes' || nonlinear
  function changeValue(key: string, value: string) {
    setDraft((current) => ({ ...current, [key]: value }))
    setError('')
  }
  const distribution =
    draft[mode + '-distribution'] ??
    (inlet ? (saved?.mode === 'inlet' ? saved.distribution : 'flux') : space?.distribution || 'uniform')
  const count = inlet || spatial ? Number(draft.count ?? saved?.count ?? 8) : 1
  const pulses = inlet || spatial ? Number(draft.pulses ?? saved?.pulses ?? 1) : 1
  const particles = count * pulses
  const duration = Number(draft.duration ?? release?.duration)
  const step = Number(draft.step ?? release?.step)
  const estimated = particles * Math.ceil(duration / step)
  return (
    <details open={focus || undefined}>
      <summary>{replay ? 'Release particles on saved flow' :
        (release?.inertia ? 'Inertial' : 'Passive') + ' particle · ' + (release ? 'enabled' : 'off')}</summary>
      <p>
        {!replay && 'Recheck injection locations after geometry changes. '}
        {start === undefined
          ? replay ? 'One-way tracing uses the saved velocity field.' : 'One-way tracing uses the stationary velocity field.'
          : 'Release delay is measured from the first saved velocity frame (' +
            start +
            ' s). Tracing ends no later than the last saved frame.'}
      </p>
      <form
        onChange={() => dirty?.(true)}
        onSubmit={(e) => {
          e.preventDefault()
          const data = new FormData(e.currentTarget)
          const value = (name: string) => Number(data.get(name))
          if (!(value('duration') > 0)) return setError('Enter a positive tracking duration.')
          if (value('duration') / value('step') > 2000) return setError('Use at most 2000 nominal steps.')
          const total = value('count') * value('pulses')
          if (
            mode !== 'point' &&
            (total > 64 || value('duration') / value('step') > Math.floor(8192 / total))
          )
            return setError(
              'Use up to 64 particles and 8192 nominal steps in total. Reduce the release count or tracking duration.',
            )
          setError('')
          if (inertial && value('step') > value('tau') / 2)
            return setError('Reduce the maximum step to at most ' + value('tau') / 2 + ' s to resolve relaxation.')
          const tracking = {
            duration: value('duration'), step: value('step'), delay: value('delay'),
            ...(inertial ? { inertia: readMotion(data) } : {}),
          }
          const submit = (next: Release) => apply(next,
            sphere ? readStokesSphere(data, nonlinear ? 'schiller-naumann' : undefined) : undefined)
          const schedule = {
            ...tracking,
            count: value('count'),
            pulses: value('pulses'),
            period: value('period'),
            seed: value('seed'),
            integrate_pressure: data.has('pressure'),
          }
          if (inlet)
            return void submit({
              mode: 'inlet',
              distribution: data.get('distribution') === 'flux' ? 'flux' : 'uniform',
              ...schedule,
            })
          if (spatial) {
            const first: [number, number, number] = [value('x'), value('y'), value('z')]
            const last: [number, number, number] = [value('xEnd'), value('yEnd'), value('zEnd')]
            if (mode === 'line' && first.every((x, i) => x === last[i]))
              return setError('Enter distinct start and end points for the release line.')
            if (mode === 'region' && first.some((x, i) => x >= last[i]))
              return setError('Each upper coordinate of the release box must exceed its lower coordinate.')
            return void submit({
              mode,
              distribution: data.get('distribution') === 'random' ? 'random' : 'uniform',
              first,
              last,
              ...schedule,
            })
          }
          void submit({
            x: value('x'),
            y: value('y'),
            z: value('z'),
            ...tracking,
          })
        }}
      >
        <fieldset className="engineering-form" disabled={locked}>
          <EngineeringField label="Motion">
            <select value={motion} onChange={e => {
              setMotion(e.target.value)
              setError('')
            }}>
              <option value="passive">Passive tracer</option>
              <option value="linear">Inertial · linear drag</option>
              {replay && (stokes || stokesSupported) && <option value="stokes">Spherical Stokes drag and buoyancy</option>}
              {replay && (stokes || stokesSupported) && <option value="schiller-naumann">Spherical Schiller–Naumann drag and buoyancy</option>}
            </select>
          </EngineeringField>
          {inertial && <ParticleMotion original={release?.inertia} draft={draft} edit={changeValue} />}
          {sphere && <ParticleMotion sphere={{input: stokes, nonlinear}} draft={draft} edit={changeValue} />}
          <EngineeringField label="Release from">
            <select
              value={mode}
              onChange={(e) => {
                setError('')
                setMode(e.target.value as typeof mode)
              }}
            >
              <option value="point">Point in fluid</option>
              <option value="inlet">All assigned inlets</option>
              <option value="line">Line segment</option>
              <option value="region">Box region</option>
            </select>
          </EngineeringField>
          {!inlet &&
            (spatial ? ['first', 'last'] : ['first']).map((end) => {
              const last = end === 'last'
              const prefix = spatial
                ? mode === 'line'
                  ? last
                    ? 'End '
                    : 'Start '
                  : last
                    ? 'Upper '
                    : 'Lower '
                : ''
              return (
                <div key={end}>
                  {(['x', 'y', 'z'] as const).map((axis, i) => {
                    const name = axis + (last ? 'End' : '')
                    const fallback = last ? space?.last[i] : (space?.first[i] ?? point?.[axis])
                    const key = mode + '-' + name
                    return (
                      <EngineeringField key={name} label={prefix + axis + ' (m)'}>
                        <input
                          type="number"
                          required
                          name={name}
                          step="any"
                          value={draft[key] ?? fallback ?? ''}
                          onChange={(e) => changeValue(key, e.target.value)}
                        />
                      </EngineeringField>
                    )
                  })}
                </div>
              )
            })}
          {mode !== 'point' && (
            <>
              <EngineeringField label="Sampling">
                <select
                  name="distribution"
                  value={distribution}
                  onChange={(e) => changeValue(mode + '-distribution', e.target.value)}
                >
                  {inlet && <option value="flux">Inward flux</option>}
                  <option value="uniform">{inlet ? 'Uniform area' : 'Evenly distributed'}</option>
                  {!inlet && <option value="random">Uniform random</option>}
                </select>
              </EngineeringField>
              {(
                [
                  ['count', 'Particles per pulse', 8, 1, 64],
                  ['pulses', 'Pulses', 1, 1, 8],
                  ['period', 'Pulse interval (s)', 1, 1e-9, 1e6],
                  ['seed', 'Random seed', 0, 0, 2147483647],
                ] as const
              ).map(([k, label, v, min, max]) => (
                <EngineeringField key={k} label={label}>
                  <input
                    required
                    type="number"
                    name={k}
                    min={min}
                    max={max}
                    step={k === 'period' ? 'any' : 1}
                    value={draft[k] ?? saved?.[k] ?? v}
                    onChange={(e) => changeValue(k, e.target.value)}
                  />
                </EngineeringField>
              ))}
              <label>
                <input
                  type="checkbox"
                  name="pressure"
                  checked={
                    draft.pressure !== undefined ? draft.pressure === '1' : !!saved?.integrate_pressure
                  }
                  onChange={(e) => changeValue('pressure', e.target.checked ? '1' : '0')}
                />
                Integrate pressure over time
              </label>
            </>
          )}
          {(['delay', 'duration', 'step'] as const).map((k) => (
            <EngineeringField
              key={k}
              label={
                { delay: 'Release delay (s)', duration: 'Tracking duration (s)', step: 'Maximum step (s)' }[
                  k
                ]
              }
            >
              <input
                id={k === 'delay' && !replay ? 'input-particle-release' : undefined}
                required
                type="number"
                name={k}
                min={k === 'step' ? 1e-9 : 0}
                max={1e6}
                step="any"
                value={draft[k] ?? release?.[k] ?? (k === 'delay' ? 0 : '')}
                onChange={(e) => changeValue(k, e.target.value)}
                autoFocus={k === 'delay' && focus}
              />
            </EngineeringField>
          ))}
          {particles > 0 && Number.isInteger(particles) && (
            <output aria-live="polite">
              {particles} of 64 particles
              {!sphere && Number.isFinite(estimated) && estimated > 0 && ' · ' + estimated + ' of 8192 nominal steps'}
            </output>
          )}
        </fieldset>
        {error && <p role="alert">{error}</p>}
        <button disabled={locked}>{replay ? 'Trace particles' : 'Save release'}</button>
        {release && !replay && (
          <button
            type="button"
            disabled={locked}
            onClick={() => apply(null)}
          >
            Disable tracking
          </button>
        )}
      </form>
    </details>
  )
}

export function ParticleReleaseDialog({ release, start, stokes, stokesSupported, apply, close }: {
  release: NonNullable<Release>
  start?: number
  stokes?: StokesSphere
  stokesSupported?: boolean
  apply: (release: NonNullable<Release>, stokes?: StokesSphere) => void
  close: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const previous = document.activeElement
    dialog.current?.showModal()
    return () => { if (previous instanceof HTMLElement && previous.isConnected) previous.focus() }
  }, [])
  return <EngineeringDialog ref={dialog} className="engineeringDialog" aria-label="Edit particle release"
    onCancel={event => { event.preventDefault(); close() }}>
    <header><h2>Edit particle release</h2><button type="button" onClick={close}>Cancel</button></header>
    <div className="review-content">
      <ParticleSetup replay focus release={release} start={start} locked={false}
        stokes={stokes} stokesSupported={stokesSupported}
        apply={(next, sphere) => { if (next) apply(next, sphere) }} />
    </div>
  </EngineeringDialog>
}
type Range = { minimum: number; maximum: number; min_node: number; max_node: number }
export type Dataset = {
  source?: FieldSource
  boundary_impedance?: {
    tag: string
    label: string
    boundaries: number[]
    resistance_Pa_s_m: number
    reactance_Pa_s_m: number
    citation?: string | null
  }[]
  exterior?: { tag: string; label: string; scattered?: boolean; point_m: number[]; pressure_Pa: [number, number] }[]
  fields?: {
    dimension?: number
    coordinates?: string
    regions?: number[]
    layout?: string
    hash: string
    mesh: string
    frame: number
    axes?: { time_s?: number; mode?: number; frequency_Hz?: number; load_factor?: number }
    name: string
    unit: string
    association: string
    components: string[]
  }[]
  quantity_names?: Record<string, string[]>
  statistics?: Record<string, Record<string, Range>>
  trajectory?: Tracking
}
type Field = NonNullable<Dataset['fields']>[number]
type Address = { client: Client; run: string; artifact: string; revision: number }
type DiffusionPorts = {
  unit: string
  rows: { boundaries: number[]; outward: number }[]
  net: number
}
type Extremum = Omit<NodeLocation, 'end'>
type Measure = { source: FieldSource; derived: boolean; minimum: Extremum; maximum: Extremum }
type Plot = { shortcuts?: FieldPreferencesControls; plot: (source: FieldSource, location?: NodeLocation) => void;
  plotted?: Pick<NonNullable<FieldSource['evaluation']>, 'field' | 'name' | 'checksum'> }
export function readMeasures({ client, run, artifact, revision }: Address, field: Field, signal: AbortSignal) {
  return client.query<{
    quantities: string[]
    statistics: Record<string, Measure>
    bounds_m?: FieldBounds
    integration?: IntegrationScope
    ports?: DiffusionPorts
  }>(
    {
      op: 'nodal-statistics',
      run,
      artifact,
      revision,
      field: field.name,
      frame: field.axes ? field.frame : undefined,
      checksum: field.hash,
      mesh: field.mesh,
    },
    signal,
  )
}

function Locations({
  field, choices,
  client,
  run,
  artifact,
  revision,
  plot,
  plotted, shortcuts,
  onAnalyze,
  historyAxis,
  dataset,
  timeFrames,
}: Address &
  Plot & {
    field: Field
    choices?: string[]
    onAnalyze?: (draft: AnalysisDraft) => void
    historyAxis?: 'time' | 'frequency'
    dataset?: FieldSource
    timeFrames?: number
  }) {
  const [statistics, report] = useState<Record<string, Measure>>()
  const [bounds, setBounds] = useState<FieldBounds>()
  const display = useDisplay()
  const [ports, showPorts] = useState<DiffusionPorts>()
  const [scope, allowIntegration] = useState<IntegrationScope>()
  const [selected, select] = useState(choices?.[0] ?? '')
  const [busy, wait] = useState(false)
  const [failure, fail] = useState('')
  const request = useRef<AbortController>(null)
  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => {
    if (plotted?.field === field.name && plotted.checksum === field.hash && (statistics?.[plotted.name] || choices?.includes(plotted.name)))
      select(plotted.name)
  }, [plotted?.field, plotted?.checksum, plotted?.name, field.hash, field.name, !!choices])
  async function evaluate(action?: 'line' | 'arc' | 'plot' | 'difference' | 'streamlines' | 'distribution' | 'temporal' | 'integral' | 'grid') {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    wait(true)
    fail('')
    try {
      const result = await readMeasures({ client, run, artifact, revision }, field, controller.signal)
      if (controller.signal.aborted) return
      report(Object.fromEntries(result.quantities.map((name) => [name, result.statistics[name]])))
      const name = result.quantities.includes(selected) ? selected :
        plotted?.field === field.name && plotted.checksum === field.hash && result.quantities.includes(plotted.name)
          ? plotted.name : result.quantities[0]
      select(name)
      showPorts(result.ports)
      allowIntegration(result.integration)
      setBounds(result.bounds_m)
      if (action === 'plot') plot(result.statistics[name].source)
      else if (action === 'difference') openDifference(name, result.statistics[name])
      else if (action === 'distribution') openDistribution(name, result.statistics[name])
      else if (action === 'temporal') openTemporal(name, result.statistics[name])
      else if (action === 'integral') openIntegral(name, result.statistics[name], result.integration)
      else if (action === 'grid') {
        if (result.bounds_m) openGrid(result.bounds_m, name, result.statistics[name])
      }
      else if (action === 'streamlines') {
        if (result.bounds_m) openStreamlines(result.bounds_m)
      }
      else if (action && result.bounds_m) {
        openProfile(action, result.bounds_m, name, result.statistics[name])
      }
    } catch (e) {
      if (!controller.signal.aborted) fail(explain(e))
    } finally {
      if (!controller.signal.aborted) wait(false)
    }
  }
  function openIntegral(name: string, measurement: Measure, selection?: IntegrationScope) {
    if (!selection) return fail('Spatial integration is unavailable for this field.')
    onAnalyze?.({
      title: fieldLabel(field.name) + ' · Integral and mean',
      scope: selection,
      spec: {
        kind: 'integral', level: 'domain', entities: [], revolved: selection.axisymmetric,
        source: { run, artifact, revision, mesh: field.mesh, checksum: field.hash, field: field.name,
          frame: field.axes ? field.frame : undefined, name, derived: measurement.derived },
      },
    })
  }
  function openGrid(extent: FieldBounds, name: string, measurement: Measure) {
    const dimension = field.dimension
    if (dimension !== 2 && dimension !== 3) return
    const clean = (value: number, axis: number) => {
      const rounded = Number(value.toPrecision(14))
      const span = extent[1][axis] - extent[0][axis]
      return Math.abs(rounded - value) <= span * 1e-12 ? rounded : value
    }
    const minimum_m: FieldBounds[0] = [clean(extent[0][0], 0), clean(extent[0][1], 1), clean(extent[0][2], 2)]
    const maximum_m: FieldBounds[1] = [clean(extent[1][0], 0), clean(extent[1][1], 1), clean(extent[1][2], 2)]
    const samples = (i: number) => (dimension === 2 && i === 2) || minimum_m[i] === maximum_m[i] ? 1 :
      dimension === 2 ? 25 : 13
    const counts: [number, number, number] = [samples(0), samples(1), samples(2)]
    if (counts.filter(n => n > 1).length < 2) return fail('Choose a field with a nonzero extent along two axes.')
    onAnalyze?.({
      title: fieldTitle(measurement.source) + ' · Cartesian grid',
      spec: { kind: 'cartesian-grid', dimension, minimum_m, maximum_m, counts,
        source: { run, artifact, revision, mesh: field.mesh, checksum: field.hash, field: field.name,
          frame: field.axes ? field.frame : undefined, name, derived: measurement.derived } },
    })
  }
  function openProfile(shape: 'line' | 'arc', extent: FieldBounds, name: string, measurement: Measure) {
    const location = profileLocation(extent, shape)
    if (!location) return fail('Choose a field with a nonzero spatial extent.')
    onAnalyze?.({
      title:
        fieldLabel(field.name) +
        (field.name === name ? '' : ' · ' + name) +
        (shape === 'arc' ? ' · circular profile' : ' · line profile'),
      spec: {
        kind: 'profile',
        ...location,
        source: {
          run,
          artifact,
          revision,
          mesh: field.mesh,
          checksum: field.hash,
          field: field.name,
          frame: field.axes ? field.frame : undefined,
          name,
          derived: measurement.derived,
        },
      },
    })
  }
  function openDifference(name: string, measurement: Measure) {
    if (measurement.source.quantity.selection !== 'all domains') return fail('Choose a field defined on all mesh domains.')
    onAnalyze?.({ title: fieldTitle(measurement.source) + ' · Field difference',
      spec: { kind: 'field-difference', source: { run, artifact, revision, mesh: field.mesh,
        checksum: field.hash, field: field.name, frame: field.axes ? field.frame : undefined,
        name, derived: measurement.derived } } })
  }
  function openDistribution(name: string, measurement: Measure) {
    onAnalyze?.({ title: fieldLabel(field.name) + ' · Distribution', spec: {
      kind: 'distribution', bins: 16, unit: field.unit,
      source: { run, artifact, revision, mesh: field.mesh, checksum: field.hash, field: field.name,
        frame: field.axes ? field.frame : undefined, name, derived: measurement.derived },
    } })
  }
  function openTemporal(name: string, measurement: Measure) {
    if (!timeFrames || measurement.source.quantity.selection !== 'all domains')
      return fail('Choose a field defined on all mesh domains.')
    onAnalyze?.({ title: fieldTitle(measurement.source) + ' · Time statistics', spec: {
      kind: 'temporal-field', window: { first: 0, last: timeFrames - 1, statistic: 'mean' },
      source: { run, artifact, revision, mesh: field.mesh, checksum: field.hash, field: field.name,
        frame: field.frame, name, derived: measurement.derived },
    } })
  }
  function openStreamlines(extent: FieldBounds) {
    const line = profileLocation(extent, 'line')
    if (!line?.end_m) return fail('Choose a velocity field with a nonzero spatial extent.')
    const start = line.start_m.map((value, i) => (value + line.end_m![i]) / 2) as typeof line.start_m
    onAnalyze?.({ title: 'Spatial streamlines', spec: {
      kind: 'streamlines', start_m: start, maximum_length_m: Math.hypot(...line.end_m.map((value, i) => value - line.start_m[i])),
      source: { run, artifact, revision, mesh: field.mesh, checksum: field.hash, field: field.name,
        frame: field.axes ? field.frame : undefined, name: 'Magnitude', derived: true },
    } })
  }
  const canStream = onAnalyze && field.name === 'velocity' && field.dimension === 3 && field.coordinates === 'Cartesian' &&
    field.association === 'point' && field.regions?.length === 1 && !field.layout?.startsWith('Elmer fluid domain') &&
    dataset?.quantity.configuration === 'undeformed' &&
    (dataset.quantity.study === 'stationary' || dataset.quantity.study === 'time')
  const names = statistics ? Object.keys(statistics) : choices
  const metric = statistics?.[selected]
  const canCompare = dataset?.quantity.configuration === 'undeformed' &&
    ['stationary', 'time'].includes(dataset.quantity.study) && field.coordinates === 'Cartesian' &&
    field.association === 'point' && !field.layout?.startsWith('Elmer fluid domain') &&
    ['temperature', 'displacement', 'stress', 'small_strain', 'deflection', 'velocity', 'concentration',
      'concentration_c2'].includes(field.name)
  const item = { field: fieldIdentity(field), name: selected }
  const pinned = shortcuts?.fieldPreferences.pinned.some(x => sameChoice(x, item))
  const ends = ['minimum', 'maximum'] as const
  function exportTable() {
    if (!statistics) return
    const hasAxes = Object.values(statistics).some(metric => metric.minimum.principal_axis !== undefined)
    const rows = Object.entries(statistics).flatMap(([quantity, m]) =>
      ends.map((end) =>
        [
          run,
          revision,
          artifact,
          field.mesh,
          field.hash,
          field.name,
          quantity,
          m.derived,
          field.unit,
          end,
          m[end].value,
          m[end].node,
          ...m[end].xyz_m,
          field.frame,
          field.axes?.time_s ?? '',
          field.axes?.mode ?? '',
          field.axes?.frequency_Hz ?? '',
          field.axes?.load_factor ?? '',
          ...(hasAxes ? [m[end].principal_axis === null ? 'unresolved' : m[end].principal_axis ? 'unique' : '',
            ...(m[end].principal_axis ?? ['', '', ''])] : []),
        ].join(','),
      ),
    )
    download(
      new Blob(
        [
          [
            'run,revision,artifact,mesh,field_checksum,field,quantity,derived,unit,extremum,value,node,x_m,y_m,z_m,frame,time_s,mode,frequency_Hz,load_factor' +
              (hasAxes ? ',principal_axis_status,principal_axis_x,principal_axis_y,principal_axis_z' : ''),
            ...rows,
          ].join('\n'),
        ],
        { type: 'text/csv' },
      ),
      run + '-' + field.name + '-extrema.csv',
    )
  }
  return (
    <section aria-label={field.name + ' extrema'}>
      {ports && (
        <section className="port-rates" aria-label="Diffusion ports">
          <h4>Outward transfer · {ports.unit}</h4>
          <PropertyFacts
            rows={[
              ...ports.rows.map(({ boundaries, outward }): [string, string] => [
                'Boundary ' + boundaries.join(', '),
                display.number(outward),
              ]),
              ['Net outward', display.number(ports.net)],
            ]}
          />
          <small>
            Fixed concentration · negative enters the domain. Summed Elmer nodal reactions
            {field.dimension === 2 ? ' per metre of depth' : ''}.
          </small>
          <button
            type="button"
            onClick={() => {
              const csv = [
                'run,revision,artifact,mesh,field_checksum,boundaries,outward,unit',
                ...ports.rows.map((row) =>
                  [
                    run,
                    revision,
                    artifact,
                    field.mesh,
                    field.hash,
                    row.boundaries.join(' '),
                    row.outward,
                    ports.unit,
                  ].join(','),
                ),
              ].join('\n')
              download(new Blob([csv], { type: 'text/csv' }), run + '-diffusion-ports.csv')
            }}
          >
            Export port rates CSV
          </button>
        </section>
      )}
      {names && <EngineeringField label="Quantity" stacked>
        <select disabled={busy} value={selected} onChange={(e) => select(e.target.value)}>
          {names.map((name) => (
            <option key={name} value={name}>{name === field.name ? fieldLabel(name) : name}</option>
          ))}
        </select>
      </EngineeringField>}
      {statistics && metric && <div className="engineering-actions">
        <button type="button" className="primary" onClick={() => plot(metric.source)}>Plot quantity</button>
      </div>}
      {!statistics && (
        <div className="engineering-actions">
        {shortcuts && <button type="button" className="primary" disabled={busy} onClick={() => evaluate('plot')}>
          Plot field
        </button>}
        <button type="button" disabled={busy} onClick={() => evaluate()}>
          {busy
            ? 'Evaluating…'
            : field.name === 'concentration' && !historyAxis
              ? 'Locate extrema · check port rates'
              : 'Locate extrema'}
        </button>
        </div>
      )}
      {canStream && <button type="button" disabled={busy}
        onClick={() => bounds ? openStreamlines(bounds) : void evaluate('streamlines')}>Spatial streamlines…</button>}
      {onAnalyze && (!statistics || bounds) && (
        <div className="engineering-actions">
          {(['line', 'arc'] as const).filter(shape => field.dimension !== 1 || shape === 'line').map((shape) => (
            <button
              key={shape}
              type="button"
              disabled={busy}
              title={
                names
                  ? 'Use the selected quantity'
                  : 'Use the first native quantity. Locate extrema for other components.'
              }
              onClick={() =>
                metric && bounds ? openProfile(shape, bounds, selected, metric) : void evaluate(shape)
              }
            >
              {shape === 'arc' ? 'Circular profile…' : 'Line profile…'}
            </button>
          ))}
          {canCompare && <button type="button" disabled={busy}
            onClick={() => metric ? openDifference(selected, metric) : void evaluate('difference')}>Field difference…</button>}
        </div>
      )}
      {onAnalyze && <div className="engineering-actions">
        <button type="button" disabled={busy}
          onClick={() => metric ? openDistribution(selected, metric) : void evaluate('distribution')}>Distribution…</button>
        {field.dimension !== 1 && (!statistics || scope) && <button type="button" disabled={busy}
          onClick={() => metric ? openIntegral(selected, metric, scope) : void evaluate('integral')}>Integral and mean…</button>}
        {field.dimension !== 1 && field.association === 'point' && field.coordinates === 'Cartesian' &&
          dataset?.quantity.configuration === 'undeformed' && <button type="button" disabled={busy}
            onClick={() => metric && bounds ? openGrid(bounds, selected, metric) : void evaluate('grid')}>Cartesian grid…</button>}
        {(timeFrames ?? 0) > 1 && dataset?.quantity.configuration === 'undeformed' &&
          field.coordinates === 'Cartesian' && <button type="button" disabled={busy}
            onClick={() => metric ? openTemporal(selected, metric) : void evaluate('temporal')}>Time statistics map…</button>}
      </div>}
      {statistics && field.name === 'concentration' && !historyAxis && !ports && (
        <small>
          Diffusive port rates require archived nodal reactions, separate fixed-concentration boundaries and
          stationary diffusion in a stagnant Cartesian model without reactions or prescribed fluxes.
        </small>
      )}
      {failure && <p role="alert">{failure}</p>}
      {statistics && metric && (
        <>
          <small>
            {field.layout?.startsWith('OpenFOAM')
              ? 'Reconstructed from cell values'
              : metric.derived
                ? 'Derived at native nodes'
                : 'Native nodal values'}{' '}
            · first node on ties
          </small>
          {ends.map((end) => (
            <p key={end}>
              {end === 'minimum' ? 'Minimum' : 'Maximum'} ·{' '}
              <b>
                {metric[end].value.toPrecision(7)} {displayUnit(field.unit)}
              </b>
              <br />
              Node {metric[end].node} · XYZ (m){' '}
              {metric[end].xyz_m.map((x) => Number(x.toPrecision(7))).join(', ')}
              {shortcuts && <button type="button" className="node-location"
                onClick={() => plot(metric.source, { ...metric[end], end })}>Show {end}</button>}
              {metric[end].principal_axis !== undefined && <>
                <br />
                <small>{metric[end].principal_axis === null ? 'Principal axis unresolved · coincident principal values'
                  : 'Principal axis (XYZ) · ' + metric[end].principal_axis?.map(value => Number(value.toFixed(6))).join(', ')}</small>
              </>}
            </p>
          ))}
          <div className="engineering-actions">
            {shortcuts && <button type="button" aria-pressed={pinned}
              onClick={() => shortcuts.saveFieldPreferences(recordChoice(shortcuts.fieldPreferences, item, true))}>
              {pinned ? 'Unpin quantity' : 'Pin quantity'}
            </button>}
          </div>
          {historyAxis && onAnalyze && (
            <button
              onClick={() =>
                onAnalyze({
                  title: `${fieldLabel(field.name)} · ${historyAxis === 'time' ? 'time history' : 'frequency response'}`,
                  spec: {
                    kind: 'profile',
                    history_axis: historyAxis,
                    source: {
                      run,
                      artifact,
                      revision,
                      mesh: field.mesh,
                      checksum: field.hash,
                      field: field.name,
                      frame: field.frame,
                      name: selected,
                      derived: metric.derived,
                    },
                    start_m: metric.maximum.xyz_m as [number, number, number],
                  },
                })
              }
            >
              {historyAxis === 'time' ? 'Plot point history' : 'Plot frequency response'}
            </button>
          )}
          <SpatialProbe
            key={selected}
            client={client}
            unit={field.unit}
            initial={metric.maximum.xyz_m}
            onAnalyze={onAnalyze}
            address={{
              run,
              artifact,
              revision,
              mesh: field.mesh,
              checksum: field.hash,
              field: field.name,
              frame: field.axes ? field.frame : undefined,
              name: selected,
              derived: metric.derived,
            }}
          />
          <button onClick={exportTable}>Export all extrema (CSV)</button>
        </>
      )}
    </section>
  )
}

function Probe({ field, client, run, artifact, revision }: Address & { field: Field }) {
  const [output, set] = useState('')
  const [loading, read] = useState(false)
  return (
    <form
      className="scienceFields"
      onSubmit={async (e) => {
        e.preventDefault()
        const start = Number(new FormData(e.currentTarget).get('node'))
        read(true)
        try {
          const row = await client.query<{ binary: string; hash: string; columns: string[] }>({
            op: 'native-samples',
            run,
            revision,
            artifact,
            mesh: field.mesh,
            field: field.name,
            frame: field.axes ? field.frame : undefined,
            checksum: field.hash,
            start,
            count: 1,
          })
          const bytes = Uint8Array.from(atob(row.binary), (s) => s.charCodeAt(0))
          const checksum = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
            v.toString(16).padStart(2, '0'),
          ).join('')
          if (checksum !== row.hash || bytes.length !== 8 * row.columns.length)
            throw Error('Sample integrity check failed')
          const values = new DataView(bytes.buffer)
          set(
            'Node ' +
              start +
              ' · ' +
              row.columns
                .map((c, i) => c + ' ' + values.getFloat64(i * 8, true).toPrecision(7))
                .join(' · '),
          )
        } catch (e) {
          set(explain(e))
        } finally {
          read(false)
        }
      }}
    >
      <div className="row">
        <input
          style={{ width: '7em' }}
          name="node"
          type="number"
          min="0"
          defaultValue="0"
          required
          aria-label={'Native node · ' + field.name}
        />
        <button disabled={loading}>Probe node</button>
      </div>
      {output && <output>{output}</output>}
    </form>
  )
}
export type NativeCatalogueField = {
  id: string
  label: string
  symbol: string
  unit: string
  association: 'cell' | 'face'
  method: string
  analysis?: AnalysisDraft
  unavailable?: string
}

const fieldAssociations: Record<string, string> = {
  point: 'Nodes',
  cell: 'Cells',
  face: 'Faces',
}

export function DatasetView({
  data,
  run,
  client,
  artifact,
  revision,
  plot,
  plotted, shortcuts,
  particlePath, particleControls,
  previewPath,
  workbench = false,
  onAnalyze,
  nativeFields = [],
  historyAxis,
  timeFrames,
  particleStart,
}: Address &
  Plot & {
    data: Dataset & { foam?: { cell_hash?: string; rho?: number; nu?: number; tank?: unknown } }
    particleControls?: import('./ParticleResults').ParticleControls
    particlePath?: ParticlePath
    previewPath?: (path?: ParticlePath) => void
    workbench?: boolean
    onAnalyze?: (draft: AnalysisDraft) => void
    nativeFields?: NativeCatalogueField[]
    historyAxis?: 'time' | 'frequency'
    timeFrames?: number
    particleStart?: number
  }) {
  const [query, search] = useState('')
  const [association, setAssociation] = useState('')
  const [selected, choose] = useState(plotted?.field ?? '')
  useEffect(() => {
    if (plotted?.field) {
      search('')
      setAssociation('')
      choose(plotted.field)
    }
  }, [plotted?.field, plotted?.name])
  const pendingChoice = useRef<AbortController>(null)
  const [opening, setOpening] = useState(false)
  const [error, fail] = useState('')
  const frame = data.fields?.[0]?.frame
  const canTrace = workbench && onAnalyze && data.source?.quantity.configuration === 'undeformed' &&
    (data.source.quantity.study === 'stationary' || historyAxis === 'time') &&
    data.fields?.some(field => field.name === 'velocity' && field.dimension === 3 &&
      !field.layout?.startsWith('Elmer fluid domain'))
  useEffect(() => {
    setOpening(false)
    fail('')
    return () => pendingChoice.current?.abort()
  }, [artifact, run, frame])
  function cancelRecall() {
    pendingChoice.current?.abort()
    setOpening(false)
    fail('')
  }
  const [receiver, chooseReceiver] = useState('')
  const observer = data.exterior?.find(o => o.tag === receiver) ?? data.exterior?.[0]
  const nameOf = (field: Field) => fieldLabel(field.name)
  const associationName = (key: string) => fieldAssociations[key] ?? key
  const associations = [...new Set([...(data.fields ?? []).map(field => field.association),
    ...nativeFields.map(field => field.association)])]
  const nativeMatches = nativeFields.filter(field => (!association || association === field.association) &&
    matchesField(query, { name:field.id, unit:field.unit, association:field.association, components:[] },
      associationName(field.association), [field.label, field.symbol, field.method]))
  const fields = data.fields?.filter((field) => {
    if (associations.includes(association) && association !== field.association) return false
    return matchesField(query, field, associationName(field.association), data.quantity_names?.[field.name])
  })
  const lookup = (item: FieldChoice) => data.fields?.find(f => fieldIdentity(f) === item.field)
  const pinned = shortcuts?.fieldPreferences.pinned.filter(lookup) ?? []
  const recent = shortcuts?.fieldPreferences.recent.filter(item => lookup(item) && !pinned.some(x => sameChoice(item, x))) ?? []
  function display(source: FieldSource, location?: NodeLocation) {
    const f = data.fields?.find(f => f.name === source.evaluation?.field && f.hash === source.evaluation.checksum)
    if (shortcuts && f && source.evaluation) {
      shortcuts.saveFieldPreferences(recordChoice(shortcuts.fieldPreferences, { field: fieldIdentity(f), name: source.evaluation.name }))
    }
    cancelRecall()
    plot(source, location)
  }
  async function recall(item: FieldChoice) {
    const field = lookup(item)
    if (!field) return
    pendingChoice.current?.abort()
    const controller = new AbortController()
    pendingChoice.current = controller
    setOpening(true)
    fail('')
    try {
      const result = await readMeasures({ client, run, artifact, revision }, field, controller.signal)
      if (controller.signal.aborted) return
      const source = result.statistics[item.name]?.source
      if (!result.quantities.includes(item.name) || source?.evaluation?.name !== item.name ||
          source.evaluation.field !== field.name || source.evaluation.checksum !== field.hash ||
          source.artifact !== artifact || source.run !== run || source.mesh_hash !== field.mesh ||
          source.revision !== revision || source.quantity.frame !== field.frame) {
        fail('This quantity is unavailable on the selected frame.')
        return
      }
      search('')
      setAssociation('')
      choose(field.name)
      display(source)
    } catch (error) {
      if (!controller.signal.aborted) fail(explain(error))
    } finally {
      if (!controller.signal.aborted) setOpening(false)
    }
  }
  function shortcut(item: FieldChoice) {
    const field = lookup(item)!
    const name = [fieldLabel(field.name), item.name === field.name ? '' : item.name].filter(Boolean).join(' · ')
    return <button key={JSON.stringify(item)} type="button" onClick={() => recall(item)} disabled={opening}
      title={name + ' · ' + displayUnit(field.unit)} aria-pressed={plotted?.checksum === field.hash &&
        plotted.field === field.name && plotted.name === item.name}>{name}</button>
  }
  const activeNative = nativeMatches.find(field => field.id === selected) ?? (fields?.length ? undefined : nativeMatches[0])
  const active = activeNative ? undefined : fields?.find(f => f.name === selected) ?? fields?.[0]
  const scopedName = (field: Field) =>
    [
      nameOf(field),
      (field.layout === 'Elmer domain potential' ||
        field.layout === 'Derived electrolyte domain heating' ||
        field.layout?.startsWith('Elmer domain current density') ||
        field.layout?.startsWith('Elmer fluid domain')) &&
        field.regions?.length &&
        `Domain ${field.regions.join(', ')}`,
    ]
      .filter(Boolean)
      .join(' · ')
  const representation = (field: Field) =>
    [scopedName(field), displayUnit(field.unit), field.association].filter(Boolean).join(' · ')
  if (!data.statistics) return null
  const acoustic = data.fields?.find(f => f.name === (observer?.scattered ? 'scattered_phasor' : 'acoustic_phasor') && f.dimension === 3)
  const lessons = workbench ? tutorialAnalyses(
      document.documentElement.dataset.tutorial ?? '',
      data,
      run,
      artifact,
      revision,
      historyAxis,
    ) : []
  return (
    <>
      {onAnalyze && lessons.length > 0 && <LessonPlots lessons={lessons} revision={revision} open={onAnalyze} />}
      {onAnalyze && lessons.length > 0 && <section aria-label="Tutorial results">
        <h4>Tutorial results</h4>
        <div className="engineering-actions">
          {lessons.map(lesson => {
            const draft = prepareLesson(lesson)
            const label = (lesson.spec.kind === 'integral' || lesson.spec.kind === 'particle-trace'
              ? 'Tutorial analysis' : 'Tutorial plot') + ' · ' + lesson.title
            return <button key={lesson.title} type="button" aria-label={label}
              title={draft.evaluateOnOpen ? label : label + (lesson.spec.kind === 'integral' && lesson.spec.magnetic_force
                ? ' · Choose bodies' : ' · Choose boundaries')}
              onClick={() => onAnalyze(draft)}>{lesson.title}{draft.evaluateOnOpen ? '' : '…'}</button>
          })}
        </div>
      </section>}
      <h4>{workbench ? 'Field catalogue' : 'Solution fields'}</h4>
      {!!pinned.length && <div className="field-shortcuts" role="group" aria-label="Pinned quantities">
        <strong>Pinned</strong>{pinned.map(shortcut)}
      </div>}
      {!!recent.length && <details className="field-recent"><summary>Recent quantities · {recent.length}</summary>
        <div className="field-shortcuts">{recent.map(shortcut)}</div>
      </details>}
      {opening && <small role="status">Reading selected frame…</small>}
      {error && <p role="alert">{error}</p>}
      {(workbench || (data.fields?.length ?? 0) > 2) && (
        <div className="engineering-form">
          <EngineeringField label="Find a field" stacked>
            <input
              type="search"
              value={query}
              onChange={(e) => { cancelRecall(); search(e.target.value) }}
              placeholder="Name, symbol, unit or component…"
            />
          </EngineeringField>
          {workbench && associations.length > 1 && (
            <EngineeringField label="Association">
              <select
                value={associations.includes(association) ? association : ''}
                onChange={(event) => { cancelRecall(); setAssociation(event.target.value) }}
              >
                <option value="">All associations</option>
                {associations.map((key) => (
                  <option key={key} value={key}>
                    {associationName(key)}
                  </option>
                ))}
              </select>
            </EngineeringField>
          )}
          {workbench && (active || activeNative) && (
            <EngineeringField label="Field" stacked>
              <select value={active?.name ?? activeNative?.id} title={active ? scopedName(active) : activeNative?.label}
                onChange={(event) => { cancelRecall(); choose(event.target.value) }}>
                {fields?.map((field) => (
                  <option key={field.name} value={field.name}>{scopedName(field)}</option>
                ))}
                {nativeMatches.map(field => (
                  <option key={field.id} value={field.id}>{field.label} · {associationName(field.association)}</option>
                ))}
              </select>
            </EngineeringField>
          )}
        </div>
      )}
      {(query.trim() || association) && !fields?.length && !nativeMatches.length && (
        <p role="status">No matching fields in this dataset.</p>
      )}
      {activeNative && <details open key={activeNative.id}>
        <summary>Field details</summary>
        <PropertyFacts rows={[
          ['Field ID', activeNative.symbol],
          ['Unit', displayUnit(activeNative.unit) || 'Dimensionless'],
          ['Association', associationName(activeNative.association)],
          ['Source', activeNative.method],
        ]} />
        {activeNative.unavailable && <p role="status">{activeNative.unavailable}</p>}
        {activeNative.analysis && onAnalyze && (
          <button type="button" onClick={() => onAnalyze(activeNative.analysis!)}>
            {activeNative.association === 'face' ? 'Inspect native faces…' : 'Evaluate native cells…'}
          </button>
        )}
      </details>}
      {(workbench ? (active ? [active] : []) : fields)?.map((field) => (
        <details key={field.name + '/' + field.frame} open>
          <summary>{workbench ? 'Field details' : representation(field)}</summary>
          <Locations dataset={data.source} choices={workbench ? data.quantity_names?.[field.name] : undefined}
            {...{ client, run, artifact, revision, field, plot: display, plotted, shortcuts, onAnalyze, historyAxis, timeFrames }} />
          {workbench && (
            <PropertyFacts
              rows={[
                ['Field ID', field.name],
                ['Symbol', fieldSymbol(field.name) ?? ''],
                ['Unit', displayUnit(field.unit) || 'Unspecified'],
                ['Association', associationName(field.association)],
                ['Components', field.components.join(', ')],
                ['Source', field.layout ?? ''],
              ]}
            />
          )}
          {field.layout?.startsWith('Smitc rotation gradient') && <p>
            {field.name === 'plate_moment' ? 'Moment per unit width (N·m/m). M = −∫zσ dz.'
              : field.name === 'plate_curvature' ? 'κ = sym(∇θ). The xy component is half the twisting curvature.'
              : field.name === 'plate_bending_energy' ? '½ M:κ per mid-surface area. Integrate the domain for bending energy.'
              : 'Plane stress at z = ' + (field.name === 'plate_top' ? '+h/2' : '−h/2') + '. Positive normal stress means tension.'}
            {' '}Recovered from plate rotations. Excludes transverse shear. Refine near clamps and slots.
          </p>}
          {['small_strain', 'green_strain'].includes(field.name) && <p>
            {field.name === 'small_strain'
              ? 'ε = (H + Hᵀ)/2. Use for small rotations.'
              : 'E = (H + Hᵀ + HᵀH)/2. The strain measure does not change the solver formulation.'}
            {' '}H is the recovered displacement gradient on the original mesh. Total strain includes thermal expansion.
            Shear is a tensor component. 1 µε = 10⁻⁶ strain.
            {field.components.length === 3 && ' Only in-plane values are available.'}
            {field.components.includes('Hoop') && ' X is radial and Y is axial.'}
          </p>}
          {field.name === 'volume_ratio' && <p>
            J = det(I + H), with H recovered from physical displacement on the reference mesh.
            Values below one indicate local compression and values above one indicate expansion.
            J ≤ 0 indicates a singular or inverted recovered gradient.
          </p>}
          {field.name === 'native_joule_heat' && <p>
            Nodal heat source from Electric Currents, in W/m³. Integrate over a domain for its generated power.
          </p>}
          {field.layout === 'Elmer axisymmetric stress components' && <p>
            X is radial, Y is axial. Hoop stress acts around the axis. Positive normal stress means tension.
          </p>}
          {field.name === 'equivalent_plastic_strain' && <p>
            The plot averages incident element values at each node. Results also reports the original
            Elmer cell extrema.
          </p>}
          {field.name === 'umat_von_mises' && <p>
            The plot averages the von Mises values saved by the material law on the incident elements.
          </p>}
          {field.layout?.startsWith('Recovered from potential') && <p>
            {field.name === 'electric_field' ? 'Electric field E = −∇V.'
              : field.name === 'electric_displacement' ? 'Displacement D = εE.'
              : field.name === 'electric_energy' ? 'Stored energy per volume ½ ε|E|².'
              : field.name === 'conduction_current' ? 'Conduction current J = σE.'
              : 'Local resistive loss σ|E|².'}
            {field.layout.endsWith('σ(T)') && ' Conductivity is interpolated at each saved nodal temperature.'}
            {' '}Element gradients are averaged at shared nodes. Check mesh sensitivity at corners.
            {data.fields?.some(item => item.name === 'terminal_potential') && ' Unit terminal solution (1 V).'}
          </p>}
          {field.layout?.includes('Temporal derivative') && <p>
            {field.name === 'local_temperature_rate' ? '∂T/∂t at a fixed mesh node.'
              : 'DT/Dt = ∂T/∂t + u · ∇T follows a moving fluid parcel.'}
            {' '}{field.layout.includes('secant') ? 'The two saved times give one common secant.'
              : 'Three saved outputs per estimate. Endpoints use one-sided differences.'}
            {' '}Check sensitivity to the output interval.
          </p>}
          {field.layout?.includes('Temperature gradient') && <p>
            {field.name === 'temperature_gradient' ? '∇T points towards increasing temperature, opposite to isotropic conduction.'
              : field.name === 'advective_rate' ? 'u · ∇T is the contribution from motion through the spatial temperature gradient.'
              : 'ρ Cp u · ∇T uses the archived density and heat capacity. Integrate over the fluid to estimate advected power.'}
            {' '}Positive rates mean warming. Nodal gradients are averaged from adjacent elements.
            {field.layout.includes('meridional') && ' X is radial and Y is axial.'}
          </p>}
          {['electrolyte_current', 'electrode_current', 'heat_flux'].includes(field.name) && <p>
            {field.name === 'heat_flux' ? 'Conductive heat flux excludes advection.' : 'For total current use electrode reactions when available.'}
            {' '}Elmer projects the vector onto mesh nodes.
          </p>}
          {field.layout?.startsWith('Species transport') && <p>
            {field.name === 'convective_flux' ? 'Advection c u from the computed velocity.'
              : field.name === 'diffusive_flux' ? 'Diffusion −D∇c projected by Elmer.'
              : 'Total molar flux c u − D∇c. Includes advection and diffusion.'}
            {' '}Use a signed component for direction or a boundary integral for the outward rate.
          </p>}
          {field.layout?.startsWith('Nernst–Planck') && <p>
            {field.name === 'diffusive_flux' ? 'Diffusion −D∇c from the archived solution.'
              : field.name === 'migration_flux' ? 'Electrical drift −zDFc∇φ/(RT) from the archived potential gradient.'
              : 'Signed vector sum of diffusion and electrical drift. No advection.'}
            {' '}Nodal flux density. Use a signed component to inspect direction.
          </p>}
          {field.layout?.startsWith('Incompressible pressure') && <p>
            {field.name === 'total_pressure' ? 'pₜ = p + ρ|u|²/2. Uses the static pressure reference of this solution. Compare drops between runs.'
              : 'q = ρ|u|²/2 from the nodal velocity. Potential energy is excluded.'}
            {' '}{field.layout}.
          </p>}
          {field.layout?.startsWith('Velocity gradient') && <p>
            {field.name === 'velocity_divergence' ? 'Trace of the velocity gradient. Check local expansion or compression.'
              : field.name === 'rotation_q' ? 'Q = (‖Ω‖² − ‖S‖²)/2. Positive values indicate rotation dominates strain.'
              : field.name === 'strain_rate' ? 'Shear rate √(2 S:S) from the symmetric velocity gradient.'
              : field.name === 'vorticity_theta' ? 'Azimuthal curl ∂uᵣ/∂Y − ∂uᵧ/∂r. Positive around +Y by the right-hand rule.'
              : 'Curl of velocity. Positive components follow the right-hand rule.'}
            {field.layout.includes('cylindrical') && field.name !== 'vorticity_theta' && ' Includes radial expansion uᵣ/r. At the axis use ∂uᵣ/∂r and zero shear.'}
            {' '}Derivatives are averaged at nodes before evaluation. Check mesh sensitivity near edges and walls.
          </p>}
          {field.name === 'acoustic_velocity' && <p>
            Peak phasor from the pressure gradient, exp(+iωt). Magnitude is the complex vector norm.
            Check mesh sensitivity near edges.
          </p>}
          {['solid_velocity_phasor', 'solid_acceleration_phasor'].includes(field.name) && <p>
            {field.name === 'solid_velocity_phasor' ? 'v = iωU' : 'a = −ω²U'} from archived displacement, exp(+iωt).
            Vector peak and RMS cover one full cycle. Use a component for phase.
          </p>}
          {['solid_velocity', 'solid_acceleration'].includes(field.name) && <p>
            {field.layout}. Derived on the fixed mesh. Compare with a finer saved-output interval near rapid changes.
          </p>}
          {field.name === 'elastic_stress_phasor' && <p>
            Small-strain elastic stress from archived displacement and isotropic moduli.
            The von Mises peak and RMS cover one cycle. The recovered stress excludes the viscous contribution.
            {field.layout?.includes('Axisymmetric basis') && ' XX is radial, YY is axial and ZZ is hoop stress.'}
            {field.layout?.endsWith('Plane stress') && ' The out-of-plane normal stress is zero.'}
            Check mesh convergence near load and constraint edges.
          </p>}
          {['active_intensity', 'reactive_intensity'].includes(field.name) && <p>
            {field.name === 'active_intensity' ? 'Real' : 'Imaginary'} part of ½ p v*.
            Select a signed component to check direction. Magnitude has no sign.
          </p>}
          {['acoustic_velocity', 'active_intensity', 'reactive_intensity'].includes(field.name) &&
            field.layout && <p>{field.layout}</p>}
          {magneticVector(field.name) && (
            <p>Elmer averages these nodal vectors across material interfaces. Check mesh sensitivity near gaps
              and corners. Magnitude is the complex vector norm. Use a component for amplitude or phase.
              {field.layout?.includes('Z azimuthal') && ' X is radial, Y is axial, and Z is azimuthal.'}</p>
          )}
          {field.name === 'flux_density' && (
            <p>Nodal magnitude. Material interfaces may average values from adjacent domains.</p>
          )}
          {field.name === 'scattered_phasor' && <p>
            Total pressure minus the incident wave at each node. Weak signals can be sensitive to mesh resolution.
          </p>}
          {field.name === 'incident_phasor' && <p>Plane wave evaluated at the mesh nodes. Peak amplitude, exp(+iωt).</p>}
          {['sound_level', 'scattered_level'].includes(field.name) && (
            <p>Derived at nodes · RMS relative to 20 µPa. Values below 10⁻³⁰ Pa use that floor.</p>
          )}
          {Object.entries(data.statistics?.[field.name] ?? {}).map(([component, r]) => (
            <div
              className="inputRow"
              key={component}
              title={'Node indices · ' + r.min_node + ' / ' + r.max_node}
            >
              {['sound_level', 'scattered_level'].includes(field.name) ? 'Level' : component === field.name ? fieldLabel(component) : component}{' '}
              <b>
                {r.minimum.toPrecision(5)} … {r.maximum.toPrecision(5)}
              </b>
            </div>
          ))}
          <Probe {...{ client, run, artifact, revision, field }} />
        </details>
      ))}
      {data.exterior && data.exterior.length > 1 && (
        <EngineeringField label="Exterior receiver" stacked>
          <select value={observer?.tag} onChange={event => chooseReceiver(event.target.value)}>
            {data.exterior.map(({tag, label}) => <option key={tag} value={tag}>{label}</option>)}
          </select>
        </EngineeringField>
      )}
      {observer && <ExteriorReceiver {...{ observer, acoustic, onAnalyze, run, artifact, revision, historyAxis }} />}
      {data.trajectory && (
        <ParticleResults key={run} controls={particleControls} client={client} artifact={artifact} revision={revision} data={data.trajectory} run={run} path={particlePath} preview={previewPath} />
      )}
      {canTrace && <ParticleSetup key={'release-' + run} replay start={particleStart} locked={false}
        stokesSupported={!!(data.foam?.rho && data.foam.nu && !data.foam.tank)} apply={(release, stokes) => {
          if (release) onAnalyze?.({ title: 'Particle release on saved flow', evaluateOnOpen: true,
            spec: { kind: 'particle-trace', source: { run, revision, artifact }, release, stokes } })
        }} />}
      <button
        onClick={() =>
          download(new Blob([JSON.stringify(data)], { type: 'application/json' }), run + '-dataset.json')
        }
      >
        Export result metadata
      </button>
    </>
  )
}

function ExteriorReceiver({
  historyAxis,
  observer,
  acoustic,
  onAnalyze,
  run,
  artifact,
  revision,
}: Omit<Address, 'client'> & {
  historyAxis?: 'time' | 'frequency'
  observer: NonNullable<Dataset['exterior']>[number]
  acoustic?: Field
  onAnalyze?: (draft: AnalysisDraft) => void
}) {
  const {
    tag,
    label,
    point_m,
    pressure_Pa: [re, im],
  } = observer
  return (
    <section key={tag} aria-label={label}>
      <h4>{label}</h4>
      <p>XYZ (m) · {point_m.join(', ')}</p>
      <p>
        {observer.scattered ? 'Scattered' : 'Exterior'} pressure · {re.toPrecision(7)} {im < 0 ? '−' : '+'} {Math.abs(im).toPrecision(7)} i Pa
      </p>
      <small>Kirchhoff–Helmholtz integral · exp(+iωt){observer.scattered && ' · Incident field removed'}</small>
      {acoustic && onAnalyze && (
        <div className="engineering-actions">
          {[false, ...(historyAxis === 'frequency' ? [true] : [])].map(map => (
            <button key={String(map)} type="button" onClick={() => onAnalyze({
              title: map ? (observer.scattered ? 'Scattering directivity · ' : 'Directivity · ') + tag : `${observer.scattered ? 'Scattering' : 'Exterior'} pattern · ${tag} · ${acoustic.axes?.frequency_Hz} Hz`,
              spec: {
                kind: 'profile', exterior_tag: tag,
                source: { run, artifact, revision, frame: acoustic.frame, mesh: acoustic.mesh,
                  field: acoustic.name, checksum: acoustic.hash, derived: true, name: 'Magnitude' },
                start_m: [0, 0, 0], count: 73,
                arc: { plane: 'xy', radius_m: Math.hypot(...point_m) || 1, start_deg: 0, stop_deg: 360, plot: 'polar' },
                directivity: map ? { normalization: 'peak', log_frequency: true } : undefined,
              },
            })}>{map ? 'Directivity map' : 'Plot exterior pattern'}</button>
          ))}
        </div>
      )}
    </section>
  )
}
