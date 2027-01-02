import { OutletCurve } from './OutletCurve'
import { ExposurePairs } from './ExposurePairs'
import type { BandPowerSchedule, BandPowerSchedules, OpticalExposureFrame, ParticleDose, PowerSchedule, WindowIllumination } from '../../experiments/p2/contracts'
import { parsePower, PowerGraph, PowerTable, ramp, type PowerRow } from './OpticalPower'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { XYChart } from './ScientificChart'
import { exposureIntervals, particleDistribution, restoreDoseView, type DoseView, type ExposureTrack } from './particleDistribution'
import './particle-distribution.css'
import { useEffect, useRef, useState } from 'react'
import { download, explain, type Client } from './api'
import { SpectrumChart } from './OpticalSamples'

type Source = {
  run: string; rev: number; kind: 'flow' | 'optical'; topology: string
  wavelengths_nm?: number[]; band_edges_nm?: number[] | null
  mesh_hash?: string | null; batches?: number | null
  source_label?: string | null
}
export type DoseSelection = {
  flow: string; optical: string
  power_schedule?: PowerSchedule
  band_power_schedules?: BandPowerSchedules
  optical_frames?: ParticleDose['optical_frames']
}
type PowerMode = 'constant' | 'common' | 'spectral' | 'frames'
type BandDraft = { enabled: boolean; rows: PowerRow[] }
type FrameDraft = { optical: string; time: string }
type ExposureSource = { run: string; revision: number; artifact?: string }
const powerRows = (schedule: NonNullable<PowerSchedule>): PowerRow[] => schedule.map(p => ({
  time: String(p.time_s), percent: String(Number((100*p.fraction).toPrecision(15))),
}))
const bandLabel = (band: number, wavelength: number, edges?: number[] | null) =>
  `${edges ? `${value(edges[band])}–${value(edges[band+1])}` : value(wavelength)} nm`
const opticalLabel = (source: Source) =>
  [source.source_label, `Optical revision ${source.rev}`, source.run.slice(0,8)].filter(Boolean).join(' · ')
type Band = {
  exposure_J_m2: (number | null)[]
  standard_error_J_m2: (number | null)[]
  statistics: {
    mean: number | null
    mean_optical_se: number | null
    bin_edges: number[]
    frequency: number[]
    denominator_weight: number
    population_weight: number
  }
}
export type DoseReport = {
  power_schedule?: PowerSchedule
  band_power_schedules?: BandPowerSchedule[]
  inputs: Record<'flow' | 'optical', ExposureSource> & { optical_frames?: { time_s: number; source: ExposureSource }[] }
  all_bands: Band
  history?: boolean
  spectrum: (Band & { wavelength_nm: number })[]
  band_edges_nm: number[] | null
  observations: {
    particle_id: number[]
    outlet: number[]
    termination: string[]
    coverage: ('complete' | 'lower_bound' | 'undefined')[]
    residence_s: number[]
    covered_s: number[]
    weight: number[]
  }
  residence: { mean: number | null; outlet_recovery_fraction: number }
}

