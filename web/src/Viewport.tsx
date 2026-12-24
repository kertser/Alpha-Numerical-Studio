import { useEffect, useRef, useState } from 'react'
import {
  Box,
  Camera as Capture,
  Eye,
  EyeOff,
  Focus,
  Minus,
  Plus,
  Rotate3D,
  Axis3d,
  Layers,
  Info,
  RefreshCcw,
} from 'lucide-react'
import type { Camera, Frame, Layer, Manifest, Style, Gesture, Renderer } from './scene'
import { palette } from './scene'
import { download, explain, type Client, type Evidence } from './api'

type Events = {
  picked: (id: number, epoch: number) => void
  onFrame: (f: Frame, m?: Manifest) => void
  error: (s: string) => void
  ready: () => void
}
// One outstanding render. Coalesce pointer motion, retain explicit operations.
class View implements Renderer {
  worker = new Worker(new URL('./render.worker.ts', import.meta.url), { type: 'module' })
  observer: ResizeObserver
  pending: Gesture[] = []
  size?: number[]
  dirty = false
  busy = false
  loaded = false
  disposed = false
  raw?: ArrayBuffer
  layer?: Layer
  style!: Style
  selected: number[] = []
  timer = 0
  constructor(
    public canvas: HTMLCanvasElement,
    public events: Events,
  ) {
    this.worker.onmessage = ({ data }) => {
      if (this.disposed) return
      if (data.error) return events.error(data.error)
      if (data.ready) {
        clearTimeout(this.timer)
        events.ready()
        return
      }
      this.busy = false
      if (!this.raw) {
        if (data.frame) events.onFrame(data.frame, data.manifest)
        if (data.pick !== undefined) events.picked(data.pick, data.epoch)
      }
      this.flush()
    }
    this.worker.onerror = (e) => events.error(e.message || 'Renderer worker unavailable')
    const off = canvas.transferControlToOffscreen()
    this.worker.postMessage({ canvas: off }, [off])
    this.timer = window.setTimeout(() => events.error('Renderer startup timed out'), 30000)
    this.observer = new ResizeObserver(this.measure)
    this.observer.observe(canvas)
    window.addEventListener('resize', this.measure)
  }
  measure = () => {
    const { width, height } = this.canvas.getBoundingClientRect()
    if (width < 2 || height < 2) return
    const scale = Math.min(
      devicePixelRatio,
      4096 / width,
      4096 / height,
      Math.sqrt(6000000 / (width * height)),
    )
    this.size = [Math.round(width * scale), Math.round(height * scale)]
    this.flush()
  }
  load(raw: ArrayBuffer, layer: Layer) {
    this.raw = raw
    this.layer = layer
    this.loaded = true
    this.dirty = true
    this.flush()
  }
  gesture(g: Gesture) {
    const last = this.pending.at(-1)
    if (g.orbit && last?.orbit) last.orbit = last.orbit.map((x, i) => x + g.orbit![i])
    else if (g.pan && last?.pan) last.pan = last.pan.map((x, i) => x + g.pan![i])
    else if (g.zoom && last?.zoom) last.zoom *= g.zoom
    else this.pending.push(g)
    this.flush()
  }
  display(style: Style, faces: number[]) {
    this.style = style
    this.selected = faces
    this.dirty = true
    this.flush()
  }
  flush() {
    if (!this.loaded || this.busy || this.disposed || (!this.pending.length && !this.dirty && !this.size))
      return
    this.busy = true
    this.worker.postMessage(
      {
        gestures: this.pending,
        raw: this.raw,
        layer: this.layer,
        size: this.size,
        style: this.dirty ? this.style : undefined,
        selected: this.selected,
      },
      this.raw ? [this.raw] : [],
    )
    this.pending = []
    this.raw = undefined
    this.size = undefined
    this.dirty = false
  }
  dispose() {
    if (this.disposed) return
    this.disposed = true
    this.observer.disconnect()
    window.removeEventListener('resize', this.measure)
    clearTimeout(this.timer)
    this.worker.postMessage({ dispose: true })
    setTimeout(() => this.worker.terminate(), 350)
  }
}

