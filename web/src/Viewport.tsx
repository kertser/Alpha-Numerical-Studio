import { isQuality } from './meshQuality'
import { ProfileOverlay } from './ProfileLocator'
import { EmitterOverlay, type Emission } from './RegionGeometry'
import { chartScale } from './fieldCatalogue'
import { EngineeringDialog, ToolOptions } from './EngineeringForm'
import { fieldTitle, modeLabel } from './scene'
import { metricNames, sameMap, sameQuantity, sceneKey } from './scene'
import { Guide } from './Inspection'
import { cadCursor } from './cursors'
import { useDisplay } from './Display'
import { contextLabel } from './numbers'
import { eligible, fraction, type Filter, type Intent } from './selection'
import { useEffect, useLayoutEffect, useRef, useState, useImperativeHandle } from 'react'
import {
  Box,
  Camera as Capture,
  Eye,
  EyeOff,
  Ruler,
  BoxSelect,
  MousePointer2,
  ListChecks,
  Focus,
  Minus,
  Plus,
  Rotate3D,
  Axis3d,
  Layers,
  Ellipsis,
  Info,
  RefreshCcw,
} from 'lucide-react'
import type { Camera, Frame, FrameRequest, Layer, Manifest, Style, Gesture, Renderer } from './scene'
import { maps, transfer, colorLimits, type Palette } from './colors'
import { download, explain, type Client, type Evidence } from './api'
import { exportPlotFigure } from './figureExport'

type Events = {
  picked: (
    ids: number[],
    epoch: number,
    intent: Intent,
    box: boolean,
    window: boolean,
    hover?: number,
  ) => void
  selectionError: (s: string) => void
  onFrame: (f: Frame, m?: Manifest) => void
  error: (s: string) => void
  ready: () => void
}
// One outstanding render. Coalesce pointer motion, retain explicit operations.
class View implements Renderer {
  worker = new Worker(new URL('./render.worker.ts', import.meta.url), { type: 'module' })
  observer: ResizeObserver
  renderWindow: Window & typeof globalThis
  pending: Gesture[] = []
  size?: number[]
  pixelScale = 1
  lastSize = ''
  scheduled = 0
  dirty = false
  busy = false
  loaded = false
  disposed = false
  raw?: ArrayBuffer | true
  extra: { layer: Layer; raw: ArrayBuffer | true }[] = []
  resident = new Set<string>()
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
        if (data.selectionError) events.selectionError(data.selectionError)
        for (const p of data.picks || []) events.picked(p.ids, p.epoch, p.intent, p.box, p.window, p.hover)
      }
      this.flush()
    }
    this.worker.onerror = (e) => events.error(e.message || 'Renderer worker unavailable')
    const off = canvas.transferControlToOffscreen()
    this.worker.postMessage({ canvas: off }, [off])
    this.timer = window.setTimeout(() => events.error('Renderer startup timed out'), 110000)
    this.renderWindow = canvas.ownerDocument.defaultView ?? window
    this.observer = new this.renderWindow.ResizeObserver(this.measure)
    this.observer.observe(canvas)
    this.renderWindow.addEventListener('resize', this.measure)
    canvas.addEventListener('studio-graphics-window', this.move)
  }
  move = () => {
    const target = this.canvas.ownerDocument.defaultView
    if (this.disposed || !target || this.renderWindow === target) return
    this.renderWindow.cancelAnimationFrame(this.scheduled)
    this.scheduled = 0
    this.observer.disconnect()
    this.renderWindow.removeEventListener('resize', this.measure)
    this.renderWindow = target
    this.observer = new target.ResizeObserver(this.measure)
    this.observer.observe(this.canvas)
    target.addEventListener('resize', this.measure)
    this.lastSize = ''
    this.measure()
  }
  measure = () => {
    const { width, height } = this.canvas.getBoundingClientRect()
    if (width < 2 || height < 2) return
    const scale = Math.min(
      this.renderWindow.devicePixelRatio,
      4096 / width,
      4096 / height,
      Math.sqrt(6000000 / (width * height)),
    )
    const next = [Math.round(width * scale), Math.round(height * scale)]
    if (this.lastSize === next.join() && this.pixelScale === scale) return
    this.pixelScale = scale
    this.lastSize = next.join()
    this.size = next
    this.schedule()
  }
  schedule() {
    if (!this.scheduled)
      this.scheduled = this.renderWindow.requestAnimationFrame(() => {
        this.scheduled = 0
        this.flush()
      })
  }
  load(raw: ArrayBuffer | true, layer: Layer, extra: View['extra'] = []) {
    this.extra = extra
    this.raw = raw
    this.layer = layer
    this.loaded = true
    this.dirty = true
    this.flush()
  }
  gesture(g: Gesture) {
    // Retain at most the latest preselection behind a slow frame. Explicit picks always win.
    if (this.pending.at(-1)?.query?.hover !== undefined) this.pending.pop()
    const last = this.pending.at(-1)
    if (g.orbit && last?.orbit) last.orbit = last.orbit.map((x, i) => x + g.orbit![i])
    else if (g.pan && last?.pan) last.pan = last.pan.map((x, i) => x + g.pan![i])
    else if (g.zoom && last?.zoom) last.zoom *= g.zoom
    else this.pending.push(g)
    if (g.zoom || g.orbit || g.pan) this.schedule()
    else this.flush()
  }
  display(style: Style, faces: number[]) {
    if (
      this.style &&
      this.style.highlight === style.highlight &&
      this.style.hidden === style.hidden &&
      this.style.invisibleCurves === style.invisibleCurves &&
      this.style.muted === style.muted &&
      this.style.masks === style.masks &&
      this.style.plane === style.plane &&
      this.style.opacity === style.opacity &&
      this.style.toolFaces?.join() === style.toolFaces?.join() &&
      this.style.symbols === style.symbols &&
      this.style.symbolDensity === style.symbolDensity &&
      this.style.symbolScale === style.symbolScale &&
      this.style.symbolSizing === style.symbolSizing &&
      String(this.style.qualityFocus) === String(style.qualityFocus) &&
      this.style.symbolsThrough === style.symbolsThrough &&
      this.style.nodeLocation === style.nodeLocation &&
      this.style.particlePath === style.particlePath &&
      this.style.streamlines === style.streamlines &&
      this.style.mode === style.mode &&
      this.style.flow === style.flow &&
      this.style.volumeStyle === style.volumeStyle &&
      this.style.divisions === style.divisions &&
      this.style.contourLevels === style.contourLevels &&
      this.style.palette === style.palette &&
      this.style.centerK === style.centerK &&
      this.style.limits === style.limits &&
      this.style.edges === style.edges &&
      this.style.visible === style.visible &&
      this.selected.join() === faces.join()
    )
      return
    this.style = style
    this.selected = faces
    this.dirty = true
    this.flush()
  }
  flush() {
    if (!this.loaded || this.busy || this.disposed || (!this.pending.length && !this.dirty && !this.size))
      return
    this.busy = true
    if (this.raw)
      this.resident = new Set([this.layer!, ...this.extra.map((x) => x.layer)].map((l) => l.packet || ''))
    this.worker.postMessage(
      {
        extra: this.extra,
        gestures: this.pending,
        raw: this.raw,
        layer: this.layer,
        size: this.size,
        pixelScale: this.pixelScale,
        style: this.dirty ? this.style : undefined,
        selected: this.selected,
      },
      [this.raw, ...this.extra.map((x) => x.raw)].filter((x): x is ArrayBuffer => x instanceof ArrayBuffer),
    )
    this.pending = []
    this.extra = []
    this.raw = undefined
    this.size = undefined
    this.dirty = false
  }
  dispose() {
    if (this.disposed) return
    this.disposed = true
    this.renderWindow.cancelAnimationFrame(this.scheduled)
    this.observer.disconnect()
    this.renderWindow.removeEventListener('resize', this.measure)
    this.canvas.removeEventListener('studio-graphics-window', this.move)
    clearTimeout(this.timer)
    this.worker.postMessage({ dispose: true })
    setTimeout(() => this.worker.terminate(), 350)
  }
}