export function DoseSetup({ client, refresh, selection, choose, locked, submit, configureOptics, archived, inventory, windowBuild }: {
  client: Client
  refresh?: string
  selection: DoseSelection
  archived?: DoseReport
  choose: (selection: DoseSelection) => void
  locked: boolean
  submit: (selection: DoseSelection) => Promise<boolean>
  inventory?: string
  windowBuild?: string
  configureOptics?: (window?: WindowIllumination) => void
}) {
  const [open, setOpen] = useState(false)
  const [mode, setMode] = useState<PowerMode>('constant')
  const [points, editPoints] = useState<PowerRow[]>(ramp)
  const [bandDrafts, setBandDrafts] = useState<Record<string, Record<number, BandDraft>>>({})
  const [chosenBand, chooseBand] = useState(0)
  const [frames, editFrames] = useState<FrameDraft[]>([{ optical: '', time: '' }])
  const [windowSide, chooseWindow] = useState<NonNullable<WindowIllumination['side']>>('upper')
  const power = mode === 'common' ? parsePower(points) : {}
  const [sources, setSources] = useState<Source[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    if (!open) return
    let connected = true
    setError('')
    void client.query<Source[]>({ op: 'dose-inputs' }).then(
      (data) => { if (connected) setSources(data) },
      (err) => { if (connected) setError(explain(err)) },
    )
    return () => { connected = false }
  }, [client, open, refresh])
  const flows = sources.filter((source) => source.kind === 'flow')
  const flow = flows.find((source) => source.run === selection.flow)
  const traces = sources.filter((source) => source.kind === 'optical' && source.topology === flow?.topology)
  const trace = traces.find((source) => source.run === selection.optical)
  const compatible = traces.filter(source => JSON.stringify([source.wavelengths_nm, source.band_edges_nm]) ===
    JSON.stringify([trace?.wavelengths_nm, trace?.band_edges_nm]) &&
    (!trace?.mesh_hash || !source.mesh_hash || trace.mesh_hash === source.mesh_hash) &&
    (!trace?.batches || !source.batches || trace.batches === source.batches))
  const opticalFrames: OpticalExposureFrame[] = mode === 'frames' ? frames.map(frame => ({
    optical: frame.optical, time_s: Number(frame.time),
  })) : []
  const framesValid = opticalFrames.every((frame, i) => Number.isFinite(frame.time_s) && frame.time_s <= 1e12 &&
    frame.time_s > (opticalFrames[i-1]?.time_s ?? 0) && compatible.some(source => source.run === frame.optical))
  const wavelengths = trace?.wavelengths_nm ?? []
  const band = Math.max(0, Math.min(chosenBand, wavelengths.length - 1))
  const drafts = bandDrafts[selection.optical] ?? {}
  const draft = drafts[band] ?? { enabled: false, rows: ramp }
  const schedules: BandPowerSchedule[] = []
  let spectralError = ''
  if (mode === 'spectral') {
    for (const [index, wavelength] of wavelengths.entries()) {
      if (!drafts[index]?.enabled) continue
      const parsed = parsePower(drafts[index].rows)
      if (parsed.schedule) schedules.push({ band: index, points: parsed.schedule })
      if (parsed.error) spectralError = `${bandLabel(index, wavelength, trace?.band_edges_nm)}. ${parsed.error}`
    }
    if (!spectralError && !schedules.length) spectralError = 'Enable a schedule for at least one band.'
  }
  function changeBandDraft(next: BandDraft) {
    setBandDrafts(previous => ({...previous, [selection.optical]: {...previous[selection.optical], [band]: next}}))
  }
  return (
    <details open={open} onToggle={e => setOpen(e.currentTarget.open)}>
      <summary>Particle radiant exposure</summary>
      {open && (
        <form className="scienceFields" onSubmit={e => {
          e.preventDefault()
          const [first, ...rest] = schedules
          const [firstFrame, ...laterFrames] = opticalFrames
          if (flow && trace && !power.error && !spectralError && framesValid) void submit({
            flow: flow.run, optical: trace.run, power_schedule: power.schedule,
            band_power_schedules: first ? [first, ...rest] : undefined,
            optical_frames: firstFrame ? [firstFrame, ...laterFrames] : undefined,
          })
        }}>
          <fieldset className="engineering-form" disabled={locked}>
            {archived && flows.some(item => item.run === archived.inputs.flow.run) &&
              sources.some(item => item.run === archived.inputs.optical.run) && (
              <div className="engineering-actions"><button type="button" onClick={() => {
                choose({flow:archived.inputs.flow.run, optical:archived.inputs.optical.run})
                setMode(archived.inputs.optical_frames?.length ? 'frames' :
                  archived.band_power_schedules?.length ? 'spectral' : archived.power_schedule ? 'common' : 'constant')
                if (archived.inputs.optical_frames?.length) editFrames(archived.inputs.optical_frames.map(frame => ({
                  optical: frame.source.run, time: String(frame.time_s),
                })))
                if (archived.power_schedule) editPoints(powerRows(archived.power_schedule))
                if (archived.band_power_schedules?.length) {
                  chooseBand(archived.band_power_schedules[0].band)
                  setBandDrafts(previous => ({...previous, [archived.inputs.optical.run]: Object.fromEntries(
                    archived.band_power_schedules!.map(table => [table.band, {enabled: true, rows: powerRows(table.points)}]),
                  )}))
                }
              }}>Use displayed report settings</button></div>
            )}
            <EngineeringField stacked label="Particle trajectories">
              <select value={flow?.run || ''} onChange={(e) => choose({ flow: e.target.value, optical: '' })}>
                <option value="">Choose a flow result</option>
                {flows.map((source) => <option key={source.run} value={source.run}>Flow revision {source.rev} · {source.run.slice(0,8)}</option>)}
              </select>
            </EngineeringField>
            <EngineeringField stacked label={mode === 'frames' ? 'Optical field at 0 s' : 'Stationary optical field'}>
              <select value={trace?.run || ''} disabled={!flow} onChange={(e) => choose({ ...selection, optical: e.target.value })}>
                <option value="">Choose a ray tracing result</option>
                {traces.map((source) => <option key={source.run} value={source.run}>{opticalLabel(source)}</option>)}
              </select>
            </EngineeringField>
            {trace && <>
              <EngineeringField label="Source power">
                <select value={mode} onChange={e => setMode(e.target.value as PowerMode)}>
                  <option value="constant">Constant · 100%</option>
                  <option value="common">Common time schedule</option>
                  <option value="spectral" disabled={!wavelengths.length && mode !== 'spectral'}>Independent band schedules</option>
                  <option value="frames">Interpolate archived optical states</option>
                </select>
              </EngineeringField>
              {mode === 'common' && <PowerTable rows={points} change={editPoints}/>}
              {mode === 'frames' && <>
                <p>Times use the flow clock. Fluence rate varies linearly between states and holds after the final time.
                  Each state must share the same optical mesh, spectral bands and batch count.</p>
                {frames.map((entry, index) => <fieldset className="engineering-form" key={index}>
                  <legend>Optical state {index + 2}</legend>
                  <EngineeringField label={`Optical archive ${index + 2}`} stacked>
                    <select required value={entry.optical} onChange={event => editFrames(frames.map((item, i) =>
                      i === index ? {...item, optical: event.target.value} : item))}>
                      <option value="">Choose a ray tracing result</option>
                      {compatible.map(source => <option key={source.run} value={source.run}>
                        {opticalLabel(source)}
                      </option>)}
                    </select>
                  </EngineeringField>
                  <EngineeringField label={`Optical state ${index + 2} time (s)`}>
                    <input type="number" required inputMode="decimal" step="any" max={1e12} value={entry.time}
                      onChange={event => editFrames(frames.map((item, i) =>
                        i === index ? {...item, time: event.target.value} : item))} />
                  </EngineeringField>
                  {frames.length > 1 && <button type="button" onClick={() => editFrames(frames.filter((_, i) => index !== i))}>
                    Remove state {index + 2}
                  </button>}
                </fieldset>)}
                <button type="button" disabled={frames.length >= 3}
                  onClick={() => editFrames([...frames,{optical:'',time:''}])}>Add optical state</button>
              </>}
              {mode === 'spectral' && wavelengths.length > 0 && <>
                <EngineeringField label="Schedule band">
                  <select value={band} onChange={e => chooseBand(Number(e.target.value))}>
                    {wavelengths.map((wavelength, index) => <option key={index} value={index}>
                      {bandLabel(index, wavelength, trace.band_edges_nm)} · {drafts[index]?.enabled ? 'Scheduled' : '100%'}
                    </option>)}
                  </select>
                </EngineeringField>
                <label className="row"><input type="checkbox" checked={draft.enabled}
                  onChange={e => changeBandDraft({...draft, enabled: e.target.checked})}/>Schedule this band</label>
                {draft.enabled && <PowerTable rows={draft.rows} change={rows => changeBandDraft({...draft, rows})}
                  band={bandLabel(band, wavelengths[band], trace.band_edges_nm)}/>}
                {!spectralError && schedules.length < wavelengths.length && <small>Unscheduled bands use 100% of archived power.</small>}
              </>}
            </>}
            {error && <p role="alert">{error}</p>}
            {trace && spectralError && <p role="status">{spectralError}</p>}
            {trace && !framesValid && <p role="status">Choose compatible archives and enter increasing times after 0 s.</p>}
            {!error && !flows.length && <p>Run a 3D flow study with a particle release to save trajectories.</p>}
            {!error && flow && !traces.length && <p>Calculate a spectral ray trace on the matching geometry.</p>}
            <button className="primary" type="submit" disabled={!flow || !trace || !!power.error || !!spectralError || !framesValid}>Calculate exposure</button>
          </fieldset>
          {configureOptics && flow && (windowBuild || !traces.length) && (
            flow.topology !== inventory
              ? <p>The current geometry differs from this flow result. Choose a matching flow or restore its geometry.</p>
              : <div>
                <p>Ray analysis replaces the active flow setup. Undo restores it. Saved flow results remain available.</p>
                {windowBuild && <>
                  <EngineeringField label="Illuminated window" hint="100 mW at 254 and 280 nm. The opposite window collects escaping power.">
                    <select value={windowSide} disabled={locked} onChange={event =>
                      chooseWindow(event.target.value === 'lower' ? 'lower' : 'upper')}>
                      <option value="upper">Upper window</option>
                      <option value="lower">Lower window</option>
                    </select>
                  </EngineeringField>
                  <button className={traces.length ? undefined : 'primary'} type="button" disabled={locked} onClick={() => configureOptics({
                    build: windowBuild, power: '100[mW]', refractive_index: '1.33', side: windowSide,
                    packets: 80000, batches: 8, seed: 12, threads: 2, mesh_size: 2, grid: [20, 10, 3],
                    lines: [
                      { wavelength_nm: 254, weight: .6, absorption_per_m: 30 },
                      { wavelength_nm: 280, weight: .4, absorption_per_m: 10 },
                    ],
                  })}>Apply tutorial illumination</button>
                </>}
                <button type="button" disabled={locked} onClick={() => configureOptics()}>
                  {windowBuild ? 'Start with empty ray setup' : 'Set up ray analysis'}
                </button>
              </div>
          )}
        </form>
      )}
    </details>
  )
}

