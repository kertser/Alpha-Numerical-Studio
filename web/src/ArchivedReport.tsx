import { DesignReport } from './OpticalDesign'
import type { AnalysisDraft } from './AnalysisWorkbench'
import { useEffect, useState } from 'react'
import { download, explain, type Client } from './api'
import { EngineeringField } from './EngineeringForm'
import { DomainOpticalProperties, OpticalReport, type TraceReport } from './OpticalStudy'
import { ParticleDoseReport } from './ParticleDose'
import type { Job } from './Science'
import { OpticalSurface } from './OpticalSurface'
import { OpticalVolume } from './OpticalVolume'
import { relativePower, restoreOpticalView, type OpticalView } from './opticalGrid'
import './archived-report.css'

type Bands = {
  detector: number
  boundaries: number[]
  wavelengths_nm: number[]
  band_W: number[]
  band_se_W: (number | null)[]
  measurement?: string
  exterior?: boolean
  axis?: number[]
}

function DetectorSpectrum({ client, run, artifact, report, index, select, calibrate, chemistry, showMap }: {
  chemistry: (ids: number[], lesson?: boolean) => void
  calibrate: () => void
  showMap: () => void
  index: number; select: (index: number) => void
  client: Client; run: string; artifact: string; report: TraceReport
}) {
  const [response, receive] = useState<Bands>()
  const [issue, fail] = useState('')
  const [attempt, retry] = useState(0)
  const data = response?.detector === index ? response : undefined
  useEffect(() => {
    const controller = new AbortController()
    fail('')
    receive(undefined)
    client.query<Bands>({ op: 'optical-spectrum', run, artifact, detector: index }, controller.signal)
      .then((result) => { if (!controller.signal.aborted) receive(result) })
      .catch((error) => { if (!controller.signal.aborted) fail(explain(error)) })
    return () => controller.abort()
  }, [client, run, artifact, index, attempt])
  const lesson = document.documentElement.dataset.tutorial === 'solar-trough' &&
    report.detectors[index]?.label === 'Active underside' && !report.edges_nm &&
    report.wavelengths_nm.join(',') === '450,630'
  const edges = report.edges_nm
  const max = Math.max(...report.emitted_W, ...(data?.band_W.map(Math.abs) ?? []))
  const fmt = (v: number | null) => v == null ? '—' : Number(v.toPrecision(7)).toString()
  function csv() {
    if (!data) return
    const rows = data.wavelengths_nm.map((w, i) => [run, artifact, index + 1, w, edges?.[i], edges?.[i+1],
      report.emitted_W[i], data.band_W[i], data.band_se_W[i], relativePower(data.band_W[i], report.emitted_W[i]),
      data.measurement, ...(data.axis ?? ['', '', ''])].join(','))
    download(new Blob(['run,artifact,detector,centre_nm,lower_nm,upper_nm,emitted_W,detected_W,standard_error_W,detected_over_emitted,measurement,axis_x,axis_y,axis_z\n',
      rows.join('\n')], { type: 'text/csv' }), run + '-detector-' + (index + 1) + '.csv')
  }
  return <section aria-label="Detector spectrum">
    <div className="report-tools">
      <h3>Detector spectrum</h3>
      {data?.measurement !== 'net' && <button type="button" disabled={!data} onClick={calibrate}>Apply calibration…</button>}
      <button type="button" disabled={!data} onClick={showMap}>Show detector map</button>
      <button type="button" disabled={!data} onClick={csv}>Export spectrum CSV</button>
    </div>
    <EngineeringField label="Detector">
      <select value={index} onChange={(e) => select(Number(e.target.value))}>
        {report.detectors.map((detector, i) => <option key={i} value={i}>
          {detector.label} · {detector.measurement}
        </option>)}
      </select>
    </EngineeringField>
    {issue ? <p role="alert">{issue} <button onClick={() => retry(attempt + 1)}>Retry</button></p>
      : !data ? <p role="status">Reading archived surface tallies…</p> : <>
        {data.boundaries?.length > 0 && data.boundaries.length <= 128 && <div className="report-tools">
          <span>Detector boundaries · {data.boundaries.join(', ')}</span>
          {data.exterior !== false && <button onClick={() => chemistry(data.boundaries, lesson)}>
            {lesson ? 'Tutorial analysis · Receiver coating' : 'Analyze surface absorption…'}
          </button>}
        </div>}
        {data.axis && ['forward', 'backward', 'net'].includes(data.measurement ?? '') &&
          <p>Reference axis ({data.axis.map(fmt).join(', ')}) · Crossings are oriented by the face normal.</p>}
        <div className="report-scroll">
          <table className="detector-spectrum">
            <thead><tr><th>{edges ? 'Band' : 'Line'} (nm)</th><th>Emitted (W)</th>
              <th>Detected (W)</th><th>Std. error (W)</th><th>Detected / emitted</th></tr></thead>
            <tbody>{data.wavelengths_nm.map((w, i) => <tr key={i}>
              <th scope="row">{edges ? fmt(edges[i]) + '–' + fmt(edges[i+1]) : fmt(w)}</th>
              {[report.emitted_W[i], data.band_W[i]].map((value, j) => <td key={j}>
                {fmt(value)}
                <span className="power-line" style={{width: (max ? 100 * Math.abs(value) / max : 0) + '%'}} />
              </td>)}
              <td>{fmt(data.band_se_W[i])}</td>
              <td>{fmt(relativePower(data.band_W[i], report.emitted_W[i]))}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <small>Bars show absolute power on a shared scale from 0 to {fmt(max)} W.
          Detector values include the configured response. Repeated crossings can give a ratio above one.
          A dash indicates no emitted power or an unavailable estimate.</small>
      </>}
  </section>
}

export function ArchivedReport({ client, current, job, open, view, update, analyze, doseView, saveDoseView }: {
  doseView?: import('./particleDistribution').DoseView
  saveDoseView: (view: import('./particleDistribution').DoseView) => void
  current: number
  analyze: (draft: AnalysisDraft) => void
  client: Client; job: Job; open: (run: string) => void; view?: OpticalView; update: (view: OpticalView) => void
}) {
  const report = job.result
  if (!report?.artifact) return null
  const optical = restoreOpticalView(view, report.optical?.wavelengths_nm.length ?? 0, report.optical?.detectors.length)
  const turbidity = document.documentElement.dataset.tutorial === 'turbidity-monitor'
    && report.optical?.detectors.some(detector => detector.label === 'Side-scatter detector')
  const chemistry = (ids?: number[], lesson = false) => analyze({ title: lesson ? 'Receiver coating' : ids ? 'Surface reaction' : 'Photochemical amount', spec: {
    kind: 'photochemistry', source: { run: job.run, revision: job.revision, artifact: report.artifact! },
    species: '', reaction: '', spectrum: '', duration_s: 1, profile_source: '', conditions: '',
    ...(lesson && { species: 'Film A', reaction: 'A to B', spectrum: '450 0.2 0.5\n630 0.2 0.5',
      duration_s: 10, profile_source: 'Synthetic tutorial example', conditions: 'Uniform active coating' }),
    physical_spectrum: false, use_band_centres: false, boundaries: ids?.length ? [ids[0], ...ids.slice(1)] : undefined,
  } })
  return <article className="archived-report" aria-label="Archived report">
    <header><h2>{report.dose ? 'Particle exposure' : 'Ray optics'}</h2>
      <span>Revision {job.revision} · {job.run.slice(0, 8)}</span></header>
    {report.optical && <nav className="optical-modes" aria-label="Optical result">
      <button type="button" aria-pressed={!optical.surface} onClick={() => update({ ...optical, surface: undefined })}>Spectrum & volume</button>
      <button type="button" aria-pressed={!!optical.surface} onClick={() => update({ ...optical, surface: optical.surface || 'incident' })}>Surface & rays</button>
    </nav>}
    {report.optical && optical.surface && <OpticalSurface key={optical.surface === 'detector' ? 'detector' : 'exterior'}
      analyze={chemistry} client={client} current={current} job={job} artifact={report.artifact}
      report={report.optical} view={optical} update={update} />}
    {report.optical && !optical.surface && <>
      {report.optical.search && <DesignReport key={job.run} search={report.optical.search} run={job.run} artifact={report.artifact} />}
      {!!report.optical.detectors.length &&
        <DetectorSpectrum chemistry={chemistry} index={optical.detector ?? 0} select={detector => update({ ...optical, detector })}
          showMap={() => update({ ...optical, surface: 'detector' })}
          calibrate={() => analyze({ title: 'Detector ' + ((optical.detector ?? 0) + 1) + ' signal', spec: {
            kind: 'detector', source: { run: job.run, revision: job.revision, artifact: report.artifact! },
            detector: optical.detector ?? 0, response: 'responsivity', spectrum: '', profile_source: '',
            use_band_centres: false,
          } })}
          report={report.optical} run={job.run} client={client} artifact={report.artifact} />}
      <DomainOpticalProperties key={report.artifact} client={client} run={job.run} artifact={report.artifact}
        wavelength={report.optical.wavelengths_nm} edges={report.optical.edges_nm}
        view={optical.medium ?? (turbidity ? { open: true, band: 1 } : undefined)}
        preferredMedium={turbidity ? 'Sample liquid' : undefined}
        update={medium => update({ ...optical, medium })} />
      <OpticalVolume client={client} run={job.run} artifact={report.artifact} report={report.optical}
        view={optical} update={update} />
      <button type="button" onClick={() => chemistry()}>Analyze photochemistry…</button>
      <OpticalReport report={report.optical} />
    </>}
    {report.dose && <ParticleDoseReport client={client} artifact={report.artifact}
      report={report.dose} initial={doseView} remember={saveDoseView} run={job.run} open={open} expanded />}
  </article>
}
