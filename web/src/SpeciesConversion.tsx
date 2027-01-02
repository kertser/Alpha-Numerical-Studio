import { csvCell } from './analysisReport'
import { download } from './api'
import { PropertyFacts, PropertySection } from './EngineeringForm'
import { describe, XYChart } from './ScientificChart'
import type { FieldSource } from './scene'

export type SpeciesConversionReport = {
  domain: number
  rate_s_inv: number
  amount_unit: 'mol' | 'mol/m'
  revolved?: true
  samples: { time_s?: number; precursor: number; product: number; total: number; rate: number
    precursor_sha256: string; product_sha256: string }[]
}

export function SpeciesConversion({ report, source, anchor, frame, show }: {
  report: SpeciesConversionReport; source: FieldSource; anchor: string; frame: number; show: (frame: number) => void
}) {
  const selected = report.samples[frame] ?? report.samples[0]
  const unit = report.amount_unit
  const rateUnit = unit === 'mol' ? 'mol/s' : 'mol/(m·s)'
  const entries = [['c', 'precursor'], ['c2', 'product'], ['Total', 'total']] as const
  const series = entries.map(([label, key]) => ({ label,
    samples: report.samples.map(row => ({ coordinate: row.time_s ?? 0, value: row[key] })),
  }))
  function exportConversion() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Time (s)', 'Domain', 'Rate constant (1/s)',
      `c (${unit})`, `c2 (${unit})`, `Total (${unit})`, `Converted (${rateUnit.replace('·', '*')})`,
      'c field SHA-256', 'c2 field SHA-256']
    const rows = report.samples.map(row => [source.run, source.revision, source.artifact, row.time_s,
      report.domain, report.rate_s_inv, row.precursor, row.product, row.total, row.rate,
      row.precursor_sha256, row.product_sha256])
    download(new Blob([[columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')],
      { type: 'text/csv' }), source.run + '-species-conversion.csv')
  }
  return <PropertySection title="Species conversion" id={anchor}>
    {report.samples.length > 1 && <XYChart series={series} label="Dissolved amounts" ordinate="Amount" unit={unit}
      argument="Time" argumentUnit="s" active={frame} select={show} logarithmic={false} table={false} />}
    <PropertyFacts rows={[
      ['Reaction', 'c → c2'], ['Domain', String(report.domain)],
      ...(report.revolved ? [['Integration', 'Full revolution'] as [string, string]] : []),
      ['First-order rate constant', describe(report.rate_s_inv) + ' s⁻¹'],
      ['Combined dissolved amount', describe(selected.total) + ' ' + unit],
      ['Conversion rate', describe(selected.rate) + ' ' + rateUnit],
    ]} />
    <button type="button" onClick={exportConversion}>Export conversion CSV</button>
  </PropertySection>
}
