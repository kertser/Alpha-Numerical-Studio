import { useState } from 'react'
import { csvCell } from './analysisReport'
import { download } from './api'
import { EngineeringField, PropertyFacts, PropertySection } from './EngineeringForm'
import { describe } from './ScientificChart'
import type { FieldSource } from './scene'

export type PdeDiffusionReport = {
  unit: 'm^2/s' | 'm^3/s'
  field_sha256: string
  revolved?: true
  max_interface_imbalance_diffusive_rate: number | null
  domains: { domain: number; diffusivity_m2_s: number; net_outward_diffusive_rate: number }[]
  boundaries: { domain: number; boundary: number; neighbor: number | null; length_m?: number; area_m2?: number
    outward_diffusive_rate: number }[]
}

export function PdeDiffusion({ report, source, anchor, plot }: {
  report: PdeDiffusionReport; source: FieldSource; anchor: string; plot?: (domain: number, boundary?: number) => void
}) {
  const [selected, select] = useState(report.domains[0].domain)
  const domain = report.domains.find(entry => entry.domain === selected) ?? report.domains[0]
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  const planar = report.unit === 'm^2/s'
  const unit = planar ? 'm²/s' : 'm³/s'
  const measure = (row: PdeDiffusionReport['boundaries'][number]) => (row.area_m2 ?? row.length_m)!
  const rows = report.boundaries.filter(row => row.domain === domain.domain)
  function exportDiffusion() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Scalar field SHA-256', 'Domain', 'Boundary', 'Adjacent domain',
      'Diffusivity (m^2/s)', planar ? 'Length (m)' : 'Area (m^2)', `Outward diffusion (${report.unit})`]
    const values = report.boundaries.map(row => [source.run, source.revision, source.artifact, report.field_sha256,
      row.domain, row.boundary, row.neighbor, report.domains.find(entry => entry.domain === row.domain)?.diffusivity_m2_s,
      measure(row), row.outward_diffusive_rate])
    if (time !== undefined) {
      columns.push('Time (s)')
      values.forEach(row => row.push(time))
    }
    const csv = [columns, ...values].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-pde-diffusion.csv')
  }
  return <PropertySection title="Diffusive flux" id={anchor}>
    {report.domains.length > 1 && <EngineeringField label="Diffusion domain">
      <select value={domain.domain} onChange={event => select(Number(event.target.value))}>
        {report.domains.map(item => <option key={item.domain} value={item.domain}>Domain {item.domain}</option>)}
      </select>
    </EngineeringField>}
    <PropertyFacts rows={[
      ...(time === undefined ? [] : [['Time', describe(time) + ' s'] as [string, string]]),
      ...(report.revolved ? [['Integration', 'Full revolution'] as [string, string]] : []),
      ['Diffusion coefficient', describe(domain.diffusivity_m2_s) + ' m²/s'],
      ['Net outward diffusion', describe(domain.net_outward_diffusive_rate) + ' ' + unit],
      ...(report.max_interface_imbalance_diffusive_rate === null ? [] : [
        ['Largest shared-boundary imbalance', describe(report.max_interface_imbalance_diffusive_rate) + ' ' + unit] as [string, string],
      ]),
    ]} />
    <p>The flux uses the scalar gradient and diffusion coefficient on the selected side of each boundary.</p>
    <div className="scientificTable" role="region" aria-label="Diffusion by boundary" tabIndex={0}>
      <table><thead><tr><th scope="col">Boundary</th><th scope="col">Adjacent domain</th>
        <th scope="col">{planar ? 'Length (m)' : 'Area (m²)'}</th><th scope="col">Outward diffusion ({unit})</th>
        {plot && <th scope="col">History</th>}
      </tr></thead><tbody>{rows.map(row => <tr key={row.boundary}>
        <th scope="row">{row.boundary}</th><td>{row.neighbor ?? 'Exterior'}</td>
        <td>{describe(measure(row))}</td><td>{describe(row.outward_diffusive_rate)}</td>
        {plot && <td><button type="button" onClick={() => plot(row.domain, row.boundary)}
          aria-label={`Plot diffusive flux from domain ${row.domain} across boundary ${row.boundary}`}>Plot</button></td>}
      </tr>)}</tbody></table>
    </div>
    <button type="button" onClick={exportDiffusion}>Export diffusive flux CSV</button>
    {plot && <button type="button" onClick={() => plot(domain.domain)}>Plot net outward diffusion</button>}
  </PropertySection>
}
