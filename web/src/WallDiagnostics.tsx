import { useState } from 'react'
import type { AnalysisDraft } from './AnalysisWorkbench'
import { csvCell } from './analysisReport'
import { download } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import { BinnedChart, describe } from './ScientificChart'
import type { FieldSource } from './scene'

type WallStatistics = {
  minimum: number
  maximum: number
  mean: number
  maximum_at_m: [number, number, number]
  area_histogram: { edges: number[]; fractions: number[] }
}
type WallBoundary = {
  boundary: number
  label: string | null
  faces: number
  measure: number
  shear_Pa: WallStatistics
  y_plus?: WallStatistics
  mean_traction_Pa: [number, number, number]
}
const unavailable = {
  'no-walls': 'The solved case has no no-slip walls.',
  'tool-unavailable': 'The selected Foundation installation did not provide foamPostProcess.',
  'postprocess-failed': 'Native wall post-processing failed. See the solver log for this attempt.',
  'invalid-wall-data': 'The native wall files did not match the solved mesh, time or units.',
}
export type WallReport = {
  time_directory: string
} & ({ status: keyof typeof unavailable } | {
  status: 'available'
  measure_unit: 'm' | 'm^2'
  density_kg_m3: number
  boundaries: WallBoundary[]
  utility_hash: string
  face_hash: string
  frames?: { frame: number; time_s: number }[]
  history_issue?: 'limit' | 'postprocess-failed'
})

function wallName(row: WallBoundary) {
  return row.label ? `${row.label} · Boundary ${row.boundary}` : `Boundary ${row.boundary}`
}

