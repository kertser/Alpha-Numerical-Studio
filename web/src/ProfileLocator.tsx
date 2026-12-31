import { createContext, useContext, useLayoutEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from 'react'
import type { Profile, SeriesReport } from './analysisReport'
import { sameQuantity, fieldTitle, type FieldSource, type Frame } from './scene'
import { projectPoints } from './selection'

type Trace = { source: Profile['source']; samples: Pick<Profile['samples'][number], 'xyz_m' | 'value'>[] }
type Reading = { profile: Trace; index: number }

// Only the overlay subscribes to cursor movement. The VTK scene and the
// workbench layout stay mounted and do not receive a new render request.
function profileCursor() {
  let reading: Reading | undefined
  const observers = new Set<() => void>()
  return {
    read: () => reading,
    subscribe(callback: () => void) {
      observers.add(callback)
      return () => { observers.delete(callback) }
    },
    set(next?: Reading) {
      if (next?.profile === reading?.profile && next?.index === reading?.index) return
      reading = next
      for (const notify of observers) notify()
    },
  }
}

const Link = createContext<ReturnType<typeof profileCursor> | null>(null)
const Target = createContext<FieldSource | undefined>(undefined)

export function ProfileLink({ children, source }: { children: ReactNode; source?: FieldSource }) {
  const [link] = useState(profileCursor)
  return <Link.Provider value={link}><Target.Provider value={source}>{children}</Target.Provider></Link.Provider>
}

function matches(profile: Trace, target?: FieldSource) {
  const s = profile.source
  return target && "study" in s.quantity && s.project === target.project && s.run === target.run && s.revision === target.revision &&
    s.artifact === target.artifact && s.mesh_hash === target.mesh_hash && s.quantity.frame === target.quantity.frame &&
    s.quantity.study === target.quantity.study && s.quantity.configuration === 'undeformed' &&
    target.quantity.configuration === 'undeformed'
}

export function ShowField({ source, show, label = 'Show field' }: {
  source: Profile['source']; show: (source: FieldSource) => void; label?: string
}) {
  const displayed = useContext(Target)
  if (!('study' in source.quantity) || !source.evaluation || source.quantity.field !== 'nodal') return null
  const target = source as FieldSource
  const current = displayed && displayed.run === target.run && displayed.artifact === target.artifact &&
    displayed.revision === target.revision && sameQuantity(displayed, target)
  return <button type="button" disabled={!!current} title={fieldTitle(target) + ' · r' + target.revision}
    onClick={() => show(target)}>{label}</button>
}

export function LocateSample({ profile: primary, reference, index }: Reading & { reference?: Profile }) {
  const link = useContext(Link)
  const source = useContext(Target)
  const profile = reference && matches(reference, source) && !matches(primary, source) ? reference : primary
  const [shown, show] = useState(true)
  const available = !!matches(profile, source)
  useLayoutEffect(() => {
    link?.set(shown && available ? { profile, index } : undefined)
  }, [link, profile, index, shown, available])
  useLayoutEffect(() => () => link?.set(), [link])
  if (!available || !link) return null
  return <label title="Project the sampled path through the model on the reference mesh. Hidden portions remain visible.">
    <input type="checkbox" checked={shown} onChange={e => show(e.target.checked)} /> {profile.samples.length === 1 ? 'Locate point' : 'Project path'}{reference && (profile === reference ? ' B' : ' A')}
  </label>
}

export function LocateHistoryPoint({ report }: { report: SeriesReport }) {
  const target = useContext(Target)
  const point = useMemo(() => {
    const sample = report.samples.find(row => row.frame === target?.quantity.frame)
    if (!sample?.source || sample.value === null || !report.xyz_m) return
    return { source: sample.source, samples: [{ xyz_m: report.xyz_m, value: sample.value }] }
  }, [report, target])
  return point ? <LocateSample profile={point} index={0} /> : null
}

const subscribeNone = () => () => {}
const noReading = () => undefined

export function ProfileOverlay({ frame, source }: { frame: Frame; source: FieldSource }) {
  const link = useContext(Link)
  const cursor = useSyncExternalStore(link?.subscribe ?? subscribeNone, link?.read ?? noReading)
  const profile = cursor?.profile
  const [width, height] = frame.pixels
  const data = useMemo(() => {
    if (!profile || !matches(profile, source) || !width || !height) return
    const xyz = new Float64Array(profile.samples.flatMap(row => row.xyz_m))
    let points: Float64Array
    try {
      points = projectPoints(xyz, frame.camera, width / height)
    } catch {
      return // A point is behind the perspective camera.
    }
    if (!points.every(Number.isFinite)) return
    const xy = profile.samples.map((sample, i) => sample.value === null ? null :
      { x: points[2*i]*width, y: points[2*i+1]*height })
    const line = xy.map((p,i) => p ? (xy[i-1] ? 'L' : 'M') + p.x + ' ' + p.y : '').join(' ')
    return { xy, line }
  }, [profile, source, width, height, frame.camera])
  if (!data || !cursor) return null
  const point = data.xy[cursor.index]
  return <svg aria-hidden="true" className="profile-overlay" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
    <path d={data.line} stroke="#16334c" strokeWidth="3.5" vectorEffect="non-scaling-stroke"/>
    <path d={data.line} stroke="white" strokeWidth="1.6" strokeDasharray="5 3" vectorEffect="non-scaling-stroke"/>
    {point && <circle cx={point.x} cy={point.y} r={6 * window.devicePixelRatio} stroke="#162d44"
      strokeWidth="2" vectorEffect="non-scaling-stroke" fill="#ffce48"/>}
  </svg>
}