const value = (n: number | null) => n === null ? '—' : Number(n.toPrecision(6)).toString()
const coverageLabels = { complete: 'Complete', lower_bound: 'Partial · lower bound', undefined: 'Outside optical field' }

type ViewControls = { view: DoseView; update: (patch: Partial<DoseView>) => void }

function OutletDistribution({ run, report, band, inspect, expanded, view, update }: ViewControls & {
  expanded?: boolean
  run: string; report: DoseReport; band: Band; inspect: (id: number) => void
}) {
  const obs = report.observations
  const { outlet, metric, count, bin: selection } = view
  const residence = metric === 'time'
  const focus = (bin?: number) => update({ bin })
  const unit = residence ? 's' : 'J/m²'
  const tracks = obs.particle_id.flatMap((id, i) => obs.termination[i] === 'outlet' ? [{
    id, weight: obs.weight[i], outlet: obs.outlet[i], residence: obs.residence_s[i],
    exposure: obs.coverage[i] === 'complete' ? band.exposure_J_m2[i] : null,
    lowerBound: obs.coverage[i] === 'lower_bound' ? band.exposure_J_m2[i] : null,
  }] : [])
  const outlets = [...new Set(tracks.map((p) => p.outlet))].sort((a, b) => a - b)
  const sample = particleDistribution(tracks, outlet ? Number(outlet) : undefined,
    residence ? 'residence' : 'exposure', count)
  const bin = selection === undefined ? undefined : sample?.bins[selection]
  const rows = bin?.members ?? sample?.samples
  const top = sample ? Math.max(...sample.bins.map((b) => b.fraction)) : 1
  return (
    <details className="outlet-distribution" open={expanded || undefined}>
      <summary>Outlet distributions</summary>
      <EngineeringField label="Outlet">
        <select value={outlet} onChange={(e) => update({ outlet: e.target.value, bin: undefined })}>
          <option value="">All outlets</option>
          {outlets.map((n) => <option key={n} value={n}>Boundary {n}</option>)}
        </select>
      </EngineeringField>
      <EngineeringField label="Distribution">
        <select value={metric} onChange={(e) => update({ metric: e.target.value, bin: undefined })}>
          <option value="dose">Radiant exposure (J/m²)</option>
          <option value="time">Residence time (s)</option>
          <option value="exposureCDF">Cumulative exposure · threshold</option>
          <option value="timeCDF">Cumulative residence time · threshold</option>
          <option value="pairs">Exposure vs residence time</option>
        </select>
      </EngineeringField>
      {metric === 'exposureCDF' || metric === 'timeCDF' ?
        <OutletCurve key={metric} tracks={tracks} time={metric === 'timeCDF'} run={run} band={view.band}
          outlet={outlet ? Number(outlet) : undefined} inspect={report.history ? inspect : undefined}
          cutoff={metric === 'timeCDF' ? view.cutoff_s : view.cutoff_J_m2}
          setCutoff={n => update(metric === 'timeCDF' ? {cutoff_s:n} : {cutoff_J_m2:n})} />
        : metric === 'pairs' ? <ExposurePairs tracks={tracks} outlet={outlet ? Number(outlet) : undefined}
        inspect={report.history ? inspect : undefined} /> : <>
      <EngineeringField label="Bins">
        <select value={count} onChange={(e) => update({ count: Number(e.target.value), bin: undefined })}>
          {[5, 10, 20].map((n) => <option key={n}>{n}</option>)}
        </select>
      </EngineeringField>
      {sample ? <>
        <p>Histogram includes {value(100 * sample.coverage)}% of the selected outlet weight.
          {!residence && ' Statistics use complete exposure only.'}</p>
        <PropertyFacts rows={[
          ['Weighted mean', value(sample.mean) + ' ' + unit],
          ['P10 / P50 / P90', sample.quantiles.map(value).join(' / ') + ' ' + unit],
        ]} />
        <small>{value(100 * top)}% of selected outlet weight</small>
        <div className="outlet-bars" role="group" aria-label="Select a histogram interval">
          {sample.bins.map((item, i) => {
            const name = `[${value(item.lower)}, ${value(item.upper)}${item.last ? ']' : ')'} ${unit} · ${value(100 * item.fraction)}%`
            return <button type="button" key={i} title={name} aria-label={name} aria-pressed={selection === i}
              disabled={!item.members.length} onClick={() => focus(selection === i ? undefined : i)}>
              <span style={{ height: (100 * item.fraction / top) + '%' }} />
            </button>
          })}
        </div>
        <div className="outlet-axis"><span>{value(sample.bins[0].lower)}</span><span>{unit}</span>
          <span>{value(sample.bins.at(-1)!.upper)}</span></div>
        {bin && <p role="status">[{value(bin.lower)}, {value(bin.upper)}{bin.last ? ']' : ')'} {unit}
          {' · '}{value(100 * bin.fraction)}% <button type="button" onClick={() => focus(undefined)}>All bins</button></p>}
        <div className="outlet-records">
          <table><thead><tr><th>Particle</th><th>Time (s)</th><th>J/m²</th></tr></thead>
            <tbody>{rows?.map((p) => <tr key={p.id}>
              <td>{report.history ? <button type="button" onClick={() => inspect(p.id)}>Particle {p.id + 1}</button> : p.id + 1}</td>
              <td>{value(p.residence)}</td><td>{value(p.exposure)}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </> : <p>No eligible observations for this selection.</p>}
      </>}
    </details>
  )
}

function ExposurePlot({ track, absolute, run, artifact, report, view, update }: ViewControls & {
  track: ExposureTrack; absolute: boolean; run: string; artifact: string; report: DoseReport
}) {
  const { rate, compare, cursor } = view
  const move = (cursor: number) => update({ cursor })
  const { band, particle } = track
  const clock = absolute ? 'Flow time' : 'Elapsed time'
  const edges = report.band_edges_nm
  const label = band === null ? 'All bands' : (edges
    ? value(edges[band]) + '–' + value(edges[band + 1])
    : value(report.spectrum[band].wavelength_nm)) + ' nm'
  const all = track.all_bands_J_m2
  const overlay = compare && all && report.spectrum.length > 1
  const name = run + '-particle-' + (particle + 1) + '-' + (band === null ? 'all' : 'band-' + band)
    + '-' + (absolute ? 'flow' : 'elapsed')
  const rows = (values: number[]) => track.elapsed_s.map((t, i) => [t + (absolute ? track.start_s! : 0), values[i]])
  const intervals = rate ? exposureIntervals(track, absolute) : []
  const active = Math.min(cursor, intervals.length - 1)
  const current = intervals[active]
  const [table, showTable] = useState(false)
  const span = (a: number, b: number) => {
    for (let digits = 6; digits <= 15; digits++) {
      const start = Number(a.toPrecision(digits)), end = Number(b.toPrecision(digits))
      if (start !== end) return [start, end]
    }
    return [a, b]
  }
  const samples = [{ label, samples: intervals }]
  const total = intervals.map(row => ({ ...row, value: row.total }))
  if (overlay) samples.push({ label: 'All bands', samples: total })
  function csv() {
    const lines = ['run,artifact,particle_id,band_centre_nm,low_nm,high_nm,clock,start_s,end_s,covered_s,mean_fluence_rate_W_m2,all_bands_W_m2']
    for (const r of intervals) lines.push([run, artifact, particle,
      band === null ? '' : report.spectrum[band].wavelength_nm, band === null ? '' : edges?.[band],
      band === null ? '' : edges?.[band + 1], absolute ? 'flow' : 'elapsed', r.start, r.end, r.covered,
      r.value, band === null ? r.value : r.total].join(','))
    download(new Blob([lines.join('\n')], { type: 'text/csv' }), name + '-intervals.csv')
  }
  return <>
    <div className="row wrap">
      <button type="button" aria-pressed={!rate} onClick={() => update({ rate: false })}>Exposure</button>
      <button type="button" aria-pressed={rate} onClick={() => update({ rate: true })}>Interval fluence rate</button>
      {all && report.spectrum.length > 1 && <label>
        <input type="checkbox" checked={compare} onChange={e => update({ compare: e.target.checked })} />Compare with all bands
      </label>}
    </div>
    {rate && current ? <section aria-label="Interval fluence rate">
      <XYChart series={samples} active={active} select={move} logarithmic={false} markSamples separateMarkers
        unit="W/m²" argument={clock} argumentUnit="s" label="Mean fluence rate" />
      <p>{span(current.start, current.end).join('–')} s · {label} · <strong>{current.value === null
        ? 'Unavailable' : value(current.value) + ' W/m²'}</strong>
        {overlay && current.total !== null && <> · All bands {value(current.total)} W/m²</>}</p>
      <small>Exposure increment divided by interval duration, plotted at the midpoint. Partial and zero-duration intervals have no rate.</small>
      <div className="row wrap">
        <label>Interval <input type="range" min={1} max={intervals.length} value={active + 1}
          onChange={e => move(e.target.valueAsNumber - 1)} /> {active + 1} / {intervals.length}</label>
        <button type="button" onClick={csv}>Export intervals CSV</button>
      </div>
      <details onToggle={e => showTable(e.currentTarget.open)}><summary>Interval samples</summary>
        <div className="report-scroll voxel-table"><table>
          <thead><tr><th>Start (s)</th><th>End (s)</th><th>Covered (s)</th><th>{label} (W/m²)</th>
            {overlay && <th>All bands (W/m²)</th>}</tr></thead>
          <tbody>{table && intervals.map((r, i) => <tr key={i} aria-current={i === active}>
            <td><button type="button" onClick={() => move(i)}>{span(r.start, r.end)[0]}</button></td>
            <td>{span(r.start, r.end)[1]}</td><td>{value(r.covered)}</td><td>{value(r.value)}</td>{overlay && <td>{value(r.total)}</td>}
          </tr>)}</tbody>
        </table></div>
      </details>
    </section> : <SpectrumChart timeAxis={clock} samples={{ columns: ['Radiant exposure'], rows: rows(track.samples_J_m2) }}
      comparison={overlay ? { name: 'All bands', rows: rows(all) } : undefined} seriesName={label}
      unit="s" property={{ label: 'Accumulated radiant exposure', unit: 'J/m²' }} ariaLabel="Accumulated radiant exposure over time"
      fileName={name + '-exposure-history.csv'} sampleLabel="Saved trajectory samples" />}
  </>
}

function ExposureHistory({ client, run, artifact, particles, band, selected, report, view, update }: ViewControls & {
  selected?: { id: number }; report: DoseReport
  client: Client; run: string; artifact: string; particles: number[]; band: number | null
}) {
  const { history: open, particle, flowClock } = view
  const heading = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!selected) return
    heading.current?.focus()
    heading.current?.scrollIntoView({ block: 'start' })
  }, [selected])
  const [track, show] = useState<ExposureTrack>()
  const data = track?.particle === particle && track.band === band ? track : undefined
  const absolute = flowClock && data?.start_s != null
  const [issue, setIssue] = useState('')
  useEffect(() => {
    if (!open) return
    let live = true
    show(undefined)
    setIssue('')
    void client.query<ExposureTrack>({ op: 'exposure-history', run, artifact, particle, band }).then(
      (track) => { if (live) show(track) },
      (error) => { if (live) setIssue(explain(error)) },
    )
    return () => { live = false }
  }, [client, open, run, artifact, particle, band])
  return (
    <details open={open} onToggle={e => { if (open !== e.currentTarget.open) update({ history: e.currentTarget.open }) }}>
      <summary ref={heading}>Exposure history</summary>
      <EngineeringField label="Particle history">
        <select value={particle} onChange={(e) => update({ particle: Number(e.target.value), cursor: 0 })}>
          {particles.map((id) => <option key={id} value={id}>Particle {id + 1}</option>)}
        </select>
      </EngineeringField>
      {report.spectrum.length > 1 && <details>
        <summary>Particle spectrum</summary>
        <table>
          <thead><tr><th>Band (nm)</th><th>J/m²</th><th>Optical SE</th></tr></thead>
          <tbody>{report.spectrum.map((item, i) => {
            const index = particles.indexOf(particle)
            const edges = report.band_edges_nm
            return <tr key={i} aria-current={i === band}>
              <td>{edges ? value(edges[i]) + '–' + value(edges[i+1]) : value(item.wavelength_nm)}</td>
              <td>{value(item.exposure_J_m2[index])}</td><td>{value(item.standard_error_J_m2[index])}</td>
            </tr>
          })}</tbody>
        </table>
      </details>}
      {issue && <p role="alert">{issue}</p>}
      {open && !issue && !data && <p role="status">Loading history…</p>}
      {data && (
        <>
          <p>{coverageLabels[data.coverage]} · {value(data.covered_s.at(-1) ?? 0)} s inside the optical field.</p>
          {data.start_s != null && <EngineeringField label="History time">
            <select value={absolute ? 'flow' : 'elapsed'} onChange={e=>update({ flowClock: e.target.value === 'flow' })}>
              <option value="elapsed">Elapsed since release</option>
              <option value="flow">Flow clock · start {value(data.start_s)} s</option>
            </select>
          </EngineeringField>}
          {data.coverage !== 'undefined' && data.elapsed_s.length > 1 && (
            <ExposurePlot key={particle} view={view} update={update} track={data} absolute={absolute} run={run} artifact={artifact} report={report} />
          )}
        </>
      )}
    </details>
  )
}

