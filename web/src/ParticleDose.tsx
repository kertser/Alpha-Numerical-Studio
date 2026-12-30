import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { particleDistribution } from './particleDistribution'
import './particle-distribution.css'
import { useEffect, useRef, useState } from 'react'
import { download, explain, type Client } from './api'
import { SpectrumChart } from './OpticalSamples'

type Source = { run: string; rev: number; kind: 'flow' | 'optical'; topology: string }
export type DoseSelection = { flow: string; optical: string }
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
  inputs: Record<'flow' | 'optical', { run: string; revision: number }>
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

export function DoseSetup({ client, refresh, selection, choose, locked, submit, configureOptics }: {
  client: Client
  refresh?: string
  selection: DoseSelection
  choose: (selection: DoseSelection) => void
  locked: boolean
  submit: (selection: DoseSelection) => Promise<boolean>
  configureOptics?: () => void
}) {
  const [open, setOpen] = useState(false)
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
  return (
    <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Particle radiant exposure</summary>
      {open && (
        <form className="scienceFields" onSubmit={(e) => { e.preventDefault(); if (flow && trace) void submit(selection) }}>
          <fieldset disabled={locked}>
            <label>
              Particle trajectories
              <select value={flow?.run || ''} onChange={(e) => choose({ flow: e.target.value, optical: '' })}>
                <option value="">Choose a flow result</option>
                {flows.map((source) => <option key={source.run} value={source.run}>Flow revision {source.rev}</option>)}
              </select>
            </label>
            <label>
              Stationary optical field
              <select value={trace?.run || ''} disabled={!flow} onChange={(e) => choose({ ...selection, optical: e.target.value })}>
                <option value="">Choose a ray tracing result</option>
                {traces.map((source) => <option key={source.run} value={source.run}>Optical revision {source.rev}</option>)}
              </select>
            </label>
            {error && <p role="alert">{error}</p>}
            {!error && !flows.length && <p>Run a 3D flow study with a particle release to save trajectories.</p>}
            {!error && flow && !traces.length && <p>Calculate a spectral ray trace on the matching geometry.</p>}
            <button type="submit" disabled={!flow || !trace}>Calculate exposure</button>
          </fieldset>
          {configureOptics && flow && !traces.length && (
            <div>
              <p>Start a ray analysis on this geometry. Flow settings and results stay in project history.</p>
              <button type="button" disabled={locked} onClick={configureOptics}>Set up ray analysis</button>
            </div>
          )}
        </form>
      )}
    </details>
  )
}

const value = (n: number | null) => n === null ? '—' : Number(n.toPrecision(6)).toString()
const coverageLabels = { complete: 'Complete', lower_bound: 'Partial · lower bound', undefined: 'Outside optical field' }

type ExposureTrack = { elapsed_s: number[]; covered_s: number[]; samples_J_m2: number[]; coverage: keyof typeof coverageLabels }

