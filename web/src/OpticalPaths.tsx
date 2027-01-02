import { useEffect, useState } from 'react'
import { csvCell } from './analysisReport'
import { download, explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import type { OpticalView } from './opticalGrid'
import type { TraceReport } from './OpticalStudy'
import { describe, reading } from './ScientificChart'

type PathView = NonNullable<OpticalView['paths']>
type PathRow = {
  rank: number; path: string; power_W: number; standard_error_W: number | null
  fraction_of_emitted: number; rays: number; events: number; codes: number[]
}
type Ranking = { available: false } | {
  available: true; band: number | null; page: number; page_size: number; depth: number; count: number
  emitted_W: number; terminal_W: number; terminal_se_W: number | null; rows: PathRow[]
}
const defaultView: PathView = {open: false, band: null, page: 0}

export function OpticalPaths({client, run, artifact, report, view = defaultView, update}: {
  client: Client; run: string; artifact: string; report: TraceReport; view?: PathView; update: (view: PathView) => void
}) {
  const {open, band, page} = view
  const [response, receive] = useState<Ranking>()
  const [issue, fail] = useState('')
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    receive(undefined)
    fail('')
    client.query<Ranking>({op: 'optical-paths', run, artifact, band, page}, controller.signal)
      .then(result => { if (!controller.signal.aborted) receive(result) })
      .catch(error => { if (!controller.signal.aborted) fail(explain(error)) })
    return () => controller.abort()
  }, [open, client, run, artifact, band, page])
  const data = response?.available && response.band === band &&
    response.page === Math.min(page, Math.max(0, Math.ceil(response.count / response.page_size) - 1)) ? response : undefined
  const pages = data ? Math.max(1, Math.ceil(data.count / data.page_size)) : 1
  const labels = report.wavelengths_nm.map((wavelength, i) => report.edges_nm
    ? `${describe(report.edges_nm[i])}–${describe(report.edges_nm[i + 1])} nm` : `${describe(wavelength)} nm`)
  function exportRows() {
    if (!data) return
    const heading = ['run','artifact','band_index','wavelength_nm','band_min_nm','band_max_nm','rank','sequence',
      'terminal_W','optical_se_W','fraction_of_emitted','packets','recorded_codes','path_depth']
    const rows = data.rows.map(row => [run, artifact, band, band === null ? null : report.wavelengths_nm[band],
      band === null ? null : report.edges_nm?.[band], band === null ? null : report.edges_nm?.[band+1],
      row.rank, row.path, row.power_W, row.standard_error_W, row.fraction_of_emitted, row.rays, row.codes.join(' '), data.depth])
    const csv = [heading, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), `${run}-paths-${band === null ? 'all' : `band-${band+1}`}-${data.page+1}.csv`)
  }
  return <details open={open} onToggle={event => {
    if (open !== event.currentTarget.open) update({...view, open: event.currentTarget.open})
  }}>
    <summary>Ranked optical paths</summary>
    {open && <section aria-label="Ranked optical paths">
      {response?.available !== false && <EngineeringField label="Path spectrum">
        <select value={band ?? ''} onChange={event => update({...view, band: event.target.value === '' ? null : Number(event.target.value), page: 0})}>
          <option value="">All bands</option>
          {labels.map((label, index) => <option key={index} value={index}>{label}</option>)}
        </select>
      </EngineeringField>}
      {issue ? <p role="alert">{issue}</p> : !response && <p role="status">Reading archived path tallies…</p>}
      {response?.available === false && <p>This archive has no path tallies.</p>}
      {data && <>
        <PropertyFacts rows={[
          ['Emitted power', reading(data.emitted_W, 'W')],
          ['Total terminal power', reading(data.terminal_W, 'W')],
          ['Terminal batch standard error', data.terminal_se_W === null ? '—' : reading(data.terminal_se_W, 'W')],
        ]} />
        <p>Terminal power counts escape and final surface absorption. Consecutive scattering in one domain shares a path step.
          Sequences longer than {data.depth} steps share their recorded prefix.</p>
        {!!data.count ? <>
          <div className="report-scroll voxel-table path-ranking" role="region" aria-label="Path power ranking" tabIndex={0}>
            <table><thead><tr><th scope="col">Rank</th><th scope="col">Recorded sequence</th>
              <th scope="col">Terminal power (W)</th><th scope="col">Batch SE (W)</th>
              <th scope="col">Emitted power (%)</th><th scope="col">Packets</th></tr></thead>
              <tbody>{data.rows.map(row => <tr key={row.rank}>
                <th scope="row">{row.rank}</th><td>{row.path.replaceAll(' -> ', ' → ')}</td>
                <td>{describe(row.power_W)}</td><td>{row.standard_error_W === null ? '—' : describe(row.standard_error_W)}</td>
                <td>{describe(row.fraction_of_emitted*100)}</td><td>{row.rays.toLocaleString()}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <div className="report-tools">
            {pages > 1 && <div className="row wrap" aria-label="Path ranking pages">
              <button type="button" disabled={data.page === 0} onClick={() => update({...view, page: data.page-1})}>Previous page</button>
              <span>Page {data.page+1} of {pages}</span>
              <button type="button" disabled={data.page+1 >= pages} onClick={() => update({...view, page: data.page+1})}>Next page</button>
            </div>}
            <button type="button" onClick={exportRows}>Export page CSV</button>
          </div>
        </> : <p>No paths contributed terminal power in this selection.</p>}
      </>}
    </section>}
  </details>
}
