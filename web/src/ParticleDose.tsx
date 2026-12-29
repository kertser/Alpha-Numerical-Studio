import { useEffect, useState } from 'react'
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

function ExposureHistory({ client, run, artifact, particles, band }: {
  client: Client; run: string; artifact: string; particles: number[]; band: number | null
}) {
  const [open, setOpen] = useState(false)
  const [particle, select] = useState(particles[0])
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
      <summary>Exposure history</summary>
      <label>
        Particle history
        <select value={particle} onChange={(e) => select(Number(e.target.value))}>
          {particles.map((id) => <option key={id} value={id}>Particle {id + 1}</option>)}
        </select>
      </label>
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

export function ParticleDoseReport({ client, artifact, report, run, open }: {
  client: Client; artifact: string; report: DoseReport; run: string; open: (run: string) => void
}) {
  const [selected, select] = useState('all')
  const band = selected === 'all' ? report.all_bands : report.spectrum[Number(selected)]
  const obs = report.observations
  const stats = band.statistics
  const fraction = stats.denominator_weight ? stats.population_weight / stats.denominator_weight : 0
  const rows = obs.particle_id.map((id, i) => [
    id, obs.termination[i], obs.coverage[i], obs.residence_s[i], obs.covered_s[i], obs.weight[i],
    band.exposure_J_m2[i], band.standard_error_J_m2[i],
  ])
  return (
    <section aria-label="Particle radiant exposure results">
      <h4>Particle radiant exposure</h4>
      <div className="row wrap">
        <button onClick={() => open(report.inputs.flow.run)}>Flow revision {report.inputs.flow.revision}</button>
        <button onClick={() => open(report.inputs.optical.run)}>Optical revision {report.inputs.optical.revision}</button>
      </div>
      <label>
        Wavelength band
        <select value={selected} onChange={(e) => select(e.target.value)}>
          <option value="all">All bands</option>
          {report.spectrum.map(({ wavelength_nm }, i) => (
            <option key={i} value={i}>
              {report.band_edges_nm ? `${value(report.band_edges_nm[i])}–${value(report.band_edges_nm[i + 1])}` : value(wavelength_nm)} nm
            </option>
          ))}
        </select>
      </label>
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
        <ExposureHistory client={client} run={run} artifact={artifact} particles={obs.particle_id}
          band={selected === 'all' ? null : Number(selected)} />
      )}
      <button onClick={() => download(new Blob([
        'particle,termination,coverage,residence_s,covered_s,weight,exposure_J_m2,optical_se_J_m2\n',
        rows.map((row) => row.join(',')).join('\n'),
      ], { type: 'text/csv' }), `${run}-exposure-${selected}.csv`)}>Export exposure CSV</button>
    </section>
  )
}
