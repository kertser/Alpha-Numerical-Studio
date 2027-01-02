import { useState } from 'react'
import type { CellDistribution as Settings } from '../../experiments/p2/contracts'
import { cellWindowProvenance, csvCell, type CellReport } from './analysisReport'
import { download } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale, displayUnit } from './fieldCatalogue'
import { IntervalHistogram } from './NodeDistribution'
import { describe } from './ScientificChart'

export function CellDistribution({ report, settings, busy, apply }: {
  report: CellReport; settings?: Settings | null; busy: boolean; apply: (settings?: Settings) => void
}) {
  const first = report.rows.findIndex(row => !row.error)
  const [opened, open] = useState(!!settings)
  const [index, choose] = useState(settings?.index ?? first)
  const [bins, setBins] = useState(settings?.bins ?? 16)
  const [threshold, setThreshold] = useState(settings?.threshold == null ? '' : String(settings.threshold))
  const row = report.rows[index]
  if (first < 0) return null
  if (!opened) return <button type="button" disabled={busy} onClick={() => open(true)}>Distribution by cell measure…</button>
  return <section aria-label="Native cell distribution" className="property-group">
    <form onSubmit={event => {
      event.preventDefault()
      apply({ index, bins, threshold: threshold === '' ? undefined : Number(threshold) })
    }}>
      <fieldset className="engineering-form" disabled={busy}>
        <legend>Distribution by cell measure</legend>
        <EngineeringField label="Distribution expression">
          <select value={index} onChange={event => {
            choose(Number(event.target.value))
            setThreshold('')
          }}>
            {report.rows.map((candidate, i) => <option key={i} value={i} disabled={!!candidate.error}>
              {candidate.expression} {candidate.unit && '(' + displayUnit(candidate.unit) + ')'}
            </option>)}
          </select>
        </EngineeringField>
        <EngineeringField label="Intervals">
          <select value={bins} onChange={event => setBins(Number(event.target.value))}>
            {Array.from(new Set([5, 10, 16, 20, 32, 50, 64, bins])).sort((a,b) => a-b)
              .map(n => <option key={n}>{n}</option>)}
          </select>
        </EngineeringField>
        <EngineeringField label={'Threshold (' + displayUnit(row?.unit ?? '') + ')'}>
          <input type="number" step="any" placeholder="Optional" value={threshold} onChange={event => setThreshold(event.target.value)} />
        </EngineeringField>
        <div className="engineering-actions">
          <button type="submit" disabled={!row || !!row.error}>Apply distribution</button>
          <button type="button" onClick={() => { open(false); if (settings) apply() }}>Close distribution</button>
        </div>
      </fieldset>
    </form>
    <CellDistributionChart report={report} exportable />
  </section>
}

export function CellDistributionChart({ report, exportable = false }: { report: CellReport; exportable?: boolean }) {
  const [active, choose] = useState(0)
  const histogram = report.distribution
  if (!histogram) return null
  const row = report.rows[histogram.index]
  const measure = report.planar ? 'm²' : 'm³'
  const label = report.planar ? 'In-plane area' : 'Cell volume'
  const [unit, multiplier] = chartScale(row.unit ?? '', Math.max(Math.abs(histogram.edges[0]), Math.abs(histogram.edges.at(-1)!)))
  const fraction = (value?: number) => value == null ? '' : describe(100*value/report.measure) + '%'
  function exportDistribution() {
    if (!histogram) return
    const origin = cellWindowProvenance(report.window)
    const header = ['run','revision','artifact_sha256','cell_archive_sha256','cell_values_sha256','expression','unit',
      'lower','upper','measure','measure_unit','share_percent','threshold','below','equal','above', ...origin.headers]
    const prefix = [report.source.run, report.source.revision, report.source.artifact, report.cell_hash,
      histogram.values_sha256, row.expression, row.unit]
    const rows = histogram.intervals.map((amount, i) => [...prefix, histogram.edges[i], histogram.edges[i+1],
      amount, measure, 100*amount/report.measure, histogram.threshold, histogram.below, histogram.equal, histogram.above, ...origin.values])
    download(new Blob([[header, ...rows].map(cells => cells.map(csvCell).join(',')).join('\r\n')], {type:'text/csv'}),
      `${report.source.run}-cell-distribution.csv`)
  }
  return <>
    <PropertyFacts rows={[
      ['Expression', row.expression], [label, describe(report.measure) + ' ' + measure],
      ['Threshold', histogram.threshold == null ? '' : describe(histogram.threshold * multiplier) + ' ' + unit],
      ['Below / equal / above', [histogram.below, histogram.equal, histogram.above].map(fraction).filter(Boolean).join(' / ')],
    ]} />
    <IntervalHistogram {...{ active, choose, measure, label, unit, multiplier }} edges={histogram.edges}
      intervals={histogram.intervals} total={report.measure} shares accessibleLabel="Native cell measure histogram" threshold={histogram.threshold} />
    {exportable && <div className="engineering-actions">
      <button type="button" onClick={exportDistribution}>Export distribution CSV</button>
    </div>}
    <p className="muted">Each archived cell contributes its full measure at its constant value.</p>
  </>
}