type Props = {
  cad?: {
    context: Layer[]
    overlay?: React.ReactNode
    bounds: number[]
    offset: (v: number) => void
    empty: boolean
    space: () => void
    commands: React.Ref<(g: Gesture) => boolean>
    prepare: (stage?: string) => void
    menu: (x: number, y: number) => void
    operand: string
    measure: () => void
    levels: string[]
    filter: (level: string) => void
    measuring: boolean
    measurement: string
    preview?: string
    through: boolean
    level: string
    selectedCount: number
    ids: number[]
    open: () => void
    pick: (hits: number[], intent: Intent, box: boolean, window: boolean) => void
    apply: (ids: number[], intent: Intent) => void
    hint: (hits: number[], intent: Intent) => string
    cycle: () => void
    local: boolean
  }
  client: Client
  layer: Layer
  current: number
  reviewedPick?: boolean
  selectionCaption?: string
  emitter?: Emission
  eligibleIds?: number[]
  selected: number[]
  epoch: { current: number }
  onScene: (m: Manifest) => void
  onRenderFailure?: (message: string) => void
  requestFrame?: FrameRequest
  seriesLimits?: [number, number]
  onPick: (m: Manifest, ids: number[], intent: Intent, reveal?: boolean) => void
  inspectOwner: (id: string) => void
  describeOwner: (id: string) => string
  camera: { current: Camera | undefined }
  setCamera: (a: Camera) => void
  style: Style
  setStyle: (s: Style) => void
  record?: Evidence | boolean
  geometry: () => void
  clearLocation?: () => void
  analyzePoint?: (xyz: [number, number, number], end?: [number, number, number]) => void
  saveThumbnail?: boolean
}
export const initialStyle: Style = { visible: true, edges: true, mode: 'Surface', axes: true }
function sameFrame(m: Manifest, layer: Layer) {
  return !!m.mirrored === !!layer.mirrored && sameMap(m.optical, layer.optical) && sameQuantity(m.source, layer.source)
}