export function WallDiagnostics({ report, source, transient, frame, onAnalyze, onRefine }: {
  report: WallReport
  source: FieldSource
  transient: boolean
  frame?: number
  onAnalyze?: (draft: AnalysisDraft) => void
  onRefine?: (boundary: number) => void
}) {
  const [wall, setWall] = useState('')
  const [quantity, setQuantity] = useState<'shear_Pa' | 'y_plus'>('shear_Pa')
  const reportAt = transient ? `Final saved time ${report.time_directory} s` : `Final iteration ${report.time_directory}`
  if (report.status !== 'available') return (
    <details><summary>Native wall diagnostics</summary><p>{unavailable[report.status]}</p></details>
  )
  const row = report.boundaries.find(row => String(row.boundary) === wall) ?? report.boundaries[0]
  const selected = report.frames?.find(output => output.frame === frame)
  const yPlus = quantity === 'y_plus' && !!row.y_plus
  const data = yPlus ? row.y_plus! : row.shear_Pa
  const label = yPlus ? 'Wall y⁺' : 'Wall shear magnitude'
  const [stressUnit, stressScale] = chartScale('Pa', row.shear_Pa.maximum)
  const unit = yPlus ? '' : ' ' + stressUnit
  const scale = yPlus ? 1 : stressScale
  const [lengthUnit, lengthScale] = chartScale('m', Math.max(...data.maximum_at_m.map(Math.abs)))
  const areaLabel = report.measure_unit === 'm' ? 'Share of wall length' : 'Share of wall area'
  const measureUnit = report.measure_unit === 'm' ? 'm' : 'm²'
  const reading = (value: number) => describe(value * scale) + unit

  function exportSummary() {
    if (report.status !== 'available') return
    const columns = ['run', 'revision', 'artifact', 'wall_faces_hash', 'foamPostProcess_hash',
      'output_directory', 'boundary', 'label', 'faces',
      'wall_measure', 'measure_unit', 'density_kg_m3', 'shear_min_Pa', 'shear_mean_Pa', 'shear_max_Pa',
      'mean_traction_x_Pa', 'mean_traction_y_Pa', 'mean_traction_z_Pa', 'y_plus_min', 'y_plus_mean', 'y_plus_max']
    const rows = report.boundaries.map(row => [
      source.run, source.revision, source.artifact, report.face_hash, report.utility_hash, report.time_directory,
      row.boundary, row.label ?? '', row.faces, row.measure, report.measure_unit, report.density_kg_m3,
      row.shear_Pa.minimum, row.shear_Pa.mean, row.shear_Pa.maximum, ...row.mean_traction_Pa,
      row.y_plus?.minimum ?? '', row.y_plus?.mean ?? '', row.y_plus?.maximum ?? '',
    ])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-wall-summary.csv')
  }

  return <details>
    <summary>Native wall diagnostics</summary>
    <div className="engineering-form">
      <p>{reportAt} · No-slip faces</p>
      {report.history_issue && <small>{report.history_issue === 'limit'
        ? 'Only the final wall output was archived. The wall and output count exceeded the wall history budget.'
        : 'The native wall history could not be evaluated. See the solver log for this attempt.'}</small>}
      <EngineeringField label="Wall boundary">
        <select value={row.boundary} onChange={event => setWall(event.target.value)}>
          {report.boundaries.map(row => <option key={row.boundary} value={row.boundary}>{wallName(row)}</option>)}
        </select>
      </EngineeringField>
      {row.y_plus && <EngineeringField label="Quantity">
        <select value={quantity} onChange={event => setQuantity(event.target.value === 'y_plus' ? 'y_plus' : 'shear_Pa')}>
          <option value="shear_Pa">Wall shear magnitude</option>
          <option value="y_plus">Wall y⁺</option>
        </select>
      </EngineeringField>}
      <PropertyFacts rows={[
        ['Wall measure', `${describe(row.measure)} ${measureUnit} · ${row.faces} faces`],
        ['Minimum', reading(data.minimum)],
        ['Weighted mean', reading(data.mean)],
        ['Maximum', reading(data.maximum)],
        [`Maximum at (${lengthUnit})`, data.maximum_at_m.slice(0, report.measure_unit === 'm' ? 2 : 3)
          .map(value => describe(value * lengthScale)).join(', ')],
        ...(!yPlus ? [[`Mean traction (${stressUnit})`, row.mean_traction_Pa
          .map(value => describe(value * stressScale)).join(', ')] as [string, string]] : []),
      ]} />
      <BinnedChart edges={data.area_histogram.edges.map(value => value * scale)} heights={data.area_histogram.fractions}
        quantity={label} ordinate={areaLabel} caption={`${areaLabel} by ${label.toLowerCase()}`} edgeUnit={unit}
        formatEdge={value => describe(value) + unit} formatHeight={fraction => describe(100 * fraction) + '%'} />
      <small>{yPlus ? 'Dimensionless wall distance evaluated by the native turbulence model.'
        : 'Native stress projected onto the wall with the solver’s inward normal convention and converted using the archived fluid density.'}</small>
      <div className="property-actions">
        {onAnalyze && <button type="button" onClick={() => onAnalyze({
          title: `${label} · ${wallName(row)}`, evaluateOnOpen: true,
          spec: { kind: 'wall', boundary: row.boundary, quantity: yPlus ? 'y_plus' : 'shear', frame: selected?.frame,
            source: { run: source.run, revision: source.revision, artifact: source.artifact } },
        })}>{selected ? `Inspect wall at ${describe(selected.time_s)} s` : 'Inspect wall faces'}</button>}
        {onAnalyze && (report.frames?.length ?? 0) > 1 && <button type="button" onClick={() => onAnalyze({
          title: `${label} history · ${wallName(row)}`, evaluateOnOpen: true,
          spec: { kind: 'wall', boundary: row.boundary, quantity: yPlus ? 'y_plus' : 'shear', history: true,
            source: { run: source.run, revision: source.revision, artifact: source.artifact } },
        })}>Plot wall history…</button>}
        {onRefine && <button type="button" onClick={() => onRefine(row.boundary)}>Set local size on this wall…</button>}
        <button type="button" onClick={exportSummary}>Export wall summary CSV</button>
      </div>
    </div>
  </details>
}
