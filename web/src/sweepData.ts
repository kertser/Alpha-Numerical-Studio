import type { FieldSource } from './scene'
import type { SweepPointProbe } from '../../experiments/p2/contracts'
import type { LengthUnit } from './CoordinateFields'

export type Measure = { name: string; unit: string; value: number }
export type ProbeField = { field: string; unit: string; dimension: number; options: SweepPointProbe['quantity'][] }
export type Case = {
  index: number; parameters: Record<string, string>; si?: Record<string, number>
  status: string; run?: string; repair?: number; artifact?: string; method?: string
  source?: FieldSource
  measures: Measure[]
  probe_checksum?: string; probe_mesh?: string; probe_issue?: 'field-unavailable' | 'outside-mesh'
}
export type ResponseData = {
  axes: { name: string; unit: string }[]
  mode: 'cartesian' | 'paired'
  points: Case[]
  coordinates_s?: number[]; time_s?: number | null
  frequencies_Hz?: number[]; frequency_Hz?: number | null
  probe_fields?: ProbeField[]; probe?: SweepPointProbe; probe_measure?: Pick<Measure, 'name' | 'unit'>
}
export type SweepView = {
  revision: number; study: string; metric?: string; axis?: string; index?: number; open: boolean
  time_s?: number; frequency_Hz?: number
  probe?: SweepPointProbe
  probe_unit?: LengthUnit
}

export function key(m: Pick<Measure, 'name' | 'unit'>) {
  return JSON.stringify([m.name, m.unit])
}

export function slices(data: ResponseData, axis: string, metric: string) {
  const groups = new Map<string, { point: Case; value: number; coordinate: number }[]>()
  const fixed = data.mode === 'cartesian' ? data.axes.filter(a => a.name !== axis) : []
  for (const point of data.points) {
    const measure = point.measures.find(m => key(m) === metric)
    if (!measure || !point.si || !Number.isFinite(measure.value)) continue
    const coordinate = axis ? point.si[axis] : point.index + 1
    if (!Number.isFinite(coordinate)) continue
    const label = axis ? fixed.map(a => a.name + ' = ' + point.si![a.name] + ' ' + a.unit).join(' · ') : ''
    const group = groups.get(label) ?? []
    group.push({ point, coordinate, value: measure.value })
    groups.set(label, group)
  }
  return [...groups].map(([label, rows]) => ({
    label, rows: rows.sort((a,b) => a.coordinate - b.coordinate),
    repeated: new Set(rows.map(r => r.coordinate)).size !== rows.length,
  }))
}

export function sweepCSV(data: ResponseData, view: SweepView, measure: Pick<Measure, 'name' | 'unit'>, project: string) {
  const cell = (v: string | number | undefined) => {
    if (typeof v === 'number') return String(v)
    if (v === undefined) return ''
    const text = /^[\s]*[=+@-]/.test(v) ? "'" + v : v
    return '"' + text.replaceAll('"', '""') + '"'
  }
  const probe = data.probe_measure && key(data.probe_measure) === key(measure) ? data.probe : undefined
  const header = ['project','revision','study','case','run','artifact','repair','status',
    ...(data.coordinates_s ? ['comparison time (s)', 'archived time (s)', 'frame', 'field hash'] : []),
    ...(data.frequencies_Hz ? ['comparison frequency (Hz)', 'archived frequency (Hz)', 'frame', 'field hash'] : []),
    ...(probe ? ['probe X (m)', 'probe Y (m)', 'probe Z (m)', 'probe field', 'probe quantity',
      'probe native field SHA-256', 'probe mesh SHA-256', 'probe frame', 'probe issue'] : []),
    ...data.axes.flatMap(a => [a.name + ' expression', a.name + ' (' + a.unit + ')']),
    measure.name + ' (' + measure.unit + ')','domain averaging method']
  return [header, ...data.points.map(p => {
    const selected = p.source?.quantity
    return [project, view.revision, view.study, p.index+1, p.run, p.artifact, p.repair, p.status,
      ...(data.coordinates_s ? [data.time_s ?? undefined, selected?.study === 'time' ? selected.time_s : undefined,
        selected?.frame, p.source?.field_hash] : []),
      ...(data.frequencies_Hz ? [data.frequency_Hz ?? undefined, selected?.study === 'freq' ? selected.frequency_Hz : undefined,
        selected?.frame, p.source?.field_hash] : []),
      ...(probe ? [...probe.xyz_m, probe.field, probe.quantity, p.probe_checksum, p.probe_mesh,
        p.probe_checksum ? selected?.frame ?? 0 : undefined, p.probe_issue] : []),
      ...data.axes.flatMap(a => [p.parameters[a.name], p.si?.[a.name]]),
      p.measures.find(m => key(m) === key(measure))?.value, p.method]
  })].map(row => row.map(cell).join(',')).join('\r\n')
}