export function ParticleDoseReport({ client, artifact, report, run, open, expanded, initial, remember }: {
  initial?: DoseView; remember?: (view: DoseView) => void
  expanded?: boolean
  client: Client; artifact: string; report: DoseReport; run: string; open: (run: string) => void
}) {
  const [view, setView] = useState(() => restoreDoseView(initial, report.spectrum.length,
    report.observations.particle_id, report.observations.outlet ?? []))
  const [inspected, reveal] = useState<{ id: number }>()
  function update(patch: Partial<DoseView>) {
    const next = { ...view, ...patch }
    setView(next)
    remember?.(next)
  }
  function inspect(item: { id: number }) {
    update({ particle: item.id, history: true, cursor: 0 })
    reveal(item)
  }
  const selected = view.band
  const band = selected === 'all' ? report.all_bands : report.spectrum[Number(selected)]
  const obs = report.observations
  const stats = band.statistics
  const fraction = stats.denominator_weight ? stats.population_weight / stats.denominator_weight : 0
  const timeline = report.inputs.optical_frames?.length
    ? [{time_s:0, source:report.inputs.optical}, ...report.inputs.optical_frames] : undefined
  const timelineCell = timeline && '"' + JSON.stringify(timeline).replaceAll('"', '""') + '"'
  const rows = obs.particle_id.map((id, i) => [
    id, obs.termination[i], obs.outlet?.[i], obs.coverage[i], obs.residence_s[i], obs.covered_s[i], obs.weight[i],
    band.exposure_J_m2[i], band.standard_error_J_m2[i],
  ])
  return (
    <section aria-label="Particle radiant exposure results">
      {!expanded && <h4>Particle radiant exposure</h4>}
      <div className="row wrap">
        <button onClick={() => open(report.inputs.flow.run)}>Flow revision {report.inputs.flow.revision}</button>
        <button onClick={() => open(report.inputs.optical.run)}>Optical revision {report.inputs.optical.revision}
          {report.inputs.optical_frames?.length ? ' · 0 s' : ''}</button>
      </div>
      {report.inputs.optical_frames?.length ? <details>
        <summary>Archived optical states · {report.inputs.optical_frames.length + 1}</summary>
        <div className="engineering-actions">
          {report.inputs.optical_frames.map(({time_s, source}) => <button key={time_s} onClick={() => open(source.run)}>
            Optical revision {source.revision} · {value(time_s)} s
          </button>)}
        </div>
        <p>Fluence rate is linear between the archived states and constant after the final state. The optical
          standard error uses paired batch totals.</p>
      </details> : report.band_power_schedules?.length ? (
        <details>
          <summary>Source power by wavelength · {report.band_power_schedules.length} scheduled</summary>
          {report.band_power_schedules.map(({band: index, points}) => {
            const label = bandLabel(index, report.spectrum[index].wavelength_nm, report.band_edges_nm)
            return <details key={index}>
              <summary>{label} · {points.length} time points</summary>
              <PowerGraph points={points} run={run} band={label} bandIndex={index}/>
            </details>
          })}
          {report.band_power_schedules.length < report.spectrum.length && <small>Unscheduled bands use 100% of archived power.</small>}
        </details>
      ) : report.power_schedule ? (
        <details>
          <summary>Source power · {report.power_schedule.length} time points</summary>
          <PowerGraph points={report.power_schedule} run={run}/>
        </details>
      ) : <small>Stationary optical field · full source power</small>}
      <EngineeringField label="Wavelength band">
        <select value={selected} onChange={e => update({ band: e.target.value, bin: view.metric === 'time' ? view.bin : undefined })}>
          <option value="all">All bands</option>
          {report.spectrum.map(({ wavelength_nm }, i) => (
            <option key={i} value={i}>
              {report.band_edges_nm ? `${value(report.band_edges_nm[i])}–${value(report.band_edges_nm[i + 1])}` : value(wavelength_nm)} nm
            </option>
          ))}
        </select>
      </EngineeringField>
      <p>{value(100 * report.residence.outlet_recovery_fraction)}% of released weight reached an outlet.
        {report.residence.mean !== null && ` Mean residence time ${value(report.residence.mean)} s.`}</p>
      <p>{value(100 * fraction)}% reached an outlet with complete optical coverage.</p>
      {stats.mean === null ? <p>No complete outlet exposure is available for this band.</p> : (
        <>
          <p>Mean exposure at outlets {value(stats.mean)} J/m²
            {stats.mean_optical_se !== null && ` ± ${value(stats.mean_optical_se)} J/m² optical standard error`}.</p>
          <details>
            <summary>Exposure distribution</summary>
            <table>
              <thead><tr><th>Upper bin edge (J/m²)</th><th>Released weight</th></tr></thead>
              <tbody>{stats.frequency.map((share, i) => (
                <tr key={i}><td>{value(stats.bin_edges[i + 1])}</td><td><meter min={0} max={1} value={share} /> {value(100 * share)}%</td></tr>
              ))}</tbody>
            </table>
          </details>
        </>
      )}
      {obs.outlet && <OutletDistribution run={run} view={view} update={update} expanded={expanded} report={report} band={band} inspect={(id) => inspect({ id })} />}
      <details>
        <summary>Individual particles</summary>
        <table>
          <thead><tr><th>Particle</th><th>Termination</th><th>Coverage</th><th>Tracked (s)</th><th>Exposure (J/m²)</th></tr></thead>
          <tbody>{obs.particle_id.map((id, i) => (
            <tr key={id}><td>{report.history ? <button type="button" onClick={() => inspect({ id })}>
                Particle {id + 1}</button> : id + 1}</td><td>{obs.termination[i].replaceAll('_', ' ')}</td>
              <td>{coverageLabels[obs.coverage[i]]}</td><td>{value(obs.residence_s[i])}</td>
              <td>{value(band.exposure_J_m2[i])}</td></tr>
          ))}</tbody>
        </table>
      </details>
      {report.history && (
        <ExposureHistory view={view} update={update} selected={inspected} report={report} client={client} run={run} artifact={artifact} particles={obs.particle_id}
          band={selected === 'all' ? null : Number(selected)} />
      )}
      <button onClick={() => download(new Blob([
        'particle,termination,boundary,coverage,residence_s,covered_s,weight,exposure_J_m2,optical_se_J_m2' +
          (timelineCell ? ',optical_frames\n' : '\n'),
        rows.map(row => timelineCell ? [...row,timelineCell].join(',') : row.join(',')).join('\n'),
      ], { type: 'text/csv' }), `${run}-exposure-${selected}.csv`)}>Export exposure CSV</button>
    </section>
  )
}
