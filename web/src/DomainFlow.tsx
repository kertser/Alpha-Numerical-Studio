import { csvCell } from './analysisReport'
import type { AnalysisDraft } from './AnalysisWorkbench'
import { download } from './api'
import { describe } from './ScientificChart'

export type DomainFlowReport = {
  rows: { a: number; b: number; faces: number; a_to_b: number; b_to_a: number; net_a_to_b: number }[]
  phi_sha256: string
  face_source?: { entry: string; checksum: string }
}

export function DomainFlow({ report, unit, run, revision, artifact, time, onHistory }: {
  report: DomainFlowReport
  unit: 'm^2/s' | 'm^3/s'
  run: string
  revision: number
  artifact: string
  time?: number
  onHistory?: (draft: AnalysisDraft) => void
}) {
  const label = unit === 'm^3/s' ? 'm³/s' : 'm²/s'
  function exportFlow() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Time (s)', 'Domain A', 'Domain B', 'Native faces',
      `A to B (${unit})`, `B to A (${unit})`, `Net A to B (${unit})`, 'Native phi SHA-256', 'Interface face data SHA-256']
    const rows = report.rows.map(row => [run, revision, artifact, time, row.a, row.b, row.faces,
      row.a_to_b, row.b_to_a, row.net_a_to_b, report.phi_sha256, report.face_source?.checksum])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), run + '-domain-flow.csv')
  }
  return <details>
    <summary>Flow between domains</summary>
    <p>{time !== undefined && `Time ${describe(time)} s. `}Fluxes are summed across all native faces shared by each domain pair.</p>
    <div className="scientificTable" role="region" aria-label="Flow between domains" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Domains A and B</th><th scope="col">Faces</th>
          <th scope="col">A to B ({label})</th><th scope="col">B to A ({label})</th>
          <th scope="col">Net A to B ({label})</th>{onHistory && <th scope="col">History</th>}</tr></thead>
        <tbody>{report.rows.map(row => <tr key={`${row.a}-${row.b}`}>
          <th scope="row">{row.a} and {row.b}</th><td>{row.faces}</td>
          <td>{describe(row.a_to_b)}</td><td>{describe(row.b_to_a)}</td><td>{describe(row.net_a_to_b)}</td>
          {onHistory && <td><button type="button" aria-label={`Plot domain flow for ${row.a} and ${row.b}`}
            onClick={() => onHistory({ title: `Domain ${row.a} to ${row.b} · flow history`, evaluateOnOpen: true,
              spec: { kind: 'foam-domain-flow', source: { run, revision, artifact }, domains: [row.a, row.b], quantity: 'net' },
            })}>Plot</button></td>}
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportFlow}>Export domain flow CSV</button>
  </details>
}