export function Viewport(props: Props) {
  const displayUnits = useDisplay()
  const { client, layer, current, selected, style, setStyle, record } = props
  const field = layer.source?.quantity
  const thermal = !layer.optical && !layer.source?.difference && layer.source?.temporal?.statistic !== 'fluctuation' &&
    (!field || field.field === 'T' || field.unit === 'K')
  const title = layer.optical ? { incident: 'Incident irradiance', absorbed: 'Absorbed flux', escaped: 'Escaping flux',
    detector: 'Detector-weighted flux' }[layer.optical.quantity]
    : fieldTitle(layer.source)
  const unit = thermal ? displayUnits.unit : field?.unit ?? 'W/m²'
  const [instance, restart] = useState(0),
    [ready, setReady] = useState(false),
    [failure, setFailure] = useState(''),
    [frame, setFrame] = useState<Frame>(),
    [scene, setScene] = useState<Manifest>()
  const [info, setInfo] = useState(false)
  const [boxMode, boxTool] = useState(false),
    [list, showList] = useState(false),
    [filter, setFilter] = useState<Filter>('boundary'),
    [rectangle, outline] = useState<number[]>(),
    [warning, warn] = useState(''),
    [losses, countLoss] = useState(0)
  const [motion, cursor] = useState('')
  const [modifier, modify] = useState('')
  const wheel = useRef(0)
  const thumbnail = useRef('')
  const figure = useRef<{
    id: string
    key: string
    options: Parameters<typeof exportPlotFigure>[3]
  } | undefined>(undefined)
  useEffect(() => () => clearTimeout(wheel.current), [])
  const [hint, setHint] = useState('')
  const hover = useRef(0),
    timer = useRef(0)
  function leave() {
    hover.current++
    clearTimeout(timer.current)
    setHint('')
  }
  useEffect(() => {
    leave()
    return () => clearTimeout(timer.current)
  }, [
    props.cad?.level,
    props.cad?.through,
    layer.build,
    current,
    style.visible,
    style.mode,
    style.hidden,
    style.opacity,
    style.plane,
  ])
  const samples = useRef<number[]>([])
  const canvas = useRef<HTMLCanvasElement>(null),
    view = useRef<View | null>(null),
    latest = useRef(props),
    manifest = useRef<Manifest | undefined>(undefined)
  latest.current = props
  const menuPick = useRef<{ x: number; y: number; epoch: number } | null>(null)
  const drag = useRef<{
    x: number
    y: number
    pan: boolean
    moved: boolean
    box: boolean
    pixels?: string
    intent: Intent
    epoch: number
  } | null>(null)
  useEffect(() => {
    function error(s: string) {
      if (/context lost/i.test(s)) countLoss((n) => n + 1)
      latest.current.cad?.prepare()
      latest.current.onRenderFailure?.(s)
      setFailure(s)
      view.current?.dispose()
    }
    try {
      view.current = new View(canvas.current!, {
        ready: () => setReady(true),
        error,
        selectionError: warn,
        picked: (ids, epoch, intent, box, window, token) => {
          const a = manifest.current,
            p = latest.current
          if (
            a &&
            (!p.layer.build || a.build === p.layer.build) &&
            sameFrame(a, p.layer) && a.run === p.layer.run &&
            a.revision === p.layer.revision &&
            p.epoch.current === epoch &&
            (p.current === a.revision || p.reviewedPick)
          ) {
            if (token !== undefined) {
              if (p.cad && token === hover.current) setHint(p.cad.hint(ids, intent))
            } else if (canvas.current?.ownerDocument.activeElement === canvas.current) {
              p.cad ? p.cad.pick(ids, intent, box, window) : p.onPick(a, ids, intent, true)
              const at = menuPick.current
              menuPick.current = null
              if (at && at.epoch === epoch) p.cad?.menu(at.x, at.y)
            }
          }
        },
        onFrame: (f, m) => {
          if (
            m &&
            (!latest.current.layer.build || m.build === latest.current.layer.build) &&
            m.revision === latest.current.layer.revision &&
            sameFrame(m, latest.current.layer) && m.run === latest.current.layer.run
          ) {
            manifest.current = m
            latest.current.cad?.prepare()
            latest.current.onScene(m)
            setScene(m)
          }
          const a = manifest.current,
            p = latest.current
          const capture = figure.current && figure.current.id === f.captureId ? figure.current : undefined
          if (capture) figure.current = undefined
          if (
            !a ||
            !sameFrame(a, p.layer) || a.run !== p.layer.run ||
            a.revision !== p.layer.revision ||
            (p.layer.build && p.layer.build !== a.build)
          )
            return
          samples.current = [...samples.current.slice(-39), f.ms]
          setFrame(f)
          p.setCamera(f.camera)
          if (f.captureId) {
            if (capture && f.png && capture.key === sceneKey(p.layer)) {
              void exportPlotFigure(f.png, a, f, capture.options)
                .then(blob => download(blob, 'studio-figure-r' + a.revision + '-' + (a.run || 'result') + '.png'))
                .catch(err => warn(explain(err)))
            } else if (p.requestFrame?.id === f.captureId && p.requestFrame.index === a.source?.quantity.frame)
              p.requestFrame.accept(f)
          } else if (f.png) {
            const deformation = a.deformation
            const factor = a.deformationFactor
            const suffix =
              deformation && factor !== undefined
                ? `-scale-${Number(factor.toPrecision(6))}-phase-${deformation.phase_deg}`
                    .replaceAll('.', '_')
                    .replaceAll('+', '')
                : ''
            download(f.png, 'studio-r' + a.revision + '-' + (a.run || 'cad') + suffix + '.png')
          }
          if (f.thumbnail && !a.run && a.revision === p.current && f.thumbnail.size <= 45000) {
            void f.thumbnail.arrayBuffer().then((data) => p.client.query({
              op: 'thumbnail', base: a.revision, png: btoa(String.fromCharCode(...new Uint8Array(data))),
            })).catch(() => {})
          }
        },
      })
    } catch (e) {
      error(explain(e))
    }
    return () => view.current?.dispose()
  }, [instance])
  const key = sceneKey(layer) +
    '/' +
    (props.cad?.context.map((l) => l.build).join() || '')
  useEffect(() => {
    if (!ready) return
    figure.current = undefined
    let live = true
    const transfer = new AbortController()
    latest.current.cad?.prepare('Transferring verified scene')
    setFailure('')
    setScene(previous => previous?.source && layer.source && previous.run === layer.run &&
      previous.source.quantity.frame !== layer.source.quantity.frame ? previous : undefined)
    manifest.current = undefined
    const fetchScene = async (l: Layer): Promise<ArrayBuffer | true> =>
      l.packet && view.current?.resident.has(l.packet) ? true : client.scene(l, transfer.signal)
    Promise.all(
      [layer, ...(props.cad?.context || [])].map(async (l) => ({ layer: l, raw: await fetchScene(l) })),
    )
      .then(([primary, ...extra]) => {
        if (!live) return
        latest.current.cad?.prepare('Checking and preparing display')
        const c = latest.current.camera.current,
          v = view.current!
        v.loaded = false
        v.pending = []
        // Keep the branch paths, wall openings and offset bends visible from the first frame.
        const plan = latest.current.cad?.local ||
          ['flow-cell', 'thermal-flexure', 'cold-plate', 'offset-bend', 'gas-mixer', 'light-guide', 'solar-trough'].includes(document.documentElement.dataset.tutorial ?? '')
        const normal = layer.cut?.level == null && !layer.cut?.additional && layer.cut?.normal
        if (!c && latest.current.cad && !latest.current.cad.local &&
            document.documentElement.dataset.tutorial === 'twin-driver') {
          // Look towards the baffle from +Z, retaining the depth of the projecting pistons.
          v.gesture({ direction: [0, -0.5, Math.sqrt(0.75)], orient: 'Fit', project: true })
        } else if (!c && normal && Math.hypot(...normal) > 1e-12) {
          const distance = Math.hypot(...normal)
          // Keep +X to the right in an XZ section, as in the ZX camera preset.
          const sign = !normal[0] && !normal[2] && normal[1] > 0 ? -1 : 1
          v.gesture({ direction: normal.map(x => sign * x / distance), orient: 'Fit', project: true })
        } else v.gesture(c ? { restore: c } : { orient: plan && !layer.cut?.additional ? 'XY' : 'Default', project: true })
        v.display(latest.current.style, latest.current.selected)
        v.load(primary.raw, layer, extra)
      })
      .catch((e) => {
        if (live) {
          latest.current.cad?.prepare()
          const message = explain(e)
          latest.current.onRenderFailure?.(message)
          setFailure(message)
        }
      })
    return () => {
      live = false
      transfer.abort()
    }
  }, [ready, key])
  useEffect(() => {
    // A scene transfer may overlap a UI update. Never address the previous mesh
    // with the new build's vertex IDs. load() takes the latest style and selection.
    const shown = view.current?.layer
    if (shown && (!layer.build || layer.build === shown.build) && sameQuantity(shown.source, layer.source))
      view.current?.display(style, selected)
  }, [style, selected.join(','), instance])
  function send(g: Gesture) {
    view.current?.gesture(g)
  }
  const loaded =
    scene &&
    (!layer.build || scene.build === layer.build) &&
    sameFrame(scene, layer) && scene.run === layer.run &&
    scene.revision === layer.revision &&
    !failure
  useEffect(() => {
    const request = props.requestFrame
    if (loaded && request && request.index === field?.frame)
      send({snapshot: true, captureId: request.id})
  }, [loaded, props.requestFrame?.id, field?.frame])
  const revealed = useRef<Style['particlePath']>(undefined)
  useEffect(() => {
    const path = style.particlePath
    if (!path?.reveal || path === revealed.current || !loaded || layer.cut ||
        frame?.pathSelection?.[0] !== path.particle || frame.pathSelection[1] !== path.sample) return
    revealed.current = path
    // Fit once for an explicit off-screen arrival. Scrubbing never fights a manual pan.
    if (!frame.pathCursor || frame.pathCursor.some(v => v < .02 || v > .98)) send({ orient: 'Fit' })
  }, [style.particlePath, frame, loaded, layer.cut])
  const previousFrame = !failure && !loaded && scene?.source && scene.run === layer.run &&
    scene.source.quantity.frame !== field?.frame ? scene.source.quantity : undefined
  const thumbnailKey = loaded && props.saveThumbnail && style.visible && !props.cad?.empty && !layer.run && layer.build
    ? client.project + '/' + current + '/' + layer.build : ''
  useEffect(() => {
    if (!thumbnailKey || thumbnail.current === thumbnailKey) return
    thumbnail.current = thumbnailKey
    send({ thumbnail: true })
  }, [thumbnailKey])
  useImperativeHandle(
    props.cad?.commands,
    () => (g: Gesture) => {
      if (!loaded) return false
      send(g)
      return true
    },
    [loaded],
  )
  const mode = style.mode === 'Temperature' && record
  const values = loaded ? frame?.scalar : undefined
  // Use one unit for the archive even when each frame has its own color range.
  const peak = values && (field?.study === 'stationary' || Array.isArray(style.limits))
    ? Math.max(Math.abs(values.minimum), Math.abs(values.maximum))
    : props.seriesLimits ? Math.max(...props.seriesLimits.map(Math.abs)) : 0
  const [legendUnit, multiplier] = chartScale(unit, peak, layer.source?.evaluation?.field)
  const tick = thermal ? displayUnits.temperature : (x: number) => String(Number((x * multiplier).toPrecision(6)))
  const palette = values && transfer(values.palette, values.center, values.minimum, values.maximum)
  const [centerText, enterCenter] = useState<string>()
  const editable = !layer.cut && !layer.volume && !!loaded && (layer.revision === current || !!props.reviewedPick)
  const lineMesh = scene?.elementFamily === 'line2'
  const pickable =
    !lineMesh && editable && style.visible && style.mode !== 'Wire' && (style.highlight !== 'curve' || style.edges)
  const [probing, setProbing] = useState(false)
  const canProbe = !!(!lineMesh && loaded && layer.source && mode && style.visible &&
    !layer.volume && !layer.deformation && !layer.mirrored && !style.plane)
  const measuring = probing && canProbe
  const sample = measuring ? frame?.surfaceProbe : undefined
  const anchor = measuring ? frame?.lineStart : undefined
  const distance = anchor && sample ? Math.hypot(...anchor.xyz_m.map((v, i) => v - sample.xyz_m[i])) : 0
  function stopProbe() {
    if (probing) send({ probe: null, anchor: null })
    setProbing(false)
  }
  useEffect(() => {
    if (!canProbe || style.nodeLocation) stopProbe()
  }, [key, canProbe, style.nodeLocation])
  const ids = props.cad?.ids ?? props.eligibleIds ?? (scene ? eligible(scene, filter) : [])
  function apply(hits: number[], intent: Intent = 'replace') {
    if (!editable || !scene) return
    props.epoch.current++
    if (props.cad) props.cad.apply(hits, intent)
    else props.onPick(scene, hits, intent)
  }
  function clear() {
    apply([])
  }
  function invert() {
    apply(ids, 'toggle')
  }
  function resetDrag() {
    drag.current = null
    cursor('')
    outline(undefined)
  }
  const cursorMode =
    motion ||
    (!pickable
      ? 'default'
      : boxMode
        ? 'window'
        : props.cad?.measuring
          ? 'measure'
          : props.cad?.level || 'boundary')
  const count = props.cad?.selectedCount ?? selected.length
  const timings = [...samples.current].sort((a, b) => a - b)
  const change = (s: Partial<Style>) => setStyle({ ...style, ...s })
  const scale = Math.max(...(frame?.axis.map((a) => Math.hypot(a[0], a[1])) || [1]))
  const toolbar = useRef<HTMLDivElement>(null)
  const [toolbarSize, sizeToolbar] = useState('wide')
  useLayoutEffect(() => {
    const element = toolbar.current
    if (!element) return
    function resize(width: number) {
      const em = width / parseFloat(getComputedStyle(element!).fontSize)
      sizeToolbar(em < (latest.current.layer.source ? 52 : 38) ? 'narrow' : em < 62 ? 'compact' : 'wide')
    }
    const observer = new ResizeObserver(([entry]) => resize(entry.contentRect.width))
    resize(element.clientWidth)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  const overflow = !!layer.source || (!!props.cad && toolbarSize !== 'wide')
  const foldViews = overflow && toolbarSize === 'narrow'
  const orientations = ['Iso', 'XY', 'YZ', 'ZX'].map(orient => (
    <button key={orient} onClick={() => send({ orient })}>{orient}</button>
  ))
  const projectionTool = (
    <button title="Switch projection" onClick={() => send({ project: !frame?.camera.parallel })}>
      <Box />
      {frame?.camera.parallel ? 'Ortho' : 'Perspective'}
    </button>
  )
  const zoomTools = (
    <>
      <button title="Zoom in (+)" onClick={() => send({ zoom: 1.2 })}><Plus /></button>
      <button title="Zoom out (-)" onClick={() => send({ zoom: 1 / 1.2 })}><Minus /></button>
    </>
  )
  const graphicsTools = (
    <>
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
      <button
        title={
          props.cad ? (props.cad.empty ? 'Show all objects' : 'Hide all objects') : 'Show or hide object'
        }
        onClick={() => change({ visible: !style.visible })}
      >
        {style.visible && !props.cad?.empty ? <Eye /> : <EyeOff />}
      </button>
      <button
        title="Save viewport PNG without overlays"
        disabled={!loaded}
        onClick={() => send({ snapshot: true })}
      >
        <Capture />
      </button>
      {layer.source && (
        <button
          disabled={!loaded || !mode || !values || !style.visible || !!props.requestFrame}
          onClick={() => {
            if (figure.current) return
            const id = 'figure-' + crypto.randomUUID()
            figure.current = { id, key: sceneKey(layer), options: {
              title, temperatureUnit: thermal ? displayUnits.unit : undefined,
              temperature: thermal ? displayUnits.temperature : undefined,
              axes: style.axes, legendPeak: peak,
              volumeCrop: style.volumeStyle?.crop,
              annotation: style.nodeLocation,
            } }
            warn('')
            send({ snapshot: true, captureId: id })
          }}
        >
          Export figure PNG
        </button>
      )}
      <button title="Graphics diagnostics" onClick={() => setInfo(!info)}>
        <Info />
      </button>
    </>
  )
  return (
    <>
      <div className="toolbar" ref={toolbar}>
        {canProbe && (
          <button type="button" aria-pressed={measuring}
            title="Click a visible triangle to estimate the field · Esc exits"
            onClick={() => {
              if (measuring) return stopProbe()
              props.clearLocation?.()
              boxTool(false)
              setProbing(true)
            }}>Probe surface</button>
        )}
        {(!layer.source && !lineMesh || pickable) && (
          <>
            <button
              disabled={!pickable}
              aria-label="Single selection"
              title="Click to replace · Shift click adds · Ctrl click toggles"
              aria-pressed={!boxMode && !measuring}
              onClick={() => { stopProbe(); boxTool(false) }}
            >
              <MousePointer2 />
            </button>
            <button
              disabled={!pickable}
              aria-label="Rectangle selection"
              title="Rectangle (B) · Window → · Crossing ← · Through all depths"
              aria-pressed={boxMode}
              onClick={() => { stopProbe(); boxTool(!boxMode) }}
            >
              <BoxSelect />
            </button>
            {!layer.sweepReview && <button
              title="Selection inspector"
              aria-pressed={list}
              onClick={props.cad?.open ?? (() => showList(!list))}
            >
              <ListChecks /> {count}
            </button>}
            {props.cad && (
              <>
                <select
                  className="levelFilter"
                  aria-label="Pick level"
                  title="Filter the entities eligible for selection"
                  value={props.cad.level}
                  disabled={!editable || !!props.cad.operand}
                  onChange={(e) => {
                    boxTool(false)
                    props.cad?.filter(e.target.value)
                  }}
                >
                  {props.cad.levels.map((l) => (
                    <option key={l} value={l}>
                      {
                        (
                          {
                            object: 'Objects',
                            domain: 'Domains',
                            boundary: 'Boundaries',
                            edge: 'Edges',
                            point: 'Vertices',
                          } as Record<string, string>
                        )[l]
                      }
                    </option>
                  ))}
                </select>
                <button
                  title="Measure between two native vertices"
                  aria-label="Measure distance"
                  disabled={!editable || !!props.cad.operand}
                  aria-pressed={props.cad.measuring}
                  onClick={() => {
                    boxTool(false)
                    props.cad?.measure()
                  }}
                >
                  <Ruler />
                </button>
              </>
            )}
          </>
        )}
        {!layer.volume && <select
          aria-label="Representation"
          title={mode ? title : style.mode}
          value={style.mode}
          onChange={(e) => change({ mode: e.target.value as Style['mode'] })}
        >
          <option>Surface</option>
          {props.cad && <option>Interfaces</option>}
          <option value="Mesh">{props.cad ? 'Facets' : 'Mesh'}</option>
          <option value="Wire">{props.cad ? 'Facet wire' : 'Wire'}</option>
          {record && (
            <option value="Temperature">{layer.metric ? metricNames[layer.metric] : layer.source ? 'Field' : title}</option>
          )}
        </select>}
        {mode && values && palette && !isQuality(layer.metric) && (
          <>
            <select
              aria-label="Color map"
              value={palette.name}
              onChange={(e) => {
                const name = e.target.value as Palette
                const centerK = name === 'Blue–red' ? (values.minimum + values.maximum) / 2 : undefined
                enterCenter(undefined)
                change({ palette: name, centerK })
              }}
            >
              {Object.keys(maps).map((name) => (
                <option key={name} disabled={name === 'Blue–red' && values.minimum === values.maximum}>
                  {name}
                </option>
              ))}
            </select>
            {(layer.source || layer.optical) && (
              <ScaleEditor values={values} style={style} change={change} unit={thermal ? 'K' : unit} />
            )}
            {palette.name === 'Blue–red' && (
              <label title="Reference in native units, strictly inside the field range">
                Centre ({thermal ? 'K' : unit}){' '}
                <input
                  aria-label={'Diverging centre in ' + (thermal ? 'kelvin' : unit)}
                  type="number"
                  step="any"
                  className="colorCenter"
                  value={centerText ?? String(values.center)}
                  aria-invalid={
                    !!centerText && !(+centerText > values.minimum && +centerText < values.maximum)
                  }
                  onChange={(e) => {
                    const t = e.target.value
                    enterCenter(t)
                    if (t && +t > values.minimum && +t < values.maximum) change({ centerK: +t })
                  }}
                  onBlur={() => enterCenter(undefined)}
                />
              </label>
            )}
          </>
        )}
        <button title="Fit (F)" onClick={() => send({ orient: 'Fit' })}>
          <Focus />
        </button>
        {!overflow && zoomTools}
        {!foldViews && orientations}
        {!overflow && projectionTool}
        {overflow ? (
          <ToolOptions label="Graphics options" icon={<Ellipsis aria-hidden="true" />}>
            <div className="engineering-actions">
              {foldViews && orientations}
              {projectionTool}
              {zoomTools}
              {graphicsTools}
            </div>
          </ToolOptions>
        ) : graphicsTools}
      </div>
      {previousFrame && (
        <div className="caption viewport-source" role="status">
          <b>{fieldTitle(scene?.source)}</b>
          <span>
            {previousFrame.study === 'time' ? Number(previousFrame.time_s.toPrecision(10)) + ' s' :
              previousFrame.study === 'freq' ? Number(previousFrame.frequency_Hz.toPrecision(10)) + ' Hz' :
              previousFrame.study === 'eigen' ? modeLabel(previousFrame) : ''} · Loading next frame…
          </span>
        </div>
      )}
      {loaded && (
        <div className="caption viewport-source">
          {style.plane && (
            <strong>
              Section ·{' '}
              {style.plane.open
                ? 'open clip'
                : style.mode === 'Wire'
                  ? 'wire · open'
                  : frame?.cap?.fallback
                    ? 'open · fill unavailable'
                    : frame?.cap?.areas.length
                      ? 'material fill · display only'
                      : 'no cut material'}
            </strong>
          )}
          <b>
            {mode
              ? layer.metric
                ? metricNames[layer.metric]
                : layer.volume ? 'Volume · ' + title : layer.cut
                  ? (layer.cut.level != null ? layer.cut.additionalLevels ? 'Isosurfaces · ' : 'Isosurface · ' : layer.cut.additional
                    ? (layer.cut.additionalNormals ? 'Sections · ' : 'Parallel sections · ') : 'Cut plane · ') + (thermal && !layer.source?.temporal ? 'Temperature' : title)
                  : thermal && !layer.source?.temporal
                    ? 'Temperature · T'
                    : title
              : layer.run
                ? layer.worst !== undefined
                  ? 'Cell inspection'
                  : layer.optical ? 'Optical mesh'
                    : scene.nativeMesh ? 'OpenFOAM mesh' : scene.elementOrder === 1 ? 'Linear mesh' : 'Quadratic mesh'
                : props.cad?.preview || 'Geometry'}{' '}
          </b>
          <span>
            {props.cad && props.reviewedPick && !layer.run && layer.revision !== current
              ? 'Current geometry · built at r' + layer.revision
              : contextLabel(
                  layer.revision,
                  current,
                  mode ? 'result' : layer.run ? 'mesh' : 'geometry',
                )}{' '}
            · {scene.representation}
            {scene.deformation && scene.deformationFactor !== undefined && (
              <strong> · {field?.study === 'eigen' ? 'Mode scale' : 'Displacement scale'}{' '}
                {Number(scene.deformationFactor.toPrecision(6))}×
                {field?.study === 'freq' && ` · Phase ${scene.deformation.phase_deg}°`}
              </strong>
            )}
            {scene.meridian && (scene.mirrored ? ' · Mirrored section · display only' : ' · Radius ≥ 0')}
            {field?.study === 'eigen' && ' · ' + modeLabel(field)}
            {field?.study === 'freq' && ' · f = ' + Number(field.frequency_Hz.toPrecision(10)) + ' Hz'}
            {layer.source?.temporal_interval_s ? ' · ' + layer.source.temporal_interval_s.map(value => Number(value.toPrecision(10))).join('–') + ' s' :
              field?.study === 'time' && ' · t = ' + Number(field.time_s.toPrecision(10)) + ' s'}
            {layer.source?.difference ? ' · Shared archived mesh' :
              layer.source?.evaluation && (layer.source.evaluation.derived ? ' · Derived at nodes' : ' · Nodal field')}
            {mode && frame?.flow === null && ' · Vector overlay unavailable on this mesh'}
            {!!frame?.streamlineCount && ` · Spatial seeds ${frame.streamlineCount} · translucent velocity surface`}
            {mode && frame?.flow && (
              frame.flow.mode === 'arrows'
                ? (layer.cut ? ' · In-plane · ' : ' · ') + frame.flow.count + ' arrows · peak ' + displayUnits.number(frame.flow.peak * (scene.fluxHash ? multiplier : 1)) + (' ' + (scene.fluxHash ? legendUnit : 'm/s') + ' · below 3% hidden')
                : (layer.cut ? ' · In-plane · ' : ' · ') + frame.flow.count + (scene.fluxHash ? ' field lines · seed ' : field?.study === 'time' ? ' instantaneous streamlines · seed ' : ' streamlines · seed ') + (layer.cut ? 'UV' : 'XY')[frame.flow.axis] +
                  ' = ' + displayUnits.number(frame.flow.plane) + ' m' +
                  (frame.flow.count ? '' : ' · move the seed line inside the domain')
            )}
            {mode && frame?.contourLevels === null && ' · Too many segments. Choose fewer levels.'}
            {mode && frame?.contourLevels?.length === 0 && ' · No contour crossings'}
            {mode && !isQuality(layer.metric) && values?.padded && ' · Nearly uniform · padded scale'}
            {mode &&
              style.limits &&
              (style.limits === 'symmetric' ? ' · Symmetric scale' : ' · Fixed scale')}
          </span>
          {measuring && <div className="surface-reading" role="status">
            {sample ? <>
              <b>Linear estimate · {tick(sample.value)} {legendUnit}</b>
              <span>XYZ (m) · {sample.xyz_m.map(x => Number(x.toPrecision(6))).join(', ')}</span>
              {props.analyzePoint && (anchor ? <>
                <span>Length · {Number(distance.toPrecision(6))} m</span>
                <button type="button" disabled={!distance}
                  onClick={() => props.analyzePoint?.(anchor.xyz_m, sample.xyz_m)}>Open line profile</button>
              </> : <>
                <button type="button" title="Evaluate these coordinates on the archived field"
                  onClick={() => props.analyzePoint?.(sample.xyz_m)}>Open point analysis</button>
                <button type="button" onClick={() => send({ anchor: sample.xyz_m, probe: null })}>Start line</button>
              </>)}
            </> : <span>{anchor ? 'Click the end of the line' : 'Click a surface to sample the display triangles'} · Esc exits</span>}
            {anchor && <button type="button" onClick={() => send({ anchor: null })}>Clear line</button>}
          </div>}
          {style.nodeLocation && mode && <button type="button" className="clear-location"
            onClick={props.clearLocation} title={'Clear projected node marker · XYZ (m) ' + style.nodeLocation.xyz_m.map(x => Number(x.toPrecision(7))).join(', ')}>
            {style.nodeLocation.label || (style.nodeLocation.end === 'minimum' ? 'Min' : 'Max')} · Node {style.nodeLocation.node} · {
              tick(style.nodeLocation.value)} {legendUnit} ×
          </button>}
          {props.cad?.empty && <strong>All surfaces hidden · use Show all</strong>}
        </div>
      )}
      <div className="viewport-body">
      <div className={'stage' + (boxMode ? ' boxing' : '')}>
        {hint && <strong className="cadHint">{hint}</strong>}
        {list && (
          <aside className="selectionPanel" aria-label="Selection inspector">
            <strong>Selection · {selected.length}</strong>
            <button aria-label="Close selection inspector" onClick={() => showList(false)}>
              ×
            </button>
            <select
              aria-label="Entity filter"
              value={filter}
              onChange={(e) => {
                props.epoch.current++
                setFilter(e.target.value as Filter)
              }}
            >
              <option value="boundary">Boundaries</option>
              {!!scene?.terminals.length && <option value="contact">Contact faces</option>}
              <option disabled>Domains · unavailable</option>
              <option disabled>Edges · unavailable</option>
              <option disabled>Points · unavailable</option>
            </select>
            <div className="row">
              <button disabled={!editable} onClick={() => apply(ids)}>
                Select all
              </button>
              <button disabled={!editable} onClick={invert}>
                Invert
              </button>
              <button disabled={!editable} onClick={clear}>
                Clear
              </button>
            </div>
            <small>
              Shift adds · Ctrl toggles · B for box
              <br />
              Window → · Crossing ← · Through all depths
              <br />
              Inspection only · no assignment
            </small>
            {!editable && <p>Open current geometry to select.</p>}
            {scene &&
              ids.map((id) => {
                const owner = scene.owners[id]
                return (
                  <div className="boundaryRow" key={id} title={scene.signatures[id]}>
                    <label>
                      <input
                        type="checkbox"
                        checked={selected.includes(id)}
                        disabled={!editable}
                        onChange={() => apply([id], 'toggle')}
                      />{' '}
                      {id}
                    </label>
                    {owner ? (
                      <button
                        disabled={!editable}
                        title={'Reveal owner ' + owner}
                        onClick={() => props.inspectOwner(owner)}
                      >
                        {props.describeOwner(owner)}
                      </button>
                    ) : (
                      <small>No feature</small>
                    )}
                  </div>
                )
              })}
          </aside>
        )}
        {rectangle && (
          <div
            className={'marquee ' + (rectangle[2] < rectangle[0] ? 'crossing' : '')}
            style={{
              left: Math.min(rectangle[0], rectangle[2]) * 100 + '%',
              top: Math.min(rectangle[1], rectangle[3]) * 100 + '%',
              width: Math.abs(rectangle[0] - rectangle[2]) * 100 + '%',
              height: Math.abs(rectangle[1] - rectangle[3]) * 100 + '%',
            }}
          >
            {rectangle[2] < rectangle[0] ? 'Crossing' : 'Window'}
          </div>
        )}
        <canvas
          data-result-frame={loaded ? scene.source?.quantity.frame : undefined}
          data-symbol-count={frame?.symbolCount || 0}
          data-path-points={frame?.pathPoints || 0}
          data-streamline-count={frame?.streamlineCount || 0}
          data-streamline-sample={frame?.streamlineSample}
          key={instance}
          ref={canvas}
          data-tool={cursorMode}
          data-cap={JSON.stringify(frame?.cap)}
          data-section={style.plane?.offset}
          data-build={layer.build}
          style={{ cursor: measuring && !motion ? 'crosshair' : cadCursor(cursorMode, modifier) }}
          data-heap={frame?.heap}
          data-camera={JSON.stringify(frame?.camera)}
          data-draws={frame?.draws}
          data-highlights={frame?.highlights}
          data-curves={frame?.curveCount}
          data-render-ms={frame?.ms}
          data-pixels={frame?.pixels.join('x')}
          data-disk={JSON.stringify(frame?.disk)}
          tabIndex={0}
          aria-label="Engineering view. Arrows orbit, Shift arrows pan, plus or minus zoom, F fits."
          onContextMenu={(e) => {
            e.preventDefault()
            if (e.nativeEvent.detail === 0 && e.nativeEvent.button !== 2)
              props.cad?.menu(e.clientX, e.clientY)
          }}
          onKeyDown={(e) => {
            leave()
            if (e.shiftKey || e.ctrlKey || e.metaKey) modify(e.shiftKey ? 'add' : 'toggle')
            const k = e.key,
              x = k === 'ArrowLeft' ? -1 : k === 'ArrowRight' ? 1 : 0,
              y = k === 'ArrowUp' ? -1 : k === 'ArrowDown' ? 1 : 0
            if (k === ' ' && props.cad && editable) {
              e.preventDefault()
              if (!e.repeat) props.cad.space()
            }
            if (k.toLowerCase() === 'n' && editable) props.cad?.cycle()
            if (k === 'Escape') {
              if (drag.current) {
                if (drag.current.box) boxTool(false)
                resetDrag()
                e.preventDefault()
              } else if (measuring) {
                stopProbe()
                e.preventDefault()
              } else if (boxMode) {
                boxTool(false)
                e.preventDefault()
              } else if (props.cad?.measuring) {
                props.cad.measure()
                e.preventDefault()
              } else if (!props.cad?.operand && count) {
                clear()
                e.preventDefault()
              }
              return
            }
            if ((e.ctrlKey || e.metaKey) && ['a', 'i'].includes(k.toLowerCase())) {
              e.preventDefault()
              if (k.toLowerCase() === 'a') apply(ids)
              else invert()
              return
            }
            if (k.toLowerCase() === 'b' && pickable) {
              stopProbe()
              boxTool(!boxMode)
              return
            }
            if (x || y) {
              e.preventDefault()
              send(e.shiftKey ? { pan: [x * 0.05, y * 0.05] } : { orbit: [x * 8, y * 8] })
            }
            if (k === '+' || k === '=' || k === '-') send({ zoom: k === '-' ? 1 / 1.15 : 1.15 })
            if (k.toLowerCase() === 'f') send({ orient: 'Fit' })
          }}
          onKeyUp={(e) => modify(e.shiftKey ? 'add' : e.ctrlKey || e.metaKey ? 'toggle' : '')}
          onPointerLeave={() => {
            leave()
            modify('')
          }}
          onBlur={() => {
            resetDrag()
            modify('')
            leave()
          }}
          onWheel={(e) => {
            leave()
            if (!e.ctrlKey) {
              clearTimeout(wheel.current)
              cursor(e.deltaY < 0 ? 'zoom-in' : 'zoom-out')
              wheel.current = window.setTimeout(() => cursor(''), 180)
            }
            if (!e.ctrlKey) send({ zoom: Math.exp(-Math.max(-200, Math.min(200, e.deltaY)) * 0.001) })
          }}
          onPointerDown={(e) => {
            leave()
            clearTimeout(wheel.current)
            cursor('')
            e.currentTarget.setPointerCapture(e.pointerId)
            warn('')
            view.current?.measure()
            menuPick.current = null
            drag.current = {
              pixels: frame?.pixels.join(),
              x: e.clientX,
              y: e.clientY,
              pan: e.button !== 0 || (!boxMode && !e.altKey && e.shiftKey),
              moved: false,
              box: e.button === 0 && (boxMode || e.altKey),
              intent: e.ctrlKey || e.metaKey ? 'toggle' : e.shiftKey ? 'add' : 'replace',
              epoch: props.epoch.current,
            }
          }}
          onPointerMove={(e) => {
            const d = drag.current
            if (!d) {
              modify(e.ctrlKey || e.metaKey ? 'toggle' : e.shiftKey ? 'add' : '')
              if (!props.cad || !pickable || boxMode) return
              leave()
              const token = hover.current,
                epoch = props.epoch.current
              const point = fraction(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect())
              const intent = e.ctrlKey || e.metaKey ? 'toggle' : e.shiftKey ? 'add' : 'replace'
              timer.current = window.setTimeout(() => {
                if (token === hover.current)
                  send({
                    epoch,
                    query: { hover: token, point, intent, through: props.cad?.through, filter },
                  })
              }, 120)
              return
            }
            const x = e.clientX - d.x,
              y = e.clientY - d.y
            if (!d.moved && Math.hypot(x, y) < 4) return
            if (d.box) cursor(x < 0 ? 'crossing' : 'window')
            else if (!d.moved) cursor(d.pan ? 'move' : 'rotate')
            d.moved = true
            if (d.box) {
              const b = e.currentTarget.getBoundingClientRect()
              outline([...fraction(d.x, d.y, b), ...fraction(e.clientX, e.clientY, b)])
              return
            }
            d.x = e.clientX
            d.y = e.clientY
            send(
              d.pan
                ? { pan: [x / e.currentTarget.clientWidth, y / e.currentTarget.clientHeight] }
                : { orbit: [-0.35 * x, 0.35 * y] },
            )
          }}
          onPointerCancel={resetDrag}
          onPointerUp={(e) => {
            const d = drag.current
            resetDrag()
            const context =
              d &&
              !d.moved &&
              e.button === 2 &&
              Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4 &&
              props.cad
            if (context && (!pickable || count || context.operand))
              return context.menu(e.clientX, e.clientY)
            if (d && !d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) >= 4) return
            if ((!pickable && !measuring) || !d || (!context && e.button !== 0) || (d.moved && !d.box)) return
            // A resized canvas may still display the previous projection until the worker catches up.
            view.current?.measure()
            if (d.pixels !== view.current?.lastSize || frame?.pixels.join() !== d.pixels) {
              warn('View resized · pick again when the view settles')
              return
            }
            const b = e.currentTarget.getBoundingClientRect(),
              end = fraction(e.clientX, e.clientY, b)
            if (measuring) return send({ probe: end })
            if (context) {
              e.currentTarget.focus()
              menuPick.current = { x: e.clientX, y: e.clientY, epoch: d.epoch }
            }
            const query = d.moved ? { box: [...fraction(d.x, d.y, b), ...end] } : { point: end }
            send({
              epoch: d.epoch,
              query: { ...query, through: props.cad?.through, filter, intent: d.intent },
            })
          }}
        />
        {previousFrame ? <div className="frame-transfer" /> : !loaded ? (
          <div className="cover">
            {failure ? (
              <>
                <b>Graphics unavailable</b>
                <span>{failure}</span>
                {document.documentElement.dataset.manager === 'true' &&
                  document.documentElement.dataset.connection !== 'Local workstation' &&
                  document.documentElement.dataset.adapter?.startsWith('Browser default') && (
                    <small>In Manager, use Project actions → Open with software graphics.</small>
                  )}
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
            {props.cad?.overlay}
            {props.emitter && frame && loaded && style.visible && !style.plane &&
              <EmitterOverlay source={props.emitter} frame={frame} />}
            {props.cad && frame && style.plane?.guide && (
              <Guide
                plane={style.plane}
                frame={frame}
                bounds={props.cad.bounds}
                change={props.cad.offset}
              />
            )}
            {loaded && mode && layer.source && frame && style.visible && !layer.volume && !layer.deformation && !layer.cut &&
              !style.plane && !measuring && <ProfileOverlay frame={frame} source={layer.source} />}
            {anchor?.cursor && <>
              {sample?.cursor && <svg aria-hidden="true" className="probe-line">
                <line x1={anchor.cursor[0]*100+'%'} y1={anchor.cursor[1]*100+'%'}
                  x2={sample.cursor[0]*100+'%'} y2={sample.cursor[1]*100+'%'} />
              </svg>}
              <span className="path-cursor node-cursor" aria-hidden="true"
                style={{ left: anchor.cursor[0] * 100 + '%', top: anchor.cursor[1] * 100 + '%' }} />
            </>}
            {sample?.cursor && (
              <span className="path-cursor surface-cursor" aria-hidden="true"
                style={{ left: sample.cursor[0] * 100 + '%', top: sample.cursor[1] * 100 + '%' }} />
            )}
            {loaded && frame?.nodeCursor && style.nodeLocation?.node === frame.nodeCursor[2] && <>
              {frame.nodeAxis && <svg aria-hidden="true" className="probe-line principal-axis">
                <line x1={frame.nodeAxis[0]*100+'%'} y1={frame.nodeAxis[1]*100+'%'}
                  x2={frame.nodeAxis[2]*100+'%'} y2={frame.nodeAxis[3]*100+'%'} />
              </svg>}
              <span className="path-cursor node-cursor" aria-hidden="true"
                style={{ left: frame.nodeCursor[0] * 100 + '%', top: frame.nodeCursor[1] * 100 + '%' }} />
            </>}
            {frame?.pathCursor && style.particlePath && (
              <span aria-hidden="true" className="path-cursor"
                style={{ left: frame.pathCursor[0] * 100 + '%', top: frame.pathCursor[1] * 100 + '%' }} />
            )}
            {frame && style.axes && (
              <svg className="axes" viewBox="-48 -48 96 96">
                {frame.axis.map(([x, y], i) => (
                  <g
                    key={i}
                    onClick={
                      props.cad
                        ? (e) =>
                            send({ direction: [0, 1, 2].map((j) => (i === j ? (e.shiftKey ? -1 : 1) : 0)) })
                        : undefined
                    }
                    fill={['#b8443e', '#007558', '#335abe'][i]}
                  >
                    <line
                      x1="0"
                      y1="0"
                      x2={(x * 30) / scale}
                      y2={(-y * 30) / scale}
                      stroke={['#b8443e', '#007558', '#335abe'][i]}
                      strokeWidth={2}
                    />
                    {props.cad && (
                      <>
                        <title>{'View along ' + 'XYZ'[i] + ' · Shift for opposite'}</title>
                        <circle cx={(x * 39) / scale} cy={(-y * 39) / scale} r={9} fill="#ffffffd9" />
                      </>
                    )}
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
                {frame.vendor} · WebGL2 pixel check passed · Init {frame.initMs.toFixed()} ms · Losses{' '}
                {losses}
                <br />
                {scene.points.toLocaleString()} points · {scene.boundaries} boundaries · Worker frames (
                {timings.length}) p50 {timings[Math.ceil(timings.length * 0.5) - 1]?.toFixed(1)} / p95{' '}
                {timings[Math.ceil(timings.length * 0.95) - 1]?.toFixed(1)} ms
                <br />
                {document.documentElement.dataset.adapter} ·{' '}
                {document.documentElement.dataset.adapter?.startsWith('Software requested') &&
                /SwiftShader/.test(frame.driver)
                  ? 'Software WebGL2'
                  : 'Acceleration unverified'}{' '}
                · WebGPU disabled · Display only
              </div>
            )}
          </>
        )}
      </div>
      {mode && style.visible && !isQuality(layer.metric) && (
        <div className="scale-column">
            {loaded && values && palette && (
              <div className="legend">
                <b title={palette.name}>{layer.metric ? metricNames[layer.metric] : legendUnit}</b>
                <div
                  className="scale"
                  style={{
                    background:
                      'linear-gradient(var(--scale-direction),' +
                      palette.stops.map(({ color, t }) => color + ' ' + t * 100 + '%').join(',') +
                      ')',
                  }}
                >
                  {frame?.contourLevels?.filter(value => value > values.minimum && value < values.maximum).map(value => (
                    <i key={value} title={tick(value)} style={{
                      '--level': 100 * (value - values.minimum) / (values.maximum - values.minimum) + '%',
                    } as React.CSSProperties} />
                  ))}
                </div>
                {Array.from({ length: 5 }, (_, i) => (
                  <span key={i}>
                    {layer.metric
                      ? Number(
                          (values.maximum - ((values.maximum - values.minimum) * i) / 4).toPrecision(4),
                        )
                      : tick(values.maximum - ((values.maximum - values.minimum) * i) / 4)}
                  </span>
                ))}
              </div>
            )}
        </div>
      )}
      </div>
      <div className="viewfoot">
        {props.cad && !props.reviewedPick && layer.revision !== current && (
          <button onClick={props.geometry}>Rebuild · F8</button>
        )}
        {layer.run && !layer.optical && <button onClick={props.geometry}>Current CAD</button>}
        {(!layer.source || pickable || warning) && <span>
          {(props.cad && !props.reviewedPick && layer.revision !== current
            ? 'Historical view · rebuild to pick current entities'
            : '') ||
            warning ||
            (props.cad && !pickable ? 'Picking unavailable' : '') ||
            props.cad?.measurement ||
            (props.cad?.operand ? props.cad.operand + ' · select in view or tree' : '') ||
            props.cad?.preview ||
            props.selectionCaption ||
            (props.cad && boxMode ? 'Window → · Crossing ← · Through all depths' : '') ||
            (props.cad && count
              ? 'Shift adds · Ctrl toggles'
              : selected.length === 1
                ? (scene?.surface === 'domain' ? 'Domain ' : 'Boundary ') + selected[0]
                : selected.length
                  ? selected.length + (scene?.surface === 'domain' ? ' domains' : ' boundaries')
                  : !pickable
                    ? 'Picking unavailable'
                    : boxMode
                      ? 'Window → · Crossing ← · Through all depths'
                      : 'Drag to orbit · Right drag to pan · Wheel to zoom')}
        </span>}
        {!layer.sweepReview && (!layer.source && !lineMesh || pickable) && <button
          title="Selection inspector and controls"
          onClick={props.cad?.open ?? (() => showList(!list))}
        >
          {props.cad?.level ??
            (boxMode
              ? 'Box · through'
              : filter === 'contact'
                ? 'Contact faces'
                : scene?.surface === 'domain'
                  ? 'Domains'
                  : 'Boundaries')}{' '}
          · {count}
        </button>}
      </div>
    </>
  )
}

function ScaleEditor({
  values,
  style,
  change,
  unit,
}: {
  values: NonNullable<Frame['scalar']>
  style: Style
  change: (style: Partial<Style>) => void
  unit: string
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const [error, fail] = useState('')
  const [low, lo] = useState('')
  const [high, hi] = useState('')
  function apply(limits?: Style['limits']) {
    const range = colorLimits(values.dataMin, values.dataMax, limits)
    const centerK = style.palette === 'Blue–red' ? (range.minimum + range.maximum) / 2 : undefined
    change({ limits, centerK })
    ref.current?.close()
  }
  return (
    <>
      <button
        onClick={() => {
          lo(String(values.minimum))
          hi(String(values.maximum))
          fail('')
          ref.current?.showModal()
        }}
      >
        Color limits
      </button>
      <EngineeringDialog
        ref={ref}
        aria-label="Color limits"
        className="scaleEditor"
        onKeyDown={(e) => e.stopPropagation()}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (!low.trim() || !high.trim() || !(+low < +high) || !Number.isFinite(+high - +low)) {
              fail('Enter finite limits with the upper value above the lower value.')
              return
            }
            apply([+low, +high])
          }}
        >
          <b>Color limits ({unit})</b>
          <p>
            Data range · {values.dataMin} to {values.dataMax}
          </p>
          <label>
            Lower limit
            <input type="number" step="any" value={low} onChange={(e) => lo(e.target.value)} />
          </label>
          <label>
            Upper limit
            <input type="number" step="any" value={high} onChange={(e) => hi(e.target.value)} />
          </label>
          <p>
            Values outside the limits use the endpoint colors. Evaluation and export use the original
            values.
          </p>
          {error && <p role="alert">{error}</p>}
          <div className="row wrap">
            <button type="button" onClick={() => apply()}>
              Automatic
            </button>
            <button type="button" onClick={() => apply('symmetric')}>
              Symmetric
            </button>
            <button type="button" onClick={() => ref.current?.close()}>
              Cancel
            </button>
            <button className="primary">Apply limits</button>
          </div>
        </form>
      </EngineeringDialog>
    </>
  )
}
