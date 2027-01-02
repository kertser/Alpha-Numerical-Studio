import { useEffect, useMemo, useRef, useState } from 'react'
import type { AnalysisRun, WallAnalysis as Query } from '../../experiments/p2/contracts'
import { explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { facePose, type FaceMesh, type Pose } from './faceMap'
import { FacePicker } from './FacePicker'
import { chartScale } from './fieldCatalogue'
import { describe, reading, XYChart } from './ScientificChart'
import type { WallReport } from './WallDiagnostics'

const none: number[] = []
export const wallQuantity = {
  shear: 'Wall shear magnitude',
  y_plus: 'Wall y⁺',
  friction_velocity: 'Friction velocity',
  skin_friction: 'Skin-friction magnitude',
}
export type WallAnalysisReport = {
  kind: 'wall'
  source: AnalysisRun
  method: string
  boundary: number
  label: string | null
  quantity: Query['quantity']
  unit: 'Pa' | '1' | 'm/s'
  density_kg_m3?: number
  reference_speed_m_s?: number
  reference_pressure_Pa?: number
  statistics: { minimum: number; mean: number; maximum: number }
  measure: number
  measure_unit: 'm' | 'm^2'
  band?: Query['band']
  face_hash: string
  utility_hash: string
  stress_hash?: string
  y_plus_hash?: string | null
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
  const speed = useRef<number | undefined>(undefined)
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
    {!!report.frames?.length && <EngineeringField label="Wall output">
      <select value={spec.history ? 'history' : spec.frame ?? 'final'} onChange={event => {
        const output = event.target.value
        change({ ...spec, history: output === 'history',
          frame: output === 'final' || output === 'history' ? undefined : Number(output),
          plot_scale: output === 'history' ? spec.plot_scale : undefined })
      }}>
        <option value="final">Final saved output</option>
        {report.frames.map(frame => <option key={frame.frame} value={frame.frame}>{describe(frame.time_s)} s</option>)}
        {report.frames.length > 1 && <option value="history">History · weighted mean</option>}
      </select>
    </EngineeringField>}
    <EngineeringField label="Wall boundary">
      <select value={spec.boundary} onChange={event => {
        const boundary = Number(event.target.value)
        const next = report.boundaries.find(row => row.boundary === boundary)
        if (next) change({ ...spec, boundary, quantity: spec.quantity === 'y_plus' && !next.y_plus ? 'shear' : spec.quantity })
      }}>
        {report.boundaries.map(row => <option key={row.boundary} value={row.boundary}>
          {row.label && row.label + ' · '}Boundary {row.boundary}
        </option>)}
      </select>
    </EngineeringField>
    <EngineeringField label="Quantity">
      <select value={spec.quantity} onChange={event => {
        const quantity = event.target.value as Query['quantity']
        if (spec.reference_speed_m_s != null) speed.current = spec.reference_speed_m_s
        change({ ...spec, quantity, reference_speed_m_s: quantity === 'skin_friction' ? speed.current : undefined })
      }}>
        <option value="shear">{wallQuantity.shear}</option>
        {wall?.y_plus && <option value="y_plus">{wallQuantity.y_plus}</option>}
        {!!report.density_kg_m3 && <>
          <option value="friction_velocity">{wallQuantity.friction_velocity}</option>
          <option value="skin_friction">{wallQuantity.skin_friction}</option>
        </>}
      </select>
    </EngineeringField>
    {spec.quantity === 'skin_friction' && <EngineeringField label="Reference speed (m/s)" stacked
      hint="Use a positive bulk or freestream speed. Density comes from the archived fluid.">
      <input type="number" step="any" min="0" max="1000000000" required value={spec.reference_speed_m_s ?? ''}
        onChange={event => change({ ...spec, reference_speed_m_s: event.target.value ? event.target.valueAsNumber : undefined })} />
    </EngineeringField>}
    <WallFaceBand key={spec.source.run + '/' + JSON.stringify(spec.band ?? null)}
      band={spec.band} planar={report.measure_unit === 'm'} change={band => change({ ...spec, band })} />
  </>
}

function WallFaceBand({ band, planar, change }: {
  band: Query['band']; planar: boolean; change: (band: Query['band']) => void
}) {
  const [axis, setAxis] = useState(band?.axis ?? 'x')
  const [lower, setLower] = useState(band?.lower_m?.toString() ?? '')
  const [upper, setUpper] = useState(band?.upper_m?.toString() ?? '')
  const low = Number(lower), high = Number(upper)
  const valid = lower.trim() && upper.trim() && Number.isFinite(low) && Number.isFinite(high) && low < high
  return <details open={band ? true : undefined}>
    <summary>{band ? `Face range · ${band.axis.toUpperCase()}` : 'Face range'}</summary>
    <EngineeringField label="Coordinate axis" hint="Keep faces whose original centre lies in the inclusive range.">
      <select value={axis} onChange={event => setAxis(event.target.value as typeof axis)}>
        <option value="x">X</option><option value="y">Y</option>{!planar && <option value="z">Z</option>}
      </select>
    </EngineeringField>
    <EngineeringField label="Lower coordinate (m)">
      <input type="number" step="any" value={lower} onChange={event => setLower(event.target.value)} />
    </EngineeringField>
    <EngineeringField label="Upper coordinate (m)">
      <input type="number" step="any" value={upper} onChange={event => setUpper(event.target.value)} />
    </EngineeringField>
    <div className="engineering-actions">
      <button type="button" disabled={!valid} onClick={() => change({ axis, lower_m: low, upper_m: high })}>Apply range</button>
      {band && <button type="button" onClick={() => change(undefined)}>Use whole wall</button>}
    </div>
  </details>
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
    if (mesh) setPose(facePose(mesh, index + 1))
  }
  return <>
    <PropertyFacts rows={[
      ['Wall', [report.label, `Boundary ${report.boundary}`].filter(Boolean).join(' · ')],
      ...(report.band ? [['Face centres along ' + report.band.axis.toUpperCase(),
        `${describe(report.band.lower_m)} to ${describe(report.band.upper_m)} m`]] as [string,string][] : []),
      ...(report.stress_hash ? [['Saved time', report.time_directory + ' s']] as [string,string][] : []),
      ['Measure', reading(report.measure, measure) + ` · ${report.count} faces`],
      ['Minimum', reading(report.statistics.minimum * scale, unit)],
      ['Weighted mean', reading(report.statistics.mean * scale, unit)],
      ['Maximum', reading(report.statistics.maximum * scale, unit)],
      ...(report.density_kg_m3 != null ? [['Archived density', reading(report.density_kg_m3, 'kg/m³')] as [string,string]] : []),
      ...(report.reference_speed_m_s != null ? [['Reference speed', reading(report.reference_speed_m_s, 'm/s')] as [string,string],
        ['Reference dynamic pressure', reading(report.reference_pressure_Pa!, 'Pa')] as [string,string]] : []),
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
    </> : <p>Wall face maps support up to 24,000 selected faces. The statistics cover the selected faces.</p>}
    <p>{report.method}</p>
  </>
}
