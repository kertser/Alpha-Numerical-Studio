import { useEffect, useMemo, useState } from 'react'
import type { AnalysisRun, WallAnalysis as Query } from '../../experiments/p2/contracts'
import { explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { facePose, type FaceMesh, type Pose } from './faceMap'
import { FacePicker } from './FacePicker'
import { chartScale } from './fieldCatalogue'
import { describe, reading, XYChart } from './ScientificChart'
import type { WallReport } from './WallDiagnostics'

const none: number[] = []
export const wallQuantity = { shear: 'Wall shear magnitude', y_plus: 'Wall y⁺' }
export type WallAnalysisReport = {
  kind: 'wall'
  source: AnalysisRun
  method: string
  boundary: number
  label: string | null
  quantity: Query['quantity']
  unit: 'Pa' | '1'
  statistics: { minimum: number; mean: number; maximum: number }
  measure: number
  measure_unit: 'm' | 'm^2'
  face_hash: string
  utility_hash: string
  time_directory: string
  count: number
  axis: 0 | 1 | null
  mesh: FaceMesh | null
  faces: {
    native_face: number[]
    centre_m: [number, number, number][]
    measure: number[]
    values: number[]
    traction_Pa: [number, number, number][]
  } | null
}

export function WallAnalysisForm({ client, spec, change }: {
  client: Client
  spec: Query
  change: (next: Query) => void
}) {
  const [report, setReport] = useState<WallReport>()
  const [error, setError] = useState('')
  useEffect(() => {
    const request = new AbortController()
    setReport(undefined)
    setError('')
    client.query<{ result?: { foam?: { wall?: WallReport } } }>({ op: 'run', run: spec.source.run }, request.signal)
      .then(row => {
        if (request.signal.aborted) return
        const wall = row.result?.foam?.wall
        if (wall?.status === 'available') setReport(wall)
        else setError('The archived solution has no native wall data.')
      })
      .catch(reason => { if (!request.signal.aborted) setError(explain(reason)) })
    return () => request.abort()
  }, [client, spec.source.run])
  if (report?.status !== 'available') return error
    ? <p role="status">{error}</p> : <small role="status">Opening wall data…</small>
  const wall = report.boundaries.find(row => row.boundary === spec.boundary)
  return <>
    <EngineeringField label="Wall boundary">
      <select value={spec.boundary} onChange={event => {
        const boundary = Number(event.target.value)
        const next = report.boundaries.find(row => row.boundary === boundary)
        if (next) change({ ...spec, boundary, quantity: next.y_plus ? spec.quantity : 'shear' })
      }}>
        {report.boundaries.map(row => <option key={row.boundary} value={row.boundary}>
          {row.label && row.label + ' · '}Boundary {row.boundary}
        </option>)}
      </select>
    </EngineeringField>
    <EngineeringField label="Quantity">
      <select value={spec.quantity} onChange={event => change({ ...spec, quantity: event.target.value === 'y_plus' ? 'y_plus' : 'shear' })}>
        <option value="shear">{wallQuantity.shear}</option>
        {wall?.y_plus && <option value="y_plus">{wallQuantity.y_plus}</option>}
      </select>
    </EngineeringField>
  </>
}

export function WallAnalysisPlot({ report }: { report: WallAnalysisReport }) {
  const [active, select] = useState(0)
  const [hover, setHover] = useState<number>()
  const [pose, setPose] = useState<Pose>()
  const { faces, axis, mesh } = report
  const [unit, scale] = chartScale(report.unit, report.statistics.maximum)
  const label = wallQuantity[report.quantity]
  const density = useMemo(() => faces && { label, unit: unit === '1' ? '' : unit,
    values: faces.values.map(value => value * scale) }, [faces, label, unit, scale])
  const position = hover ?? active
  const point = faces?.centre_m[position]
  const [distanceUnit, distanceScale] = chartScale('m', point ? Math.max(...point.map(Math.abs)) : 0)
  const measure = report.measure_unit === 'm' ? 'm' : 'm²'
  const [axisUnit, axisScale] = chartScale('m',
    axis === null || !faces ? 0 : Math.max(Math.abs(faces.centre_m[0][axis]), Math.abs(faces.centre_m.at(-1)![axis])))
  function locateMaximum() {
    if (!faces) return
    const index = faces.values.reduce((largest, value, i) => value > faces.values[largest] ? i : largest, 0)
    setHover(undefined)
    select(index)
    if (mesh) setPose(facePose(mesh, index))
  }
  return <>
    <PropertyFacts rows={[
      ['Wall', [report.label, `Boundary ${report.boundary}`].filter(Boolean).join(' · ')],
      ['Measure', reading(report.measure, measure) + ` · ${report.count} faces`],
      ['Minimum', reading(report.statistics.minimum * scale, unit)],
      ['Weighted mean', reading(report.statistics.mean * scale, unit)],
      ['Maximum', reading(report.statistics.maximum * scale, unit)],
    ]}/>
    {faces && density ? <>
      {axis !== null && faces.values.length > 1 && (
        <XYChart active={active} select={select} unit={unit} logarithmic={false} markSamples separateMarkers
          argument={'XY'[axis]} argumentUnit={axisUnit} label={label + ' at wall face centres'}
          series={[{ label, samples: faces.centre_m.map((coordinates, i) =>
            ({ coordinate: coordinates[axis] * axisScale, value: density.values[i] })) }]} />
      )}
      {mesh && <FacePicker mesh={mesh} density={density} selected={none} orientTo={pose}
        focus={position + 1}
        highlight={id => setHover(id === undefined ? undefined : id - 1)}
        toggle={id => select(id - 1)} />}
      <div className="engineering-actions">
        <button type="button" disabled={active === 0} onClick={() => select(active - 1)}>Previous face</button>
        <button type="button" disabled={active + 1 === faces.values.length} onClick={() => select(active + 1)}>Next face</button>
        <button type="button" onClick={locateMaximum}>Locate maximum</button>
      </div>
      <PropertyFacts rows={[
        ['Native face', String(faces.native_face[position])],
        [`Centre (${distanceUnit})`, point!.slice(0, axis === null ? 3 : 2).map(x => describe(x * distanceScale)).join(', ')],
        [label, reading(density.values[position], unit)],
        ['Face measure', reading(faces.measure[position], measure)],
        ['Tangential traction (Pa)', faces.traction_Pa[position].map(describe).join(', ')],
      ]}/>
    </> : <p>Wall face maps support up to 24,000 faces per selected wall. The statistics cover the full wall.</p>}
    <p>{report.method}</p>
  </>
}
