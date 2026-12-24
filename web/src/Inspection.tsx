import { useRef, useState } from 'react'
import { Bookmark, FlipVertical2, Slice, X } from 'lucide-react'
import { projectPoints, type Plane } from './selection'
import type { Camera, Frame, Gesture, Style } from './scene'
import type { CadBuild } from '../../experiments/p2/contracts'

type Section = Plane & { enabled: boolean }
type BookmarkView = {
  name: string
  component: string
  camera: Camera
  section?: Section
  mode: Style['mode']
  edges: boolean
  revision: number
}
export type InspectionState = { sections: Record<string, Section>; bookmarks: BookmarkView[] }
function vector(v: number[]) {
  return Array.isArray(v) && v.length === 3 && v.every((x) => Number.isFinite(x) && Math.abs(x) < 1e18)
}
function valid(s: Section) {
  return (
    s &&
    vector(s.normal) &&
    Math.abs(Math.hypot(...s.normal) - 1) < 1e-8 &&
    Number.isFinite(s.offset) &&
    Math.abs(s.offset) < 1e18 &&
    (s.open === undefined || typeof s.open === 'boolean') &&
    [s.flip, s.guide, s.enabled].every((x) => typeof x === 'boolean')
  )
}
export function restoreInspection(raw: unknown): InspectionState {
  const empty = { sections: {}, bookmarks: [] }
  try {
    const { sections, bookmarks } = raw as InspectionState
    const keys = Object.keys(sections)
    if (
      keys.length > 9 ||
      keys.some((id) => (id !== 'combined' && !/^[a-f0-9]{32}$/.test(id)) || !valid(sections[id]))
    )
      return empty
    if (
      !Array.isArray(bookmarks) ||
      bookmarks.length > 8 ||
      bookmarks.some((b) => {
        const c = b.camera
        return (
          typeof b.name !== 'string' ||
          b.name.length > 32 ||
          !Number.isSafeInteger(b.revision) ||
          !['Surface', 'Interfaces', 'Mesh', 'Wire'].includes(b.mode) ||
          typeof b.edges !== 'boolean' ||
          (b.section && !valid(b.section)) ||
          ![c.position, c.target, c.up].every(vector) ||
          !(
            c.scale > 0 &&
            c.scale < 1e18 &&
            c.angle > 0 &&
            c.angle < 180 &&
            typeof c.parallel === 'boolean'
          ) ||
          !Math.hypot(
            ...cross(
              c.position.map((x, i) => x - c.target[i]),
              c.up,
            ),
          )
        )
      })
    )
      return empty
    return { sections, bookmarks }
  } catch {
    return empty
  }
}
const cross = ([a, b, c]: number[], [x, y, z]: number[]) => [b * z - c * y, c * x - a * z, a * y - b * x]
const unit = (v: number[]) => v.map((x) => x / Math.hypot(...v))
const axes = { XY: [0, 0, 1], YZ: [1, 0, 0], XZ: [0, 1, 0] }
export function boundsOf(builds: CadBuild[]) {
  const boxes = builds.flatMap((b) => b.entities.boundary.map((e) => e.bounds.map((x) => x * b.scale)))
  return Array.from({ length: 6 }, (_, i) => (i < 3 ? Math.min : Math.max)(...boxes.map((b) => b[i])))
}
function range(bounds: number[], n: number[]) {
  return [0, 3].map((k) => n.reduce((v, x, i) => v + x * bounds[i + (x >= 0 ? k : 3 - k)], 0))
}
function initial(b: number[], normal = axes.XY): Section {
  const [low, high] = range(b, normal)
  return { normal, offset: (low + high) / 2, flip: false, guide: true, enabled: true }
}
export function Guide({
  frame,
  bounds,
  plane,
  change,
}: {
  frame: Frame
  bounds: number[]
  plane: Plane
  change: (offset: number) => void
}) {
  const drag = useRef<{ y: number; offset: number; step: number } | null>(null)
  const [low, high] = range(bounds, plane.normal)
  const n = plane.normal
  const u = unit(cross(n, Math.abs(n[2]) > 0.9 ? axes.XZ : axes.XY)),
    v = cross(n, u)
  const center = n.map((x, i) => (bounds[i] + bounds[i + 3]) / 2 + x * (plane.offset - (low + high) / 2))
  const size = (vec: number[]) => {
    const [a, b] = range(bounds, vec)
    return 0.61 * (b - a)
  }
  const a = size(u),
    b = size(v)
  const corners = [
    [-1, -1],
    [1, -1],
    [1, 1],
    [-1, 1],
    [0, 0],
  ].flatMap(([s, t]) => center.map((x, i) => x + s * u[i] * a + t * v[i] * b))
  let uv: Float64Array
  try {
    uv = projectPoints(new Float64Array(corners), frame.camera, frame.pixels[0] / frame.pixels[1])
  } catch {
    return null
  }
  return (
    <>
      <svg className="planeGuide" viewBox="0 0 1 1" preserveAspectRatio="none">
        <polygon points={Array.from(uv.slice(0, 8)).join(' ')} vectorEffect="non-scaling-stroke" />
      </svg>
      <button
        className="planeHandle"
        aria-label="Drag section vertically"
        title="Drag vertically or use ↑ ↓ to offset the plane"
        style={{ left: uv[8] * 100 + '%', top: uv[9] * 100 + '%' }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = {
            y: e.clientY,
            offset: plane.offset,
            step: (high - low) / e.currentTarget.parentElement!.clientHeight,
          }
        }}
        onPointerMove={(e) => {
          const d = drag.current
          if (d) change(Math.min(high, Math.max(low, d.offset + (d.y - e.clientY) * d.step)))
        }}
        onLostPointerCapture={() => (drag.current = null)}
        onKeyDown={(e) => {
          if (['ArrowUp', 'ArrowDown'].includes(e.key)) {
            e.preventDefault()
            change(plane.offset + (high - low) * (e.key === 'ArrowUp' ? 0.01 : -0.01))
          }
        }}
      >
        ↕
      </button>
    </>
  )
}
function Numeric({ label, value, change }: { label: string; value: number; change: (x: number) => void }) {
  const [text, edit] = useState<string>()
  return (
    <input
      type="number"
      aria-label={label}
      step="any"
      value={text ?? Number(value.toPrecision(12))}
      onChange={(e) => edit(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter') e.currentTarget.blur()
        if (e.key === 'Escape') {
          edit(undefined)
          e.stopPropagation()
        }
      }}
      onBlur={() => {
        if (text?.trim() && Number.isFinite(+text) && Math.abs(+text) < 1e15) change(+text)
        edit(undefined)
      }}
    />
  )
}
export function Inspection({
  build,
  scope,
  tab,
  open,
  bounds,
  inspection,
  save,
  style,
  apply,
  camera,
  send,
  face,
  children,
}: {
  build: CadBuild
  scope: string
  tab: string
  open: (name: string) => void
  bounds: number[]
  inspection: InspectionState
  save: (s: InspectionState) => void
  style: Style
  apply: (s: Style) => void
  camera: { current?: Camera }
  send: (g: Gesture) => void
  face?: number[]
  children?: React.ReactNode
}) {
  const [name, rename] = useState('')
  const { sections, bookmarks } = inspection
  const { component: id, unit: label, scale } = build
  const s = sections[scope] || { ...initial(bounds), enabled: false }
  const [low, high] = range(bounds, s.normal)
  const set = (next: Partial<Section>) =>
    save({ ...inspection, sections: { ...sections, [scope]: { ...s, ...next } } })
  const [nx, ny, nz] = s.normal
  const az = Math.atan2(ny, nx),
    el = Math.asin(Math.min(1, Math.max(-1, nz)))
  const turn = (a: number, e: number) =>
    set(initial(bounds, [Math.cos(a) * Math.cos(e), Math.sin(a) * Math.cos(e), Math.sin(e)]))
  const own = bookmarks.filter((b) => b.component === id)
  const same = (b: BookmarkView) => b.component === id && b.name === name.trim()
  return (
    <div className="inspection">
      <div className="lensBar">
        {build.dimension === 3 && (
          <button
            aria-label="Section view"
            title="Display section · filled or open"
            aria-pressed={s.enabled}
            onClick={() => {
              if (!s.enabled) set({ enabled: true })
              open(tab === 'section' ? '' : 'section')
            }}
          >
            <Slice />
            Section
          </button>
        )}
        <button
          aria-label="Camera views"
          title="Views and projection"
          aria-pressed={tab === 'views'}
          onClick={() => open(tab === 'views' ? '' : 'views')}
        >
          <Bookmark />
          Views
        </button>
      </div>
      {tab && (
        <div className="lensPanel">
          <header>
            <strong>{tab === 'section' ? 'Section view' : 'Camera views'}</strong>
            <button aria-label="Close view controls" onClick={() => open('')}>
              <X />
            </button>
          </header>
          {tab === 'section' ? (
            <>
              <div className="row">
                {Object.entries(axes).map(([key, n]) => (
                  <button
                    key={key}
                    aria-pressed={n.join() === s.normal.join()}
                    onClick={() => set(initial(bounds, n))}
                  >
                    {key}
                  </button>
                ))}
                <button
                  title="Invert clipping side"
                  aria-label="Invert clipping side"
                  aria-pressed={s.flip}
                  onClick={() => set({ flip: !s.flip })}
                >
                  <FlipVertical2 />
                </button>
              </div>
              <label>
                Offset · {label}
                <Numeric
                  label="Section offset"
                  value={s.offset / scale}
                  change={(x) => set({ offset: x * scale })}
                />
              </label>
              <input
                aria-label="Section position"
                type="range"
                min={low}
                max={high}
                step="any"
                value={s.offset}
                onChange={(e) => set({ offset: +e.target.value })}
              />
              <details>
                <summary>Plane normal · degrees</summary>
                <label>
                  Azimuth
                  <Numeric
                    label="Azimuth"
                    value={(az * 180) / Math.PI}
                    change={(x) => turn((x * Math.PI) / 180, el)}
                  />
                </label>
                <label>
                  Elevation
                  <Numeric
                    label="Elevation"
                    value={(el * 180) / Math.PI}
                    change={(x) => turn(az, (Math.min(90, Math.max(-90, x)) * Math.PI) / 180)}
                  />
                </label>
              </details>
              <div className="row">
                <label>
                  <input type="checkbox" checked={s.guide} onChange={() => set({ guide: !s.guide })} />
                  Guide
                </label>
                <button aria-pressed={s.enabled} onClick={() => set({ enabled: !s.enabled })}>
                  {s.enabled ? 'Disable section' : 'Enable section'}
                </button>
              </div>
              <label>
                Cut surface
                <select
                  aria-label="Cut surface"
                  value={s.open ? 'open' : 'filled'}
                  onChange={(e) => set({ open: e.target.value === 'open' })}
                >
                  <option value="filled">Material fill</option>
                  <option value="open">Open clip</option>
                </select>
              </label>
              <small>Display only · tessellation · {s.flip ? '−' : '+'} side</small>
            </>
          ) : (
            <>
              {children}
              <div className="row">
                {['X', 'Y', 'Z'].map((k, i) => (
                  <span key={k}>
                    {[1, -1].map((x) => (
                      <button
                        key={x}
                        onClick={() => send({ direction: axes.XY.map((_, j) => (i === j ? x : 0)) })}
                      >
                        {x > 0 ? '+' : '−'}
                        {k}
                      </button>
                    ))}
                  </span>
                ))}
              </div>
              {face?.length === 3 && (
                <button onClick={() => send({ direction: unit(face) })}>Normal to face</button>
              )}
              <label>
                Name
                <input
                  aria-label="View name"
                  maxLength={32}
                  placeholder="Detail"
                  value={name}
                  onChange={(e) => rename(e.target.value)}
                />
              </label>
              <button
                disabled={!name.trim() || bookmarks.length >= 8 || bookmarks.some(same)}
                onClick={() => {
                  if (camera.current) {
                    save({
                      ...inspection,
                      bookmarks: [
                        ...bookmarks,
                        {
                          component: id,
                          name: name.trim(),
                          revision: build.revision,
                          mode: style.mode,
                          edges: style.edges,
                          camera: camera.current,
                          section: sections[scope],
                        },
                      ],
                    })
                    rename('')
                  }
                }}
              >
                Save view
              </button>
              {own.map((b) => (
                <div className="row" key={b.name}>
                  <button
                    title="Restore camera and display settings"
                    onClick={() => {
                      set(b.section || { enabled: false })
                      apply({ ...style, mode: b.mode, edges: b.edges })
                      send({ restore: b.camera })
                    }}
                  >
                    {b.name} · r{b.revision}
                  </button>
                  <button
                    aria-label={'Forget ' + b.name}
                    onClick={() => save({ ...inspection, bookmarks: bookmarks.filter((x) => x !== b) })}
                  >
                    <X />
                  </button>
                </div>
              ))}
              <small>Pose, projection, display and section · current geometry</small>
            </>
          )}
        </div>
      )}
    </div>
  )
}