type Props = {
  client: Client
  layer: Layer
  current: number
  selected: number[]
  epoch: { current: number }
  onScene: (m: Manifest) => void
  onPick: (m: Manifest, id: number) => void
  camera: { current: Camera | undefined }
  setCamera: (a: Camera) => void
  style: Style
  setStyle: (s: Style) => void
  record?: Evidence
  geometry: () => void
}
export const initialStyle: Style = { visible: true, edges: true, mode: 'Surface', axes: true }
export function Viewport(props: Props) {
  const { client, layer, current, selected, style, setStyle, record } = props
  const [instance, restart] = useState(0),
    [ready, setReady] = useState(false),
    [failure, setFailure] = useState(''),
    [frame, setFrame] = useState<Frame>(),
    [scene, setScene] = useState<Manifest>()
  const [info, setInfo] = useState(false)
  const canvas = useRef<HTMLCanvasElement>(null),
    view = useRef<View | null>(null),
    latest = useRef(props),
    manifest = useRef<Manifest | undefined>(undefined)
  latest.current = props
  const drag = useRef<{ x: number; y: number; pan: boolean; moved: boolean } | null>(null)
  useEffect(() => {
    function error(s: string) {
      setFailure(s)
      view.current?.dispose()
    }
    try {
      view.current = new View(canvas.current!, {
        ready: () => setReady(true),
        error,
        picked: (id, epoch) => {
          const a = manifest.current,
            p = latest.current
          if (
            a &&
            a.run === p.layer.run &&
            a.revision === p.layer.revision &&
            p.epoch.current === epoch &&
            document.activeElement === canvas.current
          )
            p.onPick(a, id)
        },
        onFrame: (f, m) => {
          if (m && m.revision === latest.current.layer.revision && m.run === latest.current.layer.run) {
            manifest.current = m
            latest.current.onScene(m)
            setScene(m)
          }
          const a = manifest.current,
            p = latest.current
          if (!a || a.run !== p.layer.run || a.revision !== p.layer.revision) return
          setFrame(f)
          p.setCamera(f.camera)
          if (f.png) download(f.png, 'studio-r' + a.revision + '-' + (a.run || 'cad') + '.png')
        },
      })
    } catch (e) {
      error(explain(e))
    }
    return () => view.current?.dispose()
  }, [instance])
  const key = layer.run || 'cad' + layer.revision
  useEffect(() => {
    if (!ready) return
    let live = true
    setScene(undefined)
    manifest.current = undefined
    client
      .scene(layer)
      .then((raw) => {
        if (!live) return
        const c = latest.current.camera.current,
          v = view.current!
        v.loaded = false
        v.pending = []
        v.gesture(c ? { restore: c } : { orient: 'Iso', project: true })
        v.display(latest.current.style, latest.current.selected)
        v.load(raw, layer)
      })
      .catch((e) => {
        if (live) setFailure(explain(e))
      })
    return () => {
      live = false
    }
  }, [ready, key])
  useEffect(() => {
    view.current?.display(style, selected)
  }, [style, selected.join(','), instance])
  function send(g: Gesture) {
    view.current?.gesture(g)
  }
  const loaded = scene && scene.run === layer.run && scene.revision === layer.revision && !failure
  const mode = style.mode === 'Temperature' && record
  const values = record?.values
  const change = (s: Partial<Style>) => setStyle({ ...style, ...s })
  const scale = Math.max(...(frame?.axis.map((a) => Math.hypot(a[0], a[1])) || [1]))
  return (
    <>
      <div className="toolbar">
        <select
          aria-label="Representation"
          value={style.mode}
          onChange={(e) => change({ mode: e.target.value as Style['mode'] })}
        >
          <option>Surface</option>
          <option>Mesh</option>
          <option>Wire</option>
          {record && <option>Temperature</option>}
        </select>
        <button title="Fit (F)" onClick={() => send({ orient: 'Fit' })}>
          <Focus />
        </button>
        <button title="Zoom in (+)" onClick={() => send({ zoom: 1.2 })}>
          <Plus />
        </button>
        <button title="Zoom out (-)" onClick={() => send({ zoom: 1 / 1.2 })}>
          <Minus />
        </button>
        {['Iso', 'XY', 'YZ', 'ZX'].map((orient) => (
          <button key={orient} onClick={() => send({ orient })}>
            {orient}
          </button>
        ))}
        <button title="Switch projection" onClick={() => send({ project: !frame?.camera.parallel })}>
          <Box />
          {frame?.camera.parallel ? 'Ortho' : 'Perspective'}
        </button>
        <button
          title="Toggle outlines"
          aria-pressed={style.edges}
          onClick={() => change({ edges: !style.edges })}
        >
          <Layers />
        </button>
        <button title="Show axes" aria-pressed={style.axes} onClick={() => change({ axes: !style.axes })}>
          <Axis3d />
        </button>
        <button title="Show or hide object" onClick={() => change({ visible: !style.visible })}>
          {style.visible ? <Eye /> : <EyeOff />}
        </button>
        <button
          title="Save viewport PNG without overlays"
          disabled={!loaded}
          onClick={() => send({ snapshot: true })}
        >
          <Capture />
        </button>
        <button title="Graphics diagnostics" onClick={() => setInfo(!info)}>
          <Info />
        </button>
      </div>
      <div className="stage">
        <canvas
          key={instance}
          ref={canvas}
          data-heap={frame?.heap}
          data-camera={JSON.stringify(frame?.camera)}
          data-draws={frame?.draws}
          data-render-ms={frame?.ms}
          data-pixels={frame?.pixels.join('x')}
          data-disk={JSON.stringify(frame?.disk)}
          tabIndex={0}
          aria-label="Engineering view. Arrows orbit, Shift arrows pan, plus or minus zoom, F fits."
          onContextMenu={(e) => e.preventDefault()}
          onKeyDown={(e) => {
            const k = e.key,
              x = k === 'ArrowLeft' ? -1 : k === 'ArrowRight' ? 1 : 0,
              y = k === 'ArrowUp' ? -1 : k === 'ArrowDown' ? 1 : 0
            if (x || y) {
              e.preventDefault()
              send(e.shiftKey ? { pan: [x * 0.05, y * 0.05] } : { orbit: [x * 8, y * 8] })
            }
            if (k === '+' || k === '=' || k === '-') send({ zoom: k === '-' ? 1 / 1.15 : 1.15 })
            if (k.toLowerCase() === 'f') send({ orient: 'Fit' })
          }}
          onWheel={(e) => {
            if (!e.ctrlKey) send({ zoom: Math.exp(-Math.max(-200, Math.min(200, e.deltaY)) * 0.001) })
          }}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId)
            drag.current = { x: e.clientX, y: e.clientY, pan: e.button !== 0 || e.shiftKey, moved: false }
          }}
          onPointerMove={(e) => {
            const d = drag.current
            if (!d) return
            const x = e.clientX - d.x,
              y = e.clientY - d.y
            if (!d.moved && Math.hypot(x, y) < 4) return
            d.moved = true
            d.x = e.clientX
            d.y = e.clientY
            send(
              d.pan
                ? { pan: [x / e.currentTarget.clientWidth, y / e.currentTarget.clientHeight] }
                : { orbit: [-0.35 * x, 0.35 * y] },
            )
          }}
          onPointerCancel={() => (drag.current = null)}
          onPointerUp={(e) => {
            const d = drag.current
            drag.current = null
            if (loaded && d && !d.moved && !d.pan && layer.revision === current && style.mode !== 'Wire') {
              const b = e.currentTarget.getBoundingClientRect()
              send({
                epoch: ++latest.current.epoch.current,
                pick: [(e.clientX - b.x) / b.width, (e.clientY - b.y) / b.height],
              })
            }
          }}
        />
        {!loaded ? (
          <div className="cover">
            {failure ? (
              <>
                <b>Graphics unavailable</b>
                <span>{failure}</span>
                <button
                  onClick={() => {
                    setReady(false)
                    setFailure('')
                    setScene(undefined)
                    restart(instance + 1)
                  }}
                >
                  <RefreshCcw /> Rebuild view
                </button>
              </>
            ) : (
              <>
                <Rotate3D />
                {ready ? 'Preparing surface…' : 'Starting VTK · WebGL2…'}
              </>
            )}
          </div>
        ) : (
          <>
            <div className="caption">
              <b>
                {mode ? 'Temperature · T' : layer.run ? 'Quadratic mesh' : 'Geometry'}{' '}
                {layer.revision !== current ? '· Historical' : ''}
              </b>
              <span>
                r{layer.revision} {layer.run ? '· ' + layer.run.slice(0, 8) : ''} · {scene.representation}
              </span>
            </div>
            {mode && values && (
              <div className="legend">
                K
                <div
                  className="scale"
                  style={{ background: 'linear-gradient(to top,' + palette.join(',') + ')' }}
                />
                {Array.from({ length: 5 }, (_, i) => (
                  <span key={i} style={{ top: 25 * i + '%' }}>
                    {(values.maximum - ((values.maximum - values.minimum) * i) / 4).toFixed(2)}
                  </span>
                ))}
              </div>
            )}
            {frame && style.axes && (
              <svg className="axes" viewBox="-48 -48 96 96">
                {frame.axis.map(([x, y], i) => (
                  <g key={i} fill={['#b8443e', '#007558', '#335abe'][i]}>
                    <line
                      x1="0"
                      y1="0"
                      x2={(x * 30) / scale}
                      y2={(-y * 30) / scale}
                      stroke={['#b8443e', '#007558', '#335abe'][i]}
                      strokeWidth={2}
                    />
                    <text textAnchor="middle" x={(x * 39) / scale} y={4 - (y * 39) / scale}>
                      {'XYZ'[i]}
                    </text>
                  </g>
                ))}
              </svg>
            )}
            {info && frame && (
              <div className="gfx">
                {frame.window} · {frame.gl} · {frame.driver}
                <br />
                {frame.pixels.join(' × ')} px · {scene.triangles.toLocaleString()} triangles · Wasm{' '}
                {frame.heap / 1048576} MiB · last render {frame.ms.toFixed()} ms
                <br />
                Hardware unqualified · WebGPU disabled · Display only
              </div>
            )}
          </>
        )}
      </div>
      <div className="viewfoot">
        {layer.run && <button onClick={props.geometry}>Current CAD</button>}
        <span>
          {selected.length
            ? 'Boundary ' + selected.join(', ')
            : 'Drag to orbit · Right drag to pan · Wheel to zoom'}
        </span>
        <span>{loaded ? 'WebGL2 · Preview' : 'Manual controls available'}</span>
      </div>
    </>
  )
}