function OutletDistribution({ report, band, inspect, expanded }: {
  expanded?: boolean
  report: DoseReport; band: Band; inspect: (id: number) => void
}) {
  const obs = report.observations
  const [outlet, choose] = useState('')
  const [residence, change] = useState(false)
  const [count, resize] = useState(10)
  const [selection, focus] = useState<number>()
  useEffect(() => { if (!residence) focus(undefined) }, [band, residence])
  const unit = residence ? 's' : 'J/m²'
  const tracks = obs.particle_id.flatMap((id, i) => obs.termination[i] === 'outlet' ? [{
    id, weight: obs.weight[i], outlet: obs.outlet[i], residence: obs.residence_s[i],
    exposure: obs.coverage[i] === 'complete' ? band.exposure_J_m2[i] : null,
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
        <select value={outlet} onChange={(e) => { choose(e.target.value); focus(undefined) }}>
          <option value="">All outlets</option>
          {outlets.map((n) => <option key={n} value={n}>Boundary {n}</option>)}
        </select>
      </EngineeringField>
      <EngineeringField label="Distribution">
        <select value={residence ? 'time' : 'dose'} onChange={(e) => { change(e.target.value === 'time'); focus(undefined) }}>
          <option value="dose">Radiant exposure (J/m²)</option>
          <option value="time">Residence time (s)</option>
        </select>
      </EngineeringField>
      <EngineeringField label="Bins">
        <select value={count} onChange={(e) => { resize(Number(e.target.value)); focus(undefined) }}>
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
    </details>
  )
}

function ExposureHistory({ client, run, artifact, particles, band, selected, report }: {
  selected?: { id: number }; report: DoseReport
  client: Client; run: string; artifact: string; particles: number[]; band: number | null
}) {
  const [open, setOpen] = useState(false)
  const [particle, select] = useState(particles[0])
  const heading = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!selected) return
    select(selected.id)
    setOpen(true)
    heading.current?.focus()
    heading.current?.scrollIntoView({ block: 'nearest' })
  }, [selected])
  const [data, show] = useState<ExposureTrack>()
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
    <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary ref={heading}>Exposure history</summary>
      <EngineeringField label="Particle history">
        <select value={particle} onChange={(e) => select(Number(e.target.value))}>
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
          {data.coverage !== 'undefined' && data.elapsed_s.length > 1 && (
            <SpectrumChart key={`${particle}/${band}`} samples={{ columns: ['Radiant exposure'], rows: data.elapsed_s.map((elapsed, i) => [elapsed, data.samples_J_m2[i]]) }}
              unit="s" property={{ label: 'Accumulated radiant exposure', unit: 'J/m²' }} ariaLabel="Accumulated radiant exposure over time"
              fileName={`${run}-particle-${particle + 1}-exposure-history.csv`} sampleLabel="Saved trajectory samples" />
          )}
        </>
      )}
    </details>
  )
}

export function ParticleDoseReport({ client, artifact, report, run, open, expanded }: {
  expanded?: boolean
  client: Client; artifact: string; report: DoseReport; run: string; open: (run: string) => void
}) {
  const [selected, select] = useState('all')
  const [inspected, inspect] = useState<{ id: number }>()
  const band = selected === 'all' ? report.all_bands : report.spectrum[Number(selected)]
  const obs = report.observations
  const stats = band.statistics
  const fraction = stats.denominator_weight ? stats.population_weight / stats.denominator_weight : 0
  const rows = obs.particle_id.map((id, i) => [
    id, obs.termination[i], obs.outlet?.[i], obs.coverage[i], obs.residence_s[i], obs.covered_s[i], obs.weight[i],
    band.exposure_J_m2[i], band.standard_error_J_m2[i],
  ])
  return (
    <section aria-label="Particle radiant exposure results">
      {!expanded && <h4>Particle radiant exposure</h4>}
      <div className="row wrap">
        <button onClick={() => open(report.inputs.flow.run)}>Flow revision {report.inputs.flow.revision}</button>
        <button onClick={() => open(report.inputs.optical.run)}>Optical revision {report.inputs.optical.revision}</button>
      </div>
      <EngineeringField label="Wavelength band">
        <select value={selected} onChange={(e) => select(e.target.value)}>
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
      {obs.outlet && <OutletDistribution expanded={expanded} report={report} band={band} inspect={(id) => inspect({ id })} />}
      <details>
        <summary>Individual particles</summary>
        <table>
          <thead><tr><th>Particle</th><th>Termination</th><th>Coverage</th><th>Tracked (s)</th><th>Exposure (J/m²)</th></tr></thead>
          <tbody>{obs.particle_id.map((id, i) => (
            <tr key={id}><td>{id + 1}</td><td>{obs.termination[i].replaceAll('_', ' ')}</td>
              <td>{coverageLabels[obs.coverage[i]]}</td><td>{value(obs.residence_s[i])}</td>
              <td>{value(band.exposure_J_m2[i])}</td></tr>
          ))}</tbody>
        </table>
      </details>
      {report.history && (
        <ExposureHistory selected={inspected} report={report} client={client} run={run} artifact={artifact} particles={obs.particle_id}
          band={selected === 'all' ? null : Number(selected)} />
      )}
      <button onClick={() => download(new Blob([
        'particle,termination,boundary,coverage,residence_s,covered_s,weight,exposure_J_m2,optical_se_J_m2\n',
        rows.map((row) => row.join(',')).join('\n'),
      ], { type: 'text/csv' }), `${run}-exposure-${selected}.csv`)}>Export exposure CSV</button>
    </section>
  )
}
